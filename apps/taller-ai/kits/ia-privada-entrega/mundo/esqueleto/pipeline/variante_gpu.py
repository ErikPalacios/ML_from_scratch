"""Paso 6: la pila para una GPU NVIDIA. Lo que cambia del paquete cuando el motor es vLLM en una tarjeta de verdad.

    python pipeline/variante_gpu.py --muestra rtx-2060   # en tu Mac: con una muestra de mundo/nvidia/ (rtx-2060, t4, l40s…)
    python pipeline/variante_gpu.py                      # en la máquina con la GPU: lee nvidia-smi

Escribe pila-gpu/ (la pila de pila/ con el motor cambiado) y resultados/gpu.json (qué lleva y cuánto pesa el paquete).
No baja nada pesado: los tamaños salen de skopeo inspect y de la API de Hugging Face. Empacarlo y llevarlo a la GPU
es la parte que pide la tarjeta (en la página, «Salida pendiente»).

Contrato (lo revisa verificar.py gpu):
- archivos_del_modelo(repo, revision) → {nombre: {"bytes", "sha256" (o None si no es LFS)}}: GET
  https://huggingface.co/api/models/<repo>/revision/<revision>?blobs=true, sus «siblings» (rfilename, size,
  lfs.sha256), sin .gitattributes, README.md ni LICENSE. Es lo que el paquete tiene que llevar, con su huella.
- servicio_motor(e) → el dict del servicio «motor» de compose para vLLM 0.34.0 SIN internet:
    image ${IMG_MOTOR:?…}, pull_policy never, restart unless-stopped, networks [pila],
    command: la ruta LOCAL /modelos/gpu (nunca el nombre del repo: eso lo bajaría de Hugging Face al arrancar),
      --served-model-name chat-grande, --port 8080, --max-model-len, --max-num-seqs, --gpu-memory-utilization,
      --dtype half si hace falta, y el razonamiento apagado (como en elegir.comando). La imagen ya trae
      ENTRYPOINT vllm serve: command empieza con la ruta del modelo.
    environment: HF_HUB_OFFLINE=1 (si algo intenta ir a Hugging Face, que truene en vez de colgarse) y
      VLLM_NO_USAGE_STATS=1 y DO_NOT_TRACK=1 (vLLM manda estadísticas de uso por omisión), y env_file
      ${SECRETOS}/motor.env (la clave del motor: vLLM lee VLLM_API_KEY; mundo/pila.py la pone igual que LLAMA_API_KEY).
    gpus: all, ipc: host (PyTorch reparte memoria entre procesos por /dev/shm), los pesos ../modelos/gpu de solo
    lectura, y un healthcheck a /health.
- escribir(e, gpu) → pila-gpu/ con todo lo de pila/ (menos compose.yaml e imagenes.yaml, que se reescriben):
    imagenes.yaml con plataforma linux/amd64 y motor docker.io/vllm/vllm-openai:v0.34.0; compose.yaml igual al de
    pila/ pero con servicio_motor(e); modelos.json con el modelo elegido (repo, revision, archivos).
- tamano(e) → {"imagenes": {servicio: MB comprimidos para linux/amd64}, "modelo_mb", "total_gb"} con
  `skopeo inspect --override-arch amd64` (LayersData) y archivos_del_modelo. Tu RAG cuenta como lo que pesa en arm64
  (se construye; no está en ningún registro).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import elegir  # noqa: E402
from mundo.comun import PILA, RESULTADOS, escribir_json, skopeo, ultima  # noqa: E402

DESTINO = RAIZ / "pila-gpu"
VLLM = f"docker.io/vllm/vllm-openai:v{elegir.__dict__.get('VLLM_VERSION', '0.34.0')}"
SOBRAN = {".gitattributes", "README.md", "LICENSE"}


def archivos_del_modelo(repo: str, revision: str) -> dict:
    raise NotImplementedError("paso 6: archivos_del_modelo")


def servicio_motor(e: dict) -> dict:
    raise NotImplementedError("paso 6: servicio_motor")


def escribir(e: dict, gpu: dict) -> Path:
    raise NotImplementedError("paso 6: escribir")


def tamano(e: dict) -> dict:
    raise NotImplementedError("paso 6: tamano")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una muestra de mundo/nvidia/ en lugar de nvidia-smi")
    a = ap.parse_args()
    texto = (RAIZ / "mundo" / "nvidia" / f"{a.muestra}.csv").read_text() if a.muestra else elegir.correr_nvidia_smi()
    gpu = elegir.leer_nvidia_smi(texto)[0]
    e = elegir.elegir(gpu, elegir.catalogo())
    if not e.get("modelo"):
        sys.exit(f"✗ {e['por_que']}")
    escribir(e, gpu)
    t = tamano(e)
    r = {"gpu": gpu, "eleccion": e, "motor": servicio_motor(e), "tamano": t, "muestra": a.muestra}
    escribir_json(RESULTADOS / "gpu.json", r)
    print(f"✓ {gpu['nombre']} ({gpu['vram_mib']:,} MiB, cc {gpu['cc']}): {e['modelo']} con --dtype {e['dtype']}, "
          f"{e['kv_tokens']:,} tokens de KV")
    print(f"  pila-gpu/: motor {VLLM} (linux/amd64), sin internet: /modelos/gpu, HF_HUB_OFFLINE=1, VLLM_NO_USAGE_STATS=1")
    for s, mb in t["imagenes"].items():
        print(f"  {s:<13} {('%s MB' % f'{mb:,}') if mb is not None else 'la construyes tú'}")
    print(f"  modelo        {t['modelo_mb']:,} MB · el paquete para esta GPU: ≈ {t['total_gb']} GB (comprimido)")


if __name__ == "__main__":
    main()
