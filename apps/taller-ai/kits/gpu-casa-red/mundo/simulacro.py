"""El simulacro del corte de luz, visto desde tu Mac. Dado: no se toca. Lo corre mac/apagon.sh (que después trae lo de la laptop):

    python3 mundo/simulacro.py --ip 192.168.1.50                 # te va diciendo qué hacer; tú presionas Enter en cada paso

Qué hace, en orden (cada evento con la hora de tu Mac y su zona):
  1. «antes»: la laptop contesta una pregunta corta por el gateway, con la llave del aula. Si no, no hay simulacro.
  2. Te pide cortar la luz: desconectar el cable de la laptop (sin batería, se apaga en seco: es lo que pasa en un apagón).
     Toca el 4000 cada SONDA_CADA_S segundos; cuando falla dos veces seguidas, anota «cae».
  3. Te pide esperar sin luz y volver a conectar: Enter → «vuelve-luz». Luego, Enter en cuanto la veas prender y si prendió
     sola o con el botón → «prende sola» o «prende boton».
  4. Toca el 2222 y el 4000 cada SONDA_CADA_S segundos («ssh-abierto», «gateway-abierto») y, con el 4000 abierto, hace la
     pregunta corta hasta que contesta → «primera-respuesta». Se rinde a los SIMULACRO_MAX_MIN minutos («se-rindio»).
  5. Te pregunta si alguien tuvo que tocar la laptop (iniciar sesión, abrir Ubuntu, escribir algo) → «a-mano si|no».
  6. El desfase de relojes: le pide la hora a la laptop por SSH y la compara con la de tu Mac (la mitad del viaje de ida y
     vuelta se descuenta). Sin esto, las horas de la laptop y las de tu Mac no se pueden restar.
  7. Le pregunta al Prometheus de tu Mac si vio la caída: cuántas lecturas del gateway dieron up = 0 en ese rato.
Escribe entrada/apagon/mac.txt (lo anterior se mueve a entrada/anteriores/, nunca se borra).
"""
from __future__ import annotations

import argparse
import json
import shlex
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import APAGON, CAB_MAC, caso, huella_criterio, llave_de  # noqa: E402


def ahora() -> datetime:
    return datetime.now().astimezone()


class Bitacora:
    def __init__(self, ruta: Path, auto: bool):
        self.ruta, self.auto, self.eventos, self.secciones = ruta, auto, [], {}

    def evento(self, nombre: str, detalle: str = "") -> datetime:
        t = ahora()
        self.eventos.append(f"{t.isoformat(timespec='seconds')} {nombre} {detalle}".rstrip())
        print(f"  {t:%H:%M:%S} {nombre} {detalle}", flush=True)
        self.escribir()
        return t

    def escribir(self) -> None:
        out = [f"{CAB_MAC} | {ahora().isoformat(timespec='seconds')} | {socket.gethostname()}", ""]
        for nombre, lineas in self.secciones.items():
            out += [f"### {nombre}", *lineas]
        out += ["### eventos", *self.eventos]
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta.write_text("\n".join(out) + "\n")


def tcp(ip: str, puerto: int) -> bool:
    try:
        with socket.create_connection((ip, puerto), timeout=3):
            return True
    except OSError:
        return False


