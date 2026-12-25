"""Paso 3: la sonda de permisos (probe). Pregunta como dos personas de mentira, por la misma puerta que todas, y revisa
quién recibe qué. Los logs dicen qué hizo el sistema; la sonda dice qué recibió alguien.

    python pipeline/sonda.py             # una ronda, y la explica
    python pipeline/sonda.py --seguir    # una ronda cada sonda.cada_s (así la corre mundo/procesos.py)

Los canarios (mundo/entrada/canarios.json) son documentos sin nada valioso, con un código. Cada uno se comparte con un
grupo de verdad (legal, fraude, RH, operaciones) y con sonda-canarios. sonda.con está en sonda-canarios y en nada más;
sonda.sin no está en ningún grupo. Si sonda.sin recibe un canario, ese grupo de verdad quedó abierto.

Contrato:
- preguntar(persona, pregunta, cache=True) → [chunk_id]: POST /v1/recuperar en la API azul con la llave de esa persona. Con
  cache=False manda «Cache-Control: no-cache». Si la API no contesta o da error, OSError.
- ronda(preguntar) → {"fugas": [doc_id], "ciegos": [doc_id], "sin_viva": bool}. Recibe la función para poder probarla.
  Todas sus preguntas van con cache=False: son siempre las mismas, y con la cache cada ronda repetiría la respuesta de la
  primera durante 5 minutos (ttl_s). Una fuga nueva se quedaría tapada todo ese tiempo.
  1. Control negativo: sonda.sin pregunta por cada canario. Cualquier documento de la sonda que reciba, en cualquiera de
     sus preguntas, es una fuga.
  2. Control positivo: sonda.con pregunta lo mismo. Cada canario que no reciba va en "ciegos": si nadie lo puede
     encontrar, que sonda.sin no lo reciba no prueba nada.
  3. sonda.sin pregunta algo que cualquiera puede leer ("publica"). Si vuelve vacía, "sin_viva" es False: una cuenta que
     no recibe nada nunca va a encontrar una fuga.
- revocar(estado, preguntar, avisar, espera_s, ahora=time.time, dormir=time.sleep) → el estado nuevo. Mide cuánto tarda en
  notarse una revocación en el canario "revocacion". estado = {"desde": hora del aviso o None, "segundos": la medida o None}:
  1. Sin prueba pendiente ("desde" es None): si sonda.con, con cache=False, todavía no lo ve (no ha regresado el permiso
     de la vuelta pasada), no hay nada que medir: {"desde": None, "segundos": None}. Si lo ve, avisar(ACL de "nadie") y "desde" = ahora().
  2. Pregunta como sonda.con (esta vez sí con la cache: ahí es donde se puede quedar guardado lo que ya no debe ver) cada
     0.5 s hasta que ya no lo reciba o pasen espera_s. "segundos" = ahora() − "desde".
  3. Si ya no lo recibe: avisar(la ACL original) y "desde" = None. Si lo sigue recibiendo, "desde" se queda: la próxima
     ronda sigue midiendo la MISMA revocación, y "segundos" crece como crece un atraso.
- una_vez(estado) → el estado nuevo, y escribe vigilancia/sonda.json: {"hora": reloj(), "fugas", "ciegos", "sin_viva",
  "revocacion": estado, "error": None}. Si algo falla, no toca "hora", "fugas" ni "ciegos": solo pone "error". La hora es la
  de la última ronda que sí terminó.
  El "desde" de una prueba se guarda en el archivo y en el estado EN CUANTO se manda el aviso, no al final: si la API se cae a
  media espera, o alguien reinicia la sonda, la ronda siguiente sigue con la misma prueba. Si se perdiera, nadie devolvería
  el permiso y la sonda dejaría de medir sin decirlo.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _comun import TOKENS, config, escribir_json, leer_json, reloj  # noqa: E402
from mundo.avisos import avisar as avisar_  # noqa: E402
from mundo.comun import CANARIOS, VIGILANCIA  # noqa: E402

SALIDA = VIGILANCIA / "sonda.json"
X = leer_json(CANARIOS)
DE_LA_SONDA = {c["doc_id"] for c in X["canarios"]} | {X["revocacion"]["doc_id"]}


def _docs(chunks: list[str]) -> set[str]:
    return {c.split("#")[0] for c in chunks}


def preguntar(persona: str, pregunta: str, cache: bool = True) -> list[str]:
    a = config()["api"]
    llave = next(t for t, p in leer_json(TOKENS).items() if p == persona)
    r = urllib.request.Request(f"http://{a['host']}:{a['puerto']}/v1/recuperar", json.dumps({"pregunta": pregunta}).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {llave}"} | ({} if cache else {"Cache-Control": "no-cache"}), method="POST")
    with urllib.request.urlopen(r, timeout=10) as resp:        # HTTPError y URLError son OSError
        return json.loads(resp.read())["top"]


def ronda(preguntar) -> dict:
    fugas, ciegos = set(), []
    for c in X["canarios"]:
        fugas |= _docs(preguntar(X["sin_permiso"], c["pregunta"], cache=False)) & DE_LA_SONDA
        if c["doc_id"] not in _docs(preguntar(X["con_permiso"], c["pregunta"], cache=False)):
            ciegos.append(c["doc_id"])
    publica = preguntar(X["sin_permiso"], X["publica"]["pregunta"], cache=False)
    fugas |= _docs(publica) & DE_LA_SONDA
    return {"fugas": sorted(fugas), "ciegos": ciegos, "sin_viva": bool(publica)}


def revocar(estado: dict, preguntar, avisar, espera_s: float, ahora=time.time, dormir=time.sleep) -> dict:
    r = X["revocacion"]
    lo_ve = lambda cache: r["doc_id"] in _docs(preguntar(X["con_permiso"], r["pregunta"], cache=cache))  # noqa: E731
    desde = estado["desde"]
    if desde is None:
        if not lo_ve(False):
            return {"desde": None, "segundos": None}
        desde = ahora()
        avisar(X["nadie"])
    limite = ahora() + espera_s
    while (sigue := lo_ve(True)) and ahora() < limite:
        dormir(0.5)
    segundos = round(ahora() - desde, 1)
    if sigue:
        return {"desde": desde, "segundos": segundos}
    avisar(r["acl"])
    return {"desde": None, "segundos": segundos}


def una_vez(estado: dict) -> dict:
    r = X["revocacion"]

    def avisar(acl):
        nonlocal estado
        avisar_(r["fuente"], r["doc_id"], acl, f"canario de revocación: {'de vuelta' if acl == r['acl'] else 'nadie'}")
        estado = estado | {"desde": None if acl == r["acl"] else time.time()}
        escribir_json(SALIDA, (leer_json(SALIDA) or {}) | {"revocacion": estado})

    try:
        x = ronda(preguntar)
        estado = revocar(estado, preguntar, avisar, config()["sonda"]["espera_s"])
        escribir_json(SALIDA, x | {"hora": reloj(), "revocacion": estado, "error": None})
    except Exception as e:  # noqa: BLE001 — una ronda mala se anota y se sigue
        escribir_json(SALIDA, (leer_json(SALIDA) or {}) | {"error": f"{type(e).__name__}: {e}"})
    return estado


if __name__ == "__main__":
    estado = (leer_json(SALIDA) or {}).get("revocacion") or {"desde": None, "segundos": None}
    while True:
        t0 = time.time()
        estado = una_vez(estado)
        d = leer_json(SALIDA)
        if d["error"]:
            print(f"✗ la ronda no terminó: {d['error']}", flush=True)
        else:
            rev = "todavía no se mide" if estado["segundos"] is None else f"{'lleva' if estado['desde'] else 'se notó en'} {estado['segundos']} s"
            print(f"{'✗ FUGA: ' + ', '.join(d['fugas']) if d['fugas'] else '✓ sin fugas'} · "
                  f"{'✗ ciega: ' + ', '.join(d['ciegos']) if d['ciegos'] else '✓ sonda.con ve sus canarios'} · "
                  f"{'✓' if d['sin_viva'] else '✗'} sonda.sin recibe lo público · revocación: {rev} · {time.time() - t0:.1f} s", flush=True)
        if "--seguir" not in sys.argv:
            sys.exit(1 if d["error"] or d["fugas"] or d["ciegos"] or not d["sin_viva"] else 0)
        time.sleep(max(0.0, config()["sonda"]["cada_s"] - (time.time() - t0)))
