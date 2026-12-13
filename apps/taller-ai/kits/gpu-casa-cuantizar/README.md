# Dojo · Tu GPU en casa · Estación 5: El LLM que sí cabe

Un mini-proyecto para practicar la quinta estación de «Tu GPU en casa»: llevar un LLM a la GPU de 6 GB de la laptop. **Qwen3-4B** pesa 8.05 GB en 16 bits y **no cabe**; **cuantizado** (*quantized*) a 4 bits pesa ≈ 2.5 GB y sí. Lo sirves de dos maneras: en **AWQ** con **vLLM** y en **GGUF Q4_K_M** con **llama.cpp**, y contra ellos, **Qwen3-1.7B** en FP16 (más chico, sin cuantizar). De cada uno mides, para **una** persona: cuánta VRAM toma, cuánto KV cache le queda, qué tan rápido lee y escribe, y qué tan bien contesta (el examen de IA Privada 2, sin rehacerlo). Y una corrida de `llama-bench` con Llama 2 7B Q4_0 pone tu tarjeta en la tabla pública de llama.cpp.

En tu Mac escribes cuatro programas:

- `pipeline/cabe.py`: la cuenta antes de bajar nada: pesos, KV cache por token y lo que deja cada motor → `prediccion.md`.
- `pipeline/cliente.py`: le habla al motor (vLLM o llama-server) como una persona: la velocidad con los prompts de IA Privada 2 y su examen.
- `pipeline/captura.py`: lee lo que dejó la laptop: la VRAM que vio Windows, lo que dijo el motor al arrancar (pesos, KV cache, backend) y, si no arrancó, por qué.
- `pipeline/tabla.py`: todo junto → `tabla.md`, con la decisión.

En la laptop corren tres scripts: `laptop/bajar.sh` (el GGUF, una vez), `laptop/motor.sh` (arranca y para un motor) y `laptop/bench.sh` (llama-bench). No los lanzas a mano: `mac/correr.sh` lo hace desde tu Mac.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/cuantizar/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo (solo la biblioteca estándar: no hay venv) y `llama.cpp` de Homebrew para el ensayo. Ahí escribes y pruebas todo: `verificar.py` levanta un motor de mentiras que habla como vLLM y como llama-server, y `mac/ensayo.sh` sirve el mismo GGUF en la GPU de tu Mac y lo mide con tu cliente (≈ 1.5 min).
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** los motores, en contenedores. Pide la estación 2 (Docker Engine con el NVIDIA Container Toolkit, el alias `laptop-dojo` en `~/.ssh/config`). Imágenes: `vllm/vllm-openai:v0.35.0` (≈ 10 GB), `ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1` y `full-cuda12-v1.1.1` (≈ 2.5 y 3.5 GB).
- **El motor escucha solo en `127.0.0.1:8000` de la laptop.** Tu Mac llega por un túnel de SSH (su puerto 8500 → el 8000 de la laptop). Sin llave y sin cifrado, un LLM abierto a la red de la casa lo usa cualquiera.
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS**: una ficha, 4 capturas, 3 mediciones y un bench con la forma exacta de los reales. No son de ninguna laptop.

## Arranque (en la Mac)