def pregunta_corta(ip: str, c: dict, llave: str | None) -> tuple[bool, str]:
    cuerpo = {"model": c["MODELO_AULA"], "messages": [{"role": "user", "content": "Responde solo: hola"}], "max_tokens": 8, "temperature": 0}
    req = urllib.request.Request(f"http://{ip}:{c['GATEWAY_PUERTO']}/v1/chat/completions", json.dumps(cuerpo).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {llave or ''}"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            ok = bool(json.load(r)["choices"][0]["message"]["content"])
        return ok, f"status=200 segundos={time.perf_counter() - t0:.1f}"
    except urllib.error.HTTPError as e:
        return False, f"status={e.code}"
    except Exception as e:  # noqa: BLE001
        return False, f"error={type(e).__name__}"


def esperar_enter(texto: str, auto: bool, cmd: str | None = None) -> None:
    print(f"\n>>> {texto}", flush=True)
    if cmd:                                   # el ensayo: un comando hace lo que harías tú
        print(f"    (ensayo: {cmd})", flush=True)
        subprocess.run(cmd, shell=True, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not auto:
        input("    Enter cuando lo hayas hecho… ")


def elegir(texto: str, opciones: dict[str, str], auto: str | None) -> str:
    if auto:
        print(f"\n>>> {texto} (ensayo: {auto})", flush=True)
        return auto
    while True:
        r = input(f"\n>>> {texto} ").strip().lower()[:1]
        if r in opciones:
            return opciones[r]


def desfase(cmd: str) -> tuple[float, float]:
    """(reloj de la laptop − reloj de tu Mac, en s; viaje de ida y vuelta, en ms). Tres intentos; se queda el de viaje más corto."""
    mejor = None
    for _ in range(3):
        t0 = time.time()
        out = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=30).stdout.strip()
        t1 = time.time()
        lap = float(out.splitlines()[-1])
        d, rtt = lap - (t0 + t1) / 2, (t1 - t0) * 1000
        if mejor is None or rtt < mejor[1]:
            mejor = (d, rtt)
    return round(mejor[0], 3), round(mejor[1], 1)


def prometheus(url: str, desde: datetime, hasta: datetime, paso_s: int) -> tuple[bool, int, str]:
    q = urllib.parse.urlencode({"query": 'up{job="gateway"}', "start": desde.timestamp() - 60, "end": hasta.timestamp() + 30, "step": paso_s})
    try:
        with urllib.request.urlopen(f"{url}/api/v1/query_range?{q}", timeout=10) as r:
            res = json.load(r)["data"]["result"]
    except Exception as e:  # noqa: BLE001
        return False, 0, f"error={type(e).__name__}"
    ceros = sum(1 for serie in res for _, v in serie["values"] if float(v) == 0)
    return ceros > 0, ceros, f"series={len(res)}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", required=True)
    ap.add_argument("--host", default="laptop-dojo", help="el alias de SSH de la laptop (para el desfase de relojes)")
    ap.add_argument("--salida", default=str(APAGON / "mac.txt"))
    ap.add_argument("--prometheus", default=None, help="por omisión http://127.0.0.1:<PROMETHEUS_PUERTO>")
    # Solo para el ensayo en tu Mac (mac/ensayo.sh): comandos en vez de manos, y respuestas fijas.
    ap.add_argument("--cortar", help=argparse.SUPPRESS)
    ap.add_argument("--prender", help=argparse.SUPPRESS)
    ap.add_argument("--reloj", help=argparse.SUPPRESS)
    ap.add_argument("--como-prende", choices=["sola", "boton"], help=argparse.SUPPRESS)
    ap.add_argument("--a-mano", choices=["si", "no"], help=argparse.SUPPRESS)
    ap.add_argument("--sin-luz-s", type=int, default=30, help=argparse.SUPPRESS)
    a = ap.parse_args()
    c = caso()
    auto = bool(a.cortar)
    cada, limite = c["SONDA_CADA_S"], c["SIMULACRO_MAX_MIN"] * 60
    llave = llave_de("aula.llave")
    if not llave:
        sys.exit("✗ falta secretos/aula.llave: bash mac/traer.sh llaves")
    b = Bitacora(Path(a.salida), auto)
    b.secciones["simulacro"] = [f"criterio_sha256={huella_criterio(c)} ip={a.ip} cada_s={cada} max_min={c['SIMULACRO_MAX_MIN']}"
                                + (" ensayo=si" if auto else "")]
    ok, det = pregunta_corta(a.ip, c, llave)
    if not ok:
        sys.exit(f"✗ antes de cortar, la laptop no contesta por el gateway ({det}): primero que todo funcione (mac/carga.sh)")
    b.evento("antes", det)

    esperar_enter("CORTA LA LUZ: desconecta el cable de corriente de la laptop (o baja el interruptor de su contacto).", auto, a.cortar)
    fallas, t0 = 0, time.time()
    while fallas < 2:
        fallas = fallas + 1 if not tcp(a.ip, c["GATEWAY_PUERTO"]) else 0
        if time.time() - t0 > 300:
            sys.exit("✗ en 5 minutos la laptop nunca dejó de contestar: ¿de verdad se cortó la luz? (sin batería, se apaga al momento)")
        if fallas < 2:
            time.sleep(cada)
    cae = b.evento("cae", f"tcp{c['GATEWAY_PUERTO']}=sin-respuesta")

    if auto:
        time.sleep(a.sin_luz_s)
    esperar_enter(f"Espera al menos {a.sin_luz_s} s sin luz (cuenta en voz alta) y VUELVE A CONECTAR el cable.", auto, a.prender)
    b.evento("vuelve-luz")
    if not auto:
        print("\n>>> Mira la laptop. Si en 1 minuto no prende sola, aprieta el botón de encendido.", flush=True)
        input("    Enter EN CUANTO prenda (luces o ventiladores)… ")
    como = elegir("¿Prendió sola o apretaste el botón? [s = sola / b = botón]", {"s": "sola", "b": "boton"}, a.como_prende)
    b.evento("prende", como)

    vistos, t0, contesto = set(), time.time(), False
    while time.time() - t0 < limite:
        for puerto, nombre in ((c["SSH_PUERTO"], "ssh-abierto"), (c["GATEWAY_PUERTO"], "gateway-abierto")):
            if nombre not in vistos and tcp(a.ip, puerto):
                vistos.add(nombre)
                b.evento(nombre)
        if "gateway-abierto" in vistos:
            ok, det = pregunta_corta(a.ip, c, llave)
            if ok:
                b.evento("primera-respuesta", det)
                contesto = True
                break
        time.sleep(cada)
    if not contesto:
        b.evento("se-rindio", f"{c['SIMULACRO_MAX_MIN']} min sin respuesta")
    fin = ahora()

    mano = elegir("¿Alguien tuvo que tocar la laptop: iniciar sesión, abrir Ubuntu, escribir algo? [s/n]", {"s": "si", "n": "no"}, a.a_mano)
    b.evento("a-mano", mano)

    cmd = a.reloj or f"ssh -o ConnectTimeout=10 {a.host} date +%s.%N"
    try:
        d, rtt = desfase(cmd)
        b.secciones["desfase"] = [f"desfase_s={d} rtt_ms={rtt} como=«{cmd}»"]
    except Exception as e:  # noqa: BLE001
        b.secciones["desfase"] = [f"error={type(e).__name__} como=«{cmd}»"]
        print(f"  ✗ no pude medir el desfase ({e}): vuelve a correr bash mac/apagon.sh desfase cuando la laptop conteste por SSH")
    url = a.prometheus or f"http://127.0.0.1:{c['PROMETHEUS_PUERTO']}"
    vio, ceros, det = prometheus(url, cae, fin, c["LEE_CADA_S"])
    b.secciones["prometheus"] = [f"vio_caida={'si' if vio else 'no'} muestras_en_cero={ceros} {det}"]
    b.escribir()
    print(f"\n→ {a.salida}: {'contestó' if contesto else 'NO contestó'} · Prometheus {'vio' if vio else 'NO vio'} la caída ({ceros} lecturas en 0)")


if __name__ == "__main__":
    main()
