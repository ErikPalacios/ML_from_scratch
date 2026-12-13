#!/usr/bin/env python3
"""Un registro de métricas del equipo (uno por VENTANA_S) y su tabla en el MISMO buffer de la estación 6. Python 3.6. No se toca.

Lo usan vigia.py (lo arma y lo guarda), enviador_vigila.py (lo manda), el receptor de la Mac (lo valida) y tu pipeline/ (lo lee).

Un registro (JSON compacto, ≈ 1 KB):
  id          «<banda>-<arranque8>-m<seq>»: nace al GUARDAR, como el de un evento (la «m» lo distingue). Reintentar manda el
              mismo id y el receptor lo ignora (INSERT OR IGNORE).
  version     «metricas v1».  banda, arranque (un uuid4 por cada arranque del vigía), seq (su contador: 1, 2, 3…).
  boot_id     /proc/sys/kernel/random/boot_id: cambia en CADA arranque del kernel. Con él la Mac sabe que hora_mono volvió a 0
              (se fue la luz, alguien reinició la Jetson) aunque el reloj de la Jetson mienta.
  hora        la hora del reloj de la Jetson al cerrar la ventana (ISO 8601 con zona). Sin NTP ni pila puede estar mal.
  hora_mono   segundos desde que arrancó el kernel (CLOCK_MONOTONIC) al cerrar la ventana: no salta, pero solo vale dentro de un
              mismo boot_id.
  ventana_s, muestras   cuánto cubre y cuántas muestras (una cada MUESTRA_S) tiene.
  temp        {zona: [mín, media, máx]} en °C (thermal_zone*/type y temp, que viene en milésimas).
  mem_mb      disponible [mín, media, máx] (MemAvailable), total, swap_usado (máx), nvmap (máx; NvMapMemUsed si existe).
  gpu         carga [mín, media, máx] (0–1, /sys/devices/gpu.0/load viene en ‰), cur_mhz (media), tope_mhz (devfreq max_freq).
  cpu         en_linea (núcleos), tope_mhz (scaling_max_freq del cpu0).
  modo        {nombre: MAXN | 5W | desconocido, fuente: sysfs, nvpmodel: lo que diga /var/lib/nvpmodel/status, si se ve}.
  banda_cuentas  lo que pasó en la ventana (diferencias de las cuentas de /dev/shm/dojo-banda.json): productos, ok, no, dudoso,
              guardados, perdidos_disco; y fps [mín, media, máx] (de /dev/shm/dojo-ota.json).
  ota         ranura, version y fase (de /modelos/estado.json de la estación 7).
  buffer      atraso_eventos y atraso_metricas (lo que falta mandar), enviador_fallas (seguidas), disco_libre_mb,
              metricas_perdidas (las que no cupieron desde que arrancó el vigía).
  imagen      n, errores, ms (lo que costó medir), brillo [16 cuentas], nitidez [16 cuentas]: las medidas de la ventana.

La tabla «metricas» vive en /datos/buffer.db, la base de la estación 6, con los mismos pragmas (WAL, synchronous=FULL,
busy_timeout y max_page_count) porque la conexión se abre con buffer.abrir(). Eso importa: max_page_count es de la CONEXIÓN,
no del archivo; un proceso que escribe sin ponérselo puede crecer la base por encima del tope y dejar a la banda con «database
or disk is full» (revisión de hechos, VIVO con SQLite 3.22). Tabla() se niega a trabajar en una conexión sin tope.
No cambia user_version (buffer.py de la estación 6 truena si no es 1) ni toca sus tablas. Una transacción por registro (un
commit por minuto, no por muestra).
Además, un tope PROPIO: las métricas no pasan de METRICAS_MAX_MB (≈ 10 % del buffer). Al llegar, se adelgazan como abajo,
ANTES de tocar el tope compartido: así una métrica nunca le quita su lugar a un evento.
Con el disco lleno (o el tope propio), las métricas se sacrifican ANTES que los eventos:
  al guardar una métrica: (1) borra las métricas ya enviadas, (2) si no había, borra 1 de cada 2 de las no enviadas de la mitad
  más vieja (downsampling: queda una cada 2 minutos en vez de una cada minuto), (3) reintenta una vez; si no cabe, se pierde y
  se cuenta.
  NUNCA borra un evento ni una foto ni suelta la reserva de la estación 6 (es para los eventos).
  cuando un EVENTO no cabe: vigia_banda.py hace que buffer.hacer_lugar() llame primero a sacrificar(): lo mismo (1) y (2)
  antes de que la estación 6 haga lo suyo.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=, sin UPSERT (SQLite 3.22).
"""
import json
import os
import re
import sqlite3
import time

