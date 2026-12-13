# Los .csv de montaje de JetPack 4.6.1 (MUESTRA)

En la Jetson viven en `/etc/nvidia-container-runtime/host-files-for-container.d/`. Con `docker run --runtime nvidia`, el
runtime de NVIDIA lee **todos** los `.csv` de esa carpeta y monta en el contenedor cada ruta, desde la Jetson: así llegan
CUDA, cuDNN, TensorRT, los plugins de GStreamer de NVIDIA y los `/dev` de la GPU, sin ir dentro de la imagen. Cada línea es
`tipo, /ruta` con 4 tipos: `lib` (un archivo), `sym` (un enlace simbólico), `dir` (una carpeta entera, de solo lectura) y
`dev` (un dispositivo de `/dev`). Solo monta si el contenedor pide GPU con `NVIDIA_VISIBLE_DEVICES` (l4t-base trae `=all`).
Si una ruta listada no existe en la Jetson, el contenedor **no arranca** (`nvidia-container-cli: mount error: stat failed`).

| Archivo | De dónde | Qué tan cierto |
|---|---|---|
| `l4t.csv` | el paquete `nvidia-l4t-init` **32.7.4** (copia de terceros del .deb de NVIDIA) | **real**, pero de L4T 32.7.4, no 32.7.1: se supone igual o casi |
| `tensorrt.csv` | la forma real de JetPack 4.6 (TensorRT 8.0.1, publicada en el foro de NVIDIA) con las versiones cambiadas a 8.2.1 | **reconstruido** |
| `cuda.csv` | `dir, /usr/local/cuda-10.2` (foro, JetPack 4.6.1/4.6.2) + cuBLAS (deducción: libnvinfer8 depende de libcublas10) | **reconstruido** |
| `cudnn.csv` | sin fuente: las bibliotecas de cuDNN 8.2.1 que trae JetPack 4.6.1 | **reconstruido** |
| `visionworks.csv` | sin fuente: VisionWorks 1.6 (el kit no lo usa) | **reconstruido** |

No hay `opencv.csv`: el OpenCV de JetPack (4.1.1, con `cv2` para Python 3.6) **no** entra al contenedor. Por eso la banda en
el contenedor lee la cámara con el lector `tubo` de la estación 3 (GStreamer por un tubo, sin `cv2`).

Tu Jetson tiene los de verdad: `bash ~/dojo/contenedor/preparar.sh` los lista y copia sus primeras líneas en
`capturas/preparar.txt`. `mac/inspeccionar.sh` usa estos para ver si tu imagen trae algo que el runtime monta encima.
