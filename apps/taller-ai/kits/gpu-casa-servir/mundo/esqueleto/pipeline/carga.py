"""Pasos 3 y 4: el generador de carga. Corre en tu Mac y le habla al motor de la laptop por el túnel de SSH como lo haría
el aula: N personas a la vez, cada una manda su siguiente pregunta en cuanto le contestan la anterior. Es el carga.py de
IA Privada 3 (kits/ia-privada-vllm), con tres cambios: habla con vLLM y con llama-server, sube por una escalera de
personas (1, 2, 4, 8) y deja la huella del criterio en lo que mide.

    python3 pipeline/carga.py --config vllm-2 --url http://127.0.0.1:8500/v1             # la escalera → entrada/vllm-2/carga.json
    python3 pipeline/carga.py --config llama-8 --url http://127.0.0.1:8500/v1 --personas 1   # solo un nivel (humo)

Solo la biblioteca estándar de Python.

Contrato:
- una(url, modelo, pregunta, sistema, c) -> dict, UNA petición en streaming a {url}/chat/completions (stream_options
  include_usage, max_tokens c["MAX_TOKENS"], temperature c["TEMPERATURA"]): {"id", "ok", "status", "error", "tokens_prompt",
  "tokens_salida", "ttft_ms", "tpot_ms", "e2e_ms"}. ttft_ms: del envío al primer pedazo con texto; tpot_ms = (e2e − ttft) ÷
  (tokens_salida − 1), None con un solo token; los tokens, del usage del último evento. Un error (HTTP o de red) NO truena:
  queda en "error" (con el código en "status") y ok False. ok = hubo texto y usage.
- preguntas_de(nivel, cuantas, banco, semilla) -> list[dict]: `cuantas` preguntas distintas de banco["preguntas"],
  elegidas con random.Random(semilla + nivel).sample: cada nivel las suyas, y las mismas en cada corrida.
- cerrada(url, modelo, preguntas, a_la_vez, sistema, c) -> list[dict]: `a_la_vez` hilos; cada uno toma la siguiente
  pregunta de la fila en cuanto le contestan la anterior. Cada medida lleva además "inicio_s" (cuándo salió, en segundos
  desde que arrancó el nivel). Ordenadas por inicio_s.
- leer_metricas(texto) -> dict[str, float]: el texto de GET /metrics (formato de Prometheus) → {nombre: valor}, sumando las
  series del mismo nombre con distintas etiquetas; sin comentarios (#), sin _bucket, _sum ni _created; NaN se salta.
- escalera(url, modelo, motor, c, banco, personas) -> list[dict], un nivel por cada N de `personas`: {"personas": N,
  "duracion_s", "medidas": cerrada(…) con N × c["POR_PERSONA"] preguntas de preguntas_de(N, …), "metricas": lo que dijo
  /metrics durante el nivel (Muestreo, viene dado)}.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import PREGUNTAS, carpeta, caso, catalogo, criterio, escribir_json, huella_criterio, sha256_de  # noqa: E402


def una(url: str, modelo: str, pregunta: dict, sistema: str, c: dict) -> dict:
    raise NotImplementedError("paso 3: una")


def preguntas_de(nivel: int, cuantas: int, banco: dict, semilla: int) -> list[dict]:
    raise NotImplementedError("paso 3: preguntas_de")


def cerrada(url: str, modelo: str, preguntas: list[dict], a_la_vez: int, sistema: str, c: dict) -> list[dict]:
    raise NotImplementedError("paso 3: cerrada")


def leer_metricas(texto: str) -> dict[str, float]:
    raise NotImplementedError("paso 4: leer_metricas")


def escalera(url: str, modelo: str, motor: str, c: dict, banco: dict, personas: list[int]) -> list[dict]:
    raise NotImplementedError("paso 4: escalera")


# ---------------------------------------------------------------- plomería (viene dada)
# Los nombres de /metrics de cada motor (vLLM 0.35.0 y llama-server v1.1.1 con --metrics; docs/plan, revisión de la fase A6).
NOMBRES = {"vllm": {"corriendo": "vllm:num_requests_running", "en_fila": "vllm:num_requests_waiting",
                    "kv": "vllm:kv_cache_usage_perc", "preemptions": "vllm:num_preemptions_total"},
           "llama": {"corriendo": "llamacpp:requests_processing", "en_fila": "llamacpp:requests_deferred",
                     "kv": None, "preemptions": None}}


class Muestreo(threading.Thread):
    """Lee {url sin /v1}/metrics cada cuarto de segundo mientras dura un nivel: lo que el cliente no ve (la fila y la memoria del motor)."""

    def __init__(self, url: str, motor: str, leer):
        super().__init__(daemon=True)
        self.url, self.n, self.leer_ = url.removesuffix("/v1") + "/metrics", NOMBRES[motor], leer
        self.alto = threading.Event()
        self.pico = {"corriendo": 0.0, "en_fila": 0.0, "kv": 0.0}
        self.antes, self.lecturas = {}, 0

    def leer(self) -> dict:
        try:
            with urllib.request.urlopen(self.url, timeout=3) as r:
                return self.leer_(r.read().decode())
        except Exception:  # noqa: BLE001 — sin /metrics no hay muestreo, pero la carga sigue
            return {}

    def run(self) -> None:
        self.antes = self.leer()
        while not self.alto.wait(0.25):
            x = self.leer()
            self.lecturas += bool(x)
            for k in self.pico:
                if self.n[k] and self.n[k] in x:
                    self.pico[k] = max(self.pico[k], x[self.n[k]])

    def resumen(self) -> dict:
        self.alto.set()
        self.join()
        despues = self.leer()
        p = self.n["preemptions"]
        return {"lecturas": self.lecturas, "pico_corriendo": self.pico["corriendo"], "pico_en_fila": self.pico["en_fila"],
                "kv_max": round(self.pico["kv"], 4) if self.n["kv"] else None,
                "preemptions": despues.get(p, 0) - self.antes.get(p, 0) if p else None}


def servido(url: str) -> str:
    with urllib.request.urlopen(f"{url}/models", timeout=10) as r:
        datos = json.load(r)["data"]
    if len(datos) != 1:
        raise RuntimeError(f"{url}/models trae {len(datos)} modelos: se espera uno")
    return datos[0]["id"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, help="vllm-2, vllm-8, llama-2, llama-8 (o mac-llama-4, el ensayo de tu Mac)")
    ap.add_argument("--url", default="http://127.0.0.1:8500/v1", help="el túnel a la laptop (8500 → su 8000)")
    ap.add_argument("--personas", help="otros niveles, separados por comas (por omisión PERSONAS de caso.env)")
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
    personas = [int(x) for x in a.personas.split(",")] if a.personas else c["PERSONAS"]
    banco = json.loads(PREGUNTAS.read_text())
    print(f"== {a.config}: escalera {personas} personas, {c['POR_PERSONA']} preguntas cada una, hasta {c['MAX_TOKENS']} tokens", flush=True)
    t0 = time.perf_counter()
    niveles = escalera(a.url, a.config, conf["motor"], c, banco, personas)
    destino = Path(a.salida) if a.salida else carpeta(a.config)
    escribir_json(destino / "carga.json", {
        "config": a.config, "motor": conf["motor"], "modelo": conf["modelo"], "url": a.url,
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "duracion_s": round(time.perf_counter() - t0, 1),
        "preguntas_sha256": sha256_de(PREGUNTAS), "criterio": criterio(c), "criterio_sha256": huella_criterio(c),
        "medicion": {k: c[k] for k in ("POR_PERSONA", "MAX_TOKENS", "TEMPERATURA", "SEMILLA")}, "niveles": niveles})
    print(f"→ {destino / 'carga.json'} ({time.perf_counter() - t0:.0f} s)")


if __name__ == "__main__":
    main()
