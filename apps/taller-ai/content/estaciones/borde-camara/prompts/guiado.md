Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de «IA en el borde», «La cámara en tiempo real: de la IMX219 al veredicto, cuadro por cuadro», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 8 de `GUION.md`, lo que conecta la cámara CSI de mi Jetson Nano con el engine FP16 de la estación 2: probar la cámara sola, armar la cadena de GStreamer hasta Python, medir el FPS de punta a punta y en qué se va cada milisegundo, decidir por producto con un voto de varios cuadros sobre un video de la banda hecho en mi Mac, comparar el preprocesado en la CPU contra el recorte en el VIC, ver lo que ve la Jetson desde mi Mac y elegir con números la cadena que se lleva la estación 4. En la Mac escribimos tres archivos: los tiempos (`pipeline/tiempos.py`), los veredictos (`pipeline/veredictos.py`) y el presupuesto con su decisión (`pipeline/presupuesto.py`). En la Jetson corremos los scripts del kit, paso por paso. Hasta que traiga mis capturas, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en la bodega y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, el contenedor de mi Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de la Jetson tú no lo puedes correr. Cada vez que leas un número, dime si viene de mi Jetson, del contenedor de la Mac (GStreamer en software: no es la Jetson) o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la Jetson, solo lo de esta estación:** archivos en `~/dojo/camara/`. Nada de `apt`, ni `pip install opencv-python` (taparía el OpenCV de JetPack, el que trae GStreamer), ni prender el escritorio. La cámara es de un proceso a la vez: antes de usarla, que no haya otro `gst-launch-1.0` o `camara.py` corriendo, y se cierra con Ctrl+C, nunca con `kill -9`. Si `camara.py --info` dice que mi cv2 no trae GStreamer, seguimos con `--lector tubo` y lo anotamos. `jetson/motor.py` y `jetson/preprocess.py` no se tocan: son los de las estaciones 2 y 4.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
