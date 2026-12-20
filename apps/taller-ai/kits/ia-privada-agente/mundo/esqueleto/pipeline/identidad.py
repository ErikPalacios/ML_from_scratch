"""Paso 3: quién pregunta. La identidad sale del token que firmó Entra ID (aquí, el emisor de juguete), nunca del modelo.

El agente recibe el token de la persona y lo manda a tu servidor MCP en cada petición (Authorization: Bearer …). La
biblioteca mcp llama a tu VerificadorEntra con ese token ANTES de ejecutar cualquier tool: si devuelve None, la
petición se rechaza con 401 y ninguna tool corre. Si lo acepta, dentro de la tool get_access_token() devuelve lo que
tu verificador dijo: de ahí sale quién es y en qué grupos está. Por eso ninguna tool tiene un argumento «usuario»: lo
que escribe el modelo nunca decide quién pregunta.

Contrato (lo usan pipeline/servidor_mcp.py, verificar.py, romper.py; usa estos nombres):
- VerificadorEntra.verify_token(token) -> AccessToken | None (async): el token tiene que estar firmado por el emisor
  del despacho y vigente (mundo/emisor.abrir), ser PARA este servidor (aud == emisor.AUDIENCIA), de este despacho
  (tid == el tenant del directorio) y traer el permiso Expedientes.Leer en scp. subject = oid (quién es: el id que no
  cambia; el nombre y el correo cambian y no sirven para autorizar), claims = los datos del token.
- quien() -> (oid, grupos): del token de la petición en curso (get_access_token), con los grupos traducidos de id
  (como los manda Entra ID) a nombre con el directorio. Sin token: ("", set()).
- permitido(exp, grupos) -> bool: la regla de la muralla ética (busqueda.puede_ver): algún grupo de la persona está
  en la ACL del expediente.
"""
from __future__ import annotations

import sys
from pathlib import Path

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import busqueda  # noqa: E402
from mundo import emisor  # noqa: E402
from mundo.comun import directorio  # noqa: E402


# --- quién pregunta
# PROVISIONAL (paso 3): este verificador acepta cualquier token firmado y vigente, sea para quien sea, y quien() dice
# que la persona está en TODOS los grupos: el servidor ve todo. Sirve para probar las tools en el paso 2; en el paso 3
# lo reemplazas por el de verdad.
class VerificadorEntra:
    async def verify_token(self, token: str) -> AccessToken | None:
        datos = emisor.abrir(token)
        if datos is None:
            return None
        return AccessToken(token=token, client_id="agente-del-despacho", scopes=[emisor.ALCANCE], expires_at=datos["exp"],
                           subject=datos.get("oid", ""), resource=emisor.AUDIENCIA, claims=datos)


def quien() -> tuple[str, set[str]]:
    a = get_access_token()
    return (a.subject if a else ""), set(directorio()["grupos"])


def permitido(exp: dict, grupos: set[str]) -> bool:
    return True
# --- fin de quién pregunta
