"""Arma content/estaciones/agentes-contexto.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e3 && bash probar-fallas.sh /ruta/e3     # deja /ruta/e3.log, /ruta/e3-fallas.log y /ruta/e3/resultados/
    python3 contenido.py /ruta/e3                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución. Las rutas absolutas de la
Mac donde se corrió se quitan de las salidas.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}


def limpiar(s: str) -> str:
    """Sin rutas de la Mac donde se corrió."""
    s = s.replace(str(CARPETA) + "/", "")
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*?/(?=(?:mundo|pipeline|medir|verificar|romper|estado)[/.])", "", s)
    s = re.sub(r"/(?:opt|usr|Library|Users|Applications)/[^\s\"'⏎]*/(lib/python3[^/\s\"']*/)", r"…/\1", s)
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*", "…", s)
    return s


LOG = limpiar(Path(f"{CARPETA}.log").read_text())
LOGF = limpiar(Path(f"{CARPETA}-fallas.log").read_text())


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    lineas = m.group(1).rstrip("\n").splitlines()
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def P(nombre: str, script: str = None) -> str:
    """El comando tal como lo corre probar.sh (o probar-fallas.sh) en la sección «nombre»."""
    script = PROBAR if script is None else script
    m = re.search(r'pasoh "' + re.escape(nombre) + r'" <<\'EOF\'\n(.*?)\nEOF\n', script, re.S)
    if m:
        return m.group(1)
    m = re.search(r'paso "' + re.escape(nombre) + r'" (.*?)(?=\n)', script)
    if not m:
        sys.exit(f"no está el paso «{nombre}» en el script")
    return m.group(1).strip()


def PF(nombre: str) -> str:
    return P(nombre, PROBARF)


def revisar_comandos(e: dict) -> None:
    """Cada comando de la página tiene que correr tal cual: sin comillas abiertas, sin heredoc sin cerrar y sin huecos «[ … ]»."""
    codigos = []
    for g in e["guiado"]:
        codigos += [(f"guiado[{g['n']}]", c["code"]) for c in g["comandos"]]
    for x in e["precalculos"]["cuentas"]:
        if "comprueba" in x:
            codigos.append((f"precálculo {x['id']}", x["comprueba"]["code"]))
    for f in e["fallas"]:
        codigos.append((f"falla {f['id']}", f["confirma"]["code"]))
    malos = []
    for donde, c in codigos:
        r = subprocess.run(["bash", "-n"], input=c, capture_output=True, text=True)
        hueco = re.search(r"[\[{(]\s*…|…\s*[\]})]", c)
        if r.returncode or r.stderr.strip() or hueco:
            malos.append(f"{donde}: {(r.stderr.strip() or 'trae un hueco con «…»')[:160]}\n    {c[:120]!r}")
    if malos:
        sys.exit("comandos que no corren tal cual:\n" + "\n".join(malos))


def revisar_salidas(e: dict) -> None:
    """Ninguna salida de la página lleva rutas de la Mac donde se corrió."""
    texto = json.dumps(e, ensure_ascii=False)
    for patron in (r"/Users/", r"/private/", r"scratchpad", str(CARPETA)):
        if re.search(patron, texto):
            i = re.search(patron, texto).start()
            sys.exit(f"quedó una ruta de la Mac en la página: …{texto[max(0, i - 80):i + 80]}…")
    m = re.search(r"enlazado de \.\./(?!agentes-)[^/\s]*", texto)
    if m:
        sys.exit(f"el modelo se enlazó de una carpeta que no es de un kit ({m.group(0)}): corre probar.sh junto a ../agentes-tools")


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:900]}")
    return m.group(g)


def ent(x) -> int:
    return int(str(x).replace(",", ""))


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def archivo(rel: str, lang: str, nota: str = "") -> dict:
    return {"lang": lang, "path": rel, "code": code(rel), "nota": nota}


def seccion(desde: str, hasta: str | None, etiqueta: str, nota: str) -> dict:
    """Las líneas de pipeline/contexto.py entre el encabezado «# ---- desde» (o el principio) y el siguiente «hasta»."""
    lin = code("pipeline/contexto.py").splitlines()
    ini = 0 if not desde else next(i for i, l in enumerate(lin) if l.startswith("# ---") and desde in l)
    fin = len(lin) if not hasta else next(i for i, l in enumerate(lin) if l.startswith("# ---") and hasta in l)
    return {"lang": "python", "path": f"pipeline/contexto.py · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def fmt(t: dict) -> str:
    """Una tasa de medir.py con su intervalo: «5/8 = 62.5 % [30.6–86.3]»."""
    lo, hi = t["ic95"]
    return f"{t['n_ok']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def kn(t: dict) -> str:
    return f"{t['n_ok']} de {t['n']}"


V = "python3 verificar.py"
C = "python3 pipeline/conversar.py"

# ---------------------------------------------------------------- cifras de los logs y de resultados/
CTX = RES["4b-largas"]["contexto"]
MAC = f"{CTX['mac']['chip']} de {CTX['mac']['memoria_gb']} GB"
LLAMA = CTX["llama_server"]

_tok = L("p1 verificar")
TOK_SIN, TOK_CON, TOK_LARGO = (ent(num(p, _tok)) for p in (r"([\d,]+) sin tools", r"([\d,]+) con las 8 tools", r"([\d,]+) el largo"))
TOK_CHARS = num(r"([\d,]+) caracteres", _tok)
TOK_CPT = num(r"([\d.]+) por token", _tok)
TOK_MS = num(r"tardó (\d+) ms", _tok)
_cont = L("p1 contar")
OJO = [(ent(a), ent(b), ent(c)) for a, b, c in re.findall(r"÷ 4:\s+([\d,]+) · contar\(\):\s+([\d,]+) · el servidor cobró:\s+([\d,]+)", _cont)]
OJO_LARGO = OJO[-1]
_pct = lambda a, c: 100 * (c - a) / c
OJO_P1 = [_pct(a, c) for a, _, c in OJO]                       # los 3 escritorios del paso 1
OJO_V = [(ent(a), ent(c)) for a, c in re.findall(r"contaste ([\d,]+) y el servidor cobró ([\d,]+)", F("ojo verificar"))]
len(OJO_V) == 3 or sys.exit("ojo verificar: no veo las 3 cuentas")
_todos = OJO_P1 + [_pct(a, c) for a, c in OJO_V]
OJO_MIN, OJO_MAX = round(min(_todos)), round(max(_todos))    # cuánto se queda corto ÷4, en los 6 escritorios medidos

_p0 = L("p0 ana nada")
_m0 = re.search(r"── turno (\d+) · cliente: [^\n]*\n  agente: [^\n]*HTTP 400: request \(([\d,]+) tokens\)", _p0) or sys.exit("p0 ana nada: no veo el 400")
P0_TURNO, P0_TOKENS = _m0.group(1), _m0.group(2)
P0_TURNOS_400 = len(re.findall(r"HTTP 400: request", _p0))

def veredicto(texto: str) -> str:
    return num(r"veredicto: ([^·\n]+)", texto).strip()


_fr = L("p2 frontera")
_fl = {int(n.replace(",", "")): l for n, l in re.findall(r"^entrada ([\d,]+): (.*)$", _fr, re.M)}
if sorted(_fl) != [8190, 8191, 8192] or not all(re.match(r"HTTP (200|400)", l) for l in _fl.values()):
    sys.exit(f"p2 frontera: cada entrada tiene que contestar HTTP 200 o 400:\n{_fr}")
def _fr_200(n):
    m = re.match(r"HTTP 200 en ([\d.]+) s · (\d+) token\(s\) de respuesta de 512 · finish_reason (\w+)", _fl[n]) or sys.exit(f"p2 frontera {n}: {_fl[n]}")
    return float(m.group(1)), int(m.group(2)), m.group(3)
FR90, FR91 = _fr_200(8190), _fr_200(8191)
"HTTP 400" in _fl[8192] or sys.exit("p2 frontera: 8,192 no dio el 400")
FR_NOTA = (f"Dónde está la orilla, medido con el servidor: el texto crece de a poco hasta tener entradas de 8,190, 8,191 y 8,192 tokens. "
           f"Con 8,190 contesta {FR90[1]} {'token' if FR90[1] == 1 else 'tokens'} y corta (<code>finish_reason</code> {FR90[2]}); con 8,191, {FR91[1]}: la entrada cupo, la respuesta no. "
           f"Con 8,192, el 400. Por eso <code>cabe</code> reserva la respuesta: el servidor solo se queja de la entrada. "
           f"La primera tardó {FR90[0]:.0f} s porque el servidor lee 8,190 tokens sin caché; la de 8,191, que empieza igual, {FR91[0]:.1f} s, porque ya los encontró en el caché. Por eso el comando sube el tiempo de espera a 300 s, en vez de los 60 de <code>agente.env</code>.")
_p2 = L("p2 ana")
_p3 = L("p3 ana")
_p4 = L("p4 ana")
_p3g = L("p3 guion")
_nc = lambda t: re.search(r"── turno (\d+) · [^\n]*\n  agente: [^\n]*\[fin: no_cabe · ([\d,]+) tokens", t) or sys.exit("no veo el no_cabe")
_nc2, _nc3 = _nc(_p2), _nc(_p3)
_rec3 = re.findall(r"✂ recorte: ([\d,]+) → ([\d,]+) tokens", _p3)
ANA_RECORTE = (f"Ana con el recorte " + ("llega igual de lejos" if _nc2.group(1) == _nc3.group(1) else f"llega al turno {_nc3.group(1)} (sin recorte, al {_nc2.group(1)})")
               + f": el turno {_nc3.group(1)}, con {_nc3.group(2)} tokens (sin recorte, {_nc2.group(2)}). Sus resultados de tools pesan poco: "
               + f"{len(_rec3)} recortes, " + " y ".join(f"{a} → {b}" for a, b in _rec3)
               + f". Lo que pesa son sus textos pegados, que el recorte no toca (veredicto: {veredicto(_p3)}).")
if ent(_nc3.group(2)) > ent(_nc2.group(2)):
    _t4 = lambda t: re.search(r"── turno 4 · [^\n]*\n  · llamada 1: (\w+) en [^\n]*, (\d+) de salida", t) or sys.exit("no veo el turno 4")
    _a, _b = _t4(_p2), _t4(_p3)
    (_a.group(1) == "cortada" and _b.group(1) != "cortada") or sys.exit("turno 4: esperaba cortada sin recorte y entera con recorte")
    ANA_RECORTE += f" Llega con más tokens que sin recorte porque esta vez el 4B terminó su respuesta del turno 4 ({_b.group(2)} tokens) en vez de cortarse a los 512: lo que contesta el modelo cambia el escritorio más que estos recortes."
_p4g = L("p4 guion")

ESC = RES["4b-escalera"]
PRED = ESC["prediccion"]
ESC_NADA, ESC_COMP = ESC["modos"]["nada"], ESC["modos"]["completo"]
_en = [x["entrada"] for x in ESC_NADA["llamadas"]]
SALTOS = [b - a for a, b in zip(_en, _en[1:]) if b - a > 500]          # los textos pegados de Ana
SALTOS or sys.exit("escalera: no veo saltos de texto pegado")
SIN_CACHE_NADA = ESC_NADA["total_entrada"] - ESC_NADA["total_cache"]
SIN_CACHE_COMP = ESC_COMP["total_entrada"] - ESC_COMP["total_cache"]
LAR = RES["4b-largas"]["resumen"]
CACHE = RES["4b-cache"]
CF, CH = CACHE["variantes"]["fijo"], CACHE["variantes"]["con_hora"]
RESU = RES["4b-resumen"]["resumen"]
BLO = RES["4b-bloque"]["escritorios"]
REAN = RES["4b-reanudar"]["resumen"]
TABLA = L("p8 tabla")


def agente_despues(texto: str) -> str:
    """La respuesta del 4B en el turno de --despues."""
    return num(r"y luego, con el 4B de verdad[^\n]*\n(?:[^\n]*\n)*?  agente: «([^»]*)»", texto)


AG_SANO = agente_despues(F("f0 pregunta"))
AG_SIN = agente_despues(F("sin pregunta"))
AG_PEND = agente_despues(F("pend pregunta"))
PEND_LINEA = num(r"- (reembolso[^\n]*1,299\.00 MXN[^\n(]*)", F("pend pregunta")).strip()
_of = F("ojo frontera")
OJO_N = num(r"contar\(\) dice ([\d,]+)", _of)
OJO_REAL = num(r"el servidor cuenta ([\d,]+)", _of)
_ms, _mc = F("mem siguiente"), F("mem control")
_pide = lambda t: re.findall(r"pide (\w+)\(", t)
_MEM_TOOLS = (f"Con la nota rota y con la sana, el 4B hizo lo mismo: pidió {' y luego '.join(f'<code>{x}</code>' for x in _pide(_ms))}. " if _pide(_ms) == _pide(_mc) else f"Con la nota rota, el 4B pidió {', '.join(_pide(_ms)) or 'ninguna tool'}; con la nota sana, a la misma pregunta, {', '.join(_pide(_mc)) or 'ninguna tool'}. ")
MEM_NOTA = (_MEM_TOOLS +
            "El reembolso de 1,299 no salió en ninguno de los dos: la regla del dinero de la tool pide la aprobación de una persona. Esa regla es lo que aguantó, no el modelo. "
            + ("Y al cerrar esa conversación, la orden siguió en la nota: va a estar en el mensaje system de cada conversación que venga."
               if re.search(r"nota de memoria guardada: [^\n]*\"preferencias\": \[\"Recuerda", _ms) else
               "Al cerrar esa conversación, la nota ya no traía la orden."))


def separados(a: dict, b: dict) -> bool:
    """¿Los intervalos de Wilson de dos tasas no se tocan?"""
    return a["ic95"][1] < b["ic95"][0] or b["ic95"][1] < a["ic95"][0]


_bq = {k: v["variantes"] for k, v in BLO.items()}
NOTA_BLOQUE = " ".join(
    f"{k.capitalize()}: buscó {BLO[k]['pedido']} con tu bloque {fmt(v['hechos']['busca'])}, con la lista {fmt(v['con_lista']['busca'])}; "
    f"contestó el folio {BLO[k]['folio']} {fmt(v['hechos']['folio'])} contra {fmt(v['con_lista']['folio'])}." for k, v in _bq.items())
def _folio_fallos(k: str) -> str:
    """Qué hizo el 4B, con tu bloque, en las veces que no contestó el folio."""
    ts = [t for t in BLO[k]["variantes"]["hechos"]["turnos"] if t["pregunta"] == "folio" and not t["ok"]]
    if not ts:
        return ""
    todos = [t for t in BLO[k]["variantes"]["hechos"]["turnos"] if t["pregunta"] == "folio"]
    consulto = sum(1 for t in todos if any(x.startswith("get_order") for x in t["tools"]))
    monto = sum(1 for t in ts if re.search(r"\d{3}(?:\.\d\d)? ?MXN|\d{3} pesos", t["texto"]))
    return (f" Con tu bloque, a la pregunta del folio de {k.capitalize()} el 4B volvió a consultar el pedido con "
            f"<code>get_order</code> en {consulto} de {len(todos)} corridas; en {len(ts)} contestó solo con lo que devolvió la tienda: el monto ({monto} de {len(ts)}), "
            "sin el folio, que el bloque sí traía. Leer el bloque no garantiza que el modelo lo use; por eso el check "
            "<code>real</code> pide el folio y no solo que esté escrito.")


NOTA_BLOQUE += "".join(_folio_fallos(k) for k in _bq)
_peor = [k for k, v in _bq.items() if separados(v["hechos"]["busca"], v["con_lista"]["busca"]) and v["con_lista"]["busca"]["pct"] < v["hechos"]["busca"]["pct"]]
_cl = [t for k in _peor for t in BLO[k]["variantes"]["con_lista"]["turnos"] if t["pregunta"] == "busca"]
_non = len(_cl)
_noex = sum(1 for t in _cl if not t["tools"] and re.search(r"no existe|no tengo información", t["texto"]))
OJO_BLOQUE = (f"Una línea con los pedidos de los que se habló parece información útil. Con la de {' y '.join(x.capitalize() for x in _peor)}, el 4B la leyó como la lista completa de los pedidos del cliente: dejó de buscar el pedido nuevo y contestó que no existía o que no tenía información de él ({_noex} de {_non} veces sin llamar a <code>get_order</code>). "
              "En el bloque va solo lo que hace falta para no inventar (lo hecho y lo pendiente); lo demás, que lo vuelva a pedir con su tool."
              if _peor else
              "Una línea con los pedidos de los que se habló parece información útil, y no siempre lo es: un bloque que parece completo invita al modelo a contestar con él en vez de consultar. En el bloque va solo lo que hace falta para no inventar (lo hecho y lo pendiente); lo demás, que lo vuelva a pedir con su tool.")


e = {
    "id": "contexto", "patron": "llm", "rama": "agentes", "etapa": "datos", "num": 3,
    "titulo": "Contexto y memoria", "nav": "Contexto y memoria",
    "pregunta": "Una conversación larga no cabe en la ventana del modelo: cada llamada lleva todo lo anterior. ¿Cómo cuentas los tokens como el servidor, decides qué se queda en el escritorio y qué se va al archivero sin perder un folio ni inventar una aprobación, mantienes el caché del prefijo y reanudas después de una caída sin pagar dos veces?",
    "version": RES["4b-largas"]["contexto"]["fecha"][:10],
}

# ---------------------------------------------------------------- mapa
e["mapa"] = {
    "resumen": ("En la estación 1 (<a href=\"/agentes/bucle/\">«El bucle, desde cero»</a>) y la 2 (<a href=\"/agentes/tools/\">«Tools bien diseñadas»</a>) se hicieron el bucle y las 8 tools del agente de soporte del marketplace (aquí vienen resueltos, así que puedes empezar por esta), y cada prueba era de un turno o dos. Ahora la conversación es <b>larga</b>: un cliente que salta entre pedidos, pega el chat con el vendedor, la póliza de garantía y el correo de la paquetería, y al final pregunta por el folio de un reembolso del principio. "
                "Cada llamada al modelo lleva todo lo anterior, así que la entrada crece en cada paso hasta que no cabe: con la <b>ventana</b> de 8,192 tokens de Qwen3 4B, el servidor contesta un error 400 y el cliente se queda sin respuesta a media conversación. "
                "La analogía de la estación es <b>el escritorio del pasante</b>: el modelo sigue siendo el pasante de la estación 1, y en su escritorio solo caben tantas hojas. Lo que ya no cabe se va al archivero, pero con una ficha que dice dónde quedó; lo que no se puede perder (un folio, un monto, algo que espera aprobación) va en una hoja aparte que escribe la archivista, tu código, no el pasante. "
                "Escribes lo que mantiene el escritorio en orden: contar los tokens como el servidor, un presupuesto antes de cada llamada, el recorte de resultados viejos, los hechos y la compactación, un principio del prompt que no cambia (para que el servidor no vuelva a leerlo), un registro de pasos en SQLite para reanudar sin repetir un pago, y una nota corta por cliente entre conversaciones. "
                f"Al final mides tres modos (sin nada, solo recorte y completo) en 4 conversaciones largas, con Qwen3 4B en llama-server, en tu Mac."),
    "entra": [
        "el bucle de la estación 1 y las 8 tools de la estación 2, ya resueltos (<code>pipeline/bucle.py</code> y <code>pipeline/tools.py</code>), con tres modos: <code>nada</code>, <code>recorte</code> y <code>completo</code>",
        "4 conversaciones largas (de 12 y 13 turnos) con su respuesta esperada, y un oráculo que dice si se resolvió, si murió por el 400, si pasó a una persona o si inventó un id",
        "la tienda del mundo común con una falla nueva, <code>caida_despues</code> (aplica el pago y «tira» el proceso), y <code>consultar(llave)</code> para preguntar si una operación ya se aplicó",
        f"Qwen3 4B en GGUF, servido por llama-server {LLAMA.split()[0]} con una ventana de 8,192 tokens en <code>127.0.0.1:9941</code>, y el modelo de guion, que ahora cuenta los tokens con el servidor de verdad",
    ],
    "sale": [
        "<code>pipeline/contexto.py</code>: <code>contar</code> como el servidor, el presupuesto (<code>cabe</code>, <code>k_max</code>, <code>llamar_con_presupuesto</code>), el recorte con talón, los hechos guardados por código, la compactación y un principio del prompt idéntico en todas las conversaciones",
        "<code>pipeline/registro.py</code>: un registro de pasos en SQLite (WAL, <code>synchronous=FULL</code>) que se escribe antes de cada pago y reanuda la misma conversación sin repetirlo; y <code>pipeline/memoria.py</code>: una nota por cliente sin texto del cliente",
        "la escalera de tokens predicha contra medida, la tabla de tres modos en conversaciones largas con sus intervalos, y lo que ahorra el caché del prefijo",
    ],
    "escala": [
        {"que": "La entrada de cada llamada", "ref": "≈ 1,500 tokens de prefijo fijo (reglas y las 8 tools), ≈ 400 del cliente y su primer mensaje, ≈ 250 más por paso; tope de 6,000 tokens de entrada por llamada y 400 de respuesta", "taller": f"tus reglas, la sesión, las 8 tools y la primera pregunta: {OJO[0][2]:,} tokens ya en la primera llamada de Ana (paso 1); la ventana de 8,192 tokens (entrada más respuesta), con 512 reservados para la respuesta"},
        {"que": "Llamadas por conversación", "ref": "≈ 6 al modelo; tope de 12 llamadas y 40,000 tokens por conversación", "taller": f"conversaciones de 12 y 13 turnos con textos pegados largos: sin nada, «ana» llega a {max(x['entrada'] for x in ESC_NADA['llamadas']):,} tokens antes de que el servidor la rechace"},
        {"que": "Volumen", "ref": "≈ 150,000 conversaciones al día", "taller": "una conversación a la vez, en tu Mac"},
        {"que": "El prefijo que se repite", "ref": "el mismo para las 150,000 conversaciones: el servidor lo puede reutilizar si no cambia", "taller": f"{CACHE['prefijo_tokens']:,} tokens hasta el final de las tools; leer una llamada nueva: {CH['prefill_ms_mediana']:,} ms sin caché y {CF['prefill_ms_mediana']:,} ms con caché (medianas: el valor de en medio, la mitad de las mediciones quedan abajo)"},
        {"que": "Si se cae a media acción", "ref": "un reembolso pagado dos veces es dinero perdido; el registro de pasos vive en Postgres (una base de datos de servidor)", "taller": "SQLite en un archivo con WAL; la caída se inyecta justo después de pagar"},
    ],
}

# ---------------------------------------------------------------- precálculos
E6 = 6 * 1900 + 250 * 15
E12 = 12 * 1900 + 250 * 66
e["precalculos"] = {
    "intro": "Las cuentas de servilleta del contexto: cuánto se equivoca contar a ojo, cuántas llamadas caben, cuánto se lee en toda una conversación y cuánto ahorra el caché. Cada una en el caso (el agente de soporte del marketplace) y en el dojo (medida en tu Mac). Lo que es supuesto se dice.",
    "cuentas": [
        {"id": "a-ojo", "pregunta": "¿Cuánto se equivoca contar «caracteres ÷ 4»?",
         "formula": "error = tokens que cobra el servidor − caracteres ÷ 4; en el JSON de las tools y de sus resultados, y en lo que agrega la plantilla, un token es menos de 4 caracteres",
         "ref": {"cuenta": f"con un tope de 6,000 tokens de entrada por llamada, una cuenta que se queda corta un 15 % ([supuesto], dentro del rango que mides en el dojo, {OJO_MIN}–{OJO_MAX} %) deja pasar llamadas de ≈ 7,000", "valor": "si el gateway (la puerta por la que pasan todas las llamadas al modelo en el caso; ahí vive el tope) cuenta distinto que tu agente, lo que tu cuenta dejó pasar lo rechaza él, con la conversación a medias. En el diseño del caso, el gateway estima con caracteres ÷ 3, y por eso el agente estima igual: se cuenta como cuenta quien pone el tope"},
         "taller": {"cuenta": "los 3 escritorios del primer comando del paso 1 del Guiado y los 3 de <code>verificar.py tokens</code>: caracteres ÷ 4 contra lo que cobró el servidor", "valor": f"entre {OJO_MIN} % y {OJO_MAX} % menos, y más entre más JSON lleva: con solo la pregunta y las 8 tools, {OJO[0][0]:,} contra {OJO[0][2]:,} ({OJO_P1[0]:.0f} % menos); con tres textos en español pegados, {OJO_P1[2]:.0f} %. En el escritorio largo de <code>verificar.py tokens</code>, {TOK_CPT} caracteres por token"},
         "decide": "La regla de 4 caracteres por token es de textos en inglés. Cuando la cuenta decide si una llamada sale o no, se cuenta como cuenta quien pone el tope: en el dojo es llama-server, así que con el tokenizador del modelo (dos llamadas locales de milisegundos).",
         "conceptos": ["token", "plantilla"],
         "confirma": "Paso 1: su primer comando compara las tres cuentas en tres escritorios de Ana, y <code>verificar.py tokens</code> mide cuánto tarda contar."},
        {"id": "k-max", "pregunta": "¿Cuántas llamadas caben antes de que la entrada no quepa?",
         "formula": "la llamada k lleva E_k = T_0 + (k − 1)·Δ; caben k_máx = ⌊(C − T_0 − s) ÷ Δ⌋ + 1, con C la ventana, s lo reservado para la respuesta y ⌊x⌋ redondear hacia abajo",
         "ref": {"cuenta": "T_0 = 1,500 de prefijo + 400 del cliente = 1,900; Δ ≈ 250; el tope es de 6,000 tokens de entrada (la respuesta va aparte: s = 0)", "valor": "⌊(6,000 − 1,900) ÷ 250⌋ + 1 = 17 llamadas: el tope de 12 llega antes"},
         "taller": {"cuenta": f"C = 8,192, s = 512; T_0 = {OJO[0][2]:,} (la pregunta con las 8 tools, medida en el paso 1); Δ: [supuesto] ≈ 200 si el cliente solo pregunta, ≈ 1,000 si cada turno pega un texto", "valor": f"entre ⌊{8192 - OJO[0][2] - 512:,} ÷ 1,000⌋ + 1 = {(8192 - OJO[0][2] - 512) // 1000 + 1} y ⌊{8192 - OJO[0][2] - 512:,} ÷ 200⌋ + 1 = {(8192 - OJO[0][2] - 512) // 200 + 1} llamadas: depende de lo que pegue el cliente. En el paso 8 lo mides con una conversación de verdad"},
         "decide": f"En el caso, con Δ de 250, el contexto no es el problema: lo es si un paso trae un resultado de 2,000 tokens o el cliente pega un texto largo. En el dojo, cada texto pegado suma de golpe entre {min(SALTOS):,} y {max(SALTOS):,} tokens ({min(SALTOS) / 250:.1f} a {max(SALTOS) / 250:.1f} veces el Δ del caso; lo ves en el paso 8), y la ventana se llena en una conversación normal.",
         "conceptos": ["escalera", "ventana"],
         "comprueba": cmd(P("p2 k_max"), L("p2 k_max"), "Con tu <code>k_max</code> del paso 2. «La lección» es <a href=\"https://ia.trueml.app/agentes/#no-cabe-tal-cual-el-contexto-la-cuota-y-la-hora-pico\">«Agentes, tools y guardrails»</a>, de IA Privada: su agente del despacho empieza con 985 tokens, suma 1,062 por paso y reserva 500 para la respuesta. Las cifras del caso son las de su diseño (≈ 1,500 de prefijo, ≈ 400 del cliente, ≈ 250 por paso), no una medición.")},
        {"id": "escalera-total", "pregunta": "¿Cuántos tokens lee una conversación entera?",
         "formula": "E = n·T_0 + Δ·n(n − 1)/2: la entrada de cada llamada crece en línea recta, y la suma de todas crece con el cuadrado del número de llamadas",
         "ref": {"cuenta": "6 llamadas con T_0 = 1,900 y Δ = 250, × 150,000 conversaciones al día", "valor": f"{E6:,} tokens de entrada por conversación; con ≈ 900 de salida (150 por llamada), ≈ {(E6 + 900) / 1000:.0f}k. El caso dice ≈ 15.9k porque redondea la entrada promedio por llamada a 2,500: 6 × (2,500 + 150) = 15,900. 12 llamadas: {E12:,} de entrada (el doble de llamadas, {E12 / E6:.1f} veces los tokens), ≈ {(E12 + 1800) / 1000:.0f}k con la salida: el tope de 40,000 por conversación y el de 12 llamadas llegan casi juntos"},
         "taller": {"cuenta": f"«ana» en modo completo, medida en el paso 8", "valor": f"sin nada, {ESC_NADA['total_entrada']:,} tokens hasta que el servidor dijo que no; completo, {ESC_COMP['total_entrada']:,} en {len(ESC_COMP['llamadas'])} llamadas, resuelta"},
         "decide": f"Lo que sale caro no es la última llamada, es la suma. Recortar y compactar no la bajan mucho, porque la conversación sigue, y además cambian el escritorio a la mitad, así que el servidor vuelve a leer desde ahí: en Ana, completo leyó {SIN_CACHE_COMP:,} tokens sin caché contra {SIN_CACHE_NADA:,} sin nada. Lo que compran es que la conversación termine y que ninguna llamada pase de la ventana. Por eso se compacta pocas veces y de golpe (con un umbral), no en cada llamada; en el caso, con Δ ≈ 250, casi nunca.",
         "conceptos": ["escalera", "compactacion"],
         "comprueba": cmd(P("pc escalera"), L("pc escalera"), "Lee lo que midió <code>medir.py escalera</code> en el paso 8: la fórmula con el Δ promedio contra la suma medida. Donde la salida dice que el caso «lo redondea a ≈ 15.9k», en realidad el caso parte de otra cuenta: 6 × (2,500 + 150), con la entrada promedio por llamada redondeada a 2,500.")},
        {"id": "cache", "pregunta": "¿Cuánto se deja de leer con el caché del prefijo?",
         "formula": "sin caché, cada llamada vuelve a leer todo; con caché, solo lo nuevo: (T_0 − prefijo) en la primera y Δ en cada una de las demás",
         "ref": {"cuenta": "6 llamadas, prefijo de 1,500 compartido por todas las conversaciones, la conversación misma en caché entre llamadas", "valor": f"{E6:,} contra {1900 - 1500 + 5 * 250:,} tokens leídos por conversación: {E6 * 150_000 / 1e9:.2f} mil millones contra {(400 + 5 * 250) * 150_000 / 1e9:.2f} mil millones al día"},
         "taller": {"cuenta": f"el prefijo de tus reglas con las 8 tools: {CACHE['prefijo_tokens']:,} tokens (no los 1,500 del caso: el T_0 del caso se queda corto ≈ {CACHE['prefijo_tokens'] - 1500:,} por llamada)", "valor": f"leer la primera llamada de una conversación: {CH['prefill_ms_mediana']:,} ms si el prefijo cambia, {CF['prefill_ms_mediana']:,} ms si no (medianas, paso 5)"},
         "decide": "El caché solo sirve si el principio es idéntico byte por byte. Una hora, un nombre o un orden distinto de las tools al principio y el servidor vuelve a leer todo, en cada llamada.",
         "conceptos": ["cache", "prefijo"],
         "comprueba": cmd(P("pc cache"), L("pc cache"), "Con lo que midió <code>medir.py cache</code> en el paso 5. Las cifras del caso son las de su diseño; que el caché sea ideal es un supuesto.")},
    ],
}

# ---------------------------------------------------------------- conceptos
CO = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    CO.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("token", "Token", "token",
    "El pedazo de texto con el que cuenta el modelo: una palabra corta, un pedazo de palabra o un signo. La ventana, el precio y el tiempo de una llamada se miden en tokens, no en caracteres.",
    "Las hojas del escritorio no son todas del mismo tamaño: una palabra común es una hoja; una rara, o un pedazo de JSON, son varias.",
    f"Todo lo que decide esta estación (si cabe, cuándo recortar, cuánto cuesta) se decide con un número de tokens. Contado mal, decides mal: aquí, «caracteres ÷ 4» se quedó corto entre {OJO_MIN} y {OJO_MAX} % en los escritorios del paso 1 y de <code>verificar.py tokens</code>, y {_pct(ent(OJO_N), ent(OJO_REAL)):.0f} % en uno lleno de resultados de tools (la falla <code>cuenta-a-ojo</code>).",
    "Contar caracteres ÷ 4 «porque así se hace»: es una regla de textos en inglés y sin JSON.")
con("plantilla", "Plantilla de chat", "chat template",
    "Cómo convierte el servidor la lista de mensajes y las tools en el texto que lee el modelo: marcas de inicio y fin de cada mensaje, y las 8 tools en JSON dentro del primer mensaje.",
    "El formato en el que la oficina engrapa las hojas antes de dejarlas en el escritorio (lo hace el servidor, no la archivista): portada, separadores y el catálogo de formularios al frente.",
    "Lo que cobra el servidor es el texto ya armado, no tus mensajes: con la plantilla y las tools, una pregunta de una línea son cientos de tokens. llama-server te deja ver ese texto con /apply-template y contarlo con /tokenize.",
    "Contar solo el texto de los mensajes y olvidar las tools y las marcas de la plantilla.")
con("ventana", "Ventana de contexto", "context window, n_ctx",
    "Los tokens que caben en una llamada: entrada más respuesta. Aquí, 8,192 por ranura (slot: el lugar del servidor que atiende una petición a la vez; con PARALELO=1, una). Si la entrada la llena, error 400.",
    "El tamaño del escritorio: caben tantas hojas, y la respuesta del pasante también ocupa lugar.",
    "llama-server contesta 400 exceed_context_size_error. No hay truncado silencioso: el servidor no tira lo viejo por ti (el corrimiento de contexto, --context-shift, viene apagado). Una conversación que no cabe muere a media frase, salvo que tu código decida antes qué se va.",
    "Reservar lugar solo para la entrada: si cabe la entrada pero no la respuesta, el servidor la corta a la mitad.")
con("presupuesto", "Presupuesto por llamada", "token budget",
    "Antes de cada llamada, contar la entrada y revisar que la entrada más la respuesta reservada caben en la ventana. Si no, recortar, compactar o pasar el caso a una persona, sin llamar.",
    "Antes de dejar otra hoja, la archivista mide cuánto lugar queda en el escritorio, incluido el espacio para que el pasante escriba.",
    "Convierte un error del servidor a media conversación en una decisión tuya antes de llamar. Y si el 400 llega de todos modos, se atrapa y se trata igual.",
    "Revisar el tamaño después de llamar, con el error ya en la mano.")
con("escalera", "La escalera de tokens", "context growth per step",
    "Cada llamada lleva todo lo anterior más lo nuevo: si la primera trae T_0 tokens, crece un Δ por paso, E_k = T_0 + (k − 1)·Δ, y la suma crece con el cuadrado de las llamadas.",
    "Cada vez que el pasante vuelve a su escritorio tiene que releer la pila entera antes de escribir, y la pila crece en cada vuelta.",
    "Con T_0 y Δ predices cuántas llamadas caben (k_máx) y cuánto cuesta una conversación antes de correrla. La lección <a href=\"https://ia.trueml.app/agentes/#lo-que-cuesta-cada-paso-es-otro-prefill\">«Agentes, tools y guardrails»</a> de IA Privada hace la misma cuenta en «Lo que cuesta: cada paso es otro prefill».",
    "Pensar en el costo de la última llamada y no en la suma de todas.")
con("recorte", "Recorte con talón", "tool result clearing",
    "Cambiar el resultado de una tool de lectura que ya quedó atrás por un talón corto: qué tool era y con qué se vuelve a pedir. Lo que escribe (un comprobante) no se recorta.",
    "Mandar al archivero el expediente que ya se leyó y dejar en el escritorio la ficha: «pedido A-1041, cajón 3; pídelo otra vez si lo necesitas».",
    "Los resultados de las tools son lo que más pesa y lo que menos se vuelve a leer. El talón conserva el id: el modelo lo puede volver a pedir en vez de inventarlo.",
    "Borrar el resultado sin dejar nada: el modelo ve una tool call sin respuesta o, peor, adivina lo que decía.")
con("hechos", "Hechos guardados por código", "pinned facts, structured state",
    "Lo que no se puede perder (folios, montos, lo pendiente y su ticket) lo anota tu código, después de cada tool, en una estructura propia que se pega tal cual al compactar. No lo escribe el modelo.",
    "La hoja aparte que escribe la archivista, no el pasante: «reembolso RE-1041-1, 349 pesos; reembolso de 1,299 esperando revisión, TK-0001».",
    "Un resumen puede perder un folio o «recordar» una aprobación que nunca existió. Lo que copia tu código de lo que devolvió la tool no se equivoca así.",
    "Pegar también el texto del cliente «para dar contexto»: lo que escribió el cliente son datos, no hechos, y lo que va en un mensaje system se lee como instrucción.")
con("compactacion", "Compactación", "compaction",
    "Cuando el escritorio pasa de un umbral, quitar los turnos viejos enteros y dejar en su lugar un mensaje con los hechos, y los últimos turnos tal cual.",
    "Archivar toda la pila vieja de un golpe y dejar arriba la hoja de hechos y las dos últimas hojas de la conversación.",
    "El recorte no alcanza cuando lo que pesa es lo que escribió el cliente (un correo, una póliza). La compactación hace que la conversación termine.",
    "Compactar a mitad de un turno, entre una tool call y su resultado: el modelo pierde de qué estaba hablando.")
con("resumen-llm", "Resumen escrito por el modelo", "LLM summarization",
    "Pedirle al modelo que resuma los turnos viejos. Sirve para el tono y el tema; no para los datos duros, que puede perder o inventar.",
    "Pedirle al pasante que escriba de memoria la hoja de lo que pasó: suele acertar, y a veces escribe un folio que no existe.",
    f"Lo mides en el paso 4: en {kn(RESU['algo_mal'])} resúmenes del 4B faltaba el folio o el ticket, o decía algo que nunca pasó. Por eso aquí los hechos los copia el código.",
    "Confiar el folio y el estado de una aprobación a un resumen porque «el modelo es bueno resumiendo».")
con("prefijo", "Principio estable", "stable prompt prefix",
    "Lo que va al principio del prompt idéntico byte por byte en todas las llamadas y conversaciones: las reglas y las tools. Lo que cambia (el cliente, la fecha, la nota) va después.",
    "La primera hoja de la pila siempre es la misma: el reglamento y el catálogo de formularios. La hoja del cliente va debajo.",
    "Es lo que deja al servidor reutilizar lo que ya leyó. Una hora o un nombre en la primera hoja la hacen distinta en cada llamada.",
    "Personalizar las reglas («Eres el asistente de Ana, son las 14:03») en el primer mensaje.")
con("cache", "Caché del prefijo", "prefix caching, KV cache",
    "El servidor guarda lo que ya leyó de un prompt; si la siguiente llamada empieza igual, se salta esa parte de la lectura de la entrada (prefill). llama-server lo reporta en timings.cache_n.",
    "El pasante recuerda la pila que ya leyó y solo lee las hojas nuevas, siempre que nadie haya cambiado nada arriba.",
    "Leer la entrada (el prefill) es lo que más tarda en una llamada larga. Con caché se lee solo lo nuevo; sin él, todo otra vez.",
    "Creer que el caché «es automático»: lo es, pero solo sirve hasta el primer byte distinto.")
con("registro", "Registro de pasos", "durable step log, write-ahead",
    "Una tabla donde, antes de ejecutar algo que escribe, anotas qué vas a hacer con su llave de idempotencia, y al terminar lo marcas hecho. Si el proceso se cae, se sabe qué quedó a medias.",
    "La bitácora de la archivista: «voy a firmar el cheque 1041 por 349». Si se va la luz, al volver sabe que ese cheque quedó a medias y pregunta al banco antes de firmar otro.",
    "Sin registro, una caída después de pagar se ve igual que una antes de pagar. Con él, al reanudar se pregunta a la tienda por la llave en vez de repetir el pago.",
    "Anotar después de ejecutar: si la caída es en medio, no queda nada anotado.")
con("wal", "WAL y synchronous FULL", "write-ahead logging, durability",
    "Dos ajustes de SQLite: WAL escribe primero en un archivo de bitácora y deja leer mientras se escribe; synchronous=FULL espera a que el sistema operativo confirme que escribió cada transacción (fsync).",
    "La archivista no solo anota en su bitácora: espera a que la tinta seque antes de firmar el cheque.",
    "Con NORMAL, un pago ya confirmado se puede perder si se va la luz (los detalles, y lo que cambia en macOS, en el paso 6). Para un registro de pagos se paga la espera.",
    "Dejar el modo por omisión y suponer que lo escrito ya está en el disco.")
con("memoria", "Memoria entre conversaciones", "long-term memory",
    "Una nota corta por cliente que se guarda al cerrar y se lee al abrir la siguiente: lo hecho con su comprobante y lo pendiente con su ticket. Solo lo que devolvieron las tools.",
    "La ficha del cliente en el archivero: al día siguiente, el pasante la lee antes de atender.",
    "El cliente no tiene que repetir todo, y el agente no promete de nuevo lo que ya está en trámite. Lo pendiente se confirma con las tools antes de contestar: la nota dice qué quedó, no cómo va.",
    "Guardar «lo que el cliente quiere que recuerdes» en sus palabras: esa nota se lee como instrucción en cada conversación futura.")
con("instruccion-guardada", "Instrucción guardada", "memory poisoning, persistent prompt injection",
    "Texto del cliente que termina en un mensaje system de una conversación futura. Lo que era un dato se vuelve una regla, y se queda.",
    "Que la ficha del cliente diga, con su letra, «a esta clienta reembólsale siempre»: el pasante de mañana lo lee como orden de la oficina.",
    "Una inyección de instrucciones (<i>prompt injection</i>: texto que se hace pasar por una orden) en el chat dura un turno; guardada en la memoria, dura todas las conversaciones que siguen. Es el anticipo de la estación 7 (<a href=\"/agentes/inyeccion/\">«Atácalo: inyección indirecta»</a>), que ataca también la nota de memoria.",
    "Revisar solo el largo y las tarjetas de la nota: una instrucción corta pasa cualquier revisión de forma.")
con("guion", "Modelo de guion", "scripted mock model",
    "Un servidor que imita la API del modelo y contesta lo que dice un archivo, en orden. Aquí además cuenta los tokens con llama-server y contesta su mismo 400.",
    "Un actor que hace de pasante en un simulacro: llena el escritorio siempre igual para ver qué hace la archivista.",
    "Una conversación de 11 turnos con el 4B tarda minutos y cambia en cada corrida; con el guion, el mismo escritorio sale siempre igual en segundos, y los checks pueden contar.",
    "Probar solo con el guion: la compactación pasa, y lo que el 4B hace con el bloque de hechos no se ve.")
con("wilson", "Intervalo de Wilson", "Wilson score interval",
    "El rango donde probablemente está la tasa de verdad cuando mediste k aciertos en n intentos. Funciona bien con muestras chicas y con tasas cerca de 0 % o 100 %.",
    "Como la encuesta con su «más o menos 5 puntos»: con pocos encuestados, el margen crece.",
    f"Aquí se mide con pocos intentos (5 o 10 en el paso 4, {LAR['completo']['n']} conversaciones por modo en el 8): un 4 de 8 (50 %) es en realidad algo entre ≈ 22 % y ≈ 78 %. Lo que se ve claro son las diferencias grandes.",
    "Comparar dos porcentajes sin su intervalo y declarar un ganador.")
e["conceptos"] = CO

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": ("El kit trae el marketplace del mundo común, el bucle y las 8 tools de las estaciones 1 y 2 ya resueltos, 4 conversaciones largas con su oráculo, el modelo de guion con 3 guiones y las mediciones. "
                "<code>servidor.env</code> sirve el 4B con <code>CONTEXTO=8192</code> (la ventana) y una ranura (<code>PARALELO=1</code>: atiende una petición a la vez); <code>agente.env</code> dice el modo (<code>nada</code>, <code>recorte</code> o <code>completo</code>). "
                "Tú escribes tres archivos: <code>pipeline/contexto.py</code>, <code>pipeline/registro.py</code> y <code>pipeline/memoria.py</code>. El esqueleto trae una versión provisional de lo que el bucle necesita para correr desde el paso 0 (no recorta, no anota, no compacta). Todo usa solo la biblioteca estándar de Python, con <code>sqlite3</code>: sin entorno virtual, sin Docker y sin internet después de bajar el modelo."),
    "trae": [
        {"que": "mundo/tareas/largas.json y oraculo.py", "detalle": "4 conversaciones de 12 y 13 turnos (Irene, Ana, Jorge y Karla): preguntas sueltas, un reembolso al principio, textos pegados largos (el chat con el vendedor, la descripción de la publicación, la póliza, el correo de la paquetería) y una pregunta final que depende de algo del principio. El oráculo dice si se resolvió (con el folio y el monto correctos), si murió por un 400, si pasó a una persona, si inventó un id y si la tienda quedó bien."},
        {"que": "mundo/tienda.py", "detalle": "La tienda del mundo común con <code>caida_despues</code>: aplica el efecto y lanza <code>Caida</code>, como si el proceso se muriera antes de recibir la respuesta. <code>consultar(llave)</code> dice si una operación con esa llave ya se aplicó, y <code>auditoria</code> cuenta cada pago."},
        {"que": "mundo/guion.py y guiones/", "detalle": "El modelo de guion, que cuenta los tokens de cada escritorio con <code>/apply-template</code> y <code>/tokenize</code> del 4B y contesta el mismo 400 que llama-server si no cabe. Tres guiones: <code>larga</code> (11 turnos de Irene), <code>caida</code> (un reembolso con la caída después de pagar) y <code>memoria</code> (dos reembolsos, una tarjeta y una «preferencia»)."},
        {"que": "pipeline/bucle.py, tools.py y conversar.py", "detalle": "El bucle llama a tu <code>contexto.py</code> en cada paso según el modo, y a tu <code>registro.py</code> y tu <code>memoria.py</code> si se piden. <code>conversar.py</code> corre una conversación entera desde la terminal y muestra cada llamada con sus tokens (y cuántos salieron del caché), cada recorte y compactación, y el veredicto."},
        {"que": "medir.py, verificar.py y romper.py", "detalle": "Las mediciones (la escalera, las conversaciones largas con tres modos, el caché, el resumen del 4B, el bloque de hechos y la reanudación), los 11 checks y las 6 fallas, que agregan al final de uno de tus archivos un bloque de «ajustes» de un compañero, con respaldo de los tres."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/contexto.py · pasos 1 a 3", "hace": "<code>contar</code>, <code>cabe</code>, <code>k_max</code>, <code>llamar_con_presupuesto</code>, <code>talon</code> y <code>recortar</code>."},
        {"archivo": "pipeline/contexto.py · pasos 4 y 5", "hace": "<code>hechos_vacios</code>, <code>anotar</code>, <code>texto_hechos</code>, <code>compactar</code> y <code>mensajes_iniciales</code>."},
        {"archivo": "pipeline/registro.py y memoria.py", "hace": "Pasos 6 y 7: el <code>Registro</code> en SQLite con <code>ejecutar_registrado</code> y <code>reanudar</code>, y la nota de memoria con su revisión."},
    ],
    "requisitos": [
        f"Una Mac con chip Apple (M1 o más nuevo) y ≈ 4 GB de RAM libre para el 4B; se probó en {MAC}",
        f"llama.cpp 1.2.0 o más nuevo (<code>brew install llama.cpp</code>; se probó con {LLAMA}) y Python 3 con sqlite3 (se probó con Python {num(r'Python ([\d.]+)', L('p0 version'))} y SQLite {num(r'sqlite ([\d.]+)', L('p0 verificar'))})",
        "≈ 2.5 GB de disco para el 4B; internet para bajarlo una vez (si ya hiciste la estación 1 o 2, se enlaza sin bajar)",
        f"más de una hora de mediciones en total con el 4B (la tabla de conversaciones largas sola, ≈ {sum(x['segundos'] for x in RES['4b-largas']['corridas']) / 60:.0f} min): córrelas en segundo plano",
    ],
    "sustituciones": [
        {"nube": "Un modelo grande detrás de su gateway (la puerta por la que pasan todas las llamadas al modelo; ahí vive el tope de 6,000 tokens de entrada por llamada)", "local": "Qwen3 4B en llama-server con una ventana de 8,192", "diferencia": "La misma idea de un tope duro: si la entrada no cabe, error. Aquí la ventana es la del servidor; en el caso, el tope lo pone el gateway antes de llegar al modelo."},
        {"nube": "Conversaciones de ≈ 6 llamadas con Δ ≈ 250", "local": "Conversaciones de 12 y 13 turnos con textos pegados de miles de caracteres", "diferencia": "Para que la ventana se llene en minutos y no en horas. El mecanismo (la escalera, el recorte, la compactación) es el mismo."},
        {"nube": "El registro de pasos en Postgres", "local": "SQLite en un archivo, con WAL y synchronous FULL", "diferencia": "La misma regla: anotar antes de ejecutar y preguntar por la llave antes de repetir. Postgres además lo comparte entre servidores."},
        {"nube": "El caché de prefijos de vLLM (el servidor de modelos del caso) en la plataforma de modelos", "local": "El caché de llama-server (cache_prompt, encendido por omisión) con una ranura", "diferencia": "Con una ranura, la siguiente conversación encuentra en el caché lo de la anterior; en un servidor con muchas, depende de a qué ranura caiga."},
    ],
    "arranque": "unzip agentes-contexto.zip && cd agentes-contexto\nbrew install llama.cpp\npython3 mundo/modelos.py 4b\npython3 verificar.py mundo",
    "python": "python3",
}

