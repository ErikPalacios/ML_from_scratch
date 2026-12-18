Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de la rama «Agentes», «Contexto y memoria», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 8 de `GUION.md`. El bucle y las 8 tools ya vienen hechos (estaciones 1 y 2); lo que escribo es cómo el agente de soporte del marketplace cuida su contexto en conversaciones largas, con Qwen3 4B en llama-server y una ventana de 8,192 tokens:

- `pipeline/contexto.py`: contar tokens como el servidor, el presupuesto antes de llamar, el recorte de resultados viejos, los hechos y la compactación, y un principio del prompt que no cambia;
- `pipeline/registro.py`: el registro de pasos en SQLite y `reanudar`, para que una caída no pague dos veces;
- `pipeline/memoria.py`: la nota entre conversaciones, sin texto del cliente;
- y la medición con tres modos (`nada`, `recorte`, `completo`).

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas leen lo que mide `medir.py` en los pasos 4, 5 y 8: dime en qué paso las corremos y, cuando lleguemos, córrelas y compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es el escritorio del pasante: solo caben tantas hojas; lo que no cabe se va al archivero con una ficha que dice dónde quedó, y lo que no se puede perder lo apunta la archivista en una hoja aparte.
2. Escribe conmigo la parte del archivo de ese paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda. El esqueleto trae versiones PROVISIONALES (`recortar`, `hechos_vacios`, `anotar`, `compactar` y `mensajes_iniciales`) para que el bucle corra desde el paso 0: cuando lleguemos a su paso, las reescribimos y me explicas qué hacía mal la provisional.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 medir.py` y `pipeline/conversar.py` con `--registro` o `--memoria`. Esos no los corras tú sin decírmelo antes. Las conversaciones largas tardan de 2 a 3 minutos cada una, y `medir.py largas` ≈ 50: corre lo largo en segundo plano y no mandes nada más al servidor mientras.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

El paso 0 corre una conversación larga sin nada, hasta que el servidor dice que no. Antes de escribir cada parte, vuelve a ver conmigo en qué turno y por qué se rompía, para que vea qué arregla.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- para el servidor (`python3 mundo/servidor.py parar`);
- y cierra la ronda en `taller/progreso.json`.