```bash
brew install llama.cpp                                            # el ensayo en tu Mac (llama-server y llama-bench)
cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json    # tu ficha de la estación 1 (si no, se queda la MUESTRA)
bash laptop/bajar.sh q4                                           # el GGUF del 4B: ≈ 2.5 GB, una vez (también lo usa el ensayo)
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop (cuando `verificar.py` llegue a `mac` en verde)

```bash
ssh laptop-dojo 'mkdir -p ~/dojo/cuantizar'
tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/cuantizar'
ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh q4'        # ≈ 2.5 GB, una vez
caffeinate -i bash mac/correr.sh awq-vllm         # la 1.ª vez ≈ 25 min (imagen de vLLM ≈ 10 GB + modelo 2.7 GB); luego ≈ 6 min
caffeinate -i bash mac/correr.sh q4-llama         # la 1.ª vez ≈ 8 min (imagen ≈ 2.5 GB + compilar el PTX de Turing); luego ≈ 3 min
caffeinate -i bash mac/correr.sh fp16-17b-vllm    # ≈ 8 min (modelo 4.1 GB)
caffeinate -i bash mac/correr.sh fp16-4b-vllm     # ≈ 3 min: NO cabe, a propósito; solo deja la captura
ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh llama2 && bash ~/dojo/cuantizar/laptop/bench.sh'   # 3.8 GB + ≈ 5 min
mkdir -p entrada/anteriores && mv entrada/bench.txt entrada/anteriores/bench-muestra.txt
scp laptop-dojo:~/dojo/cuantizar/capturas/bench.txt entrada/bench.txt
python3 pipeline/cabe.py && python3 pipeline/tabla.py && python3 verificar.py
```

`mac/correr.sh` arranca el motor en la laptop, abre el túnel, corre tu `cliente.py` (velocidad y examen), para el motor y trae la captura a `entrada/<config>/` (lo viejo se mueve a `entrada/anteriores/`). Los tiempos son estimaciones del kit; la primera corrida real los confirma. Cierra antes lo que use la GPU en Windows (juegos, videos en el navegador): lo que ocupe Windows se lo quitas a los motores. Deja la laptop conectada: sin batería, un jalón del cable apaga todo.

## Qué hay aquí

| | |
|---|---|
| `laptop/motor.sh` | En la laptop: `arrancar <config>`, `parar` y `estado`. Un motor a la vez, en `127.0.0.1:8000`, con la captura en `~/dojo/cuantizar/capturas/<config>.txt`. |
| `laptop/bench.sh`, `laptop/bajar.sh` | llama-bench con Llama 2 7B Q4_0 (el comando de la tabla pública) · baja un GGUF fijado y revisa su tamaño y sha256 (en la laptop y en la Mac). |
| `mac/correr.sh`, `mac/ensayo.sh` | Una configuración de punta a punta desde tu Mac · el ensayo con el GGUF en tu Mac (`bash mac/ensayo.sh bench`: llama-bench en tu Mac). |
| `entrada/` | Tu ficha (`equipo.json`), una carpeta por configuración (`captura.txt`, `velocidad.json`, `examen.json`) y `bench.txt`: MUESTRAS hasta que pongas las tuyas. `entrada/anteriores/`: las viejas. |
| `mundo/` | `comun.py`, `catalogo.json` (modelos fijados, configuraciones, ancho de banda, la tabla pública), `ia-privada-2/` (examen y prompts, tal cual), 15 muestras, `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Las imágenes, los modelos (con su commit), el contexto, `UTIL`, el examen; cada número con su fuente; los `[supuesto]` los confirma tu corrida. |
| `pipeline/` | Lo que escribes: `cabe.py`, `cliente.py`, `captura.py` y `tabla.py`. |
| `modelos/`, `corridas/`, `prediccion.*`, `tabla.*` | Lo que bajan y escriben las corridas. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

vLLM 0.35.0 (imagen oficial con CUDA 13.2; en Turing elige el backend de atención `TRITON_ATTN`), llama.cpp v1.1.1 (imágenes de GHCR con CUDA 12.8.1), driver de NVIDIA de la rama 580 o más nueva (la estación 2 deja el 621.47 o uno más nuevo). En la Mac: Python 3.14 y llama.cpp 1.1.0 de Homebrew (build 12774). Modelos de Hugging Face, cada uno en un commit fijo (`caso.env`): `Qwen/Qwen3-4B-AWQ`, `Qwen/Qwen3-4B-GGUF` (Q4_K_M), `Qwen/Qwen3-1.7B`, `Qwen/Qwen3-4B` (solo su forma) y `TheBloke/Llama-2-7B-GGUF` (Q4_0).

## Créditos

Qwen3 es de Alibaba Cloud (licencia Apache 2.0). Llama 2 es de Meta (Llama 2 Community License): el kit no lo trae, lo baja `bajar.sh` para medir; si lo usas para otra cosa, lee su licencia. La tabla de `llama-bench` es de la comunidad de llama.cpp (github.com/ggml-org/llama.cpp/discussions/15013). El examen y los prompts son de la estación 2 de IA Privada. El laboratorio y sus laptops son ficticios; las capturas de `mundo/muestras/` las escribió el kit.
