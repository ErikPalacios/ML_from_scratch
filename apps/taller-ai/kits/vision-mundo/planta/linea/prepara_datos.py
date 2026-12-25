"""La primera vez: calibra con el peine y hace la revisión de arranque, las dos con el sensor simulado.

    python prepara_datos.py <carpeta de la versión> <carpeta de datos>"""
import json
import re
import sys
from pathlib import Path

version, datos = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(version))
import arranque  # noqa: E402
import calibra  # noqa: E402
from geometria import leer_config  # noqa: E402
from sensor_sim import CamaraSim  # noqa: E402

if not (datos / "config.toml").exists():
    texto = (version / "config.toml").read_text()
    for clave, valor in (("host", '"127.0.0.1"'), ("puerto", "502")):          # aquí el PLC y la visión viven en la misma caja
        texto, n = re.subn(rf'(?m)^({clave}\s*=\s*)("[^"]*"|\d+)', rf"\g<1>{valor}", texto)
        assert n == 1, f"config.toml debe traer un solo «{clave}» en [plc]"
    (datos / "config.toml").write_text(texto)
cam = CamaraSim(leer_config(datos / "config.toml"), semilla=4)
h = calibra.calibrar(cam)[0]
(datos / "calibracion.json").write_text(json.dumps({"h": h.tolist()}))
fallas = arranque.simulada(cam, h)
arranque.guardar(datos, fallas)
print("revisión de arranque:", "; ".join(fallas) or "bien")
