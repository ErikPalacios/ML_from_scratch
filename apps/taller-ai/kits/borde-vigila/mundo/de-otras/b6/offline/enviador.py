#!/usr/bin/env python3
"""El enviador: lee el buffer local (/datos/buffer.db), manda los eventos a la Mac (POST /eventos) y luego las fotos dudosas
(PUT /fotos/<id>.jpg), y marca como enviado SOLO lo que la Mac confirmó. Corre en su propio contenedor (la misma imagen que la
banda): si él truena o la red se cae, la banda sigue decidiendo y guardando. Python 3.6 (urllib, sin requests). No se toca.

    python3 /opt/dojo/offline/servicio.py enviador --receptor http://192.168.1.7:8765     # lo de siempre (en su contenedor)
    python3 enviador.py --datos /tmp/datos --receptor http://127.0.0.1:8765 --token-archivo token --una-vez   # una vuelta y sale

Cada vuelta:
  1. hasta LOTE eventos pendientes, en orden de seq → POST /eventos {"banda", "eventos": [...]} con Authorization: Bearer <token>
     y un timeout de TIMEOUT_S. La Mac responde {"aceptados": [...], "duplicados": [...], "rechazados": [...]}: aceptados y
     duplicados ya están allá (los dos se confirman); un rechazado está mal formado (se marca con su error, no se reintenta).
  2. las fotos cuyo evento ya llegó → PUT /fotos/<id>.jpg con X-Sha256 (la Mac revisa que llegó completa).
  3. si quedan más de LOTE pendientes (un atraso), otra vuelta enseguida; si no, espera ENVIO_CADA_S.
Si falla (sin red, la Mac apagada, un 5xx, un timeout): nada se marca, y espera 1 s, 2, 4… hasta ESPERA_MAX_S, con *jitter* (un
poco al azar, para que diez bandas no le caigan a la Mac en el mismo segundo cuando vuelve la red). Reintentar es seguro: el id
de cada evento nació en el buffer, así que un reenvío es el mismo evento y la Mac lo ignora.
401 (token) o 403 (la Mac no acepta esta red): no es la red, es la configuración. Lo dice una vez con «### alto» y reintenta
solo cada ESPERA_MAX_S (por si alguien lo arregla), sin martillar a la Mac. 413 (cuerpo enorme): parte el lote a la mitad.

Lo que escribe: una línea cuando cambia algo (se cayó, volvió, un alto) y un «resumen» cada RESUMEN_CADA_S; y
/datos/enviador.json (atraso, último ok, último error) cada ESTADO_CADA_S o cuando cambia el estado, que lee estado.sh.
El token se lee de un ARCHIVO montado de solo lectura (/run/secretos/token), nunca de una variable de entorno.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import http.client
import io
import json
import os
import random
import signal
import socket
import sys
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import buffer as buf_mod  # noqa: E402
import evento as ev_mod  # noqa: E402

VERSION = "enviador.py v1"
VIVO = "/dev/shm/dojo-enviador.vivo"          # el latido, en memoria: el HEALTHCHECK mira que sea reciente
SIN_RED, AUTORIZACION = "sin_red", "autorizacion"


def salida_utf8():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def decir(texto):
    print("{} {}".format(time.strftime("%H:%M:%S"), texto))
    sys.stdout.flush()


def latido():
    try:
        with open(VIVO, "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def escribir_estado(ruta, datos):
    """/datos/enviador.json de un jalón (temporal + rename). Sin fsync: si se pierde en un corte, la siguiente vuelta lo rehace."""
    try:
        tmp = ruta + ".tmp"
        with open(tmp, "w") as f:
            json.dump(datos, f, ensure_ascii=False, sort_keys=True)
        os.rename(tmp, ruta)
    except OSError:
        pass


class Falla(Exception):
    def __init__(self, tipo, codigo, texto):
        Exception.__init__(self, texto)
        self.tipo, self.codigo, self.texto = tipo, codigo, texto


class Enviador(object):
    def __init__(self, a, caso):
        self.a, self.caso = a, caso
        self.buf = buf_mod.abrir(a.datos, banda=a.banda, caso=caso)
        self.url = a.receptor.rstrip("/")
        self.token = self.leer_token()
        self.lote = int(caso.get("LOTE", 50))
        self.cada = float(caso.get("ENVIO_CADA_S", 2))
        self.timeout = float(caso.get("TIMEOUT_S", 10))
        self.espera_max = float(caso.get("ESPERA_MAX_S", 60))
        self.estado_cada = float(caso.get("ESTADO_CADA_S", 30))
        self.resumen_cada = float(caso.get("RESUMEN_CADA_S", 60))
        self.fallas_seguidas = 0
        self.ultimo_ok = None
        self.ultimo_error = None
        self.alto_dicho = None
        self.cuentas = {"aceptados": 0, "duplicados": 0, "rechazados": 0, "fotos": 0, "fallas": 0, "lotes": 0}
        self.proximo_estado = 0.0
        self.proximo_resumen = time.monotonic() + self.resumen_cada
        self.proximo_purgar = time.monotonic() + float(caso.get("PURGAR_CADA_S", 600))
        self.parar = False

    def leer_token(self):
        try:
            with open(self.a.token_archivo, encoding="utf-8") as f:
                t = f.read().strip()
        except OSError as e:
            raise SystemExit("✗ no puedo leer el token en {} ({}). En la Jetson: ~/dojo/offline/secretos/token, montado de solo "
                             "lectura en /run/secretos/token (servicio.sh lo hace). Se hace en la Mac con mac/token.sh".format(
                                 self.a.token_archivo, e))
        if len(t) < 20:
            raise SystemExit("✗ el token de {} es muy corto ({} caracteres): hazlo con mac/token.sh".format(self.a.token_archivo, len(t)))
        return t

    # ------------------------------------------------------------ HTTP
    def pedir(self, metodo, ruta, cuerpo, tipo, extra=None):
        h = {"Authorization": "Bearer " + self.token, "Content-Type": tipo, "User-Agent": VERSION}
        h.update(extra or {})
        req = urllib.request.Request(self.url + ruta, data=cuerpo, headers=h, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            texto = e.read()[:300].decode("utf-8", "replace")
            if e.code in (401, 403):
                raise Falla(AUTORIZACION, e.code, texto)
            if e.code in (400, 404, 409, 413, 422):
                return e.code, texto.encode("utf-8")
            raise Falla(SIN_RED, e.code, texto)                       # 5xx: la Mac tiene un problema; se reintenta
        except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException) as e:
            # Sin red: puerto cerrado o host sin ruta (URLError), y el timeout de LECTURA, que en 3.6 es socket.timeout (un
            # OSError, no un URLError: si solo se atrapara URLError, el enviador moriría en el primer timeout).
            raise Falla(SIN_RED, None, "{}: {}".format(type(e).__name__, getattr(e, "reason", e)))

    def mandar_eventos(self, filas):
        """Un lote → confirma lo que la Mac ya tiene. Con 413, en dos mitades. → cuántos se confirmaron."""
        cuerpo = ('{"banda":' + json.dumps(self.a.banda) + ',"eventos":[' + ",".join(j for _, j in filas) + "]}").encode("utf-8")
        codigo, resp = self.pedir("POST", "/eventos", cuerpo, "application/json")
        if codigo == 413:
            if len(filas) == 1:
                self.buf.confirmar([], {filas[0][0]: "413: el evento solo ya pasa MAX_CUERPO"})
                return 1
            mitad = len(filas) // 2
            return self.mandar_eventos(filas[:mitad]) + self.mandar_eventos(filas[mitad:])
        if codigo != 200:
            raise Falla("receptor", codigo, resp[:300].decode("utf-8", "replace"))
        r = json.loads(resp.decode("utf-8"))
        ya = list(r.get("aceptados", [])) + list(r.get("duplicados", []))
        rech = dict((x.get("id"), "; ".join(x.get("errores", []))) for x in r.get("rechazados", []) if isinstance(x, dict))
        if os.path.exists(os.path.join(self.a.datos, ".morir-antes-de-confirmar")):
            # SOLO PARA LA PRUEBA (mac/probar-py36.sh): la Mac ya guardó el lote y este proceso muere con SIGKILL antes de marcarlo,
            # como un corte de luz en el peor momento. Al volver, el mismo lote sale otra vez y la Mac dice «duplicados».
            os.remove(os.path.join(self.a.datos, ".morir-antes-de-confirmar"))
            decir("! (prueba) la Mac confirmó {} eventos; muero con SIGKILL ANTES de marcarlos como enviados".format(len(ya)))
            os.kill(os.getpid(), signal.SIGKILL)
        self.buf.confirmar(ya, rech)
        self.cuentas["aceptados"] += len(r.get("aceptados", []))
        self.cuentas["duplicados"] += len(r.get("duplicados", []))
        self.cuentas["rechazados"] += len(rech)
        self.cuentas["lotes"] += 1
        if r.get("duplicados"):
            decir("la Mac ya tenía {} de este lote (duplicados ignorados): {}…".format(len(r["duplicados"]), r["duplicados"][0]))
        return len(ya) + len(rech)

    def mandar_fotos(self, n=10):
        hechas = 0
        for foto_id, ruta, sha in self.buf.fotos_pendientes(n):
            try:
                with open(ruta, "rb") as f:
                    datos = f.read()
            except OSError:
                self.buf.confirmar_foto(foto_id)                       # se borró (disco lleno): no hay qué mandar
                continue
            codigo, resp = self.pedir("PUT", "/fotos/{}.jpg".format(foto_id), datos, "image/jpeg", {"X-Sha256": sha})
            if codigo not in (200, 201):
                raise Falla("receptor", codigo, resp[:200].decode("utf-8", "replace"))
            self.buf.confirmar_foto(foto_id)
            self.cuentas["fotos"] += 1
            hechas += 1
        return hechas

    # ------------------------------------------------------------ el ciclo
    def vuelta(self):
        """Una vuelta. → (cuántos confirmó, ¿quedan más de un lote?)."""
        try:
            filas = self.buf.pendientes(self.lote)
            n = self.mandar_eventos(filas) if filas else 0
            self.mandar_fotos()
        except buf_mod.sqlite3.OperationalError as e:
            # «database or disk is full» al marcar lo enviado: la Mac ya lo tiene, se marcará en la siguiente (y será duplicado).
            raise Falla("buffer", None, "el buffer no pudo escribir: {}".format(e))
        return n, len(filas) >= self.lote

    def espera_tras_falla(self):
        """1, 2, 4, 8… s hasta ESPERA_MAX_S, por un factor al azar entre 0.5 y 1 (*jitter*)."""
        base = min(self.espera_max, 2 ** max(0, self.fallas_seguidas - 1))
        return base * random.uniform(0.5, 1.0)

    def estado(self, forzar=False):
        if not forzar and time.monotonic() < self.proximo_estado:
            return
        c = self.buf.contar()
        escribir_estado(os.path.join(self.a.datos, "enviador.json"), {
            "version": VERSION, "receptor": self.url, "atraso": c["pendientes"], "fotos_pendientes": c["fotos_pendientes"],
            "mas_viejo_pendiente_s": c["mas_viejo_pendiente_s"], "ultimo_ok": self.ultimo_ok, "ultimo_error": self.ultimo_error,
            "fallas_seguidas": self.fallas_seguidas, "cuentas": self.cuentas, "hora": ev_mod.hora_iso()})
        self.proximo_estado = time.monotonic() + self.estado_cada

    def dormir(self, s):
        fin = time.monotonic() + s
        while not self.parar and time.monotonic() < fin:
            latido()
            time.sleep(min(1.0, max(0.0, fin - time.monotonic())))

    def correr(self):
        decir("### enviador")
        c = self.buf.contar()
        for l in ["version {}".format(VERSION), "host {}".format(socket.gethostname()), "receptor {}".format(self.url),
                  "token {} ({} caracteres, de un archivo)".format(self.a.token_archivo, len(self.token)),
                  "datos {} · sqlite {}".format(self.a.datos, buf_mod.sqlite3.sqlite_version),
                  "lote {} · cada {} s · timeout {} s · espera_max {} s".format(self.lote, self.cada, self.timeout, self.espera_max),
                  "atraso_al_arrancar {}".format(c["pendientes"])]:
            decir(l)
        decir("### corre")
        while not self.parar:
            latido()
            try:
                n, mas = self.vuelta()
                volvio = self.fallas_seguidas
                self.fallas_seguidas, self.alto_dicho = 0, None
                if n:
                    self.ultimo_ok = ev_mod.hora_iso()
                if volvio:
                    decir("✓ volvió la red: {} eventos confirmados tras {} fallas · atraso {}".format(
                        n, volvio, self.buf.contar()["pendientes"]))
                    self.estado(forzar=True)       # ya con fallas_seguidas = 0: estado.sh ve «red ok» enseguida
                if self.a.una_vez and not mas:          # --una-vez: hasta vaciar el atraso, y sale
                    self.estado(forzar=True)
                    return 0
                espera = 0 if mas else self.cada
            except Falla as f:
                self.fallas_seguidas += 1
                self.cuentas["fallas"] += 1
                self.ultimo_error = "{} {} {}".format(ev_mod.hora_iso(), f.codigo or f.tipo, f.texto[:160])
                if f.tipo == AUTORIZACION:
                    if self.alto_dicho != f.codigo:
                        decir("### alto")
                        decir("codigo {}".format(f.codigo))
                        decir("motivo {}".format(f.texto[:200]))
                        decir("significa {}".format(
                            "el token no es el de la Mac: ~/dojo/offline/secretos/token tiene que ser igual a ~/dojo-b6/secretos/token "
                            "(mac/token.sh --llevar)" if f.codigo == 401 else
                            "la Mac no acepta peticiones de esta red: revisa --red del receptor (mac/receptor.sh) y la IP de la Jetson"))
                        decir("reintento cada {:.0f} s, sin martillar".format(self.espera_max))
                        decir("### corre")
                        self.alto_dicho = f.codigo
                    espera = self.espera_max
                else:
                    espera = self.espera_tras_falla()
                    if self.fallas_seguidas == 1 or self.fallas_seguidas % 10 == 0:
                        decir("✗ sin envío ({}: {}) · falla {} seguida · espero {:.1f} s · atraso {}".format(
                            f.codigo or f.tipo, f.texto[:120], self.fallas_seguidas, espera, self.buf.contar()["pendientes"]))
                self.estado(forzar=self.fallas_seguidas == 1)
                if self.a.una_vez:
                    return 3 if f.tipo == AUTORIZACION else 2
                pendientes = [i for i, _ in self.buf.pendientes(self.lote)]
                if pendientes and f.tipo != AUTORIZACION:
                    self.buf.contar_intento(pendientes)
            self.estado()
            if time.monotonic() >= self.proximo_resumen:
                c = self.buf.contar()
                decir("resumen aceptados={aceptados} duplicados={duplicados} rechazados={rechazados} fotos={fotos} fallas={fallas} "
                      "lotes={lotes}".format(**self.cuentas) + " atraso={} fotos_pendientes={}".format(c["pendientes"], c["fotos_pendientes"]))
                self.proximo_resumen = time.monotonic() + self.resumen_cada
            if time.monotonic() >= self.proximo_purgar:
                hecho = self.buf.purgar()
                if any(hecho.values()):
                    decir("purgué lo ya enviado de hace más de RETENER_ENVIADOS_S: {}".format(json.dumps(hecho, sort_keys=True)))
                self.proximo_purgar = time.monotonic() + float(self.caso.get("PURGAR_CADA_S", 600))
            self.dormir(espera)
        return 0


def main():
    salida_utf8()
    caso = buf_mod.leer_caso()
    env = os.environ.get
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banda", default=env("DOJO_BANDA", "b1"))
    ap.add_argument("--datos", default=env("DOJO_DATOS", "/datos"))
    ap.add_argument("--receptor", default=env("DOJO_RECEPTOR"), help="http://<ip de tu Mac>:8765")
    ap.add_argument("--token-archivo", default="/run/secretos/token")
    ap.add_argument("--una-vez", action="store_true", help="manda hasta vaciar el atraso y sale: 0 bien, 2 sin red, 3 token o red no permitida")
    a = ap.parse_args()
    if not a.receptor:
        raise SystemExit("✗ falta --receptor http://<ip de tu Mac>:{}".format(caso.get("PUERTO_RECEPTOR", 8765)))
    e = Enviador(a, caso)

    def alto(_s, _f):
        e.parar = True
    signal.signal(signal.SIGTERM, alto)
    signal.signal(signal.SIGINT, alto)
    rc = e.correr()
    e.estado(forzar=True)
    decir("fin aceptados={aceptados} duplicados={duplicados} fallas={fallas}".format(**e.cuentas))
    e.buf.cerrar()
    sys.exit(rc)


if __name__ == "__main__":
    main()
