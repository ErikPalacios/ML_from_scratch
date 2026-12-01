# Dojo · IA Privada · Estación 8: Entrega sin internet

Un mini-proyecto para practicar la octava estación de IA Privada: entregarle al despacho su IA completa en un **paquete** que se lleva en un USB a un servidor **sin internet**. Escribes la pila (`compose.yaml`: el motor, LiteLLM con su base, tu RAG de la estación 5, Prometheus y Alertmanager), la fábrica que baja cada imagen por su **digest** con skopeo, enlaza los pesos con su **sha256**, arma el **manifiesto** y lo **firma** con OpenSSL (Ed25519), el instalador que revisa todo antes de arrancar y regresa solo si la versión nueva falla, la prueba de que nada sale, y la variante para una GPU NVIDIA. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/entrega/

## Dónde corre

- **En tu Mac (pasos 0 a 6 y las rondas de romper):** la fábrica es tu Mac (con internet); el servidor del despacho es un Docker 29 de verdad dentro de Docker (`docker:29-dind`) en una red interna sin salida, al que tu Mac le habla por un puente. Adentro corre todo de verdad: llama.cpp con Qwen3 0.6B (en CPU), LiteLLM 1.111.0, Postgres 17, tu RAG, Prometheus y Alertmanager.
- **En una GPU NVIDIA (paso 6, opcional):** la tuya (Linux, o Windows con WSL2) o una rentada. Ahí se empaca la variante con vLLM 0.34.0 (≈ 10 GB de imagen) y se instala sin internet.

## Arranque

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py            # Qwen3 0.6B, e5, el reranker y el tokenizer (1.4 GB); con DOJO_MODELOS=… los enlaza de otra estación
python mundo/servidor.py arrancar  # el servidor del despacho, sin internet
python mundo/llaves.py crear       # la llave de firma del integrador (y su pública, en el servidor)
python verificar.py mundo
```

Necesitas Docker Desktop abierto, OpenSSL 3 o más nuevo (`brew install openssl@3`; el `openssl` de macOS es LibreSSL), ≈ 12 GB libres de disco y libres los puertos 23750, 24000, 29090, 29093 y 29932. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas. Al terminar: `python mundo/servidor.py parar` (o `borrar`, para liberar el disco).

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El servidor sin internet y su puente, las llaves, el USB, la zona, los secretos, las novedades de cada versión, los catálogos y el esqueleto. No se toca. |
| `rag/` | Tu RAG de la estación 5, con su Dockerfile. |
| `pila/` | La pila del despacho: `compose.yaml` lo escribes tú; lo demás viene dado. |
| `pipeline/` | `empacar.py`, `instalar.py`, `sin_salida.py`, `simulacro.py` y `variante_gpu.py`: los escribes tú. `elegir.py` viene dado (estación 7). |
| `fabrica/`, `servidor/` | Lo que produce tu código: paquetes y llaves; versiones instaladas, secretos y el estado del servidor. |
| `verificar.py` / `romper.py` | Los 9 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el despacho, los expedientes y las abogadas. El modelo es [ggml-org/Qwen3-0.6B-GGUF](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF) (Apache-2.0) en [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); el retrieval, [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT) y [mmarco-mMiniLMv2](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0). [LiteLLM](https://github.com/BerriAI/litellm) es MIT; [Prometheus](https://github.com/prometheus/prometheus), [Alertmanager](https://github.com/prometheus/alertmanager), [skopeo](https://github.com/containers/skopeo) y [vLLM](https://github.com/vllm-project/vllm) son Apache-2.0; [OpenSSL](https://www.openssl.org) es Apache-2.0.
