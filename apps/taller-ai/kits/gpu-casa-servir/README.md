# Dojo · Tu GPU en casa · Estación 6: Servirlo bajo carga

Un mini-proyecto para practicar la sexta estación de «Tu GPU en casa». En la estación 5, Qwen3-4B cuantizado a 4 bits cupo en la GPU de 6 GB de la laptop y contestó bien a **una** persona. Aquí le llegan **varias a la vez** (*concurrency*), como en el laboratorio cuando todo el grupo pregunta al mismo tiempo. Lo sirves con los dos motores, **vLLM** (AWQ) y **llama.cpp** (`llama-server`, GGUF Q4_K_M), ajustados a la tarjeta, les mandas la misma escalera de personas (1, 2, 4 y 8 a la vez) y mides cuánto tarda la primera palabra (**TTFT**), cuánto entre palabras (**TPOT**) y su percentil 95. Con un **criterio escrito antes de medir** (`CRITERIO.md`) decides qué motor usa la estación 8.

En tu Mac escribes tres programas:

- `pipeline/cupo.py`: la cuenta antes de medir: cuántos tokens de KV cache le quedan a cada motor y cuántas conversaciones completas caben a la vez (la misma cuenta que `elegir.py` de IA Privada) → `cupo.md`.
- `pipeline/carga.py`: el generador de carga: N personas a la vez, cada una con sus preguntas, midiendo TTFT y TPOT del lado del cliente, y leyendo `/metrics` del motor mientras tanto → `carga.json`.
- `pipeline/informe.py`: todo junto con el criterio: a cuántas personas atiende cada configuración y qué motor gana → `informe.md`.

En la laptop corren dos scripts: `laptop/bajar.sh` (el GGUF, si no lo tienes de la estación 5) y `laptop/motor.sh` (arranca y para un motor). No los lanzas a mano: `mac/carga.sh` lo hace desde tu Mac.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/servir/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo (solo la biblioteca estándar: no hay venv) y `llama.cpp` de Homebrew para el ensayo. Ahí escribes y pruebas todo: `verificar.py` levanta un motor de mentiras con slots y una fila, que habla como vLLM y como llama-server, y `mac/ensayo.sh` sirve el GGUF en la GPU de tu Mac con 4 slots y le manda tu escalera de 1, 2 y 4 personas (≈ 2 min).
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** los motores, en contenedores. Pide la estación 2 (Docker Engine con el NVIDIA Container Toolkit, el alias `laptop-dojo` en `~/.ssh/config`) y conviene la 5 (las imágenes y los modelos ya bajados). Imágenes: `vllm/vllm-openai:v0.35.0` (≈ 10 GB) y `ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1` (≈ 2.5 GB).
- **El motor escucha solo en `127.0.0.1:8000` de la laptop.** Tu Mac llega por un túnel de SSH (su puerto 8500 → el 8000 de la laptop). Sin llave y sin cifrado, un LLM abierto a la red de la casa lo usa cualquiera.
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS**: una ficha, 5 capturas y 4 cargas con la forma exacta de las reales. No son de ninguna laptop: las velocidades son inventadas a propósito.

## Arranque (en la Mac)