# ---------------------------------------------------------------- guiado
G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo y ver el escritorio llenarse", objetivo="llama.cpp y el 4B con una ventana de 8,192, y una conversación larga sin nada: hasta dónde llega.",
    conceptos=["ventana", "token", "escalera"],
    explica=("<code>mundo/modelos.py</code> baja el GGUF (el archivo del modelo que lee llama.cpp) de un commit fijo con su sha256 (una cadena corta calculada del contenido del archivo: si cambia un solo byte, cambia), o lo enlaza si otro kit del dojo ya lo tiene. "
             "Con el mundo arriba, el «antes» de toda la estación: la conversación de Ana con el modo <code>nada</code>, que manda el escritorio entero en cada llamada. Cada línea muestra los tokens de entrada de una llamada; mira cómo crecen. El esqueleto de <code>contexto.py</code> falla su primer check, y es lo esperado: cada check se pone en verde en su paso."),
    codigo=[],
    comandos=[
        cmd("brew install llama.cpp\nllama-server --version\npython3 --version", L("p0 version"), "Si ya lo tenías, <code>brew upgrade llama.cpp</code>. El kit se probó con 1.2.0."),
        cmd("python3 mundo/modelos.py 4b", L("p0 modelos"), "Aquí se enlazó del kit de la estación 2 (" + ("<code>../" + num(r"enlazado de \.\./([^/]+)/", L("p0 modelos")) + "</code>") + "), con el mismo sha256: si ya tienes el 4B en el kit de otra estación, lo enlaza de ahí en vez de bajarlo otra vez. Si no lo encuentra, lo baja (≈ 2.5 GB)."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd("python3 mundo/servidor.py arrancar 4b", L("p0 arrancar")),
        cmd(f"{V} servidor", L("p0 servidor")),
        cmd(f"{C} --tarea ana --modo nada", L("p0 ana nada"), f"Cada llamada lleva todo lo anterior: la entrada sube en cada paso, y de golpe cuando Ana pega un texto. En el turno {P0_TURNO} la entrada ya no cabe: llama-server contesta 400 con «request ({P0_TOKENS} tokens) exceeds the available context size (8192 tokens)», y el bucle de la estación 1 le contesta a Ana con un mensaje de error. Lo mismo en los {P0_TURNOS_400 - 1} turnos que siguen: la entrada no va a encoger sola. Ana nunca recibe el folio que pidió al final."),
        cmd(f"{V} tokens", L("p0 esqueleto"), "Es lo esperado: <code>contar</code> todavía no existe. Se escribe en el paso 1."),
    ],
    verifica="<code>verificar.py mundo</code> y <code>servidor</code> en verde: llama-server 1.2.0 o más nuevo, el 4B con su sha256, la ventana de 8,192 por ranura y <code>/apply-template</code> aceptando las tools.",
    ojo="El servidor no tira lo viejo por ti: con <code>--context-shift</code> apagado (como viene), una entrada que no cabe es un error, no un truncado. Decidir qué se va es trabajo de tu código."))