VERSION = "metricas v1"
ESQUEMA = """
CREATE TABLE IF NOT EXISTS metricas (
    n INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    arranque TEXT NOT NULL,
    seq INTEGER NOT NULL,
    json TEXT NOT NULL,
    creado REAL NOT NULL,
    enviado REAL,
    intentos INTEGER NOT NULL DEFAULT 0,
    error TEXT);
CREATE INDEX IF NOT EXISTS metricas_por_enviar ON metricas(enviado, n)
"""
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,15}-[0-9a-f]{8}-m[1-9][0-9]{0,11}$")
BANDA_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,15}$")
CAMPOS = {"id": str, "version": str, "banda": str, "arranque": str, "seq": int, "boot_id": str, "hora": str,
          "hora_mono": (int, float), "ventana_s": (int, float), "muestras": int, "temp": dict, "mem_mb": dict, "gpu": dict,
          "cpu": dict, "modo": dict, "banda_cuentas": dict, "ota": dict, "buffer": dict, "imagen": dict}
LLENO = ("database or disk is full", "disk i/o error")
SIN_TOPE = 1073741823                   # el max_page_count de una conexión que no se lo puso (SQLite 3.22)


def hacer_id(banda, arranque, seq):
    return "{}-{}-m{}".format(banda, arranque[:8], int(seq))


def a_json(r):
    return json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validar(r):
    """Lo que el receptor revisa de cada registro → lista de errores (vacía = bueno). No confía en nada de lo que llega."""
    if not isinstance(r, dict):
        return ["no es un objeto JSON"]
    errores = []
    for k, tipos in CAMPOS.items():
        if k not in r:
            errores.append("falta «{}»".format(k))
        elif r[k] is None or isinstance(r[k], bool) or not isinstance(r[k], tipos):
            errores.append("«{}» tiene otro tipo ({})".format(k, type(r[k]).__name__))
    if errores:
        return errores
    sobran = sorted(set(r) - set(CAMPOS))
    if sobran:
        errores.append("campos que no conozco: {}".format(", ".join(sobran)))
    if r["version"] != VERSION:
        errores.append("version «{}»: este receptor sabe «{}»".format(r["version"][:20], VERSION))
    if not BANDA_RE.match(r["banda"]):
        errores.append("banda «{}»".format(r["banda"][:20]))
    if not ID_RE.match(r["id"]) or r["id"] != hacer_id(r["banda"], r["arranque"], r["seq"]):
        errores.append("id «{}» no es <banda>-<arranque8>-m<seq>".format(r["id"][:60]))
    if not re.match(r"^[0-9a-f-]{32,36}$", r["boot_id"]):
        errores.append("boot_id «{}»".format(r["boot_id"][:40]))
    im = r["imagen"]
    if not (isinstance(im.get("brillo"), list) and isinstance(im.get("nitidez"), list) and isinstance(im.get("n"), int)):
        errores.append("imagen: brillo y nitidez son listas de cuentas y n un entero")
    return errores


def es_lleno(e):
    return isinstance(e, sqlite3.OperationalError) and any(x in str(e).lower() for x in LLENO)


