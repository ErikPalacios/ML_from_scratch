Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de IA Privada, «Observabilidad y fallas», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, la vigilancia del servidor del despacho: el gateway publicando sus métricas sin etiquetas de persona, qué lee Prometheus y cada cuánto, las alertas del despacho con sus pruebas de promtool, a quién le llega cada aviso, la pregunta de prueba del SLA, un simulacro que tira piezas de verdad y mide cuánto tarda el aviso, y qué modelo cabe en una GPU NVIDIA. Prometheus, Alertmanager, blackbox, promtool, LiteLLM y llama-server son de verdad; las 3 réplicas de chat-grande son el vLLM del dojo (simulado: publica las métricas de vLLM con sus nombres reales, pero sus tiempos son la cuenta de servilleta).

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el despacho y en el dojo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, línea por línea o regla por regla, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian algo (`python mundo/recargar.py`, `python mundo/gateway.py arrancar`, `python pipeline/simulacro.py`, `docker compose stop|start`) no los corras tú sin decírmelo antes. Cada vez que leas un número, dime si viene del vLLM del dojo, de llama-server o de Prometheus.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Las llaves.** Las de `observabilidad/secretos/` y la maestra no se escriben en ningún YAML, en el chat ni en un comando para pegar: Prometheus y blackbox las leen de su archivo. Al mostrarme una, solo sus primeros caracteres.

**El paso 7 (la GPU).** Lo hacemos en la Mac con las muestras de `mundo/nvidia/`. Si tengo una GPU NVIDIA o quiero rentar una, sigue las rutas de `GUION.md`; nunca abras una cuenta ni lances un pod por mí, y en mi GPU no instales nada sin que te lo pida.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, para el despacho (`python mundo/despacho.py parar`) y cierra la ronda en `taller/progreso.json`.
