"""La sonda: tu Mac toca cada puerta de la laptop por la red de tu casa, como lo haría cualquier equipo de ahí. Dado: no se toca.

    python3 mundo/sonda.py --ip 192.168.1.50      # → entrada/sonda.json (mac/traer.sh sonda saca la IP de tu ~/.ssh/config)

Dos clases de pruebas:
- TCP: para cada puerto de PUERTAS (caso.env), ¿se puede abrir una conexión desde tu Mac? Abierto o cerrado, nada más: no
  manda nada. Lo que debe salir: los de «red» abiertos; los de «laptop» y «cerrado», cerrados.
- Con y sin llave (HTTP), solo a los puertos que respondieron: el gateway sin llave (401), con la del aula (200), la del aula
  intentando crear llaves (no debe poder), /metrics/ del gateway sin llave (401) y con la de Prometheus (200), la de
  Prometheus intentando preguntarle al modelo (no debe poder), y las métricas de la GPU sin token (401) y con él (200).
Además revisa que la llave maestra no esté en tu Mac: en secretos/ solo deben vivir aula.llave, prometheus.llave y
metricas.token (lo que copia mac/traer.sh llaves).
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import SECRETOS, SONDA, caso, escribir_json, llave_de, mapa_puertas  # noqa: E402

PERMITIDAS = {"aula.llave", "prometheus.llave", "metricas.token"}
NO_PUEDE = [401, 403]          # LiteLLM contesta 401 o 403 según el caso: cualquiera de los dos dice «no»


def tcp(ip: str, puerto: int, espera: float = 3) -> bool:
    try:
        with socket.create_connection((ip, puerto), timeout=espera):
            return True
    except OSError:
        return False


def http(url: str, llave: str | None = None, datos: dict | None = None) -> int:
    """El status HTTP (0 si no hubo respuesta). Nunca imprime la llave."""
    cab = {"Content-Type": "application/json"}
    if llave:
        cab["Authorization"] = f"Bearer {llave}"
    req = urllib.request.Request(url, json.dumps(datos).encode() if datos is not None else None, cab)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError):
        return 0


def maestra_en_mac() -> bool:
    if not SECRETOS.exists():
        return False
    for p in SECRETOS.iterdir():
        if p.name.startswith("."):
            continue
        if p.name not in PERMITIDAS or "LITELLM_MASTER_KEY" in p.read_text(errors="replace"):
            return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", required=True, help="la IP de la laptop en la red de tu casa")
    ap.add_argument("--salida", default=str(SONDA))
    a = ap.parse_args()
    c = caso()
    mapa = mapa_puertas(c)
    abiertos = {str(p): tcp(a.ip, p) for p in mapa}
    for p, debe in mapa.items():
        print(f"  TCP {p:>5}: {'abierto' if abiertos[str(p)] else 'cerrado'}  (debe: {'abierto' if debe == 'red' else 'cerrado'})")
    aula, prom, token = llave_de("aula.llave"), llave_de("prometheus.llave"), llave_de("metricas.token")
    g, m = f"http://{a.ip}:{c['GATEWAY_PUERTO']}", f"http://{a.ip}:{c['METRICAS_PUERTO']}"
    pregunta = {"model": c["MODELO_AULA"], "messages": [{"role": "user", "content": "di hola"}], "max_tokens": 1}
    pruebas = []
    if abiertos[str(c["GATEWAY_PUERTO"])]:
        pruebas += [
            ("gateway sin llave: /v1/models", 401, lambda: http(f"{g}/v1/models")),
            ("gateway con la llave del aula: /v1/models", 200, lambda: http(f"{g}/v1/models", aula)),
            ("la llave del aula intenta crear una llave (/key/generate)", NO_PUEDE, lambda: http(f"{g}/key/generate", aula, {"key_alias": "sonda-no"})),
            ("/metrics/ del gateway sin llave", 401, lambda: http(f"{g}/metrics/")),
            ("/metrics/ del gateway con la llave de Prometheus", 200, lambda: http(f"{g}/metrics/", prom)),
            ("la llave de Prometheus intenta preguntarle al modelo", NO_PUEDE, lambda: http(f"{g}/v1/chat/completions", prom, pregunta)),
            ("la llave de Prometheus intenta crear una llave (/key/generate)", NO_PUEDE, lambda: http(f"{g}/key/generate", prom, {"key_alias": "sonda-no"})),
        ]
    if abiertos[str(c["METRICAS_PUERTO"])]:
        pruebas += [
            ("métricas de la GPU sin token", 401, lambda: http(f"{m}/metrics")),
            ("métricas de la GPU con el token", 200, lambda: http(f"{m}/metrics", token)),
        ]
    faltan = [n for n, v in (("aula.llave", aula), ("prometheus.llave", prom), ("metricas.token", token)) if not v]
    if faltan:
        print(f"  ojo: faltan {', '.join(faltan)} en secretos/ (bash mac/traer.sh llaves): las pruebas con esa llave van sin llave")
    http_out = []
    for que, esperado, f in pruebas:
        st = f()
        ok = st in (esperado if isinstance(esperado, list) else [esperado])
        http_out.append({"que": que, "esperado": esperado, "status": st})
        print(f"  {'✓' if ok else '✗'} {que}: {st} (se espera {esperado})")
    mm = maestra_en_mac()
    print(f"  {'✗ la llave maestra (o algo que no es de las tres) está en secretos/' if mm else '✓ en secretos/ solo están las llaves que pueden salir'}")
    escribir_json(Path(a.salida), {"muestra": False, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "ip": a.ip,
                                   "tcp": abiertos, "http": http_out, "maestra_en_mac": mm})
    print(f"→ {a.salida}")


if __name__ == "__main__":
    main()
