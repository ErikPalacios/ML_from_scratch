Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de la rama «Agentes», «MCP: una tool escrita una vez», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 8 de `GUION.md`. El bucle, el contexto, las 8 tools, la política y la puerta ya vienen hechos (estaciones 1 a 4); lo que escribo es cómo esas mismas 8 tools las usan otros programas sin copiarlas, con Qwen3 4B en llama-server:

- `pipeline/servidor_mcp.py`: mis 8 tools detrás de un servidor MCP propio por Streamable HTTP en 127.0.0.1, con la lista escrita una vez y en orden estable, el cliente y el alcance sacados del token de acceso y el resultado con `isError`;
- `pipeline/cliente_mcp.py`: la conexión con su puente entre lo asíncrono y mi bucle, el juego de tools que el bucle usa por la misma puerta, el panel de solo lectura y el servidor de un tercero (la paquetería) por stdio, filtrado por mi tabla;
- y la medición: lo que agrega MCP por tool call, los tokens del modelo que pesa el bloque de tools, la caché del prompt, la paridad directo contra MCP con el 4B y el tercero tal cual contra filtrado.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas leen lo que mide `medir.py`: dime en qué paso las corremos y, cuando lleguemos, córrelas y compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es el enchufe estándar: cualquier aparato entra en cualquier contacto y nadie cablea cada lámpara a la pared; dónde se rompe: un enchufe no decide qué pasa por el cable, y un servidor MCP es código que corre con acceso a mis datos.
2. Escribe conmigo la parte del archivo de ese paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Lo que importa `mcp` se corre con `.venv/bin/python`; lo demás con `python3`. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/fondo.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/telefono.py borrar`, `.venv/bin/python medir.py`, `pipeline/conversar.py` y `claude mcp add`/`remove`. Esos no los corras tú sin decírmelo antes. La paridad de `medir.py` tarda ≈ 7 min con k = 3: corre lo largo en segundo plano y no mandes nada más al servidor del modelo mientras.
4. Corre `.venv/bin/python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

En el paso 6, si quiero conectar Claude Code a mi servidor, usa `--scope local`, dale el token del panel (no el del agente; vence en 60 min) y quítalo con `claude mcp remove` al terminar. Es opcional: ningún check depende de eso. Los servidores MCP se cargan al abrir la sesión: para probar una tool de mi servidor desde Claude Code, después de `claude mcp list` recuérdame abrir una sesión nueva de Claude Code en esta carpeta (esta no lo ve), con `mundo/fondo.py` arriba, y pedirle «usa get_order del servidor tienda con el pedido A-1041»; cuando la cierre, seguimos con el `remove`. Lo que conteste lo pego yo tal cual: la página no trae esa salida, así que no la des por hecha.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `.venv/bin/python verificar.py` completo;
- para los servidores (`python3 mundo/servidor.py parar` y `python3 mundo/fondo.py parar`);
- y cierra la ronda en `taller/progreso.json`.
