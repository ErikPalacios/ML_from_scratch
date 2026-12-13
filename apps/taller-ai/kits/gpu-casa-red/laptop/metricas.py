"""Las métricas de la laptop para el Prometheus de tu Mac, en UNA puerta con token: la GPU (nvidia-smi) y las del motor.

Corre dentro de un contenedor de casa/compose.yaml (python:3.12-slim, con la GPU para que el NVIDIA Container Toolkit le monte
nvidia-smi). Solo la biblioteca estándar. No se toca.

    GET /metrics  con «Authorization: Bearer <token>»  →  200 y el texto de Prometheus
    GET /metrics  sin token o con otro                 →  401
    GET /salud                                          →  200 «ok» (sin token: no dice nada de la laptop)

Lo que publica:
- dojo_gpu_<campo> de `nvidia-smi --query-gpu=…` (temperatura, potencia, reloj, memoria usada y total). Dentro de WSL, NVIDIA
  dice que la utilización «todavía no está soportada»: si un campo sale [N/A] o [Not Supported], NO se publica (un hueco en
  la gráfica dice la verdad; un 0 inventado, no). dojo_gpu_lectura_ok vale 1 si nvidia-smi contestó y 0 si no.
- Las del motor tal cual, leídas de MOTOR_URL/metrics (llamacpp:* o vllm:*). dojo_motor_arriba vale 1 si contestó.
  Así el motor sigue solo en 127.0.0.1 de la laptop y nadie de la red le habla directo.

Variables: MOTOR_URL (http://motor:8000), PUERTO (9400), TOKEN_ARCHIVO (/run/dojo/metricas.token), SIN_GPU=1 (en tu Mac:
sin nvidia-smi, solo las del motor), ESCUCHA (0.0.0.0).
"""
from __future__ import annotations

import hmac
import os
import subprocess
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOTOR = os.environ.get("MOTOR_URL", "http://motor:8000").rstrip("/")
PUERTO = int(os.environ.get("PUERTO", "9400"))
ESCUCHA = os.environ.get("ESCUCHA", "0.0.0.0")
TOKEN = open(os.environ.get("TOKEN_ARCHIVO", "/run/dojo/metricas.token")).read().strip()
SIN_GPU = os.environ.get("SIN_GPU") == "1"
CAMPOS = {"temperature.gpu": ("temperatura_c", "Temperatura de la GPU, en °C"),
          "power.draw": ("potencia_w", "Potencia que gasta la GPU ahora, en W"),
          "power.limit": ("limite_potencia_w", "Límite de potencia que puso el fabricante, en W"),
          "clocks.sm": ("reloj_mhz", "Reloj de la GPU ahora, en MHz"),
          "memory.used": ("memoria_usada_mib", "VRAM usada, en MiB"),
          "memory.total": ("memoria_total_mib", "VRAM total, en MiB"),
          "utilization.gpu": ("utilizacion_pct", "Utilización de la GPU, en % (dentro de WSL, NVIDIA dice que no está soportada)")}
if len(TOKEN) < 16:
    raise SystemExit("el token de métricas tiene menos de 16 caracteres: laptop/casa.sh secretos lo genera con openssl")


def gpu() -> list[str]:
    if SIN_GPU:
        return ["# sin GPU (SIN_GPU=1): solo las métricas del motor"]
    try:
        r = subprocess.run(["nvidia-smi", f"--query-gpu={','.join(CAMPOS)}", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        valores = [v.strip() for v in r.stdout.strip().splitlines()[0].split(",")]
    except (OSError, subprocess.SubprocessError, IndexError):
        return ["# HELP dojo_gpu_lectura_ok 1 si nvidia-smi contestó", "# TYPE dojo_gpu_lectura_ok gauge", "dojo_gpu_lectura_ok 0"]
    out = ["# HELP dojo_gpu_lectura_ok 1 si nvidia-smi contestó", "# TYPE dojo_gpu_lectura_ok gauge", "dojo_gpu_lectura_ok 1"]
    for (campo, (nombre, ayuda)), v in zip(CAMPOS.items(), valores):
        try:
            numero = float(v)
        except ValueError:          # [N/A], [Not Supported]: no se publica
            continue
        out += [f"# HELP dojo_gpu_{nombre} {ayuda}", f"# TYPE dojo_gpu_{nombre} gauge", f"dojo_gpu_{nombre} {numero}"]
    return out


def motor() -> list[str]:
    try:
        with urllib.request.urlopen(f"{MOTOR}/metrics", timeout=5) as r:
            texto = r.read().decode()
        arriba = 1
    except Exception:  # noqa: BLE001 — el motor caído también es una métrica
        texto, arriba = "", 0
    return ["# HELP dojo_motor_arriba 1 si el motor contestó /metrics", "# TYPE dojo_motor_arriba gauge", f"dojo_motor_arriba {arriba}",
            texto.rstrip()]


class Puerta(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/salud":
            return self.responder(200, "ok\n")
        if self.path.split("?")[0] != "/metrics":
            return self.responder(404, "no existe\n")
        dado = self.headers.get("Authorization", "")
        if not hmac.compare_digest(dado.encode(), f"Bearer {TOKEN}".encode()):   # sin atajos de tiempo
            return self.responder(401, "falta el token (Authorization: Bearer …)\n")
        self.responder(200, "\n".join(gpu() + motor()) + "\n", "text/plain; version=0.0.4")

    def responder(self, codigo: int, texto: str, tipo: str = "text/plain") -> None:
        cuerpo = texto.encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *a):  # sin una línea por cada lectura de Prometheus
        pass


if __name__ == "__main__":
    print(f"métricas en {ESCUCHA}:{PUERTO} (token de {len(TOKEN)} caracteres) · motor en {MOTOR} · {'sin GPU' if SIN_GPU else 'con nvidia-smi'}", flush=True)
    ThreadingHTTPServer((ESCUCHA, PUERTO), Puerta).serve_forever()
