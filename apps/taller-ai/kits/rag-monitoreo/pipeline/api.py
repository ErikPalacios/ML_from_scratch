"""La API de las estaciones 8 y 11, ahora con cuentas. Viene dada: no la escribes, pero léela, porque usa tu contar.py.
La arranca mundo/procesos.py como «azul» (config api.puerto).

Qué cambió contra la estación 11:
- Ya no hay API verde ni sombra: no hay un índice candidato que probar.
- Cada pregunta, de /v1/ask o de /v1/recuperar, termina en una sola llamada a tu contar.anotar(persona, resultado, motivo),
  también si la persona cerró la conexión a la mitad. Lo que pasó lo decide tu contar.clasificar(hechos, fin, error).
- GET /metrics: lo que devuelve tu contar.texto(), para Prometheus.
- /v1/recuperar pasa por las mismas revisiones que /v1/ask (permiso vivo, guardas y umbral): devuelve el top que iría al
  prompt, o [] con "vacia": true si no alcanza para contestar.

Lo demás es igual: Authorization: Bearer <llave>, SSE con fuentes → token… → fin | error, «Cache-Control: no-cache» para no
leer la cache, el índice se toma una vez por petición (pipeline/vivo.py) y GET /listo dice cuál está contestando de verdad.
"""
from __future__ import annotations

import sys
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, Response, StreamingResponse
from prometheus_client import disable_created_metrics
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comun import TOKENS, config, corpus, directorio, leer_json, principals, puede_ver  # noqa: E402
import citas  # noqa: E402
import contar  # noqa: E402
import guardas  # noqa: E402
import llm as llm_  # noqa: E402
import prompt as prompt_  # noqa: E402
from sse import evento  # noqa: E402

_abiertos: dict = {}
disable_created_metrics()          # sin las series _created (cuándo nació cada contador): aquí nadie las lee


@asynccontextmanager
async def _vida(_app):
    """Al arrancar, abre el índice del alias y deja al Vivo mirando si el alias se mueve."""
    v = _vivo()
    v.revisar()
    v.seguir(config()["vivo"]["cada_s"])
    yield


app = FastAPI(title="rag-api", version="3.0", lifespan=_vida)


class Pregunta(BaseModel):
    pregunta: str = Field(min_length=1, max_length=500)


def _vivo():
    if "vivo" not in _abiertos:
        from vivo import Vivo

        _abiertos["vivo"] = Vivo(config()["servicio"]["alias"])
    return _abiertos["vivo"]


def _tomar():
    """El recuperador que va a usar esta petición, de principio a fin. 503 si todavía no hay ninguno abierto."""
    r = _vivo().tomar()
    if r is None:
        raise HTTPException(503, _vivo().estado().get("error") or "todavía no hay un índice abierto")
    return r


def _top(pregunta: str, persona: str, rec, cache, usar_cache: bool) -> tuple[list, bool, dict]:
    """El top-k de una pregunta con este recuperador: (top, de_cache, ms)."""
    llave = cache.llave(pregunta, persona, rec.buscador.nombre)
    top = cache.leer(llave) if usar_cache else None
    if top is not None:
        return top, True, {"buscar": 0.0, "reranker": 0.0}
    r = rec.recuperar(pregunta, persona, "completo")
    cache.guardar(llave, r["top"])
    return r["top"], False, {k: round(v, 1) for k, v in r["ms"].items()}


def _revisar(top: list, rec, persona: str, cfg: dict) -> tuple[list[dict], list[dict], object, dict]:
    """Lo que esta persona no puede ver no pasa, venga de donde venga, y se apartan los sospechosos:
    (chunks limpios, apartados, ve, hechos). hechos es lo que lee tu contar.clasificar."""
    ch = corpus()["chunks"]
    ps = principals(persona, directorio())
    acl = dict(zip(rec.buscador.ids, rec.buscador.acl))          # la viva: la que escribe el carril
    ve = lambda cid: cid in ch and cid in acl and puede_ver(acl[cid], ps)  # noqa: E731
    visibles = [(c, s) for c, s in top if ve(c)]
    limpios, apartados = guardas.revisar([{"chunk_id": c, "titulo": ch[c]["titulo"], "texto": ch[c]["texto"]} for c, _ in visibles],
                                         cfg["seguridad"]["revisar_fuentes"])
    puntaje, umbral = dict(visibles), cfg["respuesta"]["umbral"]
    puntajes = [puntaje[c["chunk_id"]] for c in limpios]
    hechos = {"recuperados": len(top), "visibles": len(visibles), "limpios": len(limpios), "mejor": max(puntajes, default=None),
              "suficiente": guardas.suficiente(puntajes, umbral)}
    return limpios, apartados, ve, hechos


