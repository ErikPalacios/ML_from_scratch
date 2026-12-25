"""Paso 4: el tráfico en sombra (shadow). La API azul contesta a la persona y, aparte, le pasa una copia de la pregunta a la
API verde. Lo que conteste la verde no lo ve nadie: solo se compara. La regla de oro: la sombra nunca hace esperar ni
falla a la persona.

    python pipeline/sombra.py             # el resumen del par vigente → candidato y las preguntas que más cambiaron

Contrato:
- comparar(azul, verde) → {"solape", "primero", "entran", "salen"}: dos listas de chunk_ids. solape = cuántos comparten ÷
  el largo de la más larga (1.0 si las dos están vacías); primero = el primero es el mismo (True si las dos están
  vacías); entran = los de verde que no están en azul, salen = al revés (en su orden).
- preguntar_verde(pregunta, llave) → {"indice", "top", "ms"}: POST /v1/recuperar de la API verde con la llave de la misma
  persona (así aplica sus permisos) y «Cache-Control: no-cache», con timeout de config sombra.timeout_s.
- Sombra(preguntar=None, archivo=None, cola_max=None): por omisión preguntar_verde, sombra/comparaciones.jsonl y
  config sombra.cola_max. Arranca un hilo daemon que saca de la cola, pregunta, compara y escribe una línea:
  {"cuando", "pregunta", "persona", "azul": {"indice", "top"}, "verde": {"indice", "top", "ms"} o None, "error" (o None),
  "fugas": [chunk_id que la persona no puede ver, según _comun.acl_de_hoy(); incluye un aviso tan nuevo que el
  carril todavía no lo aplica]} más lo de comparar (si no hubo error). La
  llave de la persona nunca se escribe.
  - .ofrecer(pregunta, llave, persona, indice, top) → True si entró a la cola; False si estaba llena y se tiró. Nunca
    espera y nunca lanza.
  - .contadores() → {"ofrecidas", "tiradas", "comparadas", "errores"}.
- ultimas(azul, verde, archivo=None) → las últimas config sombra.ventana líneas de ese par de índices. Las que fallaron no
  dicen qué índice iba a contestar: cuentan si su azul es ese.
- resumen(azul, verde, archivo=None) → sobre ultimas(): {"n" (comparadas), "errores", "fugas" (líneas con alguna),
  "solape" (promedio), "primero" (fracción), "p50_ms" (de la verde), "pasa", "motivos"}. pasa = n ≥ sombra.minimo,
  0 errores, 0 fugas y solape ≥ sombra.solape_min; motivos = lo que no se cumplió.
"""
from __future__ import annotations

import json
import queue
import statistics
import sys
import threading
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comun import RAIZ, acl_de_hoy, config, directorio, leer_jsonl, principals, puede_ver, reloj  # noqa: E402
from alias import resolver  # noqa: E402

ARCHIVO = RAIZ / "sombra" / "comparaciones.jsonl"


def comparar(azul: list[str], verde: list[str]) -> dict:
    mayor = max(len(azul), len(verde))
    return {"solape": len(set(azul) & set(verde)) / mayor if mayor else 1.0, "primero": azul[:1] == verde[:1],
            "entran": [c for c in verde if c not in azul], "salen": [c for c in azul if c not in verde]}


def preguntar_verde(pregunta: str, llave: str) -> dict:
    a, s = config()["api"], config()["sombra"]
    r = urllib.request.Request(f"http://{a['host']}:{a['puerto_verde']}/v1/recuperar", json.dumps({"pregunta": pregunta}).encode(),
                               {"Content-Type": "application/json", "Authorization": f"Bearer {llave}", "Cache-Control": "no-cache"}, method="POST")
    with urllib.request.urlopen(r, timeout=s["timeout_s"]) as resp:
        d = json.loads(resp.read())
    return {"indice": d["indice"], "top": d["top"], "ms": d["ms"]}


