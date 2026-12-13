#!/usr/bin/env python3
"""El buffer local de la banda: una base de datos SQLite (/datos/buffer.db) y una carpeta de fotos (/datos/fotos/) en la microSD
de la Jetson. banda.py escribe un evento por producto; enviador.py los lee, los manda a la Mac y marca los que la Mac confirmó.
Si se cae la red, los eventos se juntan aquí (el atraso, *backlog*) y salen cuando vuelve; si se va la luz, lo que ya se
confirmó (*commit*) sigue aquí al volver. Solo la biblioteca estándar; Python 3.6 (SQLite 3.22 en la Jetson). No se toca.

    from buffer import abrir
    b = abrir("/datos", banda="b1")            # crea o abre /datos/buffer.db, /datos/fotos/ y /datos/reserva
    arranque = b.nuevo_arranque()              # una vez por proceso de banda.py
    b.guardar(evento, seq=41, foto_jpeg=jpg)   # → {"guardado": True, "id": "b1-3f2a9c1e-41", "foto": True, ...}
    b.pendientes(50)                           # lo que falta mandar, en el orden en que se guardó
    b.confirmar(["b1-3f2a9c1e-41", ...])       # lo que la Mac dijo que ya tiene (aceptado o duplicado)
    b.revisar()                                # PRAGMA integrity_check y las cuentas

Las decisiones (y por qué):
  - WAL (*write-ahead log*): cada cambio se agrega al final de buffer.db-wal y de vez en cuando se pasa a la base (checkpoint).
    Un lector (el enviador) no bloquea al que escribe (la banda), y un corte a la mitad deja la base como estaba en el último
    commit: SQLite descarta del WAL lo que no se terminó.
  - synchronous=FULL (SQLITE_SYNC de caso.env): en WAL, cada commit hace fsync del WAL antes de decir «listo». Un commit que
    regresó sobrevive a un corte de luz. Con NORMAL la base no se corrompe, pero un corte puede perder los últimos commits.
  - Un commit por evento: a 0.67 eventos/s juntarlos casi no ahorra, y así un corte pierde a lo más el evento en curso.
  - El id nace AQUÍ, al guardar: «<banda>-<arranque8>-<seq>», con el seq que trae banda.py (su contador del arranque, no un
    AUTOINCREMENT). Reintentar el envío manda el mismo id; el receptor lo ignora. Un evento que no cupo deja un hueco en seq.
  - La foto primero, la fila después: la foto se escribe a un temporal en la misma carpeta, fsync, rename y fsync de la carpeta
    (escritura atómica: nunca hay una foto a medias con el nombre bueno); luego la fila, en una transacción. Un corte entre las
    dos deja una foto sin fila (se borra al abrir), nunca una fila que apunta a una foto rota.
  - Topes: BUFFER_MAX_MB con PRAGMA max_page_count (SQLite responde «database or disk is full» al llegar, antes que el disco; no
    se guarda en el archivo: se pone en cada abrir); FOTOS_MAX_MB y DISCO_RESERVA_MB (statvfs f_bavail) para las fotos.
  - Disco lleno: guardar() NO truena. Borrar en SQLite también escribe (en el WAL): con el disco lleno, un DELETE falla igual.
    Por eso hay un archivo de reserva (/datos/reserva, RESERVA_ARCHIVO_MB) que se suelta en el primer «no cabe». En orden:
    (1) borra fotos ya mandadas (archivos: liberan sin escribir en SQLite), (2) suelta la reserva, (3) purga lo ya mandado
    más viejo en lotes chicos (PURGA_LOTE filas por transacción, con checkpoint entre lotes), (3b) solo si no había nada
    mandado: borra fotos que no se han mandado (los eventos valen más que sus fotos), (4) reintenta una vez sin foto, y
    (5) si aun así no cabe, el evento se pierde y queda su hueco en seq. Nunca se borra un evento que no se ha mandado.
    La reserva es para BORRAR y para que el enviador marque lo confirmado, no para eventos nuevos: mientras está suelta, la banda
    solo guarda si hay lugar sin tocarla (lo libre del disco + las páginas vacías de la base ≥ 2 × RESERVA_ARCHIVO_MB). Se
    vuelve a crear cuando statvfs dice que sobra lugar.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=, sin UPSERT (SQLite 3.24+).
"""
import errno
import hashlib
import json
import os
import sqlite3
import time
import uuid

