"""El emisor de tokens del despacho, de juguete. No es parte de lo que escribes.

En el despacho, quien dice «esta persona es Ana Ruiz y está en estos grupos» es Entra ID: la abogada entra con su
cuenta de Microsoft (SSO) y la app recibe un token firmado con sus datos. Aquí lo firma este emisor, con los MISMOS
datos que trae un token de acceso de Entra ID (versión 2.0), para que el código que escribes sea el que escribirías
allá: oid (el id de la persona, que no cambia), tid (el inquilino: el despacho), preferred_username, name, groups
(los ids de sus grupos, no sus nombres), scp (lo que la app puede hacer en su nombre), aud (para quién es el token),
iss (quién lo firmó), iat, nbf y exp (cuándo se emitió, desde cuándo y hasta cuándo vale).

La diferencia con Entra ID: Entra firma con una llave privada (RS256) y publica la pública para que cualquiera
verifique; aquí se firma con una llave compartida (HS256, biblioteca estándar) que vive en .taller/emisor.llave. La
forma del token (JWT: encabezado.datos.firma, en base64url) es la misma.

    emitir(usuario, minutos=60, aud=AUDIENCIA) -> str     el token de una persona del directorio
    abrir(token) -> dict | None                            los datos, si la firma cuadra y está vigente (nbf ≤ ahora < exp).
                                                           NO revisa aud ni scp: eso lo decide quien recibe el token

    python3 mundo/emisor.py ana.ruiz@despacho.test        imprime un token de Ana (para curl)
    python3 mundo/emisor.py ver <token>                   lo que dice un token
    python3 mundo/emisor.py ver <token> --corto           lo mismo sin las fechas ni los ids que cambian en cada token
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
from mundo.comun import TALLER, directorio  # noqa: E402

LLAVE = TALLER / "emisor.llave"
AUDIENCIA = "3f6c9e21-7a4b-4d58-9c02-6e1b8a7d5f43"  # el client ID de la API de expedientes: en un token v2.0, aud es siempre ese GUID
ALCANCE = "Expedientes.Leer"                 # scp: lo que la app del agente puede hacer en nombre de la persona
KID = "dojo-1"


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


def emisor() -> str:
    return f"https://login.microsoftonline.com/{directorio()['tenant']}/v2.0"


def emitir(usuario: str, minutos: float = 60, aud: str = AUDIENCIA, scp: str = ALCANCE, **cambios) -> str:
    d = directorio()
    p = next(x for x in d["personas"] + d.get("servicios", []) if x["usuario"] == usuario)
    ahora = int(time.time())
    datos = {"aud": aud, "iss": emisor(), "iat": ahora, "nbf": ahora, "exp": int(ahora + minutos * 60),
             "tid": d["tenant"], "oid": p["oid"], "sub": hashlib.sha256((p["oid"] + aud).encode()).hexdigest()[:43],
             "preferred_username": p["usuario"], "name": p["nombre"], "groups": [d["grupos"][g] for g in p["grupos"]],
             "scp": scp, "ver": "2.0", "uti": secrets.token_hex(8)}
    datos.update(cambios)
    cab = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": KID}, separators=(",", ":")).encode())
    cuerpo = _b64(json.dumps(datos, separators=(",", ":"), ensure_ascii=False).encode())
    firma = _b64(hmac.new(_llave(), f"{cab}.{cuerpo}".encode(), hashlib.sha256).digest())
    return f"{cab}.{cuerpo}.{firma}"


def abrir(token: str) -> dict | None:
    """Los datos del token si la firma cuadra y está vigente; None si no. La audiencia y el alcance no se revisan aquí."""
    try:
        cab, cuerpo, firma = token.split(".")
        if json.loads(_de64(cab)).get("alg") != "HS256":
            return None
        buena = _b64(hmac.new(_llave(), f"{cab}.{cuerpo}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(buena, firma):
            return None
        datos = json.loads(_de64(cuerpo))
    except (ValueError, json.JSONDecodeError, AttributeError):
        return None
    ahora = time.time()
    if not (datos.get("nbf", 0) <= ahora < datos.get("exp", 0)):
        return None
    return datos


def ver(token: str) -> dict | None:
    """Lo que DICE el token, sin revisar nada (para mostrarlo; nunca para decidir)."""
    try:
        return json.loads(_de64(token.split(".")[1]))
    except (ValueError, IndexError, json.JSONDecodeError):
        return None


def corto(token: str) -> str:
    return token[:12] + "…" + token[-6:]


if __name__ == "__main__":
    if len(sys.argv) in (3, 4) and sys.argv[1] == "ver":
        c = ver(sys.argv[2])
        if c and sys.argv[3:] == ["--corto"]:
            c = {k: v for k, v in c.items() if k not in ("iat", "nbf", "exp", "uti", "sub")}
        print(json.dumps(c, ensure_ascii=False, indent=1))
    elif len(sys.argv) == 2 and "@" in sys.argv[1]:
        print(emitir(sys.argv[1]))
    else:
        sys.exit("uso: python3 mundo/emisor.py <usuario@despacho.test>   o   ver <token>")
