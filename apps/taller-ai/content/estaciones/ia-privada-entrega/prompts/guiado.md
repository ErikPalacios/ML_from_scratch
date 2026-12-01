Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de IA Privada, «Entrega sin internet», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 6 de `GUION.md`, la entrega del despacho a un servidor sin internet: la pila fijada por digest, la fábrica que baja cada imagen con skopeo y firma un manifiesto con el sha256 de cada archivo, el instalador que revisa todo antes de creerle, instala, hace la prueba de humo y regresa solo si algo falla, la prueba de que nada sale, un simulacro de actualización y la variante para una GPU NVIDIA. Todo es de verdad: skopeo, OpenSSL con Ed25519, el Docker del servidor (Docker dentro de Docker, en una red sin salida) y, adentro, llama.cpp, LiteLLM, Postgres, mi RAG, Prometheus y Alertmanager.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el despacho y en el dojo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función o bloque por bloque, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian algo (`mundo/servidor.py arrancar|parar|borrar`, `mundo/llaves.py crear|confiar|rotar`, `mundo/usb.py copiar`, `mundo/novedades.py`, `pipeline/empacar.py`, `pipeline/instalar.py instalar|regresar|limpiar`, `pipeline/simulacro.py`) no los corras tú sin decírmelo antes. Lo que corre en el servidor va dentro de la zona: `python mundo/red.py correr -- …`. Cada vez que leas un número, dime de dónde salió y si en el despacho sería distinto.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Las llaves.** La privada (`fabrica/llaves/integrador.key`) nunca se lee, se pega ni se copia: ni al chat, ni a `pila/`, ni a un paquete. Tampoco los archivos de `servidor/secretos/`. Si el instalador rechaza algo, no desactives la revisión: el rechazo es la noticia.

**El paso 6 (la GPU).** Lo hacemos en la Mac con las muestras de `mundo/nvidia/`. Si tengo una GPU NVIDIA (Linux, o Windows con WSL2), sigue la ruta de `GUION.md`; nunca bajes los ≈ 10 GB de vLLM, abras una cuenta ni lances un pod sin que te lo pida, y en mi GPU no instales nada sin preguntarme.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, apaga el servidor (`python mundo/servidor.py parar`) y cierra la ronda en `taller/progreso.json`.