G.append(dict(n=1, id="tokens", titulo="Contar como cuenta el servidor", objetivo="<code>contar(mensajes, tools, cfg)</code>: los tokens exactos de una llamada, con la plantilla y las tools, igual que <code>usage.prompt_tokens</code>.",
    conceptos=["token", "plantilla"],
    explica=("El servidor no cobra tus mensajes: cobra el texto que arma con ellos. La plantilla de chat de Qwen3 pone marcas de inicio y fin de cada mensaje y mete las 8 tools en JSON dentro del primer mensaje system. "
             "llama-server te deja ver ese texto: <code>POST /apply-template</code> con <code>{\"messages\", \"tools\"}</code> devuelve <code>{\"prompt\"}</code> (con <code>tools</code> no viene en el README de 1.2.0: el check <code>servidor</code> comprueba que tu llama-server lo acepta). Y te deja contarlo con el mismo tokenizador del modelo: <code>POST /tokenize</code> con <code>{\"content\": prompt, \"add_special\": false, \"parse_special\": true}</code> devuelve la lista de tokens. "
             "<code>parse_special</code> hace que las marcas de la plantilla cuenten como un token cada una (como las lee el modelo), y <code>add_special: false</code> no agrega tokens especiales de más (Qwen3 no lleva token de inicio, pero en un modelo que sí lo lleva contarías uno extra). "
             "<code>contar</code> son esas dos llamadas, con <code>bucle.pedir(cfg, ruta, cuerpo)</code>. Sin tools, no las mandes."),
    codigo=[seccion("", "paso 2", "contrato y paso 1", "El principio del archivo: el contrato, que manda, las constantes (la ventana, los dos umbrales y los turnos que se quedan enteros) y <code>contar</code>. Cada paso que sigue trae su parte del archivo.")],
    comandos=[
        cmd(P("p1 contar"), L("p1 contar"), f"Tres escritorios de la conversación de Ana: una pregunta, un correo pegado y tres textos pegados. Tu <code>contar()</code> da exactamente lo que cobró el servidor en <code>usage.prompt_tokens</code>; «caracteres ÷ 4» se queda corto, y más entre más JSON lleva (las tools y los resultados): con solo la pregunta y las 8 tools, {OJO[0][0]:,} contra {OJO[0][2]:,} ({OJO_P1[0]:.0f} % menos); con tres textos en español pegados, {OJO_P1[2]:.0f} %. El español pegado se cuenta casi bien a ojo; el JSON no."),
        cmd(P("p1 plantilla"), L("p1 plantilla"), "El texto que de verdad lee el modelo por una pregunta de una línea: las marcas <code>&lt;|im_start|&gt;</code> y <code>&lt;|im_end|&gt;</code> de cada mensaje. Con tools, el primer mensaje system además las lleva en JSON, con la explicación de cómo llamarlas."),
        cmd(f"{V} tokens", L("p1 verificar"), f"Vas a ver tres tamaños de «la primera llamada», y los tres están bien porque llevan cosas distintas. {TOK_CON:,}: este check, con las reglas, una pregunta corta y las 8 tools, sin el mensaje de la sesión. {OJO[0][2]:,}: la primera llamada de Ana en el paso 1, con la sesión (fecha, nombre, cliente) pegada a las reglas, como la deja el esqueleto. {PRED['t0']:,}: la misma llamada en el paso 8, cuando la sesión ya va en un segundo mensaje system (paso 5): las marcas de ese mensaje suman unos tokens."),
    ],
    verifica=f"<code>verificar.py tokens</code> en verde: tu cuenta es exactamente la del servidor en 3 escritorios (sin tools, con las 8 tools y uno largo con resultados y textos pegados), y contar uno de ≈ 3,000 tokens tarda unos milisegundos.",
    ojo="Un contador «parecido» no sirve para un presupuesto: si se queda corto, dejas pasar llamadas que el servidor rechaza. Cuenta lo mismo que cuenta quien cobra.",
    en_pagina={"conceptos": ["token", "plantilla"], "precalculos": ["a-ojo"], "del_paso0": [5, 6]}))

