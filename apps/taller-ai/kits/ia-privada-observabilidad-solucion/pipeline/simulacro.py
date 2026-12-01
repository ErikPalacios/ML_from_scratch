"""Paso 6: el simulacro. Tira de verdad tres piezas del despacho en miniatura, mide cuánto tarda el aviso en llegar al
buzón y las vuelve a levantar. Una alerta que nunca has visto llegar no sabes si funciona.

    python pipeline/simulacro.py                 # los tres, uno tras otro (≈ 10 min)
    python pipeline/simulacro.py replica sonda   # algunos

Contrato:
- SIMULACROS: nombre → {"que": qué se tira, "alerta": la que tiene que llegar, "canal": a qué buzón, "presupuesto": los
  segundos que debería tardar según tus tiempos (for + scrape + evaluación + group_wait), "tope": cuánto esperas antes de
  darlo por fallido}. Los tres:
    replica  parar r2 (python mundo/motores.py parar r2)         → ReplicaCaida en /ahora
    sonda    parar chico (python mundo/motores.py parar chico)   → SondaPreguntaCaida en /ahora
    latido   parar Prometheus (docker compose stop prometheus)   → «SIN LATIDO» del buzón
- provocar(nombre) y reparar(nombre): lo tiran y lo levantan. reparar corre SIEMPRE, aunque el aviso no llegue.
- esperar_aviso(alerta, canal, desde, tope) → los segundos desde `desde` (time.time()) hasta el primer aviso de esa
  alerta en ese canal con estado «firing» (o el «SIN LATIDO» del buzón), o None si no llegó antes del tope.
- errores_del_trafico(desde, hasta) → (preguntas, no-200) de .taller/trafico.log en esa ventana: lo que vivieron los abogados.
- correr(nombre) → {"simulacro", "alerta", "canal", "segundos", "presupuesto", "tope", "llego", "preguntas", "errores"}.
- main escribe resultados/simulacro.json: {"fecha": ISO con zona, "simulacros": [lo de correr, uno por simulacro]}.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import PROM, RESULTADOS, TALLER, buzon, compose, vivo  # noqa: E402

SIMULACROS = {
    # for 2m + hasta 15 s de scrape + hasta 15 s de evaluación + group_wait 10 s
    "replica": {"que": "parar la réplica r2", "alerta": "ReplicaCaida", "canal": "ahora", "presupuesto": 160, "tope": 300},
    # 2 fallas de la sonda (una por minuto) + for 1m + evaluación + group_wait
    "sonda": {"que": "parar chat-chico (el modelo de la pregunta de prueba)", "alerta": "SondaPreguntaCaida", "canal": "ahora",
              "presupuesto": 205, "tope": 360},
    # Alertmanager sigue mandando el latido mientras la alerta no vence: Prometheus la manda válida por 4 × 1 min, así
    # que pueden llegar latidos hasta ≈ 4 min después de parar; luego el buzón espera 180 s (y revisa cada 10 s)
    "latido": {"que": "parar Prometheus (la máquina de gestión)", "alerta": "SinLatido", "canal": "buzon", "presupuesto": 430, "tope": 600},
}


def sh(*cmd: str) -> None:
    subprocess.run([sys.executable, *cmd], cwd=RAIZ, capture_output=True, text=True, timeout=180)


def provocar(nombre: str) -> None:
    if nombre == "replica":
        sh("mundo/motores.py", "parar", "r2")
    elif nombre == "sonda":
        sh("mundo/motores.py", "parar", "chico")
    elif nombre == "latido":
        compose("stop", "prometheus", timeout=120)


def reparar(nombre: str) -> None:
    if nombre == "replica":
        sh("mundo/motores.py", "arrancar", "r2")
    elif nombre == "sonda":
        sh("mundo/motores.py", "arrancar", "chico")
    elif nombre == "latido":
        compose("start", "prometheus", timeout=120)
        for _ in range(60):
            if vivo(PROM, "/-/ready"):
                break
            time.sleep(1)


def segundos_de(hora: str) -> float:
    return datetime.fromisoformat(hora).timestamp()


def esperar_aviso(alerta: str, canal: str, desde: float, tope: float) -> float | None:
    while time.time() - desde < tope:
        for a in buzon()["avisos"]:
            t = segundos_de(a["hora"])
            if t < desde or alerta not in a["alertas"]:
                continue
            if (canal == "buzon" and a["estado"] == "SIN LATIDO") or (a["canal"] == canal and a["estado"] == "firing"):
                return round(t - desde, 1)
        time.sleep(2)
    return None


def errores_del_trafico(desde: float, hasta: float) -> tuple[int, int]:
    log = TALLER / "trafico.log"
    if not log.exists():
        return 0, 0
    hoy = datetime.now().date()
    n = malos = 0
    for linea in log.read_text().splitlines():
        partes = linea.split()
        t = datetime.combine(hoy, datetime.strptime(partes[0], "%H:%M:%S").time()).timestamp()
        if desde <= t <= hasta:
            n += 1
            malos += partes[1] != "200"
    return n, malos


def correr(nombre: str) -> dict:
    s = SIMULACROS[nombre]
    print(f"▶ {nombre}: {s['que']}; espero {s['alerta']} en «{s['canal']}» (presupuesto ≈ {s['presupuesto']} s, tope {s['tope']} s)…", flush=True)
    desde = time.time()
    provocar(nombre)
    try:
        segundos = esperar_aviso(s["alerta"], s["canal"], desde, s["tope"])
    finally:
        hasta = time.time()
        reparar(nombre)
    preguntas, errores = errores_del_trafico(desde, hasta)
    print(f"  {'✓ llegó a los ' + str(segundos) + ' s' if segundos is not None else '✗ no llegó'} · "
          f"mientras tanto, {preguntas} preguntas de los abogados, {errores} con error · {nombre} de vuelta", flush=True)
    return {"simulacro": nombre, "alerta": s["alerta"], "canal": s["canal"], "segundos": segundos, "presupuesto": s["presupuesto"],
            "tope": s["tope"], "llego": segundos is not None, "preguntas": preguntas, "errores": errores}


def main() -> None:
    pedidos = sys.argv[1:] or list(SIMULACROS)
    for p in pedidos:
        if p not in SIMULACROS:
            sys.exit(f"✗ no hay simulacro «{p}». Hay: {', '.join(SIMULACROS)}")
    hechos = []
    for p in pedidos:
        hechos.append(correr(p))
        time.sleep(20)   # que lo reparado vuelva a reportar antes del siguiente
    RESULTADOS.mkdir(exist_ok=True)
    previo = {s["simulacro"]: s for s in (json.loads((RESULTADOS / "simulacro.json").read_text())["simulacros"]
                                          if (RESULTADOS / "simulacro.json").exists() else [])}
    previo.update({s["simulacro"]: s for s in hechos})
    (RESULTADOS / "simulacro.json").write_text(json.dumps({"fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
                                                           "simulacros": [previo[k] for k in SIMULACROS if k in previo]},
                                                          ensure_ascii=False, indent=2) + "\n")
    print(f"resultados/simulacro.json: {sum(s['llego'] for s in hechos)} de {len(hechos)} avisos llegaron")


if __name__ == "__main__":
    main()
