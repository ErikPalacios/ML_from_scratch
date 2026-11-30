# Dojo · IA Privada · Estación 4: Gateway de modelos

Un mini-proyecto para practicar la cuarta estación de IA Privada: poner **LiteLLM** (el gateway del despacho, versión 1.111.0) delante de **3 copias de Qwen3 32B** y un **modelo chico de respaldo**, con una **clave virtual por app** (nunca la maestra), una **cuota por abogada en tokens**, un **reparto entre copias medido** (al azar contra «la menos ocupada»), **reintentos, pausa y respaldo** dentro de la red, y un **registro sin el texto** de las preguntas. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/gateway/

## Dónde corre

Todo en tu Mac, sin GPU. El gateway es **LiteLLM de verdad**; los motores detrás son el **vLLM del dojo** de la estación 3, un simulador que habla la API de vLLM 0.34.0 y tarda lo que diría la cuenta de servilleta de una L40S (3 copias) y de una L4 (el chico). La base de LiteLLM es un Postgres en Docker.

## Arranque

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/preparar.py
python mundo/motores.py arrancar
python verificar.py mundo
```

Necesitas Python 3.10 a 3.15, Docker Desktop abierto (para Postgres) e internet solo para instalar. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | Los motores del despacho (`motores.py`: 3 copias de chat-grande, el chico y Postgres), lo que arranca y para tu gateway (`gateway.py`), una abogada de prueba (`preguntar.py`), el vLLM del dojo (`vllm_dojo.py`), las preguntas del despacho (`dataset.py`), `preparar.py`, `reiniciar.py` y el esqueleto. No se toca. |
| `gateway.env` | Las variables del gateway: la clave maestra, la base, la clave de los motores y el modo sin internet. La escribes tú. |
| `config.yaml` | El gateway: modelos, copias, reparto, reintentos, respaldo, timeouts y el registro sin texto. Lo escribes tú. |
| `cuota.env` | La cuota de cada abogada, en tokens. La escribes tú. |
| `pipeline/claves.py` | Las claves virtuales de cada app y el presupuesto por persona. Lo escribes tú; escribe `claves.local.json` y `webui.env`. |
| `pipeline/reparto.py` y `pipeline/respaldo.py` | La prueba del reparto en la hora pico y el simulacro de fallas. Los escribes tú. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (también borra la base del gateway).

## Créditos

Todo el contenido es ficticio: el despacho, los expedientes y los contratos. El gateway es [LiteLLM](https://github.com/BerriAI/litellm) (MIT, salvo la carpeta `enterprise/`). Los modelos que imita el vLLM del dojo son [Qwen/Qwen3-32B-AWQ](https://huggingface.co/Qwen/Qwen3-32B-AWQ) y [Qwen/Qwen3-8B-AWQ](https://huggingface.co/Qwen/Qwen3-8B-AWQ) (Apache-2.0); el simulador imita la API y las métricas de [vLLM](https://github.com/vllm-project/vllm) (Apache-2.0).
