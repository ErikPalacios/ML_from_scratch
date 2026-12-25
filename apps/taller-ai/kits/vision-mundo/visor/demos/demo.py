"""Mira la celda del láser trabajando, sin haber escrito nada. Solo necesita Python: no instala ni baja nada.

    python3 visor/servidor.py --abrir           # en una terminal; déjala abierta
    python3 visor/demos/demo.py                 # en otra: una pieza buena y una mala

Y los errores de los que hablan las estaciones, uno por uno:

    python3 visor/demos/demo.py calibracion     # la pieza con la que calibraron estaba chueca
    python3 visor/demos/demo.py escala          # se les olvidó el ángulo de la cámara
    python3 visor/demos/demo.py pixel           # usaron el píxel más brillante, sin fracciones
    python3 visor/demos/demo.py escalera        # lo mismo, sin el grano de la luz láser
    python3 visor/demos/demo.py disparo         # la cámara perdió la mitad de las fotos
    python3 visor/demos/demo.py silencio        # midieron bien y no contestaron

Son grabaciones: el programa resuelto corrió una vez con piezas simuladas, y aquí se repite lo que le mandó al visor.
"""
import gzip
import http.client
import json
import os
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def main(args):
    hay = sorted(p.name.split(".")[0] for p in AQUI.glob("*.jsonl.gz"))
    cual = args[0] if args else "demo"
    if cual not in hay or len(args) > 1:
        print(__doc__ if "-h" in cual else f"No conozco «{cual}». Hay: {', '.join(hay)}")
        return 0 if "-h" in cual else 1
    casa = os.environ.get("VISOR", "http://127.0.0.1:8137").split("//")[-1].strip("/")
    con = http.client.HTTPConnection(casa, timeout=5)
    try:
        con.connect()
    except OSError:
        print("El visor no está prendido. En otra terminal: python3 visor/servidor.py --abrir\nCuando se abra la página, vuelve a correr esto.")
        return 0
    renglones = [json.loads(x) for x in gzip.decompress((AQUI / f"{cual}.jsonl.gz").read_bytes()).decode().splitlines()]
    print(f"Se está viendo «{cual}» en http://localhost:{con.port}. Dura {renglones[-1][0]:.0f} segundos.")
    inicio = time.monotonic()
    try:
        for cuando, lote in renglones:
            time.sleep(max(0, inicio + cuando - time.monotonic()))
            for x in lote:
                if x["k"] == "programa":
                    x["nombre"] = f"demo.py {cual} (grabación)"
                if x["k"] == "toma":
                    x["t"] = time.time() * 1000
            tipo = lote[0]["k"] if lote[0]["k"] in ("programa", "pieza") else "sigue"
            con.request("POST", "/publica", json.dumps(lote, separators=(",", ":")).encode(), {"Content-Type": "application/json", "X-Visor": tipo})
            con.getresponse().read()
            for x in lote:
                if x["k"] == "veredicto":
                    print(f"  {x['resultado']}" + (f": {'; '.join(x['causas'])}" if x["causas"] else ""))
    except OSError:
        print("Se cerró el visor.")
    except KeyboardInterrupt:
        print("\nHasta aquí.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
