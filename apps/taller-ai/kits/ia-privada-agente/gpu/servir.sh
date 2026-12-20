#!/usr/bin/env bash
# Opcional, en tu GPU NVIDIA (Linux, o Windows con WSL2): vLLM con Qwen3 4B en AWQ, con las tools prendidas.
# Uso (en la máquina de la GPU):  bash gpu/servir.sh            (VLLM_CLAVE=… para cambiar la clave de práctica)
# Antes, una vez:  python3 -m venv ~/vllm && . ~/vllm/bin/activate && pip install vllm==0.35.0
# vLLM 0.35.0 (8 de diciembre de 2026) pide Linux, Python 3.11–3.14, compute capability 7.5 o más y un controlador
# que soporte CUDA 13 (su rueda es de CUDA 13.2): revisa con nvidia-smi.
set -euo pipefail
MODELO=Qwen/Qwen3-4B-AWQ
REVISION=74d4bd2bd4bff9cafc9345221320bffb08b406a3     # la del repositorio oficial al 19 de diciembre de 2026 (≈ 2.67 GB)
CLAVE="${VLLM_CLAVE:-dojo-gpu-5b1e}"
nvidia-smi --query-gpu=name,compute_cap,memory.total,driver_version --format=csv
python -c "import vllm; print('vllm', vllm.__version__)"
# --dtype half: Turing (RTX 20xx, T4) no tiene BF16. Con una GPU más nueva puedes quitarlo.
# --max-model-len 8192: la misma ventana por llamada que en el despacho y en la Mac.
# --enable-auto-tool-choice es obligatoria para que el modelo pueda pedir tools; hermes es el parser de Qwen3.
# --tool-strict-level parameter: el sobre y los argumentos de cada tool, atados a su esquema (desde la 0.31.0).
# --gpu-memory-utilization 0.85: deja algo para la pantalla si la GPU también la dibuja; si no arranca por memoria, bájalo.
exec vllm serve "$MODELO" --revision "$REVISION" --served-model-name qwen3-4b-awq \
  --dtype half --max-model-len 8192 --gpu-memory-utilization 0.85 \
  --enable-auto-tool-choice --tool-call-parser hermes --tool-strict-level parameter \
  --host 0.0.0.0 --port 8000 --api-key "$CLAVE"
