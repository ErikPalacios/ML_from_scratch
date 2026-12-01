# Muestras de nvidia-smi

Lo que imprime `nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits` en algunas
tarjetas, para probar `pipeline/elegir.py` en tu Mac sin GPU (`python pipeline/elegir.py --muestra rtx-2060`).
Son muestras escritas para el kit con la forma de esa salida, no capturas de una máquina: la memoria es la nominal
de cada tarjeta en MiB y el driver puede reportar unos MiB distintos. En tu GPU, `elegir.py` lee la salida de verdad.

Ojo con los modelos con varias memorias: hay RTX 2060 de 6 y de 12 GB, y RTX 3060 de 12 y de 8 GB. La GTX 1080
(Pascal, 6.1) está para ver el rechazo: vLLM pide compute capability 7.5 o más.
