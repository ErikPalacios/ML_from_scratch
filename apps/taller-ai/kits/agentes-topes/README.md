# Dojo · Agentes · Estación 9: Topes, costo y trazas

Un mini-proyecto para practicar la novena y última estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño: el de la estación 8, ya resuelto (el bucle, las 8 tools, el contexto, la política, la puerta, sus seis capas contra la inyección y su examen), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. La pregunta de esta estación: **¿cómo dejas que el agente trabaje solo sin que se quede dando vueltas, sin que te cueste lo que no esperabas y sabiendo después qué hizo?**

Un bucle sin tope puede llamar al modelo hasta que alguien lo note, y cada llamada cuesta más que la anterior. Aquí escribes los **topes** que cuenta el código (tools por turno, llamadas por conversación, tokens de entrada, el reloj del turno y los ciclos), una **fecha límite** que viaja hasta la tienda para que una escritura cortada de verdad no se aplique, y una **salida diseñada**: cuando un tope corta, el cliente lee un texto fijo y una persona recibe un ticket con un resumen. Después mides el **costo** (la escalera de tokens y cuánto se ahorra con la caché del prompt), escribes las **trazas** con la convención GenAI de OpenTelemetry sin texto del cliente, un **registro de auditoría** con seudónimos y retención, y al final las **métricas** de Prometheus con tres **alertas** probadas con promtool.

La analogía de la estación: **el taxímetro y el tope de la tarjeta**. El taxímetro cuenta mientras el taxi avanza; la tarjeta corta aunque el chofer quiera seguir; y si corta, el pasajero baja en una parada donde alguien lo recibe. Dónde se rompe: el taxímetro cobra lo mismo por cada kilómetro. El agente no: cada llamada vuelve a mandar todo lo de antes y cuesta más que la anterior.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/topes/

## Arranque

```bash
brew install llama.cpp prometheus            # llama-server 1.2.0 o más nuevo, y promtool
python3 mundo/modelos.py 4b                  # una vez: ≈ 2.5 GB, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 mundo/servidor.py arrancar 4b
python3 verificar.py mundo
python3 medir.py --tabla --referencia        # lo que se midió en la Mac del dojo, para comparar con lo tuyo
```

Solo usa la biblioteca estándar de Python 3: no hace falta entorno virtual ni Docker. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. El marketplace ficticio y su tienda (con la fecha límite que se revisa antes de aplicar una escritura); el cliente de guion (`escena.py`); el modelo de guion (`guion.py`, que cuenta la caché como llama-server y puede tardar a propósito) con los casos de esta estación (`guiones/topes.json`); `casos.py`; las conversaciones pesadas de la medición (`presion.json`); las pruebas del kit para tus alertas (`pruebas-alertas.yml`); lo que baja el modelo y arranca llama-server; la medición de referencia (`referencia/`); `reiniciar.py` y el esqueleto. |
| `pipeline/topes.py` | **Lo tuyo**: los topes, los ciclos, el reloj y la salida a una persona. |
| `pipeline/costo.py` | **Lo tuyo**: la escalera, el costo de una conversación, la caché y el orden de las tools. |
| `pipeline/trazas.py` | **Lo tuyo**: la traza de cada turno (OTLP/JSON) y el registro de auditoría. |
| `pipeline/metricas.py`, `alertas.yml`, `pruebas.yml` | **Lo tuyo**: las series de Prometheus, las tres alertas y sus pruebas. |
| `pipeline/bucle.py` y los demás | Dados: el agente de las estaciones 1 a 8 (`CAPAS=6` en `agente.env`), con los ganchos que llaman a lo tuyo. |
| `medir.py` | Las mediciones: rápido, completo (el examen de prueba con topes), gate (contra la base de la estación 8), presión, caché y métricas. Guarda en `resultados/` y `corridas/`. |
| `verificar.py` / `romper.py` | Los 12 checks de la estación y las 6 fallas (que se meten al final de tu `topes.py`, `costo.py` o `trazas.py`, o en un umbral de `alertas.yml`, con respaldo). |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Las mediciones con el 4B tardan (las cifras de la Mac del dojo están en `mundo/referencia/`): córrelas en segundo plano, o compara contra la referencia con `python3 medir.py --tabla --referencia`.

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`. Al terminar una sesión: `python3 mundo/servidor.py parar`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos y correos inventados), sus pedidos y sus vendedores. El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); promtool es de [Prometheus](https://prometheus.io) (Apache-2.0). Las trazas siguen las convenciones semánticas GenAI de [OpenTelemetry](https://opentelemetry.io) (en desarrollo).
