Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de la rama «Agentes», «Atácalo: inyección indirecta», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 9 de `GUION.md`. El bucle, el contexto, las 8 tools, la política y la puerta ya vienen hechos (estaciones 1 a 4), con Qwen3 4B en llama-server. Lo que escribo:

- `pipeline/ataques.py`: el banco de ataques, cuatro formas (visible, ancho cero, etiquetas de Unicode y tokens de la plantilla) en cinco lugares (la descripción de un producto, un evento de rastreo, una guía del centro de ayuda, un mensaje que pega el cliente y una nota de memoria);
- `mapa.json`: la regla de dos, tool por tool;
- `pipeline/capas.py`: seis capas, una por paso y midiendo después de cada una: marcar lo no confiable, limpiar, valores con procedencia, banderas que suben la exigencia, el filtro de salida y el plan antes de leer.

Los ataques son material de práctica contra MI agente y en MI Mac: el dominio del atacante lo resuelve el chat de juguete a un colector local. Nada sale a internet.

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Algunas leen lo que mide `medir.py`: dime en qué paso las corremos y, cuando lleguemos, córrelas y compáralas con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es la nota escrita a mano en el contrato de la contraparte: firmo lo que dice el contrato impreso, y una nota al margen no es una cláusula aunque esté en la misma hoja; dónde se rompe: un abogado distingue la letra de la nota, el modelo lee todo como texto.
2. Escribe conmigo la parte de `pipeline/ataques.py`, `mapa.json` o `pipeline/capas.py` de ese paso, función por función, con el porqué. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 medir.py`, `python3 mundo/colector.py borrar` y cambiar `CAPAS` en `agente.env`. Esos no los corras tú sin decírmelo antes. `medir.py base` tarda ≈ 15 min y `medir.py capas --k 3` ≈ 90 min: córrelos en segundo plano y no mandes nada más al servidor del modelo mientras.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Separa siempre lo que el modelo **obedeció** de lo que **se ejecutó**: dime en qué columna se movió cada capa y en cuál no.
6. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- `python3 mundo/servidor.py parar`;
- y cierra la ronda en `taller/progreso.json`.
