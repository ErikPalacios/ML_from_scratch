# El láser que mide soldaduras: el kit

Con `uv` instalado, en esta carpeta y sin ningún equipo conectado:

    uv run geometria.py     # el diseño óptico en números
    uv run pico.py          # tres recetas para encontrar la línea, comparadas
    uv run calibra.py       # de píxeles a milímetros con un peine
    uv run disparo.py       # reloj contra encoder
    uv run celda_sim.py     # la lógica del PLC contra una banda simulada
    uv run inspecciona.py   # siete piezas de principio a fin, con un PLC simulado por Modbus TCP
    uv run grr.py           # el estudio R&R (unos 30 segundos)
    uv run arranque.py      # la revisión diaria
    uv run prueba.py        # las pruebas

Lo que imprimió cada uno está en `salida/`. Para la línea de verdad: `camara_real.py`, `planta.py`, `plc/celda.st` y
`despliegue/`. Nada de eso se corrió en hardware. El ciclo de `planta.py` se probó con el sensor y el PLC simulados, y la
lógica de `celda.st`, con su gemela de Python, `celda_sim.py`.
