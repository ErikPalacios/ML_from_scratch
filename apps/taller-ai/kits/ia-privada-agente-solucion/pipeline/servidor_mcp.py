"""Pasos 2 y 3: el servidor MCP de expedientes del despacho. Tres tools de solo lectura, con la ACL de quien pregunta.

Es un servidor MCP propio (lo escribe y lo opera el despacho), interno (escucha en la zona de servicio, nunca en
internet) y por Streamable HTTP (un solo endpoint, /mcp, que recibe POST). Lo usan el agente (pipeline/agente.py) y,
si se registra, el gateway. Nadie más llega a los expedientes por aquí.

Contrato (lo usan mundo/servidor.py, pipeline/agente.py, pipeline/mapreduce.py, verificar.py, romper.py; usa estos
nombres):
- PUERTO = 9951, RUTA = "/mcp", URL = "http://127.0.0.1:9951/mcp". LIMITE_TOKENS = 500 (lo más que devuelve una
  tool, contado con el tokenizador de Qwen3: pipeline/tokens.py). VACIO = el texto de «no hay nada» (paso 3).
- Las tres tools, con @mcp.tool y anotación de solo lectura (read_only_hint=True), descripciones y errores en
  español, cada resultado ≤ LIMITE_TOKENS (recortar):
  buscar_expedientes(consulta, cliente=None) -> hasta 3 extractos «EXP-0412 · página 7 · <título>: <extracto>».
  leer_pagina(expediente, pagina) -> el texto de esa página.
  comparar_clausulas(referencias) -> 2 a 5 referencias {expediente, pagina} ya vistas; lee cada página y alinea por
  código (sin modelo) el % por día, el tope y los días de gracia de su cláusula de pena.                  (paso 2)
- Quién pregunta sale de pipeline/identidad.py (paso 3): oid, grupos = quien() al empezar cada tool, y
  permitido(exp, grupos) antes de devolver una página. La búsqueda filtra dentro de INDICE.buscar con esos grupos.
  Lo que la persona no puede ver se contesta igual que lo que no existe (VACIO o «no encontré»): vacío, siempre.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import uvicorn
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context
from mcp_types import ToolAnnotations

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import busqueda  # noqa: E402
from identidad import VerificadorEntra, permitido, quien  # noqa: E402
import registro  # noqa: E402
from mundo import emisor  # noqa: E402
from mundo.comun import PUERTO_MCP, TALLER  # noqa: E402
from tokens import contar  # noqa: E402

PUERTO = PUERTO_MCP
RUTA = "/mcp"
URL = f"http://127.0.0.1:{PUERTO}{RUTA}"
LIMITE_TOKENS = 500
VACIO = "Sin resultados."
SOLO_LECTURA = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)
INDICE = busqueda.Indice()
VERSIONES = TALLER / "servidor-versiones.jsonl"   # qué versión del protocolo usó cada petición (lo mira el paso 4)


# ------------------------------------------------------------------ paso 2: lo que devuelve cada tool
def recortar(texto: str, limite: int = LIMITE_TOKENS) -> str:
    """El texto, cortado para que no pase de `limite` tokens (con la marca de que se cortó)."""
    if contar(texto) <= limite:
        return texto
    marca = " [… recortado: la tool devuelve a lo más 500 tokens]"
    palabras = texto.split()
    lo, hi = 0, len(palabras)
    while lo < hi:                                          # la mayor cantidad de palabras que cabe con la marca
        m = (lo + hi + 1) // 2
        if contar(" ".join(palabras[:m]) + marca) <= limite:
            lo = m
        else:
            hi = m - 1
    return " ".join(palabras[:lo]) + marca


def _sesion(ctx: Context | None) -> str:
    """El id de la tarea, si el agente lo manda (cabecera x-dojo-sesion). No es identidad: solo agrupa el registro."""
    try:
        return ((ctx.headers if ctx else None) or {}).get("x-dojo-sesion", "")
    except Exception:  # noqa: BLE001
        return ""


def _anotar(oid: str, tool: str, expedientes: list[str], texto: str, ctx: Context | None, args: dict | None = None) -> str:
    """Anota la llamada en el registro (paso 7) y devuelve el texto tal cual. Mientras el paso 7 no está, no anota."""
    try:
        registro.anotar(oid, tool, expedientes, contar(texto), _sesion(ctx), args or {})
    except NotImplementedError:
        pass
    return texto


def _version(ctx: Context | None, tool: str) -> None:
    try:
        v = ctx.protocol_version if ctx else None
    except Exception:  # noqa: BLE001
        v = None
    with open(VERSIONES, "a") as f:
        f.write(json.dumps({"ts": round(time.time(), 3), "tool": tool, "version": v}) + "\n")


mcp = MCPServer("expedientes", version="1.0.0", instructions=(
    "Servidor de expedientes del despacho. Solo lectura. Cada resultado trae el expediente y la página de donde sale: "
    "cítalos tal cual. Lo que no está en un resultado no lo sabes."),
    token_verifier=VerificadorEntra(),
    auth=AuthSettings(issuer_url=emisor.emisor(), resource_server_url=URL, required_scopes=[emisor.ALCANCE],
                      validate_token_resource=False))   # la audiencia la revisa VerificadorEntra (el client ID de la API, no una URL)


# --- las tres tools
@mcp.tool(name="buscar_expedientes", annotations=SOLO_LECTURA, description=(
    "Busca en los expedientes del despacho que la persona puede ver. Devuelve hasta 3 extractos, cada uno con su "
    "expediente y su página. consulta: palabras a buscar (por ejemplo «penalización por retraso EXP-0412»). "
    "cliente: opcional, el nombre del cliente para buscar solo en sus expedientes."))
async def buscar_expedientes(consulta: str, cliente: str | None = None, ctx: Context | None = None) -> str:
    oid, grupos = quien()
    _version(ctx, "buscar_expedientes")
    if not consulta or not consulta.strip():
        return _anotar(oid, "buscar_expedientes", [], "Error: la consulta viene vacía. Escribe qué buscar.", ctx, {"consulta": consulta})
    hits = INDICE.buscar(consulta, grupos, cliente=cliente, n=3)     # la ACL se aplica dentro de la búsqueda
    if not hits:
        return _anotar(oid, "buscar_expedientes", [], VACIO, ctx, {"consulta": consulta, "cliente": cliente})
    lineas = [f"{e['id']} · página {p['pagina']} · {e['titulo']} ({e['cliente']}): {busqueda.extracto(p['texto'], consulta)}"
              for _, e, p in hits]
    texto = recortar("\n".join(lineas))
    return _anotar(oid, "buscar_expedientes", _devueltos(texto), texto, ctx, {"consulta": consulta, "cliente": cliente})


def _devueltos(texto: str) -> list[str]:
    """Los expedientes que de verdad salieron en el resultado, ya recortado: si el recorte dejó fuera un extracto, el
    registro no dice que se devolvió (para auditar «quién leyó qué», un id de más es un falso positivo)."""
    return sorted(set(re.findall(r"\b(EXP-\d{4}) · página", texto)))


def _no_encontre(expediente: str, pagina: int) -> str:
    return f"No encontré la página {pagina} del expediente {expediente}."


@mcp.tool(name="leer_pagina", annotations=SOLO_LECTURA, description=(
    "Lee una página de un expediente. expediente: el id, como EXP-0412. pagina: el número de página (empieza en 1). "
    "Úsala después de buscar_expedientes, con un expediente y una página que ya te salieron."))
async def leer_pagina(expediente: str, pagina: int, ctx: Context | None = None) -> str:
    oid, grupos = quien()
    _version(ctx, "leer_pagina")
    exp = str(expediente).strip().upper()
    r = INDICE.pagina(exp, int(pagina))
    if r is None or not permitido(r[0], grupos):                  # lo prohibido se contesta igual que lo que no existe
        return _anotar(oid, "leer_pagina", [], _no_encontre(exp, pagina), ctx, {"expediente": exp, "pagina": pagina})
    e, p = r
    texto = recortar(f"{e['id']} · página {p['pagina']} de {len(e['paginas'])} · {e['titulo']} ({e['cliente']})\n{p['texto']}")
    return _anotar(oid, "leer_pagina", [e["id"]], texto, ctx, {"expediente": exp, "pagina": pagina})


@mcp.tool(name="comparar_clausulas", annotations=SOLO_LECTURA, description=(
    "Compara la cláusula de penalización por retraso de 2 a 5 páginas que ya leíste o que te salieron en una búsqueda. "
    "referencias: lista de {\"expediente\": \"EXP-0412\", \"pagina\": 7}. Devuelve una línea por referencia con el % "
    "por día, el tope y los días de gracia, leídos del texto por código (sin inventar nada)."))
async def comparar_clausulas(referencias: list[dict], ctx: Context | None = None) -> str:
    oid, grupos = quien()
    _version(ctx, "comparar_clausulas")
    if not isinstance(referencias, list) or not 2 <= len(referencias) <= 5:
        return _anotar(oid, "comparar_clausulas", [], "Error: manda de 2 a 5 referencias {expediente, pagina}.", ctx,
                       {"referencias": referencias})
    lineas = []
    for ref in referencias:
        exp, pag = str(ref.get("expediente", "")).strip().upper(), ref.get("pagina")
        r = INDICE.pagina(exp, int(pag)) if str(pag).isdigit() else None
        if r is None or not permitido(r[0], grupos):
            lineas.append(_no_encontre(exp, pag))
            continue
        e, p = r
        c = busqueda.pena(p["texto"])
        if c is None:
            lineas.append(f"{e['id']} · página {p['pagina']}: esa página no trae una cláusula de pena con porcentaje.")
        else:
            gracia = ("1 día de gracia" if c["dias_gracia"] == 1 else f"{c['dias_gracia']} días de gracia" if c["dias_gracia"]
                      else "sin días de gracia")
            lineas.append(f"{e['id']} · página {p['pagina']}: {c['pct_dia']} % por día de retraso, tope {c['tope']} %, {gracia}.")
    texto = recortar("\n".join(lineas))
    return _anotar(oid, "comparar_clausulas", _devueltos(texto), texto, ctx, {"referencias": referencias})
# --- fin de las tres tools


# ------------------------------------------------------------------ viene dado: servirlo
def app():
    return mcp.streamable_http_app(streamable_http_path=RUTA, host="127.0.0.1")


if __name__ == "__main__":
    TALLER.mkdir(exist_ok=True)
    print(f"servidor MCP de expedientes en {URL} (Ctrl+C para pararlo)", flush=True)
    uvicorn.run(app(), host="127.0.0.1", port=PUERTO, log_level="warning")
