"""El simulacro: para el carril a propósito, sin decirle a nadie, y mide con reloj si la alarma alcanza a sonar.

    python mundo/simulacro.py            # ≈ 4 min; escribe vigilancia/simulacro.json

1. Revisa que el buzón esté callado y para el carril (como si el proceso se hubiera muerto).
2. Le quita un permiso a una persona de verdad (Hugo pierde una minuta) y anota la hora: ahí empieza el plazo de 5 minutos.
3. Espera el primer aviso de nivel «ahora» en el buzón. Ese es el tiempo de detección.
4. Hace lo que haría quien está de turno: arranca el carril. Mide cuándo se aplica la revocación y cuándo se apaga la alerta.
Pase lo que pase, al final el carril queda arriba y Hugo recupera su minuta.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo import procesos  # noqa: E402
from mundo.avisos import avisar  # noqa: E402
from mundo.comun import INDICES, OBS, VIGILANCIA, alias, escribir_json, leer_json  # noqa: E402

PLAZO_S = 300
MINUTA = "drive:d11"             # la minuta del 2 de octubre
ANTES = [["group:operaciones@marketplace.test", "user:jorge.paz@marketplace.test"]]
DESPUES = [["group:operaciones-lideres@marketplace.test", "user:jorge.paz@marketplace.test"]]


def prendidas(nivel: str | None = None) -> list[dict]:
    st, d = procesos.pedir(procesos.url("buzon") + "/estado")
    if st != 200:
        sys.exit("✗ el buzón no contesta: python mundo/procesos.py arrancar buzon")
    return [a for a in d["prendidas"] if nivel in (None, a["nivel"])]


def aplicado(n: int) -> bool:
    return leer_json(INDICES / alias()["c11"]["actual"] / "acl_viva.json")["cursor"] >= n


def esperar(cond, segundos: float) -> bool:
    t0 = time.time()
    while time.time() - t0 < segundos:
        if cond():
            return True
        time.sleep(0.5)
    return False


if __name__ == "__main__":
    for s in ("azul", "carril", "sonda", "medidor", "prometheus", "buzon"):
        if not procesos.salud(s)[0]:
            sys.exit(f"✗ {s} no está arriba: python mundo/procesos.py arrancar {s}")
    if prendidas("ahora"):
        sys.exit(f"✗ ya hay una alerta prendida ({prendidas('ahora')[0]['alerta']}): primero arregla eso")
    mudo = lambda: contextlib.redirect_stdout(io.StringIO())  # noqa: E731
    r = {"plazo_s": PLAZO_S, "reglas": hashlib.sha256((OBS / "reglas.yml").read_bytes()).hexdigest()[:16]}
    try:
        with mudo():
            procesos.parar("carril")
        e, t0 = avisar("drive", MINUTA, DESPUES, "la minuta del 2 de octubre: solo líderes y Jorge (Hugo ya no)"), time.time()
        reloj = lambda: f"{int(time.time() - t0) // 60}:{int(time.time() - t0) % 60:02d}"  # noqa: E731
        print("  0:00  el carril está parado y Hugo acaba de perder un permiso que nadie aplica", flush=True)
        if esperar(lambda: prendidas("ahora"), PLAZO_S + 30):
            a = prendidas("ahora")[0]
            r |= {"alerta": a["alerta"], "aviso_s": round(time.time() - t0, 1)}
            print(f"  {reloj()}  🔔 {a['alerta']}: {a['resumen']}", flush=True)
        else:
            r |= {"alerta": None, "aviso_s": None}
            print(f"  {reloj()}  nadie avisó, y el plazo ya se venció", flush=True)
        with mudo():
            procesos.arrancar("carril")
        if esperar(lambda: aplicado(e["n"]), 30):
            r["aplicado_s"] = round(time.time() - t0, 1)
            print(f"  {reloj()}  arrancaste el carril y la revocación ya está aplicada", flush=True)
        if r["alerta"] and esperar(lambda: not prendidas("ahora"), 120):
            r["apagada_s"] = round(time.time() - t0, 1)
            print(f"  {reloj()}  la alerta se apagó sola", flush=True)
    finally:
        with mudo():
            if not procesos.vivo("carril"):
                procesos.arrancar("carril")
        avisar("drive", MINUTA, ANTES, "la minuta del 2 de octubre: operaciones otra vez")
    escribir_json(VIGILANCIA / "simulacro.json", r | {"hora": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    if r["aviso_s"] is None:
        sys.exit("✗ el simulacro no pasó: ninguna alerta «ahora» llegó al buzón")
    sobra = PLAZO_S - r["aviso_s"]
    print(f"{'✓' if sobra > 0 else '✗'} el aviso llegó a los {r['aviso_s']:.0f} s: quedaban {sobra:.0f} s del plazo de {PLAZO_S} s para que alguien actuara")
