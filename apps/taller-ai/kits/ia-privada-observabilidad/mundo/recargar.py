"""Lleva tus cambios de observabilidad/ a lo que corre: Prometheus, Alertmanager o blackbox vuelven a leer su archivo.

    python mundo/recargar.py prometheus     # después de prometheus.yml o reglas.yml
    python mundo/recargar.py alertmanager   # después de alertmanager.yml
    python mundo/recargar.py blackbox       # después de blackbox.yml
    python mundo/recargar.py                # los tres

Primero espera a que el contenedor vea tu archivo completo (Docker Desktop puede tardar un momento en pasarle lo que
guardaste, y un reload a medias carga el archivo viejo o uno cortado); luego hace POST /-/reload, como en el despacho
(o `systemctl reload prometheus`). Si el archivo tiene un error, el servicio lo rechaza y sigue con el anterior: aquí
ves el error. Antes de recargar Prometheus, corre promtool check config, que también revisa tus reglas.
"""
from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import AM, BLACKBOX, OBS, PROM, compose, http, promtool  # noqa: E402

CUALES = {
    "prometheus": (PROM, ["prometheus.yml", "reglas.yml"], "/etc/prometheus"),
    "alertmanager": (AM, ["alertmanager.yml"], "/etc/alertmanager/dojo"),
    "blackbox": (BLACKBOX, ["blackbox.yml"], "/etc/blackbox"),
}


def igual_en(servicio: str, archivo: str, carpeta: str, segundos: float = 20) -> bool:
    local = hashlib.sha256((OBS / archivo).read_bytes()).hexdigest()
    t0 = time.monotonic()
    while time.monotonic() - t0 < segundos:
        r = compose("exec", "-T", servicio, "cat", f"{carpeta}/{archivo}", timeout=30)
        if r.returncode == 0 and hashlib.sha256(r.stdout.encode()).hexdigest() == local:
            return True
        time.sleep(0.5)
    return False


def recargar(servicio: str) -> bool:
    puerto, archivos, carpeta = CUALES[servicio]
    if servicio == "prometheus":
        r = promtool("check", "config", "prometheus.yml")
        if r.returncode != 0:
            print(f"✗ promtool check config:\n{(r.stdout + r.stderr).strip()}")
            return False
    for a in archivos:
        if (OBS / a).exists() and not igual_en(servicio, a, carpeta):
            print(f"✗ el contenedor {servicio} no ve todavía tu {a} (¿está arriba? python mundo/despacho.py estado)")
            return False
    st, txt, _ = http(f"http://127.0.0.1:{puerto}/-/reload", {}, metodo="POST", timeout=20)
    if st != 200:
        print(f"✗ {servicio} rechazó el archivo ({st}) y sigue con el anterior: {txt.strip()[:600]}")
        return False
    print(f"✓ {servicio} recargado ({', '.join(archivos)})")
    return True


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CUALES)
    malos = [p for p in pedidos if p not in CUALES]
    if malos:
        sys.exit(f"✗ no sé recargar {malos}. Hay: {', '.join(CUALES)}")
    sys.exit(0 if all([recargar(p) for p in pedidos]) else 1)
