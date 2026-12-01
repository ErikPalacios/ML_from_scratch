# Dojo · IA Privada · Estación 7: Observabilidad y fallas

Un mini-proyecto para practicar la séptima estación de IA Privada: vigilar el servidor del despacho con **Prometheus**, **Alertmanager** y **blackbox_exporter** de verdad. Escribes qué se lee y cada cuánto, las alertas del despacho (réplica caída, fila, memoria, TTFT, la pregunta de prueba del SLA y el «sigo vivo»), sus pruebas con promtool, a quién le llega cada aviso, la pregunta de prueba, el gateway publicando métricas sin etiquetas de persona, un simulacro que tira piezas de verdad y mide cuánto tarda el aviso, y qué modelo cabe en una GPU NVIDIA cualquiera. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/observabilidad/

## Dónde corre

- **En tu Mac (pasos 0 a 6, el 7 con muestras, y las rondas de romper):** Prometheus, Alertmanager, blackbox y Postgres en Docker (la máquina de gestión); LiteLLM 1.111.0; chat-chico en llama-server con sus métricas reales; y las 3 réplicas de chat-grande con **el vLLM del dojo**, un simulador que publica las métricas de vLLM con sus nombres reales (sus tiempos son la cuenta de servilleta de una L40S: no mide nada).
- **En una GPU NVIDIA (paso 7, opcional):** la tuya (Linux, o Windows con WSL2) o una rentada (RunPod, como la estación 3). Ahí se ve lo que solo pasa en una GPU de verdad: el KV cache lleno, las preemptions y un OOM.

## Arranque

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py          # chat-chico, Qwen3 0.6B (805 MB); con DOJO_MODELOS=… lo enlaza de otra estación
python mundo/preparar.py         # el cliente de la base de LiteLLM (una vez)
python mundo/despacho.py arrancar
python verificar.py mundo
```

Necesitas Docker Desktop abierto, llama-server 1.1.0 o más nuevo (`brew install llama.cpp`) y libres los puertos 4000, 5436, 8104, 8201–8203 y 9972–9976. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas. Al terminar: `python mundo/despacho.py parar`.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El despacho en miniatura (motores, gateway, buzón, servicio de preguntas, tráfico), la máquina de gestión, recargar y promtool, la GPU (túnel o rentada), los catálogos y el esqueleto. No se toca. |
| `gateway.yaml` | El gateway; le agregas sus métricas. |
| `observabilidad/` | `prometheus.yml`, `reglas.yml`, `pruebas.yml`, `alertmanager.yml` y `blackbox.yml`. Los escribes tú. Las llaves de `secretos/` las pone el mundo. |
| `pipeline/simulacro.py`, `pipeline/elegir.py`, `gpu.env` | El simulacro, el modelo para tu GPU y dónde está. Los escribes tú. |
| `verificar.py` / `romper.py` | Los 13 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el despacho, los expedientes y las abogadas. chat-chico es [ggml-org/Qwen3-0.6B-GGUF](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF) (Apache-2.0) en [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT). [Prometheus](https://github.com/prometheus/prometheus), [Alertmanager](https://github.com/prometheus/alertmanager) y [blackbox_exporter](https://github.com/prometheus/blackbox_exporter) son Apache-2.0; [LiteLLM](https://github.com/BerriAI/litellm), MIT. El vLLM del dojo es un simulador escrito para este kit, que imita la API y los nombres de métricas de [vLLM](https://github.com/vllm-project/vllm) (Apache-2.0).
