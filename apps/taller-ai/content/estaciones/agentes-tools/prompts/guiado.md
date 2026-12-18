Estoy en el Dojo de entrenamiento ML engineer's, en la estación 2 de la rama «Agentes», «Tools bien diseñadas», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a seguir juntos los pasos 0 a 8 de `GUION.md`. El bucle ya viene hecho (el de la estación 1); lo que escribo es `pipeline/tools.py`, las 8 tools del agente de soporte del marketplace, servidas con Qwen3 4B en llama-server:

- los esquemas estrictos, sin `customer_id`, y la clase de efecto de cada tool;
- las descripciones de cuándo sí y cuándo no;
- los resultados cortos y `ejecutar`, la puerta por donde pasa cada llamada;
- el timeout y el reintento solo en las que leen;
- la llave de idempotencia;
- los errores que el modelo puede leer;
- y la medición contra la versión apurada (`mundo/tools_v0.py`).

`GUION.md` trae los «Precálculos»: las cuentas de servilleta de la estación, en el caso y en el dojo. Para cada una, pídeme que haga la cuenta yo primero y corrígeme. Sus comandos leen lo que mide `medir.py tokens` en el paso 3: no los corras antes. Dime en qué paso los corremos y, cuando lleguemos, córrelos y compáralos con mi cuenta.

En cada paso:
1. Dime el objetivo en una línea. Explícame desde cero los conceptos que usa, con una analogía y con el término en inglés. La analogía de la estación es un formulario: uno bien hecho contra uno que deja escribir lo que sea. El modelo sigue siendo el pasante que llena papeletas y mi código la archivista que las revisa.
2. Escribe conmigo la parte del archivo de ese paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de `pipeline/tools.py` manda. El esqueleto trae cuatro funciones PROVISIONALES (`al_backend`, `llave`, `traducir` y `que_hacer`) para que `ejecutar` corra desde el paso 3: cuando lleguemos a su paso, las reescribimos y me explicas qué hacía mal la provisional.
3. Dime qué comando correr y espera a que te pegue la salida. Hay comandos que cambian algo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py` y `python3 medir.py`. Esos no los corras tú sin decírmelo antes.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

El paso 0 corre la versión 0 con el 4B. Antes de escribir cada parte, vuelve a ver conmigo lo que la versión 0 hacía mal en esa parte, para que vea por qué existe.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final:
- corre `python3 verificar.py` completo;
- para el servidor (`python3 mundo/servidor.py parar`);
- y cierra la ronda en `taller/progreso.json`.
