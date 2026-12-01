"""promtool, la herramienta de Prometheus para revisar y probar reglas, de la imagen de Prometheus 3.16.0.

    python mundo/promtool.py revisar        # promtool check rules reglas.yml (¿se puede leer? ¿las expresiones son PromQL?)
    python mundo/promtool.py prueba         # promtool test rules pruebas.yml (tus escenarios, con el tiempo simulado)
    python mundo/promtool.py config         # promtool check config prometheus.yml (y las reglas que nombra)

Corre en un contenedor desechable (docker run --rm), no en el Prometheus que está corriendo: así funciona aunque
Prometheus esté caído, como en el despacho, donde las reglas se prueban antes de copiarlas a la máquina de gestión.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import promtool  # noqa: E402

CMD = {"revisar": ("check", "rules", "reglas.yml"), "prueba": ("test", "rules", "pruebas.yml"), "config": ("check", "config", "prometheus.yml")}

if __name__ == "__main__":
    cual = sys.argv[1] if len(sys.argv) > 1 else "revisar"
    if cual not in CMD:
        sys.exit(f"✗ uso: python mundo/promtool.py {'|'.join(CMD)}")
    r = promtool(*CMD[cual])
    print((r.stdout + r.stderr).strip())
    sys.exit(r.returncode)
