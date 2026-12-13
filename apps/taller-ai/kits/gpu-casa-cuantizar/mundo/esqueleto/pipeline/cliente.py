"""Pasos 3 y 4: el cliente que corre en tu Mac y le habla al motor de la laptop (por el túnel de SSH) como lo haría UNA
persona: la velocidad con los prompts de IA Privada 2 y la calidad con su examen, sin rehacerlos.

    python pipeline/cliente.py velocidad --config awq-vllm --url http://127.0.0.1:8500/v1
    python pipeline/cliente.py examen    --config awq-vllm --url http://127.0.0.1:8500/v1
    python pipeline/cliente.py todo      --config q4-llama --url http://127.0.0.1:8500/v1 [--salida corridas/mac-q4]

Escribe entrada/<config>/velocidad.json y examen.json (o en --salida). Lo mismo contra vLLM y contra llama-server: los dos
hablan la API de OpenAI (/v1/models y /v1/chat/completions con stream). Solo la biblioteca estándar de Python.

Contrato:
- servido(url) -> str: el id del único modelo de GET {url}/models. El motor se arranca con el nombre de su configuración
  (--served-model-name en vLLM, --alias en llama-server): así sabes a quién le estás midiendo.
- cuerpo(sistema, texto, max_tokens, c, motor, largo_fijo) -> dict: el JSON de /chat/completions: los dos mensajes,
  max_tokens, temperature=c["TEMPERATURA"], seed=c["SEMILLA"], stream con stream_options.include_usage; con largo_fijo,
  ignore_eos=True (todas escriben max_tokens tokens, o la velocidad no se compara); si motor == "llama", cache_prompt=False
  (vLLM no lo conoce: su cache de prefijos se apaga al arrancarlo, con --no-enable-prefix-caching).
- una_peticion(url, modelo, cuerpo) -> dict, una muestra: {"ttft_ms", "prompt_tokens", "tokens", "decode_tps",
  "prefill_tps", "total_s", "texto"}. ttft_ms: del envío al primer pedazo con texto; decode_tps = (tokens − 1) ÷ (del
  primer pedazo con texto al último), medido en tu Mac, igual para los dos motores; prefill_tps = prompt_tokens ÷ ttft;
  tokens y prompt_tokens salen del usage del último evento. Si el motor la rechaza (HTTP 400: el prompt no cabe en su
  contexto), {"error": <su mensaje>} en vez de los números.
- medir(url, modelo, motor, prompts, c) -> {"muestras": {id: [muestra…]}, "mediana": {id: {"ttft_ms", "prefill_tps",
  "decode_tps"}}}: c["CALENTAMIENTO"] peticiones que no cuentan y c["REPETICIONES"] de cada prompt, con c["MAX_TOKENS"]
  y largo fijo. Un prompt rechazado queda en mediana como {"error": …}.
- calificar(respuesta, espera) -> bool: alguno de los textos esperados aparece en la respuesta (los dos con normalizar()).
- examen(url, modelo, motor, ex, c) -> {"vueltas": [{"aciertos", "total", "pensando", "respuestas": [{"id", "respuesta",
  "bien"}]}…]}: c["EXAMEN_VUELTAS"] vueltas de las 12 preguntas (fragmento + pregunta, el sistema del examen),
  c["EXAMEN_MAX_TOKENS"] tokens, sin largo fijo. pensando = cuántas respuestas traen «<think>» (el razonamiento se coló).
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import EXAMEN, PROMPTS, carpeta, caso, catalogo, escribir_json, normalizar, sha256_de  # noqa: E402


def servido(url: str) -> str:
    raise NotImplementedError("paso 3: servido")


def cuerpo(sistema: str, texto: str, max_tokens: int, c: dict, motor: str, largo_fijo: bool) -> dict:
    raise NotImplementedError("paso 3: cuerpo")


def una_peticion(url: str, modelo: str, cuerpo_: dict) -> dict:
    raise NotImplementedError("paso 3: una_peticion")


def medir(url: str, modelo: str, motor: str, prompts: dict, c: dict) -> dict:
    raise NotImplementedError("paso 3: medir")


def calificar(respuesta: str, espera: list[str]) -> bool:
    raise NotImplementedError("paso 4: calificar")


def examen(url: str, modelo: str, motor: str, ex: dict, c: dict) -> dict:
    raise NotImplementedError("paso 4: examen")


# ---------------------------------------------------------------- plomería (viene dada)
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["velocidad", "examen", "todo"])
    ap.add_argument("--config", required=True, help="awq-vllm, q4-llama, fp16-17b-vllm (o mac-q4, el ensayo de tu Mac)")
    ap.add_argument("--url", default="http://127.0.0.1:8500/v1", help="el túnel a la laptop (8500 → su 8000)")
    ap.add_argument("--salida", help="otra carpeta (por omisión entrada/<config>/)")
    a = ap.parse_args()
    c, cat = caso(), catalogo()
    conf = cat["configs"].get(a.config)
    if not conf:
        sys.exit(f"✗ no conozco la configuración «{a.config}» (mundo/catalogo.json → configs)")
    try:
        quien = servido(a.url)
    except OSError as e:
        sys.exit(f"✗ nadie contesta en {a.url}/models ({e}). ¿Está arriba el motor (motor.sh arrancar) y abierto el túnel?")
    if quien != a.config:
        sys.exit(f"✗ en {a.url} está «{quien}», no «{a.config}»: el túnel lleva a otro motor. Para ése y arranca el que vas a medir")
    destino = Path(a.salida) if a.salida else carpeta(a.config)
    base = {"config": a.config, "motor": conf["motor"], "modelo": conf["modelo"], "url": a.url, "fecha": datetime.now().astimezone().isoformat(timespec="seconds")}
    if a.que in ("velocidad", "todo"):
        t0 = time.perf_counter()
        r = medir(a.url, a.config, conf["motor"], json.loads(PROMPTS.read_text()), c)
        escribir_json(destino / "velocidad.json", {**base, "prompts_sha256": sha256_de(PROMPTS),
                                                    "medicion": {k: c[k] for k in ("MAX_TOKENS", "CALENTAMIENTO", "REPETICIONES", "TEMPERATURA", "SEMILLA")}, **r})
        for k, v in r["mediana"].items():
            print(f"✓ {a.config:<14} {k:<6} " + (f"no cabe: {v['error'][:110]}" if "error" in v else
                  f"TTFT {v['ttft_ms']:7,.0f} ms · leer {v['prefill_tps']:7,.0f} tokens/s · escribir {v['decode_tps']:5.1f} tokens/s"))
        print(f"  ({time.perf_counter() - t0:.0f} s) → {destino / 'velocidad.json'}")
    if a.que in ("examen", "todo"):
        r = examen(a.url, a.config, conf["motor"], json.loads(EXAMEN.read_text()), c)
        escribir_json(destino / "examen.json", {**base, "examen_sha256": sha256_de(EXAMEN),
                                                 "medicion": {k: c[k] for k in ("EXAMEN_MAX_TOKENS", "EXAMEN_VUELTAS", "TEMPERATURA", "SEMILLA")}, **r})
        v = r["vueltas"]
        print(f"✓ {a.config:<14} examen " + " y ".join(f"{x['aciertos']}/{x['total']}" for x in v)
              + (f" · ⚠ {v[0]['pensando']} respuestas con <think>: el razonamiento está prendido" if v[0]["pensando"] else "")
              + f" → {destino / 'examen.json'}")


if __name__ == "__main__":
    main()