import evento as ev_mod

VERSION = "buffer v1"
ESQUEMA_VERSION = 1
ESQUEMA = """
CREATE TABLE IF NOT EXISTS arranques (arranque TEXT PRIMARY KEY, banda TEXT NOT NULL, inicio TEXT NOT NULL, mono REAL NOT NULL);
CREATE TABLE IF NOT EXISTS eventos (
    n INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    arranque TEXT NOT NULL REFERENCES arranques(arranque),
    seq INTEGER NOT NULL,
    json TEXT NOT NULL,
    foto TEXT,
    creado REAL NOT NULL,
    enviado REAL,
    intentos INTEGER NOT NULL DEFAULT 0,
    error TEXT);
CREATE INDEX IF NOT EXISTS eventos_por_enviar ON eventos(enviado, n);
CREATE TABLE IF NOT EXISTS fotos (id TEXT PRIMARY KEY, ruta TEXT NOT NULL, bytes INTEGER NOT NULL, sha256 TEXT NOT NULL,
                                  creada REAL NOT NULL, enviada REAL);
CREATE TABLE IF NOT EXISTS estado (clave TEXT PRIMARY KEY, valor INTEGER NOT NULL);
INSERT OR IGNORE INTO estado (clave, valor) VALUES ('purgados', 0)
"""
LLENO = ("database or disk is full", "disk i/o error")


def leer_caso():
    """caso.env de la estación 6: junto a este archivo (en la imagen, /opt/dojo/offline/caso.env), una o dos carpetas arriba
    (en el kit: imagen/offline/../../caso.env; en la Jetson: ~/dojo/offline/caso.env)."""
    aqui = os.path.dirname(os.path.abspath(__file__))
    for d in (aqui, os.path.dirname(aqui), os.path.dirname(os.path.dirname(aqui))):
        ruta = os.path.join(d, "caso.env")
        if os.path.exists(ruta):
            out = {}
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.split("#", 1)[0].strip()
                    if "=" in linea:
                        k, v = linea.split("=", 1)
                        out[k.strip()] = v.strip()
            return out
    return {}


def fsync_carpeta(carpeta):
    fd = os.open(carpeta or ".", os.O_RDONLY)
    try:
        os.fsync(fd)                        # que el rename (la entrada de la carpeta) también llegue a la microSD
    finally:
        os.close(fd)


def escribir_atomico(ruta, datos):
    """Temporal en la MISMA carpeta (rename no cruza sistemas de archivos) → write → flush → fsync → rename → fsync de la
    carpeta. El nombre bueno solo aparece cuando el archivo está completo y en la microSD; un corte a la mitad deja, a lo más,
    un <ruta>.tmp-<pid> que se borra al abrir."""
    tmp = "{}.tmp-{}".format(ruta, os.getpid())
    try:
        with open(tmp, "wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    fsync_carpeta(os.path.dirname(ruta))


def es_lleno(e):
    """¿Este error es «no cabe»? SQLite: «database or disk is full» (SQLITE_FULL, también al llegar a max_page_count) o
    «disk I/O error» (SQLITE_IOERR: p. ej. al crecer el -shm). Archivos: OSError ENOSPC (28) o EDQUOT."""
    if isinstance(e, sqlite3.OperationalError):
        return any(x in str(e).lower() for x in LLENO)
    return isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT)


def libre_mb(carpeta):
    """Lo libre para un proceso sin privilegios (statvfs f_bavail, no f_bfree: ext4 aparta 5 % para root, y el contenedor corre
    como root: root seguiría escribiendo cuando df ya dice 0)."""
    s = os.statvfs(carpeta)
    return s.f_bavail * s.f_frsize / 1048576.0