class Tabla(object):
    """La tabla metricas en la conexión de un buffer de la estación 6 (buffer.abrir(...).db)."""

    def __init__(self, buf):
        self.buf = buf
        self.db = buf.db
        self.perdidas = 0                       # registros que no cupieron (desde que se abrió)
        self.sacrificadas = {"enviadas": 0, "sin_enviar": 0}
        self.paginas = self.db.execute("PRAGMA max_page_count").fetchone()[0]
        if self.paginas >= SIN_TOPE:
            raise RuntimeError("la conexión no tiene max_page_count: ábrela con buffer.abrir() de la estación 6")
        self.tope = int(float(os.environ.get("DOJO_VIGIA_METRICAS_MAX_MB") or leer_caso_metricas()) * 1048576)
        if self.db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'metricas'").fetchone()[0]:
            self.medir()                        # ya existe: nada que escribir (con el disco lleno, crearla tronaría)
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            for s in ESQUEMA.split(";"):
                if s.strip():
                    self.db.execute(s)
            self.db.execute("COMMIT")
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        self.medir()

    def medir(self):
        """Los bytes de JSON en la tabla (una pasada; se repite solo al abrir y después de sacrificar)."""
        self.bytes = self.db.execute("SELECT COALESCE(SUM(LENGTH(json)), 0) FROM metricas").fetchone()[0]
        return self.bytes

    def _insertar(self, r):
        texto = a_json(r)
        try:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT INTO metricas (id, arranque, seq, json, creado) VALUES (?, ?, ?, ?, ?)",
                            (r["id"], r["arranque"], r["seq"], texto, time.time()))
            self.db.execute("COMMIT")
            self.bytes += len(texto)
            return len(texto.encode("utf-8"))
        except sqlite3.OperationalError as e:
            if self.db.in_transaction:
                try:
                    self.db.execute("ROLLBACK")
                except sqlite3.OperationalError:
                    pass
            if es_lleno(e):
                return None
            raise

    def guardar(self, r):
        """Un registro (ya con id). → {"guardado", "bytes", "sacrificadas"}; nunca truena por disco lleno."""
        hecho = None
        if self.bytes + len(a_json(r)) > self.tope:   # el tope propio: se adelgaza antes de llegar al compartido
            hecho = self.sacrificar(objetivo=int(self.tope * 0.9))
        cabe = self.buf._cabe_sin_reserva()     # la reserva de la estación 6 es para borrar y para los eventos: no se toca
        b = self._insertar(r) if cabe else None
        if b is not None:
            return {"guardado": True, "bytes": b, "sacrificadas": hecho}
        hecho = self.sacrificar()
        b = self._insertar(r) if self.buf._cabe_sin_reserva() else None
        if b is None:
            self.perdidas += 1
        return {"guardado": b is not None, "bytes": b, "sacrificadas": hecho}

    def _borrar(self, sql, args=()):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            n = self.db.execute(sql, args).rowcount
            self.db.execute("COMMIT")
            return n
        except sqlite3.OperationalError as e:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            if not es_lleno(e):
                raise
            return 0

    def adelgazar(self):
        """1 de cada 2 de la mitad más vieja de las NO enviadas (queda una cada 2 minutos donde había una por minuto; otra pasada,
        una cada 4…). Por posición, no por número de fila: SQLite 3.22 no tiene funciones de ventana, se cuentan en Python."""
        filas = [f[0] for f in self.db.execute("SELECT n FROM metricas WHERE enviado IS NULL ORDER BY n")]
        viejas = filas[:len(filas) // 2]
        borrar = viejas[::2]
        n = 0
        for i in range(0, len(borrar), 500):
            parte = borrar[i:i + 500]
            n += self._borrar("DELETE FROM metricas WHERE n IN ({})".format(",".join("?" * len(parte))), parte)
        return n

    def sacrificar(self, objetivo=None):
        """Hace lugar con métricas: (1) las ya enviadas; (2) si no había, o si sigue arriba de `objetivo` (bytes), adelgaza las no
        enviadas. Nunca un evento. → cuántas de cada una."""
        hecho = {"enviadas": self._borrar("DELETE FROM metricas WHERE enviado IS NOT NULL"), "sin_enviar": 0}
        self.medir()
        if not hecho["enviadas"] or (objetivo is not None and self.bytes > objetivo):
            for _ in range(8):
                hecho["sin_enviar"] += self.adelgazar()
                self.medir()
                try:
                    self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")   # que el WAL devuelva su lugar entre pasada y pasada
                except sqlite3.OperationalError:
                    pass
                if objetivo is None or self.bytes <= objetivo:
                    break
        try:
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except sqlite3.OperationalError:
            pass
        for k, v in hecho.items():
            self.sacrificadas[k] += v
        return hecho

    def pendientes(self, n):
        return [(f[0], f[1]) for f in self.db.execute(
            "SELECT id, json FROM metricas WHERE enviado IS NULL ORDER BY n LIMIT ?", (int(n),))]

    def confirmar(self, ids, rechazados=None):
        ahora = time.time()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.executemany("UPDATE metricas SET enviado = ? WHERE id = ? AND enviado IS NULL", [(ahora, i) for i in ids])
            for i, err in (rechazados or {}).items():
                self.db.execute("UPDATE metricas SET enviado = ?, error = ? WHERE id = ?", (ahora, str(err)[:200], i))
            self.db.execute("COMMIT")
        except sqlite3.OperationalError:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def purgar(self, retener_s):
        """Las enviadas de hace más de retener_s (lo llama el enviador junto con la purga de la estación 6)."""
        self.db.execute("BEGIN IMMEDIATE")
        n = self.db.execute("DELETE FROM metricas WHERE enviado IS NOT NULL AND enviado < ?", (time.time() - retener_s,)).rowcount
        self.db.execute("COMMIT")
        if n:
            self.medir()
        return n

    def contar(self):
        q = lambda sql: self.db.execute(sql).fetchone()[0]   # noqa: E731
        return {"metricas": q("SELECT COUNT(*) FROM metricas"), "pendientes": q("SELECT COUNT(*) FROM metricas WHERE enviado IS NULL"),
                "bytes": self.bytes, "tope_bytes": self.tope, "perdidas": self.perdidas, "sacrificadas": dict(self.sacrificadas)}


def leer_caso_metricas():
    """METRICAS_MAX_MB de caso.env (el de la estación 8: junto a este archivo o dos carpetas arriba)."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    for d in (aqui, os.path.dirname(os.path.dirname(aqui))):
        ruta = os.path.join(d, "caso.env")
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.split("#", 1)[0].strip()
                    if linea.startswith("METRICAS_MAX_MB="):
                        return float(linea.split("=", 1)[1])
    return 50.0


def instalar_prioridad(buffer_mod):
    """Que un EVENTO que no cabe haga lugar primero con métricas: envuelve buffer.Buffer.hacer_lugar (sin tocar buffer.py)."""
    original = buffer_mod.Buffer.hacer_lugar
    if getattr(original, "_vigila", False):
        return

    def hacer_lugar(self, n=2000):
        try:
            self.soltar_reserva()                # la reserva de la estación 6 existe para esto: lugar para poder BORRAR (el WAL crece)
            t = getattr(self, "_tabla_metricas", None) or Tabla(self)
            self._tabla_metricas = t
            t.medir()
            # que quede lugar de verdad: la estación 6 pide 2 × RESERVA_ARCHIVO_MB libres para volver a escribir sin reserva
            libre = int(2.5 * self.reserva_archivo_mb * 1048576)
            antes = t.sacrificar(objetivo=max(t.bytes - libre, 0))
        except sqlite3.OperationalError:
            antes = {}
        hecho = original(self, n)
        hecho["metricas"] = sum(antes.values())
        return hecho

    hacer_lugar._vigila = True
    buffer_mod.Buffer.hacer_lugar = hacer_lugar