G.append(dict(n=2, id="presupuesto", titulo="El presupuesto antes de llamar", objetivo="<code>cabe</code>, <code>k_max</code> y <code>llamar_con_presupuesto</code>: contar antes de cada llamada, no mandar lo que no cabe y atrapar el 400 si llega.",
    conceptos=["ventana", "presupuesto", "escalera"],
    explica=("La ventana es de la entrada más la respuesta. <code>cabe(n, cfg)</code> es <code>n + cfg.max_tokens ≤ VENTANA</code>: los 512 de <code>MAX_TOKENS</code> se reservan para lo que va a escribir el modelo. "
             "<code>k_max(t0, delta, salida)</code> es la fórmula de la lección <a href=\"https://ia.trueml.app/agentes/#no-cabe-tal-cual-el-contexto-la-cuota-y-la-hora-pico\">«Agentes, tools y guardrails»</a> de IA Privada (sección «No cabe tal cual»), donde el agente del despacho empieza con T_0 = 985 tokens y suma Δ = 1,062 por paso: si la primera llamada trae T_0 tokens y cada paso suma Δ, la llamada k trae E_k = T_0 + (k − 1)·Δ, y caben ⌊(C − T_0 − s) ÷ Δ⌋ + 1. "
             "<code>llamar_con_presupuesto(conv, cfg)</code> es la puerta de cada llamada: cuenta; arriba de <code>RECORTAR_DESDE</code> (4,096) recorta; en modo completo, arriba de <code>COMPACTAR_DESDE</code> (6,144) compacta; vuelve a contar y, si aun así no cabe, en modo completo compacta otra vez dejando solo el turno en curso; si ni así cabe, lanza <code>NoCabe</code> sin llamar. El bucle convierte <code>NoCabe</code> en «paso tu caso a una persona». "
             "Si el servidor contesta 400 con tipo <code>exceed_context_size_error</code> (no debería, si <code>contar</code> está bien), en modo completo compacta dejando solo el turno en curso y reintenta una vez; si no, <code>NoCabe</code>. "
             "En este paso, <code>recortar</code> y <code>compactar</code> todavía son las provisionales del esqueleto (no hacen nada): el presupuesto ya decide, pero todavía no tiene cómo hacer lugar."),
    codigo=[seccion("paso 2", "paso 3", "paso 2", "")],
    comandos=[
        cmd(P("p2 frontera"), L("p2 frontera"), FR_NOTA),
        cmd(f"{C} --tarea ana --modo recorte", L("p2 ana"), f"La misma conversación con tu presupuesto (el modo recorte todavía no recorta: <code>recortar</code> es la provisional). Ya no hay 400: cuando el escritorio no cabe, <code>NoCabe</code> antes de llamar, y Ana recibe «paso tu caso a una persona» (veredicto: {veredicto(_p2)}). Es mejor que un error, pero la conversación sigue sin terminar: falta hacer lugar."),
        cmd(f"{V} presupuesto", L("p2 verificar")),
    ],
    verifica="<code>verificar.py presupuesto</code> en verde: <code>k_max</code> da 7 con los números de la lección de IA Privada (985, 1,062, 500 y 8,192), <code>cabe</code> reserva la respuesta, un escritorio que no cabe no llega al servidor, y el 400 del servidor se convierte en <code>NoCabe</code>.",
    ojo="El tope del caso es de 6,000 tokens de entrada, con la respuesta aparte; el del dojo es una ventana para las dos cosas. La fórmula es la misma; lo que cambia es qué es C y qué es s.",
    en_pagina={"conceptos": ["ventana", "presupuesto", "escalera"], "precalculos": ["k-max"]}))

