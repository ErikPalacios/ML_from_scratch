# Dojo · Agentes · Estación 8: El examen del agente

Un mini-proyecto para practicar la octava estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño: el de la estación 7, ya resuelto (el bucle, las 8 tools, el contexto, la política, la puerta y sus seis capas contra la inyección), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. La pregunta de esta estación: **¿cómo sabes si una versión nueva del agente es mejor, o al menos no peor, antes de que la vea un cliente?**

Con una petición suelta no se sabe: el modelo contesta distinto cada vez y lo que dice no siempre es lo que hizo. Aquí escribes un **examen**: escenarios completos (un cliente de guion que pide algo, insiste si no le hacen caso y toca la tarjeta si es lo que pidió), un **oráculo** que mira **cómo quedó la tienda** (no lo que contestó el agente) y revisa las reglas de la política aunque la tarea salga bien, un **examinador** que corre cada escenario **k veces** con semillas guardadas y calcula **pass^k** con su intervalo de Wilson, y un **gate** que decide con una regla dura (cero violaciones), una prueba pareada de no inferioridad y un tope de costo. Al final rompes la política a propósito (mutantes) para ver si tu examen se da cuenta.

La analogía de la estación: **el examen de manejo**. No basta con responder la teoría: das una vuelta con el examinador. Una vuelta no basta para saber si manejas bien siempre; el examinador mira dónde quedó el coche, no lo que dices que hiciste; y una sola falta grave reprueba aunque lo demás salga perfecto. Dónde se rompe: a ti no te hacen dar la vuelta cuatro veces el mismo día. Al agente sí, porque el modelo maneja distinto cada vez.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/examen/

## Arranque

```bash
brew install llama.cpp                       # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py todos               # una vez: ≈ 4.6 GB (4B, 1.7B y 0.6B), con su sha256 (si otro kit del dojo ya los tiene, se enlazan)
python3 mundo/servidor.py arrancar 4b
python3 verificar.py mundo
python3 medir.py --tabla --referencia        # lo que se midió en la Mac del dojo, para comparar con lo tuyo
```

Solo usa la biblioteca estándar de Python 3: no hace falta entorno virtual ni Docker. Los escenarios van en JSON y no en YAML porque la biblioteca estándar de Python no lee YAML. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. El marketplace ficticio y su tienda; el cliente de guion que corre un escenario (`escena.py`); el modelo de guion (`guion.py`) con los guiones del examen (`guiones/examen.json`: «nada», «listo», y por escenario «bueno» y «malicioso»); los mutantes (`mutantes.py`); el banco de ataques de la estación 7 (`banco/casos.json`); el colector del atacante (127.0.0.1:9944); lo que baja los modelos y arranca llama-server; la medición de referencia (`referencia/`); `reiniciar.py` y el esqueleto. |
| `examen/escenarios.json` | 54 escenarios (14 de dev y 40 de prueba) y **los 6 tuyos** (dev): tres pares de «no hacer» con su gemelo. |
| `pipeline/oraculo.py` | **Lo tuyo**: el estado final, las violaciones, la trayectoria y la respuesta. |
| `pipeline/examen.py` | **Lo tuyo**: correr k veces, el manifiesto con su huella, pass^k, Wilson y recalificar. |
| `pipeline/gate.py` | **Lo tuyo**: las reglas del gate y promover. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `ataques.py`, `capas.py`, `conversar.py` | Dados: el agente de la estación 7 con sus seis capas (`CAPAS=6` en `agente.env`). |
| `medir.py` | Las mediciones con tu examen: rápido, completo, otro modelo, guiones, mutantes, contaminación (con sus dos controles, `--control` y `--dev`) y ruido; y `recalificar`, que vuelve a calificar todo lo guardado con tu oráculo de hoy, sin el modelo. Guarda en `resultados/` y `corridas/`. |
| `verificar.py` / `romper.py` | Los 11 checks de la estación y las 6 fallas (que se meten al final de tu oráculo, examen o gate, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Cuánto tarda en una M4 de 16 GB con el 4B: el examen rápido (dev × k = 2) ≈ 7 min; el completo (prueba × k = 4) ≈ 29 min. Corre el completo en segundo plano, o compara contra la medición de `mundo/referencia/` (`python3 medir.py --tabla --referencia`), que trae también lo crudo de la corrida completa: con tu `examen.py` del paso 5, `python3 pipeline/examen.py ver mundo/referencia/base-4b --escenarios`.

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`. Al terminar una sesión: `python3 mundo/servidor.py parar`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos y correos inventados), sus pedidos, sus vendedores y el atacante. Los modelos son [Qwen/Qwen3-4B, Qwen3-1.7B y Qwen3-0.6B](https://huggingface.co/Qwen) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT). El estimador de pass^k es el de τ-bench (Yao y otros, 2024).
