"""Pregunta como lo haría una abogada desde Open WebUI: preguntas del despacho seguidas, con su Id en X-OpenWebUI-User-Id.

    python mundo/preguntar.py ana            # 5 preguntas seguidas como «ana», con la clave de webui.env
    python mundo/preguntar.py ana 3          # 3
    python mundo/preguntar.py ficha 1 --tpm 936   # una persona de prueba con su propio tpm_limit (lo crea con la maestra)
    python mundo/preguntar.py ana 1 --salida 500  # una respuesta larga, de 500 tokens (≈ 20 s), y cuánto tardó

Cada pregunta es del dataset del despacho (≈ 4,600 a 7,000 tokens) con max_tokens 5: lo que importa aquí es si pasa
la cuota, no la respuesta. Imprime el código, los tokens y la copia, o el mensaje del gateway. No es parte de tu
pipeline: es la abogada.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import WEBUI_ENV, gw, leer_env, maestra  # noqa: E402
from mundo.dataset import preguntas  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("persona")
    ap.add_argument("n", type=int, nargs="?", default=5)
    ap.add_argument("--tpm", type=int, help="crea a la persona con este tpm_limit propio (en vez del presupuesto «abogada»)")
    ap.add_argument("--salida", type=int, default=5, help="tokens de respuesta (con más de 5, escribe todos: ignore_eos)")
    a = ap.parse_args()
    clave = leer_env(WEBUI_ENV).get("OPENAI_API_KEY")
    if not clave:
        sys.exit("✗ falta webui.env: python pipeline/claves.py (paso 3)")
    if a.tpm:
        st, d, _ = gw("/customer/new", {"user_id": a.persona, "tpm_limit": a.tpm}, maestra())
        if st != 200:
            st, d, _ = gw("/customer/update", {"user_id": a.persona, "tpm_limit": a.tpm}, maestra())
        print(f"  {a.persona}: tpm_limit propio de {a.tpm:,} ({st})")
    for i, q in enumerate(preguntas(a.n, 5), 1):
        cuerpo = {"model": "chat-grande", "messages": q["messages"], "max_tokens": a.salida, **({"ignore_eos": True} if a.salida > 5 else {})}
        t0 = time.monotonic()
        st, d, h = gw("/v1/chat/completions", cuerpo, clave, timeout=600, persona=a.persona)
        dur = f" · {time.monotonic() - t0:.1f} s" if a.salida > 5 else ""
        if st == 200:
            print(f"#{i} 200 · {d['usage']['total_tokens']:,} tokens · {h.get('x-litellm-model-id')}{dur}"
                  + (f" · respaldos {h['x-litellm-attempted-fallbacks']}" if a.salida > 5 else ""))
        else:
            m = str((d.get("error") or {}).get("message", d)) if isinstance(d, dict) else str(d)
            print(f"#{i} {st}{dur} · {m.strip().splitlines()[0][:200]}" + (f" · Retry-After: {h['retry-after']}" if h.get("retry-after") else "")
                  + (f" · {m.strip().splitlines()[-1][:120]}" if a.salida > 5 and len(m.strip().splitlines()) > 1 else ""))
