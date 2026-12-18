Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de la rama «Agentes», «El bucle, desde cero», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 8 de `GUION.md`. Construimos el agente de soporte del marketplace en pequeño y sin framework, con 2 tools de lectura servidas por Qwen3 4B en llama-server:

- el prompt de tools escrito a mano y el parser que lee la `<tool_call>` del texto;
- el cliente de la API con el campo `tools`;
- la validación antes de ejecutar;
- el bucle con sus `tool_call_id`;
- el tope de pasos con un «no terminé» honesto;
- y la medición de tres tamaños de modelo.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Casi todos los comandos que las comprueban necesitan algo de un paso posterior (el servidor del paso 1, el bucle de los pasos 5 y 6): no los corras todavía. Dime en qué paso los corremos, y ahí, cuando lleguemos, córrelos y compáralos con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es el pasante (el modelo), la papeleta (la tool call) y la archivista (mi programa).
2. Escribe conmigo el archivo del paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py` y `python3 medir.py`. Esos no los corras tú sin decírmelo antes.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Algunos pasos traen una «demostración»: un error a propósito (los argumentos tratados como objeto, un `json.loads` sin `try`, una tool inventada, un bucle sin tope). Córrela conmigo antes de escribir lo correcto, para que vea cómo truena.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- para el servidor (`python3 mundo/servidor.py parar`);
- y cierra la ronda en `taller/progreso.json`.