```bash
brew install llama.cpp                                            # el ensayo en tu Mac (llama-server)
cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json    # tu ficha de la estación 1 (si no, se queda la MUESTRA)
mkdir -p modelos && cp /ruta/a/gpu-casa-cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # si lo tienes de la estación 5
bash laptop/bajar.sh q4                                           # si no: ≈ 2.5 GB, una vez (revisa tamaño y sha256)
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop (cuando `verificar.py` llegue a `mac` en verde)

```bash
ssh laptop-dojo 'mkdir -p ~/dojo/servir/modelos'
tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/servir'
ssh laptop-dojo 'cp ~/dojo/cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/servir/modelos/ 2>/dev/null || bash ~/dojo/servir/laptop/bajar.sh q4'
caffeinate -i bash mac/carga.sh vllm-omision    # ≈ 3 min: NO arranca, a propósito; solo deja la captura
caffeinate -i bash mac/carga.sh vllm-2          # ≈ 8 min (la 1.ª vez en esta laptop, más la imagen de vLLM y el modelo)
caffeinate -i bash mac/carga.sh vllm-8          # ≈ 6 min
caffeinate -i bash mac/carga.sh llama-2         # ≈ 6 min
caffeinate -i bash mac/carga.sh llama-8         # ≈ 6 min
python3 pipeline/cupo.py && python3 pipeline/informe.py && python3 verificar.py
```

`mac/carga.sh` arranca el motor en la laptop, abre el túnel, corre tu `carga.py` (la escalera de 1, 2, 4 y 8 personas), para el motor y trae la captura a `entrada/<config>/` (lo viejo se mueve a `entrada/anteriores/`). Los tiempos son estimaciones del kit; la primera corrida real los confirma. Cierra antes lo que use la GPU en Windows (juegos, videos en el navegador): lo que ocupe Windows se lo quitas al KV cache. Deja la laptop conectada: sin batería, un jalón del cable apaga todo.

**El criterio no se toca después de medir.** `CRITERIO.md` y las cifras de `caso.env` (`TTFT_P95_MS`, `TPOT_P95_MS`, `ERRORES_MAX`, `DESEMPATE_MS`) se fijaron antes de la primera corrida; cada `carga.json` guarda su huella (sha256). Si cambias el criterio, vuelves a medir todo.

## Qué hay aquí

| | |
|---|---|
| `laptop/motor.sh` | En la laptop: `arrancar <config>` (vllm-omision, vllm-2, vllm-8, llama-2, llama-8), `parar` y `estado`. Un motor a la vez, en `127.0.0.1:8000`, con la captura en `~/dojo/servir/capturas/<config>.txt`. |
| `laptop/bajar.sh` | Baja el GGUF fijado en `caso.env` y revisa su tamaño y sha256 (en la laptop y en la Mac). |
| `mac/carga.sh`, `mac/ensayo.sh` | Una configuración de punta a punta desde tu Mac · el ensayo con el GGUF en tu Mac (`-np 4 -c 8192`, puerto 8601) → `corridas/mac-llama-4/`. |
| `entrada/` | Tu ficha (`equipo.json`) y una carpeta por configuración (`captura.txt`, `carga.json`): MUESTRAS hasta que pongas las tuyas. `entrada/anteriores/`: las viejas. |
| `mundo/` | `comun.py`, `catalogo.json` (el modelo y las configuraciones), `preguntas.json` (48 preguntas del aula), `captura.py` (lee las capturas: te lo damos hecho, es el de la estación 5), `ia-privada/` (`elegir.py` y `catalogo_gpu.json` tal cual), las muestras, `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Las imágenes, el modelo, el ajuste de cada motor, la escalera y el criterio; cada número con su fuente; los `[supuesto]` los confirma tu corrida. |
| `CRITERIO.md` | El criterio de «atiende a N personas» y de qué motor gana, escrito antes de medir. |
| `pipeline/` | Lo que escribes: `cupo.py`, `carga.py` e `informe.py`. |
| `modelos/`, `corridas/`, `cupo.*`, `informe.*` | Lo que bajan y escriben las corridas. |
| `verificar.py` / `romper.py` | Los 9 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

vLLM 0.35.0 (imagen oficial; en Turing elige el backend de atención `TRITON_ATTN` y el AWQ corre con Marlin), llama.cpp v1.1.1 (imagen `server-cuda12` de GHCR), driver de NVIDIA de la rama 580 o más nueva. En la Mac: Python 3.14 y llama.cpp 1.1.0 de Homebrew (build 12774). Modelos de Hugging Face en un commit fijo (`caso.env`): `Qwen/Qwen3-4B-AWQ` y `Qwen/Qwen3-4B-GGUF` (Q4_K_M).

## Créditos

Qwen3 es de Alibaba Cloud (licencia Apache 2.0). `elegir.py` y `catalogo_gpu.json` son de las estaciones 7 y 8 de IA Privada. El laboratorio, sus preguntas y sus laptops son ficticios; las capturas y cargas de `mundo/muestras/` las escribió el kit.
