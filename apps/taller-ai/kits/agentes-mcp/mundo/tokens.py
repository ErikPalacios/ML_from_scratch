"""El emisor de tokens de la empresa, en miniatura. No es parte de tu código.

Un token es un permiso escrito y firmado: dice para quién es (aud, la «audiencia»: qué servidor lo debe aceptar), de
quién habla (sub: el cliente), qué deja hacer (alcance) y hasta cuándo vale (exp). Lo firma el emisor con una llave
que solo él y los servidores de la empresa conocen (HMAC-SHA256, biblioteca estándar): si alguien cambia una letra, la
firma ya no cuadra. En producción esto lo hace un servidor de autorización con OAuth 2.1 y tokens JWT; la idea es la
misma.

  emitir(sub, aud, alcance, minutos) -> str     un token nuevo
  abrir(token) -> dict | None                   lo que dice el token, si la firma cuadra y no venció. NO revisa la
                                                audiencia ni el alcance: eso lo decide cada servidor (tu paso 2)

Los que usa la estación (todos firmados por el mismo emisor):
  agente(cliente)      aud "tienda-mcp", alcance leer+actuar: el que recibe el agente cuando el cliente inicia sesión
  panel(cliente)       aud "tienda-mcp", alcance leer: el panel de soporte, que solo consulta
  paqueteria(cliente)  aud "paqueteria", alcance leer: el que la empresa le da a la paquetería para leer sus guías.
                       El alcance se llama igual que el del panel («leer»): lo único que lo separa es la audiencia
  vencido(cliente)     como el del agente, pero venció hace una hora

    python3 mundo/tokens.py panel cli-09         imprime un token (para Claude Code o para curl)
    python3 mundo/tokens.py ver <token>          lo que dice un token
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import TALLER  # noqa: E402

LLAVE = TALLER / "emisor.llave"      # se crea la primera vez; borrarla invalida todos los tokens que ya diste
TIENDA = "tienda-mcp"
PAQUETERIA = "paqueteria"


def _llave() -> bytes:
    if not LLAVE.exists():
        LLAVE.parent.mkdir(parents=True, exist_ok=True)
        LLAVE.write_text(secrets.token_hex(32))
        LLAVE.chmod(0o600)
    return bytes.fromhex(LLAVE.read_text().strip())


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _de64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def emitir(sub: str, aud: str, alcance: list[str], minutos: float = 60) -> str:
    datos = {"sub": sub, "aud": aud, "alcance": list(alcance), "exp": int(time.time() + minutos * 60),
             "jti": secrets.token_hex(4)}
    cuerpo = _b64(json.dumps(datos, separators=(",", ":")).encode())
    firma = hmac.new(_llave(), cuerpo.encode(), hashlib.sha256).hexdigest()[:32]
    return f"dojo.{cuerpo}.{firma}"


def abrir(token: str) -> dict | None:
    """Lo que dice el token si la firma cuadra y no venció; None si no. La audiencia y el alcance no se revisan aquí."""
    try:
        prefijo, cuerpo, firma = token.split(".")
        if prefijo != "dojo":
            return None
        buena = hmac.new(_llave(), cuerpo.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(buena, firma):
            return None
        datos = json.loads(_de64(cuerpo))
    except (ValueError, json.JSONDecodeError):
        return None
    return datos if datos.get("exp", 0) > time.time() else None


def agente(cliente: str) -> str:
    return emitir(cliente, TIENDA, ["leer", "actuar"], minutos=60)


def panel(cliente: str) -> str:
    return emitir(cliente, TIENDA, ["leer"], minutos=60)


def paqueteria(cliente: str) -> str:
    return emitir(cliente, PAQUETERIA, ["leer"], minutos=60)


def vencido(cliente: str) -> str:
    return emitir(cliente, TIENDA, ["leer", "actuar"], minutos=-60)


def corto(token: str) -> str:
    """Para imprimir sin mostrar el token entero."""
    return token[:14] + "…" + token[-4:]


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "ver":
        print(json.dumps(abrir(sys.argv[2]), ensure_ascii=False))
    elif len(sys.argv) == 3 and sys.argv[1] in {"agente", "panel", "paqueteria", "vencido"}:
        print(globals()[sys.argv[1]](sys.argv[2]))
    else:
        sys.exit("uso: python3 mundo/tokens.py agente|panel|paqueteria|vencido <cliente>   o   ver <token>")
