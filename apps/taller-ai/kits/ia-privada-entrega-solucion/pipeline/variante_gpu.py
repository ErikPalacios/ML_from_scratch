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
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true", timeout=60) as r:
        d = json.load(r)
    return {s["rfilename"]: {"bytes": s.get("size"), "sha256": (s.get("lfs") or {}).get("sha256")}
            for s in d["siblings"] if s["rfilename"] not in SOBRAN}


def servicio_motor(e: dict) -> dict:
    cmd = ["/modelos/gpu", "--served-model-name", "chat-grande", "--host", "0.0.0.0", "--port", "8080",
           "--max-model-len", str(e["max_model_len"]), "--max-num-seqs", str(e["max_num_seqs"]),
           "--gpu-memory-utilization", str(e["gpu_memory_utilization"])]
    if e["dtype"] != "auto":
        cmd += ["--dtype", e["dtype"]]
    cmd += ["--reasoning-parser", "qwen3", "--default-chat-template-kwargs", '{"enable_thinking": false}']
    return {"image": "${IMG_MOTOR:?falta IMG_MOTOR en imagenes.env}", "pull_policy": "never", "restart": "unless-stopped",
            "networks": ["pila"], "command": cmd, "env_file": "${SECRETOS}/motor.env",
            "environment": {"HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1", "DO_NOT_TRACK": "1"},
            "gpus": "all", "ipc": "host", "volumes": ["../modelos/gpu:/modelos/gpu:ro"],
            "healthcheck": {"test": ["CMD", "curl", "-fs", "http://127.0.0.1:8080/health"], "interval": "10s",
                            "start_period": "600s", "retries": 6}}


def escribir(e: dict, gpu: dict) -> Path:
    shutil.rmtree(DESTINO, ignore_errors=True)
    shutil.copytree(PILA, DESTINO)
    img = yaml.safe_load((PILA / "imagenes.yaml").read_text())
    img["plataforma"] = "linux/amd64"
    img["imagenes"]["motor"] = VLLM
    (DESTINO / "imagenes.yaml").write_text(f"# Escrito por variante_gpu.py para {gpu['nombre']} ({gpu['vram_mib']} MiB, cc {gpu['cc']})\n"
                                          + yaml.safe_dump(img, sort_keys=False, allow_unicode=True))
    c = yaml.safe_load((PILA / "compose.yaml").read_text())
    c["services"]["motor"] = servicio_motor(e)
    (DESTINO / "compose.yaml").write_text("# Escrito por variante_gpu.py: la pila de pila/ con el motor en vLLM y una GPU NVIDIA\n"
                                         + yaml.safe_dump(c, sort_keys=False, allow_unicode=True, width=140))
    (DESTINO / "modelos.json").write_text(json.dumps({"gpu": {"repo": e["modelo"], "revision": e["revision"],
                                                              "archivos": archivos_del_modelo(e["modelo"], e["revision"])}},
                                                     ensure_ascii=False, indent=1) + "\n")
    return DESTINO


def tamano(e: dict) -> dict:
    img = yaml.safe_load((DESTINO / "imagenes.yaml").read_text())["imagenes"]
    out = {}
    for servicio, ref in img.items():
        if isinstance(ref, dict):                               # tu RAG: se construye, no está en ningún registro
            out[servicio] = None
            continue
        r = skopeo("inspect", "--override-os", "linux", "--override-arch", "amd64", f"docker://{ref}", timeout=180)
        if r.returncode:
            raise ValueError(f"skopeo inspect {ref}: {ultima(r)}")
        out[servicio] = round(sum(l["Size"] for l in json.loads(r.stdout)["LayersData"]) / 1e6)
    modelo_mb = round(sum(a["bytes"] or 0 for a in archivos_del_modelo(e["modelo"], e["revision"]).values()) / 1e6)
    return {"imagenes": out, "modelo_mb": modelo_mb, "total_gb": round((sum(v or 0 for v in out.values()) + modelo_mb) / 1e3, 1)}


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
