"""promtool, la herramienta de Prometheus para revisar y probar reglas sin esperar a que pase algo malo.

    python mundo/promtool.py revisar   # promtool check rules reglas.yml (¿se puede leer? ¿las expresiones son PromQL?)
    python mundo/promtool.py prueba    # promtool test rules pruebas.yml (tus escenarios, con el tiempo simulado)
    python mundo/promtool.py cargar    # revisa la configuración y le pide a Prometheus que la vuelva a leer (POST /-/reload)

Lo corre dentro de observabilidad/, con el promtool que viene con Prometheus (brew install prometheus).
"""
from __future__ import annotations

import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PUERTO_PROMETHEUS, promtool  # noqa: E402

CMD = {"revisar": ("check", "rules", "reglas.yml"), "prueba": ("test", "rules", "pruebas.yml"), "cargar": ("check", "config", "prometheus.yml")}


def cargar() -> str | None:
    """None si Prometheus aceptó la configuración; si no, por qué."""
    r = promtool(*CMD["cargar"])
    if r.returncode:
        return (r.stdout + r.stderr).strip()
    try:
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PUERTO_PROMETHEUS}/-/reload", method="POST"), timeout=20).read()
    except urllib.error.HTTPError as e:
        return f"Prometheus rechazó el archivo y sigue con el anterior: {e.read().decode()[:400]}"
    except OSError as e:
        return f"Prometheus no contesta ({e}): python mundo/procesos.py arrancar prometheus"
    return None


if __name__ == "__main__":
    cual = sys.argv[1] if len(sys.argv) > 1 else "revisar"
    if cual not in CMD:
        sys.exit(f"✗ uso: python mundo/promtool.py {'|'.join(CMD)}")
    if cual == "cargar":
        malo = cargar()
        sys.exit(f"✗ {malo}" if malo else print("✓ Prometheus ya usa tus reglas") or 0)
    r = promtool(*CMD[cual])
    print((r.stdout + r.stderr).strip())
    sys.exit(r.returncode)
