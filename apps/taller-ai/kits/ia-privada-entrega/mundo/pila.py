"""Lo que tu instalador usa del servidor y no tiene que escribir: los secretos, la clave del RAG y esperar a la pila.

    python mundo/pila.py estado        # cada servicio de la pila: imagen, estado y salud
    python mundo/pila.py log motor     # las últimas 40 líneas del log de un servicio

- asegurar_secretos() crea servidor/secretos/ la primera vez (claves al azar) y después nunca los cambia: la base de
  Postgres ya se creó con esa contraseña, y una versión nueva o un regreso usan los mismos. Nunca viajan en un paquete.
- clave_rag() pide al gateway la clave virtual «rag» (solo chat-grande) y escribe servidor/secretos/rag.env, si no
  existe ya una que sirva.
- esperar(servicios, segundos) espera a que esos servicios estén healthy (o, sin healthcheck, running).
- compose(carpeta_version, *args) corre docker compose en el servidor con la pila de esa versión, su imagenes.env y
  SECRETOS. El proyecto siempre se llama «despacho»: así los volúmenes (la base, el índice) son los mismos entre
  versiones, y regresar a la anterior no pierde datos.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import (PROYECTO, SECRETOS, contenedores, entorno_servidor, http, http_json, leer_env, servidor, url)  # noqa: E402

SERVICIOS = ["postgres", "motor", "gateway", "rag", "prometheus", "alertmanager"]


def _escribir_secreto(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(texto)
    tmp.chmod(0o600)
    os.replace(tmp, p)


def asegurar_secretos() -> list[str]:
    """Crea los secretos que falten. Devuelve los que creó (vacío si ya estaban todos)."""
    SECRETOS.mkdir(parents=True, exist_ok=True)
    SECRETOS.chmod(0o700)
    pg = leer_env(SECRETOS / "postgres.env").get("POSTGRES_PASSWORD") or secrets.token_urlsafe(18)
    motor = leer_env(SECRETOS / "motor.env").get("LLAMA_API_KEY") or "motor-" + secrets.token_hex(12)
    creados = []
    if not (SECRETOS / "postgres.env").exists():
        _escribir_secreto(SECRETOS / "postgres.env", f"POSTGRES_USER=litellm\nPOSTGRES_DB=litellm\nPOSTGRES_PASSWORD={pg}\n")
        creados.append("postgres.env")
    if not leer_env(SECRETOS / "motor.env").get("VLLM_API_KEY"):   # la misma clave: llama-server lee una, vLLM la otra
        _escribir_secreto(SECRETOS / "motor.env", f"LLAMA_API_KEY={motor}\nVLLM_API_KEY={motor}\n")
        creados.append("motor.env")
    if not (SECRETOS / "motor.clave").exists():
        _escribir_secreto(SECRETOS / "motor.clave", motor)
        (SECRETOS / "motor.clave").chmod(0o644)   # Prometheus la lee con su propio usuario (nobody) dentro del contenedor
        creados.append("motor.clave")
    if not (SECRETOS / "gateway.env").exists():
        _escribir_secreto(SECRETOS / "gateway.env",
                          f"LITELLM_MASTER_KEY=sk-{secrets.token_hex(16)}\nDATABASE_URL=postgresql://litellm:{pg}@postgres:5432/litellm\n"
                          f"MOTOR_CLAVE={motor}\n")
        creados.append("gateway.env")
    for f in ("postgres.env", "motor.env", "gateway.env", "rag.env"):
        if (SECRETOS / f).exists():
            (SECRETOS / f).chmod(0o644)   # los lee el Docker del servidor al montarlos; en el despacho, root:docker 0640
    return creados


def maestra() -> str:
    return leer_env(SECRETOS / "gateway.env").get("LITELLM_MASTER_KEY", "")


def clave_rag() -> str:
    """La clave «rag» del gateway en servidor/secretos/rag.env. Si la que hay sirve, la deja; si no, la crea."""
    actual = leer_env(SECRETOS / "rag.env").get("CLAVE")
    if actual:
        st, d = http_json(f"{url('gateway')}/v1/models", clave=actual)
        if st == 200:
            return actual
    m = maestra()
    http(f"{url('gateway')}/key/delete", {"key_aliases": ["rag"]}, m, timeout=20)
    st, d = http_json(f"{url('gateway')}/key/generate", {"key_alias": "rag", "models": ["chat-grande"], "rpm_limit": 60}, m, timeout=30)
    if st != 200 or "key" not in d:
        raise OSError(f"el gateway no creó la clave «rag» ({st}): {d}")
    sal = leer_env(SECRETOS / "rag.env").get("SAL") or secrets.token_hex(16)
    _escribir_secreto(SECRETOS / "rag.env", f"LLM_URL=http://gateway:4000/v1\nCLAVE={d['key']}\nALIAS=chat-grande\nSAL={sal}\n")
    (SECRETOS / "rag.env").chmod(0o644)
    return d["key"]


def compose(carpeta: Path, *args: str, timeout: float = 900) -> subprocess.CompletedProcess:
    """docker compose en el servidor con la pila de una versión instalada (servidor/versiones/vN/)."""
    env = {**entorno_servidor(), "SECRETOS": str(SECRETOS)}
    return subprocess.run(["docker", "compose", "-p", PROYECTO, "-f", str(carpeta / "pila" / "compose.yaml"),
                           "--env-file", str(carpeta / "imagenes.env"), *args],
                          cwd=carpeta / "pila", capture_output=True, text=True, timeout=timeout, env=env)


def salud() -> dict[str, str]:
    """{servicio: "healthy" | "running" | "exited (1)" | …} de lo que corre en el proyecto despacho."""
    out = {}
    for c in contenedores():
        s = c["status"].lower()
        out[c["servicio"]] = ("healthy" if "(healthy)" in s else "unhealthy" if "(unhealthy)" in s else
                              "starting" if "health: starting" in s else c["estado"] if c["estado"] != "exited" else c["status"])
    return out


def esperar(servicios: list[str] | None = None, segundos: float = 300) -> tuple[bool, dict[str, str]]:
    """Espera a que cada servicio esté healthy (o running, si no tiene healthcheck). Corta antes si uno terminó."""
    servicios = servicios or SERVICIOS
    t0 = time.time()
    while True:
        s = salud()
        listos = all(s.get(x) in ("healthy", "running") for x in servicios)
        muertos = [x for x in servicios if str(s.get(x, "")).startswith(("exited", "dead", "unhealthy"))]
        if listos or muertos or time.time() - t0 > segundos:
            return listos, {x: s.get(x, "no está") for x in servicios}
        time.sleep(3)


def log(servicio: str, lineas: int = 40) -> str:
    c = next((c for c in contenedores() if c["servicio"] == servicio), None)
    if not c:
        return f"(no hay contenedor de {servicio})"
    r = servidor("logs", "--tail", str(lineas), c["nombre"], timeout=60)
    return (r.stdout + r.stderr).strip()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "estado":
        for c in contenedores():
            print(f"  {c['servicio']:<13} {c['status']:<30} {c['imagen']}")
    elif cmd == "log" and len(sys.argv) > 2:
        print(log(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 40))
    else:
        sys.exit(__doc__)