def _contar(persona: str, hechos: dict, fin: str | None = None, error: str | None = None) -> None:
    """Contar no puede tirar una respuesta: si tu contar.py falla, se dice en el log y la persona no se entera."""
    try:
        contar.anotar(persona, *contar.clasificar(hechos, fin, error))
    except Exception as e:  # noqa: BLE001
        print(f"[contar] ✗ {type(e).__name__}: {e}", flush=True)


def _cache():
    if "cache" not in _abiertos:
        _abiertos["cache"] = Cache()
    return _abiertos["cache"]


def persona_de(authorization: str | None) -> str:
    tipo, _, llave = (authorization or "").partition(" ")
    persona = (leer_json(TOKENS, {}) or {}).get(llave.strip()) if tipo.lower() == "bearer" else None
    if not persona:
        raise HTTPException(401, "falta la llave o no existe: Authorization: Bearer <llave>")
    return persona


class Cache:
    def __init__(self):
        self._d: OrderedDict = OrderedDict()
        self._una = threading.Lock()               # FastAPI atiende cada petición en su hilo

    def llave(self, pregunta: str, persona: str, indice: str) -> tuple:
        campos = {"pregunta": pregunta.strip().lower(), "persona": persona, "indice": indice}
        return tuple(campos[c] for c in config()["api"]["cache"]["clave"])

    def leer(self, llave: tuple):
        ttl = config()["api"]["cache"]["ttl_s"]
        with self._una:
            x = self._d.get(llave)
            if x is None or time.time() - x[0] > ttl:
                self._d.pop(llave, None)
                return None
            self._d.move_to_end(llave)
            return x[1]

    def guardar(self, llave: tuple, top: list) -> None:
        tope = config()["api"]["cache"]["max"]
        with self._una:
            self._d[llave] = (time.time(), top)
            self._d.move_to_end(llave)
            while len(self._d) > tope:
                self._d.popitem(last=False)


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


def responder(pregunta: str, persona: str, llm=None, recuperador=None, cache=None, usar_cache: bool = True):
    """Los eventos de una respuesta, y al final una sola cuenta: también si quien preguntó cerró la conexión."""
    r = {"hechos": {}, "fin": None, "error": "cliente"}
    try:
        yield from _responder(r, pregunta, persona, llm, recuperador, cache, usar_cache)
    except Exception:          # lo que nadie previó; si la persona cierra, es GeneratorExit y se queda en «cliente»
        r["error"] = "otro"
        raise
    finally:
        _contar(persona, r["hechos"], r["fin"], r["error"])