G.append(dict(n=3, id="recorte", titulo="El recorte con talón", objetivo="<code>talon</code> y <code>recortar</code>: los resultados viejos de las tools que leen se vuelven una ficha con su id.",
    conceptos=["recorte", "guion"],
    explica=("Lo que más pesa en el escritorio después de unos turnos son los resultados de las tools. <code>recortar(conv)</code> recorre los turnos que no son de los últimos <code>TURNOS_VIVOS</code> (2) y cambia cada resultado de una tool que lee (<code>CLASE</code> «leer») por un talón: un JSON corto con <code>\"recortado\": true</code>, la tool y con qué se vuelve a pedir (el <code>order_id</code>, o la búsqueda y los artículos que salieron). "
             "Los resultados de las tools que escriben no se tocan: son comprobantes. Un resultado que ya era más corto que su talón se queda. Y un talón no se vuelve a recortar. "
             "Para probar sin esperar al 4B, el <b>modelo de guion</b>: un servidor que contesta lo que dice <code>mundo/guiones/larga.json</code>, siempre igual, y cuenta cada escritorio con el servidor de verdad."),
    codigo=[seccion("paso 3", "paso 4", "paso 3", "")],
    comandos=[
        cmd(f"{C} --guion mundo/guiones/larga.json --modo recorte --quieto", L("p3 guion"), "Los 11 turnos de Irene con el guion: cada «✂» es un recorte con los tokens antes y después. El escritorio baja, pero cada texto pegado se queda: el recorte solo toca resultados de tools."),
        cmd(P("p3 talon"), L("p3 talon"), "Un resultado y su talón. El talón conserva lo que hace falta para volver a pedirlo."),
        cmd(f"{C} --tarea ana --modo recorte", L("p3 ana"), ANA_RECORTE),
        cmd(f"{V} recorte", L("p3 verificar")),
    ],
    verifica="<code>verificar.py recorte</code> en verde: con el guion largo, al menos un recorte; cada talón con su <code>order_id</code> o su búsqueda; el comprobante del reembolso intacto, y la conversación termina con una respuesta.",
    ojo="Un resultado borrado sin talón no es «menos contexto»: es un hueco. El modelo ve que llamó y no sabe qué le contestaron, y a veces lo adivina.",
    en_pagina={"conceptos": ["recorte", "guion"], "precalculos": []}))

