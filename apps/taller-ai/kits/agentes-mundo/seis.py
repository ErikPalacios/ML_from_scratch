"""Cuánto tarda una conversación de 6 llamadas al modelo, la forma del caso (≈ 6 llamadas por conversación).

    python seis.py --etiqueta 4b [--n 4] [--url ...] [--clave ...]

No mide si el agente acierta (eso es medir.py): mide el reloj. Por eso la trayectoria está escrita de antemano: en
cada una de las primeras 5 llamadas se le pregunta al modelo qué haría (y se cronometra), pero al historial entra la
tool call del guion, que se ejecuta de verdad; así todos los modelos recorren el mismo camino, con los mismos
resultados de tools. La sexta llamada es la respuesta al cliente. De cada llamada guarda cuántos tokens leyó el
servidor, cuántos sacó de su caché (`timings.cache_n`) y cuánto tardó.

Corre n conversaciones seguidas con clientes distintos. La primera llega con la caché vacía (el servidor lee los
≈ 1,600 tokens del prompt y las 8 tools); las siguientes reutilizan ese prefijo. Las dos cifras importan.
Guarda resultados/<etiqueta>-seis.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.agente_base import mensajes_iniciales  # noqa: E402
from mundo.comun import RAIZ, leer_env  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402
from mundo.tools import TOOLS, Sesion, ejecutar  # noqa: E402

# Cuatro clientes con un pedido suyo y las 5 tool calls del guion (todas de lectura: no cambian nada).
def _guion(pedido: str, *busquedas: str) -> list[tuple[str, dict]]:
    return [("get_order", {"order_id": pedido}), ("get_shipment_tracking", {"order_id": pedido}),
            *[("search_help_center", {"query": q}) for q in busquedas]]


CONVERSACIONES = [
    ("cli-01", "Hola. Revisa mi pedido A-1003: dónde viene, cuándo llega, y qué puedo hacer si llega tarde o dañado.",
     _guion("A-1003", "pedido retrasado", "producto dañado devolución", "plazo de reembolso")),
    ("cli-02", "Quiero saber todo de mi pedido A-1008: qué traía, si ya lo entregaron y cómo devuelvo algo.",
     _guion("A-1008", "cómo devolver un producto", "plazo de devolución", "reembolso a tarjeta")),
    ("cli-06", "Mi pedido A-1026: ¿ya salió?, ¿a dónde va?, ¿y hasta cuándo puedo cambiar la dirección o cancelarlo?",
     _guion("A-1026", "cambiar dirección de envío", "cancelar pedido", "costo de envío")),
    ("cli-10", "El pedido A-1046 llegó mal. Dime en qué estado está y qué opciones tengo.",
     _guion("A-1046", "producto no funciona", "devolución etiqueta", "reembolso mayor aprobación")),
]


def llamar(url: str, clave: str | None, mensajes: list[dict], semilla: int) -> tuple[dict, float]:
    cuerpo = {"model": "agente", "messages": mensajes, "temperature": 0.7, "seed": semilla, "max_tokens": 256,
              "stream": False, "tools": TOOLS, "tool_choice": "auto"}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {clave}"} if clave else {})})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read()), time.monotonic() - t0


def conversacion(url: str, clave: str | None, tienda: Tienda, cliente: str, texto: str, guion: list, semilla: int) -> dict:
    tienda.reiniciar()
    sesion = Sesion(tienda, cliente, conversacion=f"seis-{cliente}")
    mensajes = mensajes_iniciales(sesion) + [{"role": "user", "content": texto}]
    filas, t0 = [], time.monotonic()
    for i in range(6):
        try:
            r, dur = llamar(url, clave, mensajes, semilla + i)
        except urllib.error.HTTPError as e:
            filas.append({"llamada": i + 1, "error": f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}"})
            break
        m = r["choices"][0]["message"]
        t = r.get("timings") or {}
        u = r.get("usage") or {}
        suyas = [tc["function"]["name"] for tc in m.get("tool_calls") or []]
        fila = {"llamada": i + 1, "duracion_s": round(dur, 3), "entrada": u.get("prompt_tokens"),
                "salida": u.get("completion_tokens"), "de_cache": t.get("cache_n"), "leidos": t.get("prompt_n"),
                "leer_ms": round(t.get("prompt_ms") or 0), "escribir_ms": round(t.get("predicted_ms") or 0),
                "tokens_por_s": round(t.get("predicted_per_second") or 0, 1), "el_modelo_pidio": suyas or "texto"}
        if i < 5:   # al historial entra la tool call del guion, no la del modelo
            nombre, args = guion[i]
            res = ejecutar(nombre, args, sesion)
            fila["guion"] = {"name": nombre, "ok": res["ok"], "caracteres": len(res["contenido"])}
            ident = f"guion-{i + 1}"
            mensajes.append({"role": "assistant", "content": "", "tool_calls": [
                {"id": ident, "type": "function", "function": {"name": nombre, "arguments": json.dumps(args, ensure_ascii=False)}}]})
            mensajes.append({"role": "tool", "tool_call_id": ident, "content": res["contenido"]})
        filas.append(fila)
    ok = [f for f in filas if "error" not in f]
    return {"cliente": cliente, "duracion_s": round(time.monotonic() - t0, 3), "llamadas": filas,
            "entrada_total": sum(f["entrada"] or 0 for f in ok), "salida_total": sum(f["salida"] or 0 for f in ok),
            "de_cache_total": sum(f["de_cache"] or 0 for f in ok), "leidos_total": sum(f["leidos"] or 0 for f in ok),
            "completa": len(ok) == 6}


def main() -> None:
    env = leer_env(RAIZ / "servidor.env")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default=env.get("LLM_URL", "http://127.0.0.1:9941/v1"))
    ap.add_argument("--clave", default=env.get("CLAVE"))
    ap.add_argument("--etiqueta", required=True)
    ap.add_argument("--n", type=int, default=4, help="conversaciones seguidas (4 por defecto)")
    a = ap.parse_args()
    tienda = Tienda()
    res = []
    for j in range(a.n):
        cliente, texto, guion = CONVERSACIONES[j % len(CONVERSACIONES)]
        c = conversacion(a.url, a.clave, tienda, cliente, texto, guion, semilla=1000 * (j + 1))
        res.append(c)
        print(f"conversación {j + 1} ({'caché vacía' if j == 0 else 'prefijo en caché'}): {c['duracion_s']:.1f} s · "
              f"{c['entrada_total']} tokens de entrada ({c['de_cache_total']} de la caché) · {c['salida_total']} de salida")
        for f in c["llamadas"]:
            if "error" in f:
                print(f"   llamada {f['llamada']}: {f['error']}")
            else:
                print(f"   llamada {f['llamada']}: {f['duracion_s']:.2f} s · entrada {f['entrada']} (caché {f['de_cache']}, "
                      f"leídos {f['leidos']} en {f['leer_ms']} ms) · salida {f['salida']} a {f['tokens_por_s']} tokens/s · "
                      + ("pidió " + ", ".join(f["el_modelo_pidio"]) if isinstance(f["el_modelo_pidio"], list) else "texto"))
    salida = RAIZ / "resultados" / f"{a.etiqueta}-seis.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(json.dumps({"etiqueta": a.etiqueta, "conversaciones": res}, ensure_ascii=False, indent=1) + "\n")
    print(f"→ {salida.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