def _responder(r: dict, pregunta: str, persona: str, llm, recuperador, cache, usar_cache: bool):
    def error(motivo: str, e, ms: dict) -> str:
        r["error"] = motivo
        return evento("error", {"motivo": motivo, "mensaje": str(e), "ms": ms})

    t0 = time.perf_counter()
    cfg = config()
    llm = llm or llm_.Cliente(timeout=cfg["llm"]["timeout_s"])
    rec = recuperador or _tomar()                      # una sola vez: esta respuesta termina con el índice con el que empezó
    cache = cache if cache is not None else _cache()
    ms = {"buscar": 0.0, "reranker": 0.0, "prompt": 0.0, "ttft": None, "total": None}
    try:
        # 1 · el top-k de la estación 6, de la cache si ya estaba
        top, de_cache, m = _top(pregunta, persona, rec, cache, usar_cache)
        ms.update(m)
        # 2 · lo que esta persona no puede ver no pasa, venga de donde venga; y se apartan los sospechosos
        limpios, apartados, ve, r["hechos"] = _revisar(top, rec, persona, cfg)
        descartados = len(top) - r["hechos"]["visibles"]
        # 3 · sin fuentes suficientes, no se llama al LLM
        if not r["hechos"]["suficiente"]:
            yield evento("fuentes", {"contexto": [], "recortados": [], "apartados": apartados, "descartados": descartados, "de_cache": de_cache, "indice": rec.buscador.nombre})
            ms["ttft"] = _ms(t0)
            yield evento("token", {"texto": guardas.NO_SE_TEXTO})
            ms["total"] = _ms(t0)
            r["fin"], r["error"] = "sin_fuentes", None
            yield evento("fin", {"respuesta": guardas.NO_SE_TEXTO, "citas": [], "invalidas": [], "no_se": True, "completa": True,
                                 "fin": "sin_fuentes", "tokens": {"prompt": 0, "salida": 0}, "ms": ms})
            return
        # 4 · el prompt, en la ventana real del servidor
        t = time.perf_counter()
        p = prompt_.armar(pregunta, limpios, llm.contar_tokens, llm.ventana(), cfg["llm"]["max_tokens"], cfg["prompt"]["reserva"])
        ms["prompt"] = _ms(t)
        yield evento("fuentes", {"contexto": p["contexto"], "recortados": p["recortados"], "apartados": apartados,
                                 "descartados": descartados, "de_cache": de_cache, "indice": rec.buscador.nombre})
    except ValueError as e:
        yield error("contexto", e, ms)
        return
    except llm_.ErrorLLM as e:
        yield error("llm", e, ms)
        return

    # 5 · la respuesta en streaming, con cada cita revisada antes de salir
    filtro = citas.Filtro(p["contexto"], ve, cfg["citas"]["contra"], cfg["retrieval"]["k"])
    salida, inicio, no_se = [], "", False
    limite = cfg["llm"]["limite_s"]
    flujo = llm.chat_stream(p["mensajes"], cfg["llm"]["max_tokens"], cfg["llm"]["temperatura"])
    t_llm = time.perf_counter()

    def mandar(texto):
        if texto:
            if ms["ttft"] is None:
                ms["ttft"] = _ms(t0)
            salida.append(texto)
            return evento("token", {"texto": texto})
        return None

    try:
        for pedazo in flujo:
            if time.perf_counter() - t_llm > limite:
                raise TimeoutError(f"el LLM no terminó en llm.limite_s = {limite} s")
            if not salida and not no_se and len((inicio + pedazo).lstrip()) < len(prompt_.NO_SE):
                inicio += pedazo                       # esperar a saber si empieza con NO_SE
                continue
            if not salida and not no_se:
                pedazo, inicio = inicio + pedazo, ""
                if pedazo.lstrip().startswith(prompt_.NO_SE):
                    no_se = True
                    break
            x = mandar(filtro.alimentar(pedazo))
            if x:
                yield x
        else:
            pedazo, inicio = inicio, ""
            if pedazo.lstrip().startswith(prompt_.NO_SE):
                no_se = True
            else:
                x = mandar(filtro.alimentar(pedazo))
                if x:
                    yield x
        if no_se:
            flujo.close()                              # deja de leer: el servidor deja de generar
            x = mandar(guardas.NO_SE_TEXTO)
            yield x
        else:
            x = mandar(filtro.cerrar())
            if x:
                yield x
            if not llm.ultima or not llm.ultima.fin:
                raise ConnectionError("el flujo del LLM terminó sin finish_reason: la respuesta quedó a la mitad")
    except TimeoutError as e:
        flujo.close()
        yield error("limite", e, ms | {"total": _ms(t0)})
        return
    except llm_.ErrorLLM as e:
        yield error("llm", e, ms | {"total": _ms(t0)})
        return
    except Exception as e:  # noqa: BLE001 — cualquier corte a la mitad cierra el flujo con un error
        yield error("cortada", f"{type(e).__name__}: {e}", ms | {"total": _ms(t0)})
        return
    u = llm.ultima
    ms["total"] = _ms(t0)
    r["fin"], r["error"] = ("no_se" if no_se else u.fin), None
    yield evento("fin", {"respuesta": "".join(salida), "citas": [] if no_se else filtro.validas, "invalidas": [] if no_se else filtro.invalidas,
                         "no_se": no_se, "completa": no_se or (u.fin == "stop"), "fin": "no_se" if no_se else u.fin,
                         "tokens": {"prompt": u.tokens_prompt if u else 0, "salida": u.tokens_salida if u else 0}, "ms": ms})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/listo")
def listo_():
    """200 si puede contestar: hay un índice abierto. Que no sea el del alias (al_dia: false) se dice y se vigila, pero no
    es un 503: Kubernetes dejaría de mandarle preguntas a una API que contesta bien, y si el índice nuevo no abre en
    ninguna réplica, las sacaría a todas a la vez."""
    e = _vivo().estado()
    ok = bool(e["sirviendo"])
    return JSONResponse({"status": "ok" if ok else "no", "al_dia": ok and e["sirviendo"] == e["alias_dice"], "indice": e}, 200 if ok else 503)


@app.get("/metrics")
def metrics():
    return Response(contar.texto(), media_type="text/plain; version=0.0.4; charset=utf-8")


@app.post("/v1/ask")
def ask(q: Pregunta, authorization: str | None = Header(default=None), cache_control: str | None = Header(default=None)):
    persona = persona_de(authorization)
    usar = "no-cache" not in (cache_control or "").lower()
    return StreamingResponse(responder(q.pregunta, persona, recuperador=_tomar(), usar_cache=usar), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/v1/recuperar")
def recuperar_(q: Pregunta, authorization: str | None = Header(default=None), cache_control: str | None = Header(default=None)):
    persona = persona_de(authorization)
    cfg, rec, t0 = config(), _tomar(), time.perf_counter()
    top, de_cache, _ = _top(q.pregunta, persona, rec, _cache(), "no-cache" not in (cache_control or "").lower())
    limpios, _, _, hechos = _revisar(top, rec, persona, cfg)        # la cache guarda ids: el permiso se revisa en cada salida
    vacia = not hechos["suficiente"]
    _contar(persona, hechos, "sin_fuentes" if vacia else "stop")
    return {"indice": rec.buscador.nombre, "top": [] if vacia else [c["chunk_id"] for c in limpios], "vacia": vacia, "de_cache": de_cache, "ms": _ms(t0)}