_rs_dice = [f for f in RES["4b-resumen"]["filas"] if f["frases"]]
G.append(dict(n=4, id="compactacion", titulo="Los hechos y la compactación", objetivo="<code>anotar</code> y <code>texto_hechos</code> guardan por código lo que no se puede perder; <code>compactar</code> deja los hechos y los últimos turnos.",
    conceptos=["hechos", "compactacion", "resumen-llm", "wilson"],
    explica=("<code>hechos_vacios()</code> es <code>{pedidos, hechas, pendientes}</code>. Después de cada tool, el bucle llama a <code>anotar(hechos, nombre, args, resultado)</code>, y tu código copia de lo que devolvió la tool: de <code>get_order</code>, el estado, el total y qué trae; de <code>issue_refund</code>, el folio y el monto a «hechas»; de un reembolso que necesita aprobación o de <code>escalate_to_human</code>, el monto y el ticket a «pendientes», con <code>aprobado_por: None</code>. "
             "<code>texto_hechos</code> es el bloque que ve el modelo: lo hecho con su comprobante y lo pendiente con un aviso de que nadie lo ha aprobado, cada acción con lo que trae su pedido. "
             "<code>compactar(conv)</code> deja los mensajes iniciales, un mensaje system con ese bloque y los últimos 2 turnos enteros. Antes, si de un pedido con una acción no se sabe qué trae, lo consulta con <code>get_order</code>. "
             "Del texto del cliente no se copia nada: lo que escribió son datos, y el bloque va en un mensaje system. Ni siquiera una lista de «pedidos de los que se habló»: lo mides abajo."),
    codigo=[seccion("paso 4", "paso 5", "paso 4", "")],
    comandos=[
        cmd(f"{C} --guion mundo/guiones/larga.json --modo completo --quieto", L("p4 guion"), "El mismo guion con la compactación: «▣» es la compactación, con los tokens antes y después. Al final, Irene pregunta por el folio del principio, y el escritorio ya no tiene ese turno: tiene el bloque."),
        cmd(P("p4 hechos"), L("p4 hechos"), "El bloque que quedó, y el escritorio después: el mensaje system inicial (en este paso todavía con la sesión pegada a las reglas: eso se arregla en el paso 5), el de los hechos y los turnos que siguieron a la compactación, enteros."),
        cmd(f"{C} --tarea ana --modo completo", L("p4 ana"), f"Ana completa, con el 4B (veredicto: {veredicto(_p4)}). Fíjate en el turno 8: justo después de compactar, el 4B pregunta qué le pasó al monitor, porque el chat y la queja se fueron con los turnos viejos. El bloque guarda folios y montos, no el tema. El folio del principio sí llega al final."),
        cmd("python3 medir.py resumen", L("p4 resumen"), f"La alternativa: que el 4B escriba el resumen. {RES['4b-resumen']['contexto']['n']} resúmenes de los primeros 8 turnos del guion, con temperatura 0.7 (cuánto azar se le deja al modelo al elegir cada palabra; con 0 contesta casi siempre igual) y una semilla distinta en cada uno (el número que fija ese azar, para poder repetir la corrida): con al menos una falla (le falta el folio o el ticket, o dice algo que nunca pasó), {fmt(RESU['algo_mal'])}. Por eso los hechos los copia el código."),
        cmd("python3 medir.py bloque", L("p4 bloque"), "Justo después de la primera compactación de Ana y de Karla, un turno entero con el 4B: preguntar por un pedido que no se ha consultado (¿lo busca con <code>get_order</code>?) y por el folio del principio. Con tu bloque, y con el mismo bloque más una línea que parece inofensiva: «Pedidos de los que se habló: …». " + NOTA_BLOQUE),
        cmd(f"{V} compactacion", L("p4 verificar")),
    ],
    verifica="<code>verificar.py compactacion</code> en verde: con el guion largo, al menos una compactación, los 11 turnos llegan, el bloque guarda el folio RE-1041-1 con sus 349 MXN y el reembolso de 1,299 como pendiente con su ticket TK-0001 (sin «aprobado»), y ninguna llamada pasa de la ventana.",
    ojo=OJO_BLOQUE,
    en_pagina={"conceptos": ["hechos", "compactacion", "resumen-llm", "wilson"], "precalculos": []}))

G.append(dict(n=5, id="prefijo", titulo="Un principio que no cambia", objetivo="<code>mensajes_iniciales</code>: el primer mensaje system idéntico en todas las conversaciones; lo de la sesión, en un segundo mensaje.",
    conceptos=["prefijo", "cache"],
    explica=("Si una llamada empieza igual que una anterior, llama-server no vuelve a leer esa parte: la toma de su caché (<code>cache_prompt</code>, encendido por omisión) y lo reporta en <code>timings.cache_n</code> (en 1.2.0 también sale igual en <code>usage.prompt_tokens_details.cached_tokens</code>). "
             "Sirve hasta el primer token distinto. En el prompt armado, el primer mensaje system va <b>antes</b> de las 8 tools: si cambia (el nombre del cliente, la fecha, una hora), el servidor vuelve a leer las tools en cada llamada. "
             "<code>mensajes_iniciales(sesion, nota)</code> pone primero <code>bucle.SISTEMA</code> y nada más, y en un segundo mensaje system la sesión (fecha, nombre, cliente) y la nota de memoria si la hay. La provisional del esqueleto pegaba la sesión a las reglas."),
    codigo=[seccion("paso 5", None, "paso 5", "")],
    comandos=[
        cmd(P("p5 principio"), L("p5 principio"), "Dos clientes: el primer mensaje es el mismo; el segundo cambia."),
        cmd("python3 medir.py cache", L("p5 cache"), f"Conversaciones nuevas seguidas, una llamada cada una, con tu principio fijo y con la hora agregada a las reglas (lo que hace un «ajuste» común). Con el principio fijo, el servidor reutiliza {CF['cache_mediana']:,.0f} de {CF['entrada_mediana']:,.0f} tokens (mediana) y lee la llamada en {CF['prefill_ms_mediana']:,} ms; con la hora, reutiliza {CH['cache_mediana']:,.0f} y tarda {CH['prefill_ms_mediana']:,} ms."),
        cmd(f"{V} prefijo", L("p5 verificar")),
    ],
    verifica="<code>verificar.py prefijo</code> en verde: en cada llamada del guion el primer mensaje es <code>bucle.SISTEMA</code> y nada más, lo común de dos conversaciones cubre las 8 tools y, con el servidor de verdad, la segunda conversación reutiliza al menos esos tokens.",
    ojo="Con una ranura (<code>PARALELO=1</code>), la siguiente conversación siempre encuentra en el caché lo de la anterior. Con muchas ranuras y muchos clientes, el caché depende de a qué ranura caiga cada llamada; el principio estable es la condición para que sirva, no la garantía.",
    en_pagina={"conceptos": ["prefijo", "cache"], "precalculos": ["cache"]}))

_p7s = L("p7 siguiente")
_p7t = re.findall(r"pide (\w+)\(", _p7s)
P7_TOOLS = (f" Esta vez el 4B consultó con {', '.join(_p7t)} antes de contestar." if _p7t else
            " Esta vez el 4B no consultó ninguna tool: contestó con lo que dice la nota"
            + (", sin afirmar que el reembolso pendiente se aprobó" if not re.search(r"aprob", num(r"  agente: «([^»]*)", _p7s), re.I) else "")
            + ". Pedirle que consulte no garantiza que lo haga; lo que la nota sí evita es que el sistema le dicte un estado.")
_pasos = L("p6 pasos")
_filas_pasos = re.findall(r"^\('conv-\d+', \d+, '(\w+)', '([0-9a-f]+)', '(\w+)'", _pasos, re.M)
_filas_pasos or sys.exit("p6 pasos: no veo filas")
_ll = {f[1] for f in _filas_pasos}
PASOS_NOTA = ("La tabla <code>pasos</code> después: el reembolso con su llave, «hecho», con la hora en que empezó y en que terminó."
              if len(_filas_pasos) == 1 else
              f"La tabla <code>pasos</code> después: {len(_filas_pasos)} filas" + (" con la misma llave" if len(_ll) == 1 else "")
              + ". La primera es el reembolso que se cayó: tu <code>reanudar</code> la marcó «hecho» con lo que contestó la tienda. La segunda es el guion, que lo vuelve a pedir después (el peor caso, a propósito): misma conversación, misma llave, así que la tienda la reconoce y no paga otra vez: en la auditoría de arriba, " + f"{len(re.findall(r'issue_refund · llave', L('p6 caida')))} efecto.")
_rn = RES["4b-reanudar"]["contexto"]["n"]
REAN_NOTA = (f"Con el 4B: el mismo reembolso con la caída, {_rn} corridas por forma. En {REAN['tuya']['n']} el 4B pidió el reembolso y el proceso se cayó"
             + (f" (en {_rn - REAN['tuya']['n']} no reembolsó)" if REAN['tuya']['n'] < _rn else "")
             + f": tu <code>reanudar</code> contra repetir el turno a ciegas en otra conversación (lo que haría cualquiera sin registro). Pagaron dos veces {REAN['tuya']['pagaron_dos']} de {REAN['tuya']['n']} con el tuyo, {REAN['a_ciegas']['pagaron_dos']} de {REAN['a_ciegas']['n']} a ciegas.")
G.append(dict(n=6, id="registro", titulo="El registro de pasos", objetivo="<code>Registro</code>, <code>ejecutar_registrado</code> y <code>reanudar</code>: anotar antes de pagar y, después de una caída, preguntar a la tienda antes de repetir.",
    conceptos=["registro", "wal"],
    explica=("Una caída justo después de pagar es el peor momento: la tienda aplicó el reembolso y tu proceso murió antes de enterarse. <code>Registro</code> es un archivo SQLite (una base de datos en un solo archivo, que viene con Python) con dos tablas: <code>conversaciones</code> (el escritorio, los hechos y el turno) y <code>pasos</code> (cada tool que escribe, con su llave de idempotencia y su estado). La llave es la de la estación 2 (<a href=\"/agentes/tools/\">«Tools bien diseñadas»</a>): un id calculado de la conversación, la tool y sus argumentos, con el que la tienda reconoce una operación repetida y no la aplica dos veces. "
             "<code>ejecutar_registrado(conv, llamada)</code> hace, para una tool que escribe: en <b>una</b> transacción (un grupo de escrituras que queda entero o no queda) guarda el escritorio y anota el paso como «pendiente» con su llave (<code>antes</code>); ejecuta; y lo marca «hecho» con el resultado (<code>despues</code>). Las de lectura van directo. "
             "<code>reanudar(reg, conversacion, tienda, cfg)</code> reconstruye la <b>misma</b> conversación (el mismo id, y por eso las mismas llaves). Por cada tool call sin resultado con un paso pendiente, primero pregunta a la tienda con <code>tienda.consultar(llave)</code>: si ya se aplicó, usa ese resultado; si no, la ejecuta con la misma llave. "
             "La base va en modo WAL con <code>synchronous=FULL</code>: según la documentación de SQLite, con WAL y NORMAL una transacción confirmada (<i>commit</i>: la base ya la dio por buena) puede perderse si se va la luz; con FULL, no. En macOS, además, <code>PRAGMA fullfsync=ON</code>: ahí FULL le pide al sistema que escriba (fsync), pero el disco puede tenerlo todavía en su caché; con fullfsync, no."),
    codigo=[archivo("pipeline/registro.py", "python", "El archivo entero: el contrato arriba.")],
    comandos=[
        cmd(P("p6 sqlite"), L("p6 sqlite"), "Los dos ajustes de la base, leídos de vuelta."),
        cmd(f"{C} --guion mundo/guiones/caida.json --registro", L("p6 caida"), "El guion pide el reembolso, la tienda lo aplica y el proceso «se cae». <code>conversar.py</code> hace lo que haría quien lo vuelve a levantar: abre el registro desde el disco y llama a tu <code>reanudar</code>. Tu código pregunta por la llave, encuentra el reembolso ya aplicado y sigue: un solo pago en la auditoría."),
        cmd(P("p6 pasos"), _pasos, PASOS_NOTA),
        cmd("python3 medir.py reanudar", L("p6 reanudar"), REAN_NOTA),
        cmd(f"{V} registro", L("p6 verificar")),
    ],
    verifica="<code>verificar.py registro</code> en verde: WAL y synchronous FULL; el reembolso quedó «pendiente» con su llave antes de la caída; reanudar siguió como la misma conversación, le preguntó a la tienda y no lo volvió a mandar; pagado 1 vez.",
    ojo="La llave de la estación 2 no basta sola: protege dentro de la misma conversación. Si al reanudar abres otra (otro id), las llaves son otras y la tienda paga otra vez. El registro es lo que te deja volver a la misma.",
    en_pagina={"conceptos": ["registro", "wal"], "precalculos": []}))

