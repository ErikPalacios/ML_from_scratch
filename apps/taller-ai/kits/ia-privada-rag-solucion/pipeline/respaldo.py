"""El simulacro (paso 6): se cae el motor grande y tu RAG tiene que seguir contestando, con el chico y con citas válidas.

    python mundo/red.py correr -- python pipeline/respaldo.py     # dentro de la zona, ≈ 1 min; para y vuelve a arrancar el motor grande

Contrato (lo revisa verificar.py respaldo):
- preguntas(n) → las primeras n preguntas «directa» de test del golden set: [{"id", "persona", "pregunta"}].
- una(q) → una pregunta a tu API (POST /v1/ask, con la llave de su persona, como la app de chat; sse.preguntar):
  {"id", "status" (200, o el código HTTP), "modelo", "respaldos", "citas" (los chunk_id citados), "invalidas",
  "fin" (el fin del evento fin, o "error: <motivo>"), "ttft_ms", "respuesta" (los primeros 160 caracteres)}.
- simulacro(n=5): 1) para el motor grande (python mundo/motores.py parar grande) y hace las n preguntas, una tras otra;
  2) lo vuelve a arrancar (python mundo/motores.py arrancar grande) y pregunta cada 5 s, hasta 90 s, hasta que conteste
  grande otra vez (el gateway lo tuvo fuera de la rotación cooldown_time segundos). Pase lo que pase, al final deja
  el motor grande arriba. Escribe resultados/respaldo.json: {"caido": [filas], "de_vuelta": {"fila", "segundos",
  "intentos"}, "fecha"}.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.api import url  # noqa: E402
from mundo.comun import RESULTADOS, TOKENS, escribir_json, leer_json  # noqa: E402
from _comun import golden  # noqa: E402
from sse import preguntar  # noqa: E402


def motores(*args: str) -> None:
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "motores.py"), *args], check=True, capture_output=True, text=True)


def preguntas(n: int) -> list[dict]:
    return [{"id": q["id"], "persona": q["persona"], "pregunta": q["pregunta"]} for q in golden()[1] if q["split"] == "test" and q["tipo"] == "directa"][:n]


def una(q: dict) -> dict:
    llave = {p: t for t, p in (leer_json(TOKENS, {}) or {}).items()}[q["persona"]]
    fila = {"id": q["id"], "status": 200, "modelo": None, "respaldos": 0, "citas": [], "invalidas": [], "fin": None, "ttft_ms": None, "respuesta": ""}
    try:
        for _, nombre, d in preguntar(f"{url()}/v1/ask", llave, q["pregunta"], timeout=180):
            if nombre == "fin":
                fila |= {"modelo": d.get("modelo"), "respaldos": d.get("respaldos", 0), "citas": [c["chunk_id"] for c in d["citas"]],
                         "invalidas": d["invalidas"], "fin": d["fin"], "ttft_ms": d["ms"]["ttft"], "respuesta": d["respuesta"][:160]}
            elif nombre == "error":
                fila |= {"fin": f"error: {d['motivo']}", "respuesta": d["mensaje"][:160]}
    except urllib.error.HTTPError as e:
        fila |= {"status": e.code, "fin": "error: http"}
    return fila


def simulacro(n: int = 5) -> dict:
    qs, d = preguntas(n), {}
    try:
        print("  1) se cae el motor grande: python mundo/motores.py parar grande", flush=True)
        motores("parar", "grande")
        d["caido"] = []
        for q in qs:
            d["caido"].append(una(q))
            f = d["caido"][-1]
            print(f"     {f['id']} {f['status']} · {f['modelo']} · respaldos {f['respaldos']} · {f['fin']} · primer token {f['ttft_ms']} ms", flush=True)
    finally:
        print("  2) el motor grande de vuelta: python mundo/motores.py arrancar grande", flush=True)
        motores("arrancar", "grande")
    t0, intentos, fila = time.monotonic(), 0, None
    while time.monotonic() - t0 < 90:
        intentos += 1
        fila = una(qs[0])
        if fila["modelo"] == "grande":
            break
        time.sleep(5)
    d["de_vuelta"] = {"fila": fila, "segundos": round(time.monotonic() - t0, 1), "intentos": intentos}
    d["fecha"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    escribir_json(RESULTADOS / "respaldo.json", d)
    return d


if __name__ == "__main__":
    d = simulacro()
    c = d["caido"]
    v = d["de_vuelta"]
    print(f"\ncon el grande caído: {sum(f['modelo'] == 'chico' for f in c)} de {len(c)} contestó chico · con respaldo: {sum(f['respaldos'] >= 1 for f in c)} · "
          f"con citas válidas: {sum(bool(f['citas']) and not f['invalidas'] for f in c)}")
    print(f"de vuelta: contestó {v['fila']['modelo']} después de {v['segundos']} s ({v['intentos']} intentos)")
    print("✓ resultados/respaldo.json")
