Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de la rama «Agentes», «La caja: correr lo que no escribiste», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 7 de `GUION.md`. El bucle, el contexto, las 8 tools, la política, la puerta, mi servidor MCP y mi cliente ya vienen hechos (estaciones 1 a 5); lo que escribo es la caja donde corre el servidor MCP de un tercero (Paquetería Águila), con Qwen3 4B en llama-server y Docker Desktop:

- `revisada.env`: la referencia con huella (digest) de la versión de la paquetería que revisé;
- `pipeline/caja.py`: la imagen fijada por su huella, las banderas de `docker run` como código (sin red, disco de solo lectura, sin capabilities, usuario normal, topes de procesos y de memoria, solo el token), la conexión por stdio con un tope para arrancar y uno por tool call, y el cierre que no deja contenedores vivos;
- la prueba de la pared (9 intentos desde adentro) y la medición: qué intentó salir con y sin caja, arranque en frío contra caja viva, memoria y si el 4B sigue rastreando bien.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas leen lo que mide `medir.py`: dime en qué paso las corremos y, cuando lleguemos, córrelas y compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es la sala de visitas: el técnico externo trabaja ahí sin llaves, sin teléfono y sin poder llevarse nada, y solo entra y sale lo que pasa por la ventanilla; dónde se rompe: si le dejo el teléfono (la red) o la llave de la bodega (el socket de Docker), la sala ya no encierra nada, y lo que me dice por la ventanilla sigue siendo palabra de un extraño.
2. Escribe conmigo la parte de `pipeline/caja.py` de ese paso, función por función, con el porqué de cada bandera. No me pegues el archivo entero de golpe. El contrato de arriba del archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Lo que importa `mcp` se corre con `.venv/bin/python`; lo demás con `python3`. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/registro.py arrancar|publicar|limpiar|parar`, `python3 mundo/modelos.py`, `python3 mundo/telefono.py borrar`, `.venv/bin/python medir.py` y `pipeline/conversar.py`. Esos no los corras tú sin decírmelo antes. `medir.py utilidad --k 10` tarda ≈ 2 min: córrelo en segundo plano y no mandes nada más al servidor del modelo mientras.
4. Corre `.venv/bin/python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Docker es mío, no del kit: toca solo los contenedores con la marca (label) `dojo=agentes-sandbox-caja` o `dojo=agentes-sandbox-registro` y las imágenes `127.0.0.1:9945/paqueteria-aguila`. Nunca `docker system prune` ni nada global, y nunca montes en una caja otra carpeta que `mundo/tu_carpeta/`.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `.venv/bin/python verificar.py` completo;
- para todo: `python3 mundo/servidor.py parar`, `python3 mundo/registro.py limpiar` y `python3 mundo/registro.py parar`, y muéstrame que `docker ps -a --filter label=dojo=agentes-sandbox-caja` quedó vacío;
- y cierra la ronda en `taller/progreso.json`.