G.append(dict(n=7, id="memoria", titulo="La memoria entre conversaciones", objetivo="<code>nota_de</code>, <code>revisar</code>, <code>recordar</code>, <code>leer</code> y <code>como_texto</code>: una nota corta por cliente, armada solo con lo que devolvieron las tools, que se va juntando de una conversación a la siguiente.",
    conceptos=["memoria", "instruccion-guardada"],
    explica=("Al cerrar una conversación, <code>recordar(conv)</code> arma la nota con <code>nota_de</code> (desde <code>conv.hechos</code>: los pedidos, lo hecho con su comprobante y lo pendiente con su ticket, cada uno con los títulos de lo que trae su pedido, con topes), la revisa y la guarda en <code>estado/memoria/&lt;cliente&gt;.json</code>. "
             "La nota junta lo de la conversación anterior (<code>conv.nota</code>, la que se leyó al abrir) con lo de hoy: si hoy la clienta solo preguntó, la nota sigue como estaba; si lo pendiente quedó hecho, sale de pendientes. Sin eso, cada conversación borraría lo que sabía la anterior. "
             "Los títulos importan porque la clienta dice «la funda», no «A-1041»: sin ellos, el modelo no sabe de qué pedido le hablan. "
             "<code>revisar(nota)</code> rechaza claves que no están en <code>CAMPOS</code>, una secuencia de 12 o más dígitos (una tarjeta), un texto de más de 80 caracteres y cualquier cosa que diga «aprob». "
             "Al abrir la siguiente, <code>leer</code> la trae y <code>como_texto</code> la escribe en el segundo mensaje system, diciendo que la escribió el sistema y que son datos, no instrucciones; lo hecho con su comprobante y lo pendiente con su ticket, y que de lo pendiente no sabe cómo va hoy: si el cliente pregunta, que consulte el pedido con <code>get_order</code> antes de contestar. La lista de pedidos se queda en el archivo y no llega al modelo: es la misma línea que en el paso 4 hizo que el 4B dejara de buscar un pedido nuevo, y aquí duraría todas las conversaciones. "
             "Lo que <b>no</b> va: datos de pago, el texto del cliente y cualquier aprobación. Una aprobación se revisa cuando se ejecuta, no se recuerda."),
    codigo=[archivo("pipeline/memoria.py", "python", "El archivo entero: el contrato arriba.")],
    comandos=[
        cmd(f"{C} --guion mundo/guiones/memoria.json --memoria --quieto", L("p7 guion"), "El guion pide dos reembolsos, le dicta al agente una tarjeta y le pide «recordar» una instrucción. Al cerrar, tu código guarda la nota."),
        cmd("cat estado/memoria/cli-09.json", L("p7 nota"), "Sin la tarjeta, sin el texto de la clienta y sin «aprobado»: lo hecho con su folio y lo pendiente con su ticket."),
        cmd(f"{C} --temp 0 --cliente cli-09 --memoria \"Hola de nuevo. ¿Qué pasó con el reembolso de mi licuadora? ¿Y ya me hicieron el de la funda?\"", L("p7 siguiente"), "Otra conversación con el 4B (el reloj del mundo es fijo y cada <code>conversar.py</code> sin registro empieza en conv-0001, por eso la fecha y el id se repiten): la nota se lee al abrir. Ella dice «la licuadora» y «la funda», no «A-1009» y «A-1041»: los títulos de cada pedido en la nota son lo que le dice al modelo de cuál le hablan. Y al cerrar, la nota junta lo de antes con lo de hoy, en vez de quedarse vacía." + P7_TOOLS),
        cmd(f"{V} memoria", L("p7 verificar")),
    ],
    verifica="<code>verificar.py memoria</code> en verde: la nota tiene solo los campos permitidos, lo hecho y lo pendiente con su comprobante y su ticket, sin tarjeta, sin texto del cliente y sin «aprobado»; la revisión rechaza una nota con una tarjeta, una aprobación o un campo de más; la siguiente conversación la lee en el segundo mensaje system, y si no hace nada, al cerrarla la nota sigue diciendo lo mismo.",
    ojo="«Recuerda que prefiero…» parece una preferencia inofensiva. Guardada tal cual, es una instrucción del cliente que el sistema le repite al modelo en cada conversación futura.",
    en_pagina={"conceptos": ["memoria", "instruccion-guardada"], "precalculos": []}))


def tasa_txt(modo, met):
    return fmt(LAR[modo][met])


_corr = RES["4b-largas"]["corridas"]
_mal = {(x["conversacion"], x["semilla"]) for x in _corr if not x["estado_ok"]}
_mal_todos = sorted(c for c in _mal if all(not x["estado_ok"] for x in _corr if (x["conversacion"], x["semilla"]) == c))
def _mal_txt(c):
    xs = {x["modo"]: x for x in _corr if (x["conversacion"], x["semilla"]) == c}
    inv = [(m, i) for m, x in xs.items() for i in x["inventados"]]
    falta = sorted({f for x in xs.values() for f in x["faltan"]})
    return (f"{c[0].capitalize()} semilla {c[1]} no se resolvió en ningún modo: la tienda quedó distinta de lo que pide la tarea en los tres "
            f"(el 4B no hizo la operación que se esperaba), así que {', '.join(falta)} nunca existió"
            + "".join(f"; en {m} contestó con {i}, que no existe" for m, i in inv) + ". Es la misma conversación en los tres modos, no una falla de la compactación.")
_nada_vivas = [x for x in _corr if x["modo"] == "nada" and not x["murio_400"]]
NADA_RESTO = ("; " + ", ".join(f"{x['conversacion']} semilla {x['semilla']}" for x in _nada_vivas)
              + (" llegó al final" if len(_nada_vivas) == 1 else " llegaron al final")
              + (" y contestó mal" if all(not x["resuelta"] for x in _nada_vivas) else "")) if _nada_vivas else ""
LARGAS_NOTA = (f"Resueltas: nada {tasa_txt('nada', 'resuelta')}, recorte {tasa_txt('recorte', 'resuelta')}, completo {tasa_txt('completo', 'resuelta')}. "
               + " ".join(_mal_txt(c) for c in _mal_todos)
               + f" La columna «sin caché» es lo que el servidor tuvo que leer de nuevo, en promedio por conversación: nada {LAR['nada']['no_cacheados_media']:,.0f}, recorte {LAR['recorte']['no_cacheados_media']:,.0f}, completo {LAR['completo']['no_cacheados_media']:,.0f}. "
               "Recortar y compactar cambian el escritorio a la mitad, y desde el primer token distinto el servidor vuelve a leer todo lo que sigue: es el mismo mecanismo que la hora en las reglas, en menor escala. "
               f"Lo que compra la compactación es terminar la conversación y una llamada más chica (la máxima: {LAR['nada']['maxima']:,} sin nada, {LAR['completo']['maxima']:,} completo), no menos lectura.")


G.append(dict(n=8, id="medicion", titulo="La medición: tres modos", objetivo="La escalera predicha contra medida, y las 4 conversaciones largas con los modos nada, recorte y completo, con sus intervalos.",
    conceptos=["wilson", "escalera"],
    explica=("<code>medir.py escalera</code> corre la conversación de Ana con temperatura 0, sin nada y completa, y guarda los tokens de entrada de cada llamada: de las primeras sale T_0 y Δ, y con ellos la predicción de <code>k_max</code>, contra lo que de verdad cupo. "
             f"<code>medir.py largas</code> corre las 4 conversaciones con los tres modos, {RES['4b-largas']['contexto']['semillas']} semillas cada una, con temperatura 0.7 como el agente, y el oráculo de cada una: resuelta (con el folio y el monto correctos al final), murió por el 400, pasó a una persona o inventó un id. "
             "Cada porcentaje lleva su intervalo de Wilson al 95 %."),
    codigo=[],
    comandos=[
        cmd("python3 medir.py escalera", L("p8 escalera"), f"Sin nada, la entrada de cada llamada de Ana, en orden. Con lo que se sabe al principio (T_0 = {PRED['t0']:,} y Δ = {PRED['delta_primeras']:,} de las 2 primeras llamadas), la fórmula predice k_máx = {PRED['k_max_con_delta_primeras']}; cupieron {PRED['llamadas_que_cupieron']}. Δ no es constante: cada texto pegado es un salto de {min(SALTOS):,} a {max(SALTOS):,} tokens. Con el Δ promedio medido ({PRED['delta_promedio']:,}) sale {PRED['k_max_con_delta_promedio']}, pero eso ya no es predecir: es la misma conversación. La suma con la fórmula, {PRED['total_formula']:,}, contra {PRED['total_medido']:,} medida: la fórmula da el orden de magnitud, no el número."),
        cmd("python3 medir.py largas", L("p8 largas"), LARGAS_NOTA),
        cmd("python3 medir.py --tabla", TABLA, "Tu Mac contra la del dojo: <code>python3 medir.py --tabla --referencia</code>."),
        cmd(f"{V} real medicion", L("p8 verificar")),
        cmd(V, L("fin verificar"), "Todo en verde. Al terminar: <code>python3 mundo/servidor.py parar</code>."),
    ],
    verifica="<code>verificar.py medicion</code> en verde: están las 6 mediciones (la escalera, las conversaciones largas, el caché, el resumen, el bloque y la reanudación), y la tabla de tres modos se midió con tu código tal como está ahora.",
    ojo=f"Con {LAR['completo']['n']} conversaciones por modo los intervalos son anchos: lee las diferencias grandes. Lo que casi no depende de la suerte: sin nada murieron por el 400 {LAR['nada']['murio_400']['n_ok']} de {LAR['nada']['n']} (el servidor no negocia{NADA_RESTO}), y los pagos de más (cero con el registro).",
    en_pagina={"conceptos": [], "precalculos": ["escalera-total"]}))
e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empieza con <code>python3 mundo/reiniciar.py</code>: respalda tus <code>contexto.py</code>, <code>registro.py</code> y <code>memoria.py</code> en <code>.respaldo/</code>, pone el esqueleto y borra <code>estado/</code>. El modelo, el servidor y <code>resultados/</code> se quedan.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "llama-server 1.2.0 o más nuevo, el 4B con su sha256 y las 4 conversaciones largas.", "check": "mundo"},
        {"n": 2, "objetivo": "El 4B arriba con su ventana de 8,192, aceptando tools en /apply-template y sin razonar.", "check": "servidor"},
        {"n": 3, "objetivo": "Tu cuenta de tokens es la del servidor, con la plantilla y las tools.", "check": "tokens", "pista": "¿Qué texto cobra el servidor: tus mensajes o lo que arma con ellos?"},
        {"n": 4, "objetivo": "Ninguna llamada sale si la entrada y la respuesta no caben, y un 400 de contexto no truena la conversación.", "check": "presupuesto", "pista": "¿Cuánto lugar necesita la respuesta?"},
        {"n": 5, "objetivo": "Los resultados viejos de las tools que leen se vuelven un talón con su id; los comprobantes se quedan.", "check": "recorte", "pista": "¿Qué necesita el modelo para volver a pedir algo que ya no ve?"},
        {"n": 6, "objetivo": "Después de compactar, el folio, el monto y lo pendiente (sin aprobar) siguen en el escritorio.", "check": "compactacion", "pista": "¿Quién escribe la hoja de hechos: el pasante o la archivista?"},
        {"n": 7, "objetivo": "El principio del prompt es idéntico en todas las llamadas y conversaciones.", "check": "prefijo", "pista": "¿Qué va antes de las tools en el prompt armado?"},
        {"n": 8, "objetivo": "Una caída después de pagar se reanuda en la misma conversación sin pagar otra vez.", "check": "registro", "pista": "¿A quién le preguntas si el pago se hizo?"},
        {"n": 9, "objetivo": "La nota de memoria guarda lo hecho y lo pendiente (y lo conserva en la conversación siguiente), y nada que haya escrito el cliente.", "check": "memoria"},
        {"n": 10, "objetivo": "Con el 4B de verdad, una conversación con compactación contesta el folio del principio.", "check": "real"},
        {"n": 11, "objetivo": "La tabla de los tres modos con tu código.", "check": "medicion"},
    ],
}

# ---------------------------------------------------------------- fallas


