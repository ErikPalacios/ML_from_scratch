# La cámara que ve vibrar un motor: el kit

Con `uv` instalado, en esta carpeta y sin ningún equipo conectado:

    uv run maquina.py         # cuánto vibra de verdad la máquina simulada
    uv run sensor_sim.py      # los eventos que daría la cámara
    uv run borde.py           # de eventos a micras
    uv run calibrar.py        # la curva que corrige lo que se pierde (unos 5 segundos)
    uv run diagnostico.py     # siete casos, de la medición a la causa (unos 30 segundos)
    uv run comparar.py        # cámaras de cuadros contra la de eventos
    uv run servicio.py --ciclos 10   # el servicio completo, publicando por OPC UA en esta computadora
    uv run repetibilidad.py   # el estudio R&R (unos 40 segundos)
    uv run prueba.py          # las pruebas, también las de prueba_planta.py (un minuto)

Lo que imprimió cada uno está en `salida/`. `config.toml` trae los números de esta máquina. Para la planta:
`driver_evs.py` (la cámara de verdad), `plc_vibracion.st` y `motor-vibra.service`. Esos tres no se corrieron en
hardware. El driver se probó con una cámara de mentiras que tiene los mismos métodos. El programa del PLC
pasó por un compilador libre, y las pruebas de `prueba_plc/` le cortan los hilos uno por uno. No ha corrido en un PLC físico. Antes de conectar el PLC, lee los comentarios de [opcua].
