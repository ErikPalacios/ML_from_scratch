Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de «IA en el borde», «Un contenedor ARM64: la banda en una imagen para la Jetson», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 9 de `GUION.md`, la imagen de Docker de la banda: construirla en mi Mac para `linux/arm64`, revisar qué va dentro y qué no (ni CUDA, ni TensorRT, ni el engine), llevarla a mi Jetson Nano sin registro y con mi registro, probar antes en un Docker 20.10 dentro de mi Mac lo que hará el Docker viejo de la Jetson, medir el primer arranque (construye el engine en un volumen) contra los demás (lo reusan), y lo que el contenedor le cuesta a la banda en FPS y memoria. En la Mac escribimos tres archivos: `pipeline/imagen.py` (qué va dentro y lo que viaja), `pipeline/arranques.py` (los arranques) y `pipeline/contenedor.py` (el sobrecosto, el límite de memoria y `decision.json`). En la Jetson corremos los scripts del kit, paso por paso. Hasta que traiga mis capturas de la Jetson, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`; las capturas de la Mac que trae el kit son REALES (de la Mac donde se escribió).

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en la bodega y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa (imagen, contenedor, capa, digest, runtime, volumen, cgroup…), con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, un contenedor de mi Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de la Jetson tú no lo puedes correr. Cada vez que leas un número, dime si viene de mi Mac, de mi Jetson, del Docker 20.10 de prueba (es mi Mac, no la Jetson), de la Jetson falsa (no es una medición) o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Antes de correr algo que cambia cosas, dímelo:** los scripts de `mac/` escriben en `entrada/` y `registro.sh` y `viejo.sh` arrancan contenedores en mi Mac.

**En la Jetson, solo lo de esta estación:** archivos en `~/dojo/contenedor/`, la imagen y el volumen `dojo-motores`. Nada de `apt` ni de instalar otro Docker; `/etc/docker/daemon.json` solo con `daemon_json.py` (fusiona y guarda respaldo), y nada de `default-runtime`. La cámara es de un proceso a la vez: con la banda en su contenedor, nada de `camara.py` en otra terminal (`docker stop banda` primero). Si algo se corta: `ssh jetson-dojo 'docker rm -f banda; docker ps -a'`; si `daemon.json` quedó mal: `ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer && sudo pkill -SIGHUP dockerd'`.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