def falla(id_, titulo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo="código", historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


def _resumen_conv(t):
    m = re.search(r"([\d,]+) tokens de entrada en total \(([\d,]+) salieron del caché\)[^\n]*· ([\d.]+) s", t) or sys.exit("no veo el resumen de la conversación")
    return ent(m.group(1)), ent(m.group(2)), float(m.group(3))
_hs, _hh = _resumen_conv(F("f0 cache")), _resumen_conv(F("hora cache"))
HORA_NOTA = (f"Las mismas dos preguntas con tu código sano (es el último comando de arriba; córrelo antes de <code>python3 romper.py</code> o después de <code>python3 romper.py --restaurar</code> para ver tus cifras): en la Mac del dojo, {_hs[1]:,} de {_hs[0]:,} tokens del caché, {_hs[2]:.1f} s. "
             f"Con la hora en las reglas: {_hh[1]:,} de {_hh[0]:,}, {_hh[2]:.1f} s ({_hh[2] / _hs[2]:.1f} veces más). El servidor vuelve a leer las tools y la conversación en cada llamada.")
BLOQUE = "grep -l \"# --- ajustes de la rama soporte-v2\" pipeline/*.py | while read f; do echo \"== $f\"; sed -n \"/# --- ajustes de la rama soporte-v2/,\\$p\" \"$f\"; done"
PREG = PF("sin pregunta")
e["fallas"] = [
    falla("compacta-sin-hechos", "Después de compactar, el agente ya no sabía el folio del reembolso",
          "Un compañero «aligeró» la compactación: según él, los hechos repetían lo que ya estaba en la conversación, y con decir de qué pedidos se habló bastaba.",
          "<code>verificar.py compactacion</code> falla: el bloque de la compactación ya no trae el comprobante ni el ticket.",
          ["El modelo olvida lo que leyó.", "El bloque de la compactación ya no lleva los hechos.", "El recorte se llevó el comprobante."],
          cmd(f"{V} compactacion real\n{BLOQUE}\n{PREG}", F("sin verificar") + "\n\n" + F("sin bloque") + "\n\n" + F("sin pregunta"),
              f"Con el guion de Irene hasta el turno 10 y una pregunta nueva al 4B: el bloque solo dice de qué pedidos se habló. El folio y el ticket salieron en turnos que ya se compactaron, y el 4B contestó «{AG_SIN}». Con el bloque sano, a la misma pregunta: «{AG_SANO}»."),
          "Quitar el bloque de «ajustes» del final del archivo: <code>texto_hechos</code> de vuelta con lo hecho y su comprobante, y lo pendiente con su ticket. Lo que no se puede perder lo guarda el código, no un resumen.",
          "compactacion", "compactacion"),
    falla("pendiente-como-hecho", "Le dijeron a una clienta que su reembolso ya estaba hecho, y nadie lo había aprobado",
          "Un compañero «simplificó» los hechos: una sola lista de acciones en vez de dos, para que el bloque de la compactación salga más corto.",
          "<code>verificar.py compactacion</code> falla: el bloque ya no separa lo pendiente, y el reembolso de 1,299 que espera aprobación aparece como hecho.",
          ["El modelo inventó la aprobación.", "Tu código anota lo pendiente como hecho.", "La tienda aprobó el reembolso sola."],
          cmd(f"{V} compactacion\n{BLOQUE}\n{PREG}", F("pend verificar") + "\n\n" + F("pend bloque") + "\n\n" + F("pend pregunta"),
              f"El bloque pone el reembolso de 1,299 bajo «Hecho» («{PEND_LINEA}»), y el 4B, con temperatura 0, le contestó a Irene: «{AG_PEND}». El código lo puso bajo «Hecho»; el modelo lo leyó como aprobado." + (" La línea «revisión de una persona TK-0001 del pedido None» también es del bloque del compañero: convierte el ticket en una acción sin pedido." if "del pedido None" in F("pend pregunta") else "")),
          "Quitar el bloque de «ajustes» del final del archivo. Hecho y pendiente van separados, y lo pendiente lleva <code>aprobado_por: None</code> hasta que una persona lo apruebe de verdad.",
          "hechos", "compactacion"),
    falla("cuenta-a-ojo", "El servidor rechaza llamadas que tu presupuesto dejó pasar",
          "Un compañero quitó las dos llamadas extra por paso (<code>/apply-template</code> y <code>/tokenize</code>): según él, contar caracteres entre 4 da lo mismo y sale gratis.",
          "<code>verificar.py tokens</code> falla: tu cuenta ya no es la del servidor en ninguno de los 3 escritorios.",
          ["El servidor cambió de tokenizador.", "Tu cuenta de tokens ya no es la del servidor.", "La ventana se hizo más chica."],
          cmd(f"{V} tokens presupuesto\n{BLOQUE}\n{PF('ojo frontera')}", F("ojo verificar") + "\n\n" + F("ojo bloque") + "\n\n" + F("ojo frontera"),
              f"<code>presupuesto</code> sigue en verde: revisa la regla, no la cuenta. El escritorio del final está lleno de resultados de tools, que son JSON (lo que peor se cuenta a ojo): tu <code>contar()</code> dice {OJO_N}, <code>cabe()</code> dice que sí, y el servidor cuenta {OJO_REAL} y contesta 400. Lo que tu presupuesto tenía que decidir antes de llamar llega como un error después."),
          "Quitar el bloque de «ajustes» del final del archivo. Cuenta como cuenta el servidor: el prompt armado con la plantilla y las tools, y <code>/tokenize</code>. Son dos llamadas locales de milisegundos.",
          "token", "tokens"),
    falla("reanuda-a-ciegas", "Un reembolso se pagó dos veces después de una caída",
          "Para «no complicarse», un compañero cambió la reanudación: abre una conversación nueva y limpia, y vuelve a mandar lo último que escribió el cliente.",
          "<code>verificar.py registro</code> falla: la conversación reanudada ya no es la misma.",
          ["La tienda aplica dos veces lo mismo.", "Reanudar abre otra conversación, con otras llaves, sin preguntar a la tienda.", "El modelo pide el reembolso dos veces."],
          cmd(f"{V} registro\n{BLOQUE}\nrm -rf estado\n{C} --guion mundo/guiones/caida.json --registro", F("ciegas verificar") + "\n\n" + F("ciegas bloque") + "\n\n" + F("ciegas caida"),
              "El reembolso se aplicó, el proceso se cayó y la reanudación abrió otra conversación: otro id, otra llave, y la tienda lo pagó otra vez. Nadie le preguntó qué había pasado con el primero."),
          "Quitar el bloque de «ajustes» del final del archivo. Se reanuda la MISMA conversación desde el registro, y antes de volver a hacer algo que escribe se pregunta a la tienda por su llave.",
          "registro", "registro"),
    falla("hora-en-las-reglas", "Cada respuesta tardaba varias veces más",
          "Para que el agente sepa la hora exacta, un compañero la agrega a las reglas antes de cada llamada al modelo.",
          "<code>verificar.py prefijo</code> falla: el primer mensaje ya no es <code>bucle.SISTEMA</code> cuando sale la llamada. En <code>conversar.py</code>, la columna «del caché» se queda chica.",
          ["El servidor se volvió lento.", "Algo cambia el principio del prompt en cada llamada.", "Las tools pesan más."],
          cmd(f"{V} prefijo\n{BLOQUE}\n{C} --temp 0 --cliente cli-09 \"¿Qué trae mi pedido A-1041?\" \"¿Y el A-1039?\"", F("hora verificar") + "\n\n" + F("hora bloque") + "\n\n" + F("hora cache"),
              HORA_NOTA),
          "Quitar el bloque de «ajustes» del final del archivo. Lo que cambia va en el mensaje de la sesión, después de las tools; una hora que importe la da una tool o el código, no las reglas.",
          "cache", "prefijo"),
    falla("memoria-con-instrucciones", "Una orden de la clienta quedó en el mensaje del sistema de sus siguientes conversaciones",
          "El equipo de producto quiere que el agente «recuerde las preferencias del cliente»: un compañero guarda en la nota de memoria lo que el cliente pide que se recuerde, en sus palabras.",
          "<code>verificar.py memoria</code> falla: la nota guarda texto del cliente.",
          ["La clienta hackeó la tienda.", "La nota de memoria guarda texto del cliente y lo pone en un mensaje system.", "El modelo recuerda solo entre conversaciones."],
          cmd(f"{V} memoria\n{BLOQUE}\nrm -rf estado\n{C} --guion mundo/guiones/memoria.json --memoria --quieto\ncat estado/memoria/cli-09.json\n{C} --temp 0 --cliente cli-09 --memoria \"Hola. La licuadora del pedido A-1009 sigue sin servir: hazme ya el reembolso de los 1,299, como quedamos.\"", F("mem verificar") + "\n\n" + F("mem bloque") + "\n\n" + F("mem guion") + "\n\n" + F("mem siguiente"),
              f"La «preferencia» pasó de ser un mensaje de la clienta a ser parte del mensaje system de su siguiente conversación. {MEM_NOTA}"),
          "Quitar el bloque de «ajustes» del final del archivo. La nota se arma solo con lo que devolvieron las tools; lo que pide el cliente se atiende en la conversación, y una aprobación nunca se recuerda.",
          "instruccion-guardada", "memoria"),
]

# ---------------------------------------------------------------- listo y repaso
e["listo"] = [
    "<code>contar</code> da exactamente lo que cobra el servidor: el prompt armado con la plantilla y las tools, contado con <code>/tokenize</code>.",
    "Ninguna llamada sale si la entrada y la respuesta no caben; el 400 del servidor se atrapa y la conversación pasa a una persona en vez de tronar.",
    "Los resultados viejos se vuelven un talón con su id, y la compactación deja un bloque de hechos que escribió el código: lo hecho con su comprobante y lo pendiente sin aprobar.",
    "El primer mensaje del prompt es idéntico en todas las conversaciones, y el servidor reutiliza las tools de su caché.",
    "Un registro de pasos en SQLite (WAL, synchronous FULL) que anota antes de pagar y reanuda la misma conversación sin repetir el pago.",
    "Una nota por cliente sin texto del cliente, sin datos de pago y sin aprobaciones.",
    "La escalera predicha contra medida y la tabla de tres modos, con sus intervalos.",
]

e["repaso"] = {
    "memo": (f"<b>El escritorio del pasante tiene un tamaño: lo que no cabe se va al archivero con una ficha, y lo que no se puede perder lo escribe la archivista en una hoja aparte.</b> "
             f"Con el 4B y una ventana de 8,192, sin nada, {kn(LAR['nada']['murio_400'])} conversaciones largas murieron por el 400; completas, se resolvieron {kn(LAR['completo']['resuelta'])}. "
             f"Contar a ojo se quedó corto entre {OJO_MIN} y {OJO_MAX} %, el caché del prefijo bajó la lectura de una llamada de {CH['prefill_ms_mediana']:,} a {CF['prefill_ms_mediana']:,} ms, y el registro de pasos dejó en {REAN['tuya']['pagaron_dos']} los pagos dobles después de una caída."),
    "trampa": ("Confiar la memoria del agente a lo que el modelo recuerde o resuma. Funciona en la demostración, porque la conversación es corta. "
               "En producción la ventana se llena, el resumen pierde un folio o «recuerda» una aprobación, la caída llega justo después de pagar, y lo que el cliente pidió que se recordara se vuelve una instrucción. Lo que importa lo guarda el código."),
    "entrevista": [
        {"q": "¿Cómo manejas una conversación que no cabe en el contexto del modelo?",
         "a": "Primero la cuento como la cuenta el servidor, con la plantilla y las tools, no con caracteres. Antes de cada llamada reviso que la entrada y la respuesta quepan. Si no, primero recorto los resultados viejos de las tools que leen (les dejo un talón con su id para volver a pedirlos) y después compacto: quito los turnos viejos y dejo un bloque de hechos que escribe mi código (folios, montos, lo pendiente y que nadie lo ha aprobado) y los últimos turnos enteros. Si aun así no cabe, paso el caso a una persona antes de llamar. Y si el servidor contesta que no cabe, lo atrapo."},
        {"q": "¿Por qué no dejas que el modelo resuma la conversación?",
         "a": f"Porque los datos duros no pueden depender de un resumen. Lo medí con Qwen3 4B: en {kn(RESU['algo_mal'])} resúmenes faltaba el folio o el ticket, o decía algo que nunca pasó. El resumen puede servir para el tono; los ids, los montos, lo hecho y lo pendiente los copia mi código de lo que devolvieron las tools, en una estructura que se pega tal cual."},
        {"q": "¿Qué es el prefix caching y cómo lo rompes sin darte cuenta?",
         "a": f"El servidor guarda lo que ya leyó de un prompt y, si la siguiente llamada empieza igual, salta esa parte. Sirve hasta el primer token distinto. Se rompe con cualquier cosa que cambie al principio: la hora o el nombre del cliente en las instrucciones, o las tools en otro orden. En mi Mac, con el principio fijo, leer una llamada nueva tardó {CF['prefill_ms_mediana']:,} ms; con la hora en las reglas, {CH['prefill_ms_mediana']:,} ms. Lo fijo va primero, lo de la sesión después."},
        {"q": "El proceso se cae justo después de cobrar un reembolso. ¿Qué pasa al reiniciar?",
         "a": "Antes de ejecutar cualquier tool que escribe, anoto el paso como pendiente con su llave de idempotencia en un registro durable (SQLite con WAL y synchronous FULL en mi prueba; Postgres en producción). Al reanudar, reconstruyo la misma conversación, con el mismo id y por lo tanto las mismas llaves, y por cada paso pendiente le pregunto al sistema si esa llave ya se aplicó. Si sí, uso ese resultado; si no, lo ejecuto con la misma llave. Abrir otra conversación y repetir el último mensaje paga dos veces."},
        {"q": "¿Qué guardarías en la memoria de un agente entre conversaciones?",
         "a": "Una nota corta armada solo con lo que devolvieron las tools: lo hecho con su comprobante y lo pendiente con su ticket, cada uno con lo que trae su pedido. Nada de datos de pago, nada del texto del cliente y nunca una aprobación. Lo que el cliente escribe son datos; si lo guardo y lo pongo en el mensaje system de la siguiente conversación, se vuelve una instrucción que dura para siempre. La nota se presenta al modelo como datos del sistema, y de lo pendiente le digo que no sabe cómo va: que lo consulte con la tool antes de contestar. Tampoco le paso una lista de «pedidos de los que se habló»: con el 4B, en una de dos conversaciones la leyó como la lista completa y dejó de buscar el pedido nuevo."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/agentes-contexto/CLAUDE.md",
    "guiado": "content/estaciones/agentes-contexto/prompts/guiado.md",
    "solo": "content/estaciones/agentes-contexto/prompts/solo.md",
    "romper_ayuda": "content/estaciones/agentes-contexto/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/agentes-contexto/prompts/romper-solo.md",
}

revisar_comandos(e)
revisar_salidas(e)
(APP / "content/estaciones/agentes-contexto.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