class Buffer(object):
    def __init__(self, carpeta, banda="b1", caso=None, sync=None):
        caso = caso if caso is not None else leer_caso()
        self.carpeta = carpeta
        self.fotos_dir = os.path.join(carpeta, "fotos")
        self.ruta = os.path.join(carpeta, "buffer.db")
        self.reserva = os.path.join(carpeta, "reserva")
        self.banda = banda
        self.arranque = None
        self.sync = (sync or caso.get("SQLITE_SYNC", "FULL")).upper()
        self.buffer_max_mb = float(caso.get("BUFFER_MAX_MB", 500))
        self.fotos_max_mb = float(caso.get("FOTOS_MAX_MB", 200))
        self.reserva_mb = float(caso.get("DISCO_RESERVA_MB", 1024))
        self.reserva_archivo_mb = float(caso.get("RESERVA_ARCHIVO_MB", 1))
        self.purga_lote = int(caso.get("PURGA_LOTE", 200))
        self.retener_s = float(caso.get("RETENER_ENVIADOS_S", 86400))
        self.fotos_pausadas = None              # None = se guardan; si no, el motivo
        self.perdidos_disco = 0                 # eventos que no cupieron ni después de hacer lugar (su seq queda como hueco)
        self.purgados = {"fotos_enviadas": 0, "reserva": 0, "eventos_enviados": 0, "fotos_sin_enviar": 0}
        self.limpiados = {"temporales": 0, "fotos_sin_fila": 0}
        for d in (carpeta, self.fotos_dir):
            if not os.path.isdir(d):
                os.makedirs(d)
        espera = float(caso.get("SQLITE_ESPERA_S", 10))
        self.db = sqlite3.connect(self.ruta, timeout=espera, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        modo = self.db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if modo.lower() != "wal":
            raise RuntimeError("SQLite no quiso WAL en {} (dijo {}): ¿es un sistema de archivos de red?".format(self.ruta, modo))
        self.db.execute("PRAGMA synchronous={}".format(self.sync))
        self.db.execute("PRAGMA busy_timeout={}".format(int(espera * 1000)))
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_size_limit={}".format(4 * 1048576))   # después de un checkpoint, el WAL vuelve a ≤ 4 MB
        self._esquema()
        # El tope de buffer.db. max_page_count NO se guarda en el archivo (al reabrir vuelve al máximo): va en cada abrir.
        pagina = self.db.execute("PRAGMA page_size").fetchone()[0]
        self.db.execute("PRAGMA max_page_count={}".format(int(self.buffer_max_mb * 1048576 / pagina)))
        self.poner_reserva()

    # ------------------------------------------------------------ esquema, reserva y limpieza
    def _esquema(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            v = self.db.execute("PRAGMA user_version").fetchone()[0]
            if v == 0:
                for sentencia in ESQUEMA.split(";"):      # (executescript haría COMMIT antes: aquí todo va en UNA transacción)
                    if sentencia.strip():
                        self.db.execute(sentencia)
                self.db.execute("PRAGMA user_version={}".format(ESQUEMA_VERSION))
            elif v != ESQUEMA_VERSION:
                raise RuntimeError("buffer.db tiene el esquema {} y este código sabe el {}".format(v, ESQUEMA_VERSION))
            self.db.execute("COMMIT")
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def poner_reserva(self):
        """El archivo de reserva: RESERVA_ARCHIVO_MB de ceros que se sueltan cuando el disco se llena, para que haya lugar para
        borrar (en SQLite, borrar escribe). Se crea si no está y statvfs dice que hay lugar de sobra. → ¿está?"""
        if os.path.exists(self.reserva):
            return True
        if libre_mb(self.carpeta) < 4 * self.reserva_archivo_mb:     # solo si sobra: no se come lo que acaba de liberarse
            return False
        try:
            escribir_atomico(self.reserva, b"\0" * int(self.reserva_archivo_mb * 1048576))
            return True
        except OSError:
            return False

    def soltar_reserva(self):
        try:
            os.remove(self.reserva)
            return 1
        except OSError:
            return 0

    def limpiar(self):
        """Al arrancar: borra los temporales que dejó un corte (fotos a medias) y las fotos sin fila (el corte llegó entre la
        foto y su fila). Solo lo llama banda.py, el único que escribe fotos."""
        conocidas = set(r[0] for r in self.db.execute("SELECT ruta FROM fotos"))
        for n in os.listdir(self.fotos_dir):
            p = os.path.join(self.fotos_dir, n)
            if ".tmp-" in n:
                os.remove(p)
                self.limpiados["temporales"] += 1
            elif n not in conocidas:
                os.remove(p)
                self.limpiados["fotos_sin_fila"] += 1
        for n in os.listdir(self.carpeta):
            if n.startswith("reserva.tmp-"):
                os.remove(os.path.join(self.carpeta, n))
                self.limpiados["temporales"] += 1
        return dict(self.limpiados)

    def nuevo_arranque(self):
        """Un arranque = un proceso de banda.py: un uuid4 que va en cada id, y su seq empieza en 1. Así, si el contador volviera
        a empezar (otro arranque, una microSD nueva), los ids no chocan con los que la Mac ya tiene."""
        self.arranque = uuid.uuid4().hex
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("INSERT INTO arranques (arranque, banda, inicio, mono) VALUES (?, ?, ?, ?)",
                        (self.arranque, self.banda, ev_mod.hora_iso(), round(time.monotonic(), 3)))
        self.db.execute("COMMIT")
        return self.arranque

    # ------------------------------------------------------------ escribir
    def _fotos_mb(self):
        fila = self.db.execute("SELECT COALESCE(SUM(bytes), 0) FROM fotos").fetchone()
        return fila[0] / 1048576.0

    def tamano_mb(self):
        """buffer.db + WAL + -shm + las fotos (de la tabla: no lista la carpeta en cada evento)."""
        total = 0
        for n in ("buffer.db", "buffer.db-wal", "buffer.db-shm"):
            try:
                total += os.path.getsize(os.path.join(self.carpeta, n))
            except OSError:
                pass
        return total / 1048576.0 + self._fotos_mb()

    def _libre_base_mb(self):
        """Las páginas vacías de buffer.db (freelist): lo borrado deja páginas que SQLite reusa sin crecer el archivo (statvfs
        no las ve: el archivo no se achica)."""
        try:
            n = self.db.execute("PRAGMA freelist_count").fetchone()[0]
            return n * self.db.execute("PRAGMA page_size").fetchone()[0] / 1048576.0
        except sqlite3.OperationalError:
            return 0.0

    def _cabe_sin_reserva(self):
        """¿Se puede guardar sin comerse la reserva? Si la reserva está (o se pudo volver a crear), sí."""
        if os.path.exists(self.reserva) or self.poner_reserva():
            return True
        return libre_mb(self.carpeta) + self._libre_base_mb() >= 2 * self.reserva_archivo_mb

    def _motivo_sin_foto(self, n_bytes):
        """None si la foto cabe; si no, por qué no. Se pregunta en cada foto: las fotos vuelven solas cuando hay lugar."""
        libre = libre_mb(self.carpeta)
        if libre - n_bytes / 1048576.0 < self.reserva_mb:
            return "reserva: quedan {:.0f} MB libres y DISCO_RESERVA_MB es {:.0f}".format(libre, self.reserva_mb)
        if self._fotos_mb() + n_bytes / 1048576.0 > self.fotos_max_mb:
            return "FOTOS_MAX_MB: las fotos ya ocupan {:.1f} MB".format(self._fotos_mb())
        return None

    def guardar(self, evento, seq, foto_jpeg=None):
        """Un evento (sin id: se lo pone aquí, con el seq de banda.py) y, si se pide, su foto. Nunca truena por disco lleno.
        → {"guardado", "id", "seq", "foto", "motivo", "purgados"}."""
        if self.arranque is None:
            raise RuntimeError("primero nuevo_arranque()")
        if self._cabe_sin_reserva():
            r = self._intento(evento, seq, foto_jpeg)
            if r["guardado"] or r["motivo"] != "lleno":
                return r
        # No cupo (o solo cabría usando la reserva): se hace lugar (sin tocar lo que falta mandar) y un reintento sin foto.
        self.fotos_pausadas = "disco lleno"
        liberado = self.hacer_lugar()
        if self._cabe_sin_reserva():
            r = self._intento(evento, seq, None)
        else:
            r = {"guardado": False, "id": ev_mod.hacer_id(self.banda, self.arranque, seq), "seq": int(seq), "motivo": "lleno",
                 "error": "la reserva está suelta y no hay lugar sin ella"}
        r["purgados"] = liberado
        if not r["guardado"]:
            self.perdidos_disco += 1
            r["motivo"] = "perdido_disco"
        return r

    def _intento(self, evento, seq, foto_jpeg):
        ev = dict(evento)
        ev["seq"] = int(seq)
        ev["id"] = ev_mod.hacer_id(self.banda, self.arranque, seq)
        ev["arranque"] = self.arranque
        ev["banda"] = self.banda
        ev["foto"] = None
        foto_ruta, motivo_sin_foto = None, None
        if foto_jpeg is not None:
            motivo_sin_foto = self.fotos_pausadas = self._motivo_sin_foto(len(foto_jpeg))
        try:
            if foto_jpeg is not None and motivo_sin_foto is None:
                nombre = ev["id"] + ".jpg"
                try:
                    escribir_atomico(os.path.join(self.fotos_dir, nombre), foto_jpeg)   # 1. la foto, completa y en disco
                    foto_ruta = ev["foto"] = nombre
                except OSError as e:
                    if not es_lleno(e):
                        raise
                    self.fotos_pausadas = motivo_sin_foto = "disco lleno al escribir la foto"
            texto = ev_mod.a_json(ev)
            self.db.execute("BEGIN IMMEDIATE")           # el candado de escritura: nadie más escribe hasta el COMMIT
            self.db.execute("INSERT INTO eventos (id, arranque, seq, json, foto, creado) VALUES (?, ?, ?, ?, ?, ?)",
                            (ev["id"], self.arranque, ev["seq"], texto, foto_ruta, time.time()))      # 2. la fila
            if foto_ruta:
                self.db.execute("INSERT INTO fotos (id, ruta, bytes, sha256, creada) VALUES (?, ?, ?, ?, ?)",
                                (ev["id"], foto_ruta, len(foto_jpeg), hashlib.sha256(foto_jpeg).hexdigest(), time.time()))
            self.db.execute("COMMIT")                                                                   # 3. commit
            return {"guardado": True, "id": ev["id"], "seq": ev["seq"], "foto": bool(foto_ruta), "motivo": motivo_sin_foto,
                    "bytes": len(texto.encode("utf-8")), "evento": ev}
        except (sqlite3.OperationalError, OSError) as e:
            if self.db.in_transaction:
                try:
                    self.db.execute("ROLLBACK")
                except sqlite3.OperationalError:
                    pass
            if foto_ruta:                                 # la fila no quedó: la foto tampoco
                try:
                    os.remove(os.path.join(self.fotos_dir, foto_ruta))
                except OSError:
                    pass
            if es_lleno(e):
                return {"guardado": False, "id": ev["id"], "seq": ev["seq"], "motivo": "lleno", "error": str(e)}
            raise

    # ------------------------------------------------------------ hacer lugar
    def _borrar_fotos(self, donde, n):
        """Primero los archivos (liberan lugar sin escribir en SQLite), luego sus filas (si se puede; si no, quedan y el
        siguiente purgar las quita)."""
        filas = self.db.execute("SELECT id, ruta FROM fotos WHERE {} ORDER BY creada LIMIT ?".format(donde), (n,)).fetchall()
        for f in filas:
            try:
                os.remove(os.path.join(self.fotos_dir, f["ruta"]))
            except OSError:
                pass
        if filas:
            try:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.executemany("DELETE FROM fotos WHERE id = ?", [(f["id"],) for f in filas])
                self.db.executemany("UPDATE eventos SET foto = NULL WHERE id = ? AND enviado IS NOT NULL", [(f["id"],) for f in filas])
                self.db.execute("COMMIT")
            except sqlite3.OperationalError:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
        return len(filas)

    def _borrar_eventos_enviados(self, n, antes_de=None):
        """Lo ya mandado más viejo, en lotes de PURGA_LOTE filas (una transacción por lote, checkpoint entre lotes): un DELETE
        grande necesita un WAL grande, y con el disco lleno no cabe."""
        donde, args = "enviado IS NOT NULL", []
        if antes_de is not None:
            donde += " AND enviado < ?"
            args.append(antes_de)
        total = 0
        while total < n:
            try:
                self.db.execute("BEGIN IMMEDIATE")
                filas = self.db.execute("SELECT n, foto FROM eventos WHERE {} ORDER BY n LIMIT ?".format(donde),
                                        args + [min(self.purga_lote, n - total)]).fetchall()
                if not filas:
                    self.db.execute("COMMIT")
                    break
                fotos = [f["foto"] for f in filas if f["foto"]]
                self.db.executemany("DELETE FROM fotos WHERE ruta = ? AND enviada IS NOT NULL", [(x,) for x in fotos])
                self.db.executemany("DELETE FROM eventos WHERE n = ?", [(f["n"],) for f in filas])
                self.db.execute("UPDATE estado SET valor = valor + ? WHERE clave = 'purgados'", (len(filas),))
                self.db.execute("COMMIT")
            except sqlite3.OperationalError as e:
                if self.db.in_transaction:
                    self.db.execute("ROLLBACK")
                if not es_lleno(e):
                    raise
                break
            total += len(filas)
            vivas = set(r[0] for r in self.db.execute("SELECT ruta FROM fotos"))
            for x in fotos:
                if x not in vivas:
                    try:
                        os.remove(os.path.join(self.fotos_dir, x))
                    except OSError:
                        pass
            try:
                self.db.execute("PRAGMA wal_checkpoint(PASSIVE)")
            except sqlite3.OperationalError:
                pass
        return total

    def hacer_lugar(self, n=2000):
        """Disco lleno: lo que se puede soltar, en orden. Nunca un evento que falta mandar. → {qué: cuántos}."""
        hecho = {"fotos_enviadas": self._borrar_fotos("enviada IS NOT NULL", n), "reserva": self.soltar_reserva()}
        hecho["eventos_enviados"] = self._borrar_eventos_enviados(n)
        hecho["fotos_sin_enviar"] = 0
        if not hecho["fotos_enviadas"] and not hecho["eventos_enviados"]:
            hecho["fotos_sin_enviar"] = self._borrar_fotos("enviada IS NULL", 50)
        for k, v in hecho.items():
            self.purgados[k] = self.purgados.get(k, 0) + v
        try:
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")   # que el WAL regrese su lugar (si se puede)
        except sqlite3.OperationalError:
            pass
        return hecho

    def purgar(self, retener_s=None):
        """El mantenimiento de siempre (lo llama el enviador cada PURGAR_CADA_S): borra lo ya mandado de hace más de
        RETENER_ENVIADOS_S. Nunca lo que falta mandar. Y vuelve a poner la reserva si se había soltado."""
        retener_s = self.retener_s if retener_s is None else retener_s
        limite = time.time() - retener_s
        hecho = {"fotos_enviadas": self._borrar_fotos("enviada IS NOT NULL AND enviada < {:.3f}".format(limite), 500),
                 "eventos_enviados": self._borrar_eventos_enviados(10000, antes_de=limite)}
        hecho["reserva"] = int(self.poner_reserva())
        return hecho

    # ------------------------------------------------------------ leer y confirmar (el enviador)
    def pendientes(self, n):
        """Los n eventos más viejos que faltan, en el orden en que se guardaron: [(id, json)]."""
        return [(r["id"], r["json"]) for r in self.db.execute(
            "SELECT id, json FROM eventos WHERE enviado IS NULL ORDER BY n LIMIT ?", (int(n),))]

    def fotos_pendientes(self, n):
        """Las fotos que faltan cuyo evento ya llegó a la Mac: [(id, ruta, sha256)]."""
        return [(r["id"], os.path.join(self.fotos_dir, r["ruta"]), r["sha256"]) for r in self.db.execute(
            "SELECT f.id, f.ruta, f.sha256 FROM fotos f JOIN eventos e ON e.id = f.id "
            "WHERE f.enviada IS NULL AND e.enviado IS NOT NULL ORDER BY e.n LIMIT ?", (int(n),))]

    def confirmar(self, ids, rechazados=None):
        """Lo que la Mac confirmó (aceptado o duplicado: los dos ya están allá) y lo que rechazó por mal formado ({id: error}:
        no tiene caso reintentarlo; queda con su error)."""
        ahora = time.time()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.executemany("UPDATE eventos SET enviado = ? WHERE id = ? AND enviado IS NULL", [(ahora, i) for i in ids])
            for i, err in (rechazados or {}).items():
                self.db.execute("UPDATE eventos SET enviado = ?, error = ? WHERE id = ?", (ahora, str(err)[:200], i))
            self.db.execute("COMMIT")
            if not os.path.exists(self.reserva):
                # Disco apretado: pasar el WAL a la base ya (PASSIVE: sin esperar a nadie). Así el WAL vuelve a empezar desde
                # el principio en vez de crecer hasta el checkpoint automático (1000 páginas ≈ 4 MB), que no cabría.
                self.db.execute("PRAGMA wal_checkpoint(PASSIVE)")
        except sqlite3.OperationalError:
            if self.db.in_transaction:          # con SQLITE_FULL, SQLite a veces ya deshizo la transacción solo
                self.db.execute("ROLLBACK")
            raise

    def contar_intento(self, ids):
        try:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.executemany("UPDATE eventos SET intentos = intentos + 1 WHERE id = ?", [(i,) for i in ids])
            self.db.execute("COMMIT")
        except sqlite3.OperationalError:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")

    def confirmar_foto(self, foto_id):
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("UPDATE fotos SET enviada = ? WHERE id = ?", (time.time(), foto_id))
        self.db.execute("COMMIT")

    # ------------------------------------------------------------ mirar
    def contar(self):
        q = lambda sql, *a: self.db.execute(sql, a).fetchone()[0]   # noqa: E731
        purgados = q("SELECT valor FROM estado WHERE clave = 'purgados'") or 0
        eventos = q("SELECT COUNT(*) FROM eventos")
        pendientes = q("SELECT COUNT(*) FROM eventos WHERE enviado IS NULL")
        arranques = [{"arranque": r[0][:8], "inicio": r[1], "eventos": r[2], "seq_min": r[3], "seq_max": r[4],
                      "huecos": (r[4] - r[3] + 1 - r[2]) if r[2] else 0}
                     for r in self.db.execute(
                         "SELECT a.arranque, a.inicio, COUNT(e.n), MIN(e.seq), MAX(e.seq) FROM arranques a LEFT JOIN eventos e "
                         "ON e.arranque = a.arranque GROUP BY a.arranque ORDER BY a.rowid DESC LIMIT 3").fetchall()][::-1]
        viejo = q("SELECT MIN(creado) FROM eventos WHERE enviado IS NULL")
        return {
            "guardados": eventos + purgados, "eventos": eventos, "pendientes": pendientes, "enviados": eventos + purgados - pendientes,
            "purgados": purgados, "rechazados": q("SELECT COUNT(*) FROM eventos WHERE error IS NOT NULL"),
            "arranques": q("SELECT COUNT(*) FROM arranques"), "ultimos_arranques": arranques,
            "fotos": q("SELECT COUNT(*) FROM fotos"), "fotos_pendientes": q("SELECT COUNT(*) FROM fotos WHERE enviada IS NULL"),
            "fotos_mb": round(self._fotos_mb(), 2), "buffer_mb": round(self.tamano_mb(), 2),
            "libre_mb": round(libre_mb(self.carpeta), 1), "reserva": os.path.exists(self.reserva),
            "mas_viejo_pendiente_s": round(time.time() - viejo, 1) if viejo else 0.0,
        }

    def revisar(self):
        """PRAGMA integrity_check y quick_check (las dos dicen «ok» si la base está sana), y lo que hay suelto en fotos/."""
        integ = [r[0] for r in self.db.execute("PRAGMA integrity_check")]
        quick = [r[0] for r in self.db.execute("PRAGMA quick_check")]
        archivos = os.listdir(self.fotos_dir)
        filas = set(r[0] for r in self.db.execute("SELECT ruta FROM fotos"))
        return {"integrity_check": " | ".join(integ)[:300], "quick_check": " | ".join(quick)[:300],
                "journal_mode": self.db.execute("PRAGMA journal_mode").fetchone()[0],
                "synchronous": {0: "OFF", 1: "NORMAL", 2: "FULL", 3: "EXTRA"}.get(self.db.execute("PRAGMA synchronous").fetchone()[0]),
                "max_page_count": self.db.execute("PRAGMA max_page_count").fetchone()[0],
                "user_version": self.db.execute("PRAGMA user_version").fetchone()[0],
                "sqlite": sqlite3.sqlite_version,
                "temporales": len([n for n in archivos if ".tmp-" in n]),
                "fotos_sin_fila": len([n for n in archivos if ".tmp-" not in n and n not in filas]),
                "filas_sin_foto": len([x for x in filas if x not in archivos]),
                "fk": len(self.db.execute("PRAGMA foreign_key_check").fetchall())}

    def cerrar(self):
        try:
            self.db.close()
        except sqlite3.Error:
            pass


def abrir(carpeta, banda="b1", caso=None, sync=None):
    return Buffer(carpeta, banda=banda, caso=caso, sync=sync)


if __name__ == "__main__":
    import sys
    b = abrir(sys.argv[1] if len(sys.argv) > 1 else "/datos")
    print(json.dumps({"contar": b.contar(), "revisar": b.revisar()}, ensure_ascii=False, indent=2))