class Sombra:
    def __init__(self, preguntar=None, archivo: Path | None = None, cola_max: int | None = None):
        self._preguntar = preguntar or preguntar_verde
        self._archivo = Path(archivo or ARCHIVO)
        self._cola: queue.Queue = queue.Queue(maxsize=cola_max or config()["sombra"]["cola_max"])
        self._c = {"ofrecidas": 0, "tiradas": 0, "comparadas": 0, "errores": 0}
        self._lock = threading.Lock()
        threading.Thread(target=self._trabajar, daemon=True, name="sombra").start()

    def _contar(self, que: str) -> None:
        with self._lock:
            self._c[que] += 1

    def ofrecer(self, pregunta: str, llave: str, persona: str, indice: str, top: list[str]) -> bool:
        self._contar("ofrecidas")
        try:
            self._cola.put_nowait((pregunta, llave, persona, indice, list(top)))
            return True
        except queue.Full:                       # la verde va lenta: se pierde la copia, no el tiempo de la persona
            self._contar("tiradas")
            return False

    def _trabajar(self) -> None:
        while True:
            pregunta, llave, persona, indice, top = self._cola.get()
            fila = {"cuando": reloj(), "pregunta": pregunta, "persona": persona, "azul": {"indice": indice, "top": top},
                    "verde": None, "error": None, "fugas": []}
            try:
                v = self._preguntar(pregunta, llave)
                acl, ps = acl_de_hoy(), principals(persona, directorio())
                fila |= {"verde": v, "fugas": [c for c in v["top"] if not puede_ver(acl.get(c), ps)], **comparar(top, v["top"])}
                self._contar("comparadas")
            except Exception as e:  # noqa: BLE001 — la verde puede estar caída, lenta o rota: se anota y se sigue
                fila["error"] = f"{type(e).__name__}: {e}"
                self._contar("errores")
            try:
                self._archivo.parent.mkdir(parents=True, exist_ok=True)
                with open(self._archivo, "a") as f:
                    f.write(json.dumps(fila, ensure_ascii=False) + "\n")
            except OSError as e:                  # sin disco no hay bitácora, pero el hilo sigue
                print(f"[sombra] ✗ {e}", flush=True)

    def contadores(self) -> dict:
        with self._lock:
            return dict(self._c)


def ultimas(azul: str, verde: str, archivo: Path | None = None) -> list[dict]:
    filas = [f for f in leer_jsonl(archivo or ARCHIVO) if f["azul"]["indice"] == azul and (f["error"] or f["verde"]["indice"] == verde)]
    return filas[-config()["sombra"]["ventana"]:]


def resumen(azul: str, verde: str, archivo: Path | None = None) -> dict:
    s = config()["sombra"]
    filas = ultimas(azul, verde, archivo)
    ok = [f for f in filas if not f["error"]]
    r = {"n": len(ok), "errores": len(filas) - len(ok), "fugas": sum(bool(f["fugas"]) for f in ok),
         "solape": sum(f["solape"] for f in ok) / len(ok) if ok else 0.0,
         "primero": sum(f["primero"] for f in ok) / len(ok) if ok else 0.0,
         "p50_ms": statistics.median(f["verde"]["ms"] for f in ok) if ok else None}
    m = []
    if r["n"] < s["minimo"]:
        m.append(f"solo {r['n']} comparaciones (mínimo {s['minimo']})")
    if r["errores"]:
        m.append(f"{r['errores']} preguntas que la verde no contestó")
    if r["fugas"]:
        m.append(f"{r['fugas']} preguntas con un chunk que su persona no puede ver")
    if ok and r["solape"] < s["solape_min"]:
        m.append(f"coinciden en {r['solape']:.0%} del top (mínimo {s['solape_min']:.0%})")
    return r | {"pasa": not m, "motivos": m}


if __name__ == "__main__":
    c = config()
    azul, verde = resolver(c["servicio"]["alias"]), resolver(c["candidato"]["alias"])
    if len(sys.argv) == 3:                        # python pipeline/sombra.py <azul> <verde>: otro par
        azul, verde = sys.argv[1:]
    r = resumen(azul, verde)
    print(f"{azul} (azul) contra {verde} (verde): {r['n']} preguntas comparadas, {r['errores']} errores, {r['fugas']} con fuga")
    if r["n"]:
        print(f"  coinciden en {r['solape']:.0%} del top-8 en promedio · el primero es el mismo en {r['primero']:.0%} · la verde tarda {r['p50_ms']:.0f} ms (p50)")
        vistas = {f["pregunta"]: f for f in ultimas(azul, verde) if not f["error"]}
        for f in sorted(vistas.values(), key=lambda f: (f["solape"], f["pregunta"]))[:5]:
            print(f"  {f['solape']:.0%} «{f['pregunta']}» ({f['persona'].split('@')[0]})")
            print(f"      primero: {(f['azul']['top'] or ['—'])[0]} → {(f['verde']['top'] or ['—'])[0]} · entran {', '.join(f['entran'][:3]) or '—'} · salen {', '.join(f['salen'][:3]) or '—'}")
    print("✓ la sombra no ve problema" if r["pasa"] else "✗ " + " · ".join(r["motivos"]))
    sys.exit(0 if r["pasa"] else 1)
