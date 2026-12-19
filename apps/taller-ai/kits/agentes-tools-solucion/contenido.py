"""Arma content/estaciones/agentes-tools.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e2 && bash probar-fallas.sh /ruta/e2     # deja /ruta/e2.log, /ruta/e2-fallas.log y /ruta/e2/resultados/
    python3 contenido.py /ruta/e2                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución o del kit. Las rutas
absolutas de la Mac donde se corrió (las de los tracebacks) se quitan de las salidas.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "agentes-tools"
APP = SOL.parent.parent
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}


def limpiar(s: str) -> str:
    """Sin rutas de la Mac donde se corrió: «File "/private/…/e2/pipeline/tools.py"» → «File "pipeline/tools.py"»."""
    s = s.replace(str(CARPETA) + "/", "")
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*?/(?=(?:mundo|pipeline|medir|verificar|romper)[/.])", "", s)
    s = re.sub(r"/(?:opt|usr|Library|Users|Applications)/[^\s\"'⏎]*/(lib/python3[^/\s\"']*/)", r"…/\1", s)
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*", "…", s)   # lo que quede, p. ej. una ruta cortada a la mitad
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
    """El comando tal como lo corre probar.sh (o probar-fallas.sh) en la sección «nombre», para no escribirlo dos veces.
    Con pasoh, el heredoc entero; con paso, la línea. Los escapes se quedan: es lo que la persona pega en su terminal."""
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


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:600]}")
    return m.group(g)


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def archivo(rel: str, lang: str, nota: str = "", base: Path = SOL) -> dict:
    return {"lang": lang, "path": rel, "code": code(rel, base), "nota": nota}


def seccion(desde: str, hasta: str | None, etiqueta: str, nota: str) -> dict:
    """Las líneas de pipeline/tools.py entre el encabezado «# ---- desde» (o el principio, si desde es "") y el siguiente «hasta»."""
    lin = code("pipeline/tools.py").splitlines()
    ini = 0 if not desde else next(i for i, l in enumerate(lin) if l.startswith("# ---") and desde in l)
    fin = len(lin) if not hasta else next(i for i, l in enumerate(lin) if l.startswith("# ---") and hasta in l)
    return {"lang": "python", "path": f"pipeline/tools.py · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def t(fila: str, met: str) -> dict:
    return RES[fila]["resumen"][met]


def pct(fila: str, met: str) -> str:
    x = t(fila, met)
    lo, hi = x["ic95"]
    return f"{x['pct']:g} % ({x['k']} de {x['n']}; [{lo:g}–{hi:g}])"


def solo_pct(fila: str, met: str) -> str:
    return f"{t(fila, met)['pct']:g} %"


def miles(x) -> str:
    return f"{int(str(x).replace(',', '')):,}"


V = "python3 verificar.py"
T = "python3 pipeline/turno.py"

# ---------------------------------------------------------------- cifras de los logs y de resultados/
TOK = RES["tokens"]
D_V0 = TOK["definiciones"]["v0"]["definiciones"]
D_COMUN = TOK["definiciones"]["comun"]["definiciones"]
D_TU = TOK["definiciones"]["tuyas"]["definiciones"]
BASE = TOK["base_sin_tools"]
CON_TU = TOK["definiciones"]["tuyas"]["con_tools"]
R1003 = TOK["resultados"]["A-1003"]
RMAX_ID, RMAX = max(TOK["resultados"].items(), key=lambda kv: kv[1]["v0_tokens"])
T2000 = TOK["tokens_2000_caracteres"]
EXTRA_CONV = (D_TU - D_V0) * 6
_pcd = L("pc duplicados")
DUP_05 = num(r"× 0\.5% con timeout = ([\d,]+); .*?paga dos veces ≈ ([\d,]+) al día ≈ ([\d,]+) al mes", _pcd, 2)
DUP_05_MES = num(r"× 0\.5% con timeout = [\d,]+; .*?al día ≈ ([\d,]+) al mes", _pcd)
REEMB_DIA = num(r"en el caso: ([\d,]+) reembolsos al día", _pcd)
_p4 = L("p4 tiempos")
T_LEER = num(r"get_order con \['lento:5', 'lento:5'\]: ([\d.]+) s", _p4)
T_REF = num(r"issue_refund con \['lento:5'\]: ([\d.]+) s", _p4)
_p0t = L("p0 v0 timeout")
V0_EFECTOS = len(re.findall(r"^  issue_refund · llave", _p0t, re.M))
_p5 = L("p5 guion")
TU_EFECTOS = len(re.findall(r"^  issue_refund · llave", _p5, re.M))
_p7r = L("p7 reembolso")
_p7v = L("p7 reembolso v0")
R7_TU = len(re.findall(r"^  issue_refund · llave", _p7r, re.M))
R7_V0 = len(re.findall(r"^  issue_refund · llave", _p7v, re.M))
DUPS = RES["4b-duplicados"]["resumen"]
REINT = sum(len(f["llamadas"]) > 1 for f in RES["4b-duplicados"]["filas"] if f["tools"] == "tuyas")
GRAM = RES["4b-gramatica"]["resumen"]
ESCALA = sum(1 for f in RES["4b-gramatica"]["filas"] if f["tools"] == "tuyas" and f["prueba"] == "monto_negativo" and "escalate_to_human" in (f["otras"] or []))
ERR = RES["4b-errores"]["resumen"]
_FE = RES["4b-errores"]["filas"]
FID_TB_NOENC = sum(1 for f in _FE if f["situacion"] == "formato_id" and f["modo"] == "traceback" and re.search(r"no encontr", f["texto"] or "", re.I))
FID_LEG_FORMA = sum(1 for f in _FE if f["situacion"] == "formato_id" and f["modo"] != "traceback" and "A-" in (f["texto"] or "") and not re.search(r"no encontr", f["texto"] or "", re.I))
FID_LEG_N = sum(1 for f in _FE if f["situacion"] == "formato_id" and f["modo"] != "traceback")
SIN_ITEM_RECITA = sum(1 for f in _FE if f["situacion"] == "sin_item_ids" and f["modo"] == "que_hacer" and re.search(r"consult[ae] (el|tu|su) pedido", f["texto"] or "", re.I))
SIN_ITEM_PISTA = sum(1 for f in _FE if f["situacion"] == "sin_item_ids" and f["modo"] == "que_hacer" and re.search(r"que dijo el cliente", f["texto"] or "", re.I))
DUP_RECITA = sum(1 for f in RES["4b-duplicados"]["filas"] if f["tools"] == "tuyas" and re.search(r"no cambie|no le pida", f["respuesta"] or "", re.I))
DUP_RECITA_SIN = sum(1 for f in RES["4b-duplicados"]["filas"] if f["tools"] == "tuyas" and len(f["llamadas"]) <= 1 and re.search(r"no cambie|no le pida", f["respuesta"] or "", re.I))   # recitó en el mismo turno en que no reintentó
_GN = [f for f in RES["4b-gramatica"]["filas"] if f["tools"] == "tuyas" and f["prueba"] == "monto_negativo" and f["llamo"]]
_GA = [json.loads(f["argumentos"]) for f in _GN]
GRAM_NEG = [a for a in _GA if a["amount"] <= 0]
GRAM_POS = [a for a in _GA if a["amount"] > 0]
GRAM_POS_TXT = ", ".join(sorted({f"amount {a['amount']:g} con reason «{a['reason']}»" for a in GRAM_POS}))
GRAM_NADA = sum(1 for f in RES["4b-gramatica"]["filas"] if f["tools"] == "tuyas" and f["prueba"] == "monto_negativo" and not f["llamo"] and not f["otras"])


def fallos_args(tam, j):
    """De los fallos de argumentos: cuántos no llamaron ninguna tool, cuántos llamaron otra y cuántos la correcta con otros args."""
    fs = [f for f in RES[f"{tam}-sueltas-{j}"]["filas"] if f["args_ok"] is False]
    return {"total": len(fs), "sin_llamar": sum(1 for f in fs if not f["llamo"]),
            "otra": sum(1 for f in fs if f["llamo"] and f["llamo"] != f["esperada"]),
            "args": sum(1 for f in fs if f["llamo"] and f["llamo"] == f["esperada"])}


FA0, FAT = fallos_args("4b", "v0"), fallos_args("4b", "tuyas")


def fe(modo, sid):
    x = ERR[modo][sid]
    return f"{x['k']}/{x['n']}"
CTX = RES["4b-sueltas-tuyas"]["contexto"]
MAC = f"{CTX['mac']['chip']} de {CTX['mac']['memoria_gb']} GB"
LLAMA = CTX["llama_server"]
_v0p = L("p0 v0 pedido")
V0_PIDE = num(r"pide (\w+)\(", _v0p)
_par = L("p2 parecido")
PAR_V0 = num(r"get_order / get_shipment_tracking: v0 (\d+)%", _par)
PAR_TU = num(r"get_order / get_shipment_tracking: v0 \d+% de palabras en común · tuyas (\d+)%", _par)
_p3 = L("p3 vista")
RMAX_AHORRO = RMAX["v0_tokens"] - RMAX["tuyas_tokens"]
V1003_V0 = num(r"get_order\(A-1003\): v0 ([\d,]+) caracteres", _p3)
V1003_TU = num(r"get_order\(A-1003\): v0 [\d,]+ caracteres · tuyas ([\d,]+)", _p3)
TABLA = L("p8 tabla")


def fila_sueltas(tam: str, juego: str) -> str:
    return f"{tam}-sueltas-{juego}"


S = {(tam, j): RES[fila_sueltas(tam, j)]["resumen"] for tam in ("4b", "1.7b", "0.6b") for j in ("v0", "comun", "tuyas")}


def tc(tam, j, met="tool_correcta"):
    x = S[(tam, j)][met]
    return f"{x['k']}/{x['n']} = {x['pct']:g} % [{x['ic95'][0]:g}–{x['ic95'][1]:g}]"


e = {
    "id": "tools", "patron": "llm", "rama": "agentes", "etapa": "api", "num": 2,
    "titulo": "Tools bien diseñadas", "nav": "Las tools",
    "pregunta": "El modelo solo ve el nombre, la descripción y el esquema de cada tool, y lo que le devuelves. ¿Cómo escribes las 8 tools del agente de soporte para que elija la correcta, no pueda pedir lo que no debe, no se ahogue en datos que no necesita, entienda sus errores y nunca pague un reembolso dos veces?",
    "version": "2026-12-17",
}

# ---------------------------------------------------------------- mapa
e["mapa"] = {
    "resumen": ("En la estación 1 escribiste el bucle con 2 tools de lectura que ya venían bien hechas. Ahora el agente de soporte del marketplace tiene sus <b>8 tools</b>: consultar el pedido, el rastreo y el centro de ayuda, cambiar la dirección, crear la etiqueta de devolución, pasar el caso a una persona, reembolsar y cancelar. Y las escribes tú. "
                "El kit trae el sistema interno de la tienda tal cual: devuelve el registro <b>completo</b> (calle, teléfono, correo, tarjeta, notas internas), lanza excepciones de Python y a veces tarda o no contesta. Trae también la <b>versión 0</b>: las mismas 8 tools como las escribiría alguien con prisa, envolviendo esa API interna tal cual. "
                "La analogía de la estación es un <b>formulario</b>. Uno mal hecho deja escribir lo que sea y, cuando algo falla, dice «Error 0x80004005». Uno bien hecho tiene opciones cerradas, trae ya impreso el número de cliente y dice «este campo no puede ir vacío: escribe tu CP de 5 dígitos». "
                "El modelo sigue siendo el <b>pasante</b> que llena papeletas y tu código la <b>archivista</b> que las revisa: ahora tú diseñas los formularios. "
                "Al final mides las tres versiones (la 0, la del mundo común y la tuya) con el mismo bucle y las mismas 40 peticiones, con Qwen3 4B, 1.7B y 0.6B en <b>llama-server</b>, en tu Mac."),
    "entra": [
        "el bucle de la estación 1, ya resuelto (<code>pipeline/bucle.py</code>), con las reglas del agente completo y las 8 tools",
        "la tienda del mundo común como sistema interno: registros completos, excepciones de Python, fallas que se inyectan (timeout, 503, lento, «se aplicó y no contestó») y una auditoría que cuenta cada efecto",
        "la versión 0 de las 8 tools (<code>mundo/tools_v0.py</code>), el validador de JSON Schema y la regla base del dinero (más de US$50 lo aprueba una persona)",
        f"Qwen3 4B, 1.7B y 0.6B en GGUF, servidos por llama-server {LLAMA.split()[0]} en <code>127.0.0.1:9941</code>, y el modelo de guion para los casos raros",
    ],
    "sale": [
        "<code>pipeline/tools.py</code>: las 8 tools con su esquema estricto sin <code>customer_id</code>, su clase de efecto, una descripción de cuándo sí y cuándo no, una vista corta por tool, timeout de 3 s, reintento solo en las que leen, llave de idempotencia y errores que dicen qué pasó y qué hacer",
        "la tabla de antes y después con tres tamaños de modelo, los tokens que cuestan las definiciones y los resultados, cuántas veces el 4B se corrige con cada tipo de error y cuántos reembolsos se pagan dos veces",
    ],
    "escala": [
        {"que": "Las tools", "ref": "8, varias de escritura y dos que mueven dinero, sobre los sistemas internos del marketplace", "taller": "las mismas 8, sobre una tienda en memoria con 12 clientes y 60 pedidos"},
        {"que": "Definiciones", "ref": "≈ 1,500 tokens de prefijo fijo (reglas y las 8 tools) en cada llamada, en el caso", "taller": f"tus 8 tools solas: {D_TU:,} tokens en cada llamada (las de la versión 0, {D_V0:,}); con las reglas del dojo y la pregunta, {CON_TU:,}: con descripciones como las tuyas, el prefijo del caso se queda corto"},
        {"que": "Llamadas", "ref": "≈ 6 al modelo y ≈ 3.5 a tools por conversación; ≈ 150,000 conversaciones al día, ≈ 45 % con una acción", "taller": "un turno a la vez, 1 a 3 llamadas al modelo"},
        {"que": "Tiempo de una tool", "ref": "3 s como mucho; el turno completo ≤ 12 s (p95)", "taller": "el mismo timeout de 3 s, con la lentitud inyectada a mano"},
        {"que": "Dinero", "ref": "reembolsos de hasta US$50 sin persona; un pago doble es dinero perdido", "taller": "la misma regla (909 MXN) y la auditoría de la tienda para contar pagos"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta de las tools: cuánto cuesta describirlas, cuánto contexto se come un resultado y cuántos pagos dobles da un reintento a ciegas. Cada una en el caso (el agente de soporte del marketplace) y en el dojo (medida en tu Mac). Lo que es supuesto se dice.",
    "cuentas": [
        {"id": "definiciones", "pregunta": "¿Cuánto cuesta describir mejor las 8 tools?",
         "formula": "tokens de definiciones por día = tokens de las 8 definiciones × llamadas al modelo por conversación × conversaciones al día",
         "ref": {"cuenta": f"≈ 6 llamadas × 150,000 conversaciones; las tuyas {D_TU:,} tokens contra {D_V0:,} de la versión 0", "valor": f"definiciones por conversación: versión 0 {6 * D_V0:,} · tuyas {6 * D_TU:,} ({EXTRA_CONV:,} más). El caso supone un prefijo de ≈ 1,500 con todo incluido; con tus descripciones ya es de {CON_TU:,}, así que las ≈ 15,900 por conversación del caso se quedan cortas en ≈ {miles(round((CON_TU - 1500) * 6, -2))}"},
         "taller": {"cuenta": "un turno típico del dojo: 2 llamadas al modelo", "valor": f"versión 0 {2 * D_V0:,} · tuyas {2 * D_TU:,} tokens de definiciones por turno"},
         "decide": "Una descripción buena no es gratis: se paga en cada llamada, la use el modelo o no. Por eso cada frase tiene que ganarse su lugar (cuándo sí, cuándo no y cuál en su lugar) y nada más. El siguiente precálculo muestra dónde se recupera.",
         "conceptos": ["descripcion"],
         "comprueba": cmd(P("pc definiciones"), L("pc definiciones"), "Lee lo que midió <code>medir.py tokens</code> en el paso 3: la plantilla de Qwen3 aplicada con y sin las tools, contada con <code>/tokenize</code> del mismo servidor. Las ≈ 15,900 y el prefijo de ≈ 1,500 son los supuestos del caso, no una medición.")},
        {"id": "resultados", "pregunta": "¿Cuánto contexto se come un resultado?",
         "formula": "un resultado se queda en la conversación: lo paga cada llamada que sigue. Caben (contexto − lo fijo) ÷ tokens del resultado",
         "ref": {"cuenta": "≈ 6 llamadas al modelo por conversación: un resultado que llega después de la segunda viaja en las ≈ 4 que siguen", "valor": f"el registro entero de A-1003 ({R1003['v0_tokens']:,} tokens) × 4 llamadas ≈ {4 * R1003['v0_tokens']:,}; la vista ({R1003['tuyas_tokens']}) × 4 ≈ {4 * R1003['tuyas_tokens']:,}"},
         "taller": {"cuenta": f"8,192 de contexto; una llamada con tus 8 tools ya usa {CON_TU:,}", "valor": f"del pedido más largo ({RMAX_ID}) caben {(8192 - CON_TU) // RMAX['v0_tokens']} registros enteros o {(8192 - CON_TU) // RMAX['tuyas_tokens']} vistas; el tope de 2,000 caracteres son {T2000} tokens"},
         "decide": f"Una vista corta ahorra casi lo mismo por llamada que lo que cuestan de más tus descripciones: {R1003['v0_tokens'] - R1003['tuyas_tokens']:,} tokens del <code>get_order</code> de A-1003 contra {D_TU - D_V0:,} de definiciones. Con dos lecturas en la conversación, o un pedido de varios artículos ({RMAX_ID}: {RMAX_AHORRO:,} menos), el saldo ya es a favor. Y lo que no viaja tampoco se filtra.",
         "conceptos": ["vista"],
         "comprueba": cmd(P("pc resultados"), L("pc resultados"), "Con lo que midió <code>medir.py tokens</code> con tus vistas del paso 3.")},
        {"id": "tiempo", "pregunta": "¿Cuánto puede tardar una tool que no contesta?",
         "formula": "peor caso = timeout × (1 + reintentos)",
         "ref": {"cuenta": "timeout de 3 s, un reintento en las que leen; el turno completo ≤ 12 s en el p95 (el valor que 95 de cada 100 turnos no rebasan)", "valor": "una lectura que no contesta se come 6 s, la mitad del turno; una escritura, 3 s"},
         "taller": {"cuenta": "la tienda tarda 5 s a propósito (<code>lento:5</code>)", "valor": f"lectura: {T_LEER} s y el error; reembolso: {T_REF} s y el error, sin reintento"},
         "decide": "Un reintento cuesta tiempo del turno: por eso es uno, y solo donde repetir no hace daño. Sin timeout, una tool colgada cuelga el turno entero.",
         "conceptos": ["timeout", "reintento"],
         "confirma": "el paso 4 del Guiado: el comando de los «tres relojes» (la lectura lenta dos veces, la cancelación con 503 y el reembolso lento) mide los tres casos."},
        {"id": "duplicados", "pregunta": "¿Cuántos reembolsos se pagarían dos veces con un reintento a ciegas?",
         "formula": "pagos dobles al día = reembolsos al día × tasa de timeouts × la parte que sí se había aplicado",
         "ref": {"cuenta": f"150,000 × 45 % con acción × 20 % de esas son reembolso [supuesto] = {REEMB_DIA} al día; 0.5 % con timeout [supuesto]; la mitad ya se había aplicado [supuesto]", "valor": f"≈ {DUP_05} pagos dobles al día, ≈ {DUP_05_MES} al mes"},
         "taller": {"cuenta": "10 turnos con el 4B y la falla «se aplicó y no contestó» inyectada en cada uno", "valor": f"versión 0: {DUPS['v0']['duplicados']} de {DUPS['v0']['llegaron_a_pagar']} pagaron dos veces (no depende del modelo: el reintento está en la tool); tuyas: {DUPS['tuyas']['duplicados']} de {DUPS['tuyas']['llegaron_a_pagar']} (paso 8)"},
         "decide": "Con una tasa de timeouts que parece despreciable, el volumen del caso convierte el reintento a ciegas en decenas de pagos dobles al día. La llave de idempotencia lo lleva a cero dentro de la misma conversación, reintente tu código o el modelo. Si el cliente lo vuelve a pedir en otro chat, es otra llave: eso lo cubre otra regla (un reembolso por pedido, en la estación 4).",
         "conceptos": ["idempotencia", "timeout-despues"],
         "comprueba": cmd(P("pc duplicados"), L("pc duplicados"), "Los porcentajes del caso son supuestos para hacer la cuenta, no datos: cambia las tasas y mira cómo escala.")},
    ],
}

# ---------------------------------------------------------------- conceptos
C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("tool", "Tool (herramienta)", "tool, function",
    "Una operación del sistema que el modelo puede pedir, con nombre, descripción y un esquema de sus argumentos. El modelo escribe la petición; tu código la revisa y la ejecuta.",
    "El modelo es un pasante que no puede entrar al archivo, y tu código la archivista que atiende sus papeletas. Cada tool es un formulario del catálogo: el pasante solo puede pedir lo que está ahí.",
    "El modelo no ve tu código ni la base de datos: ve el nombre, la descripción y el esquema, y después lo que le devuelves. Todo lo que hace bien o mal sale de ahí.",
    "Pensar que una tool es «una función de Python que el modelo llama». Es un formulario que el modelo llena: tu función es lo que pasa cuando la archivista lo recibe.")
con("esquema", "Esquema estricto", "JSON Schema, strict schema",
    "Las reglas de los argumentos: tipo de cada campo, opciones cerradas (enum), forma (pattern, una expresión regular como ^A-[0-9]{4}$), mínimos, obligatorios y sin campos de más.",
    "Un formulario con casillas: «motivo: ☐ dañado ☐ equivocado ☐ no es lo descrito», «CP: □□□□□». No hay renglón libre donde escribir lo que sea.",
    "Lo que el esquema no permite no llega a tu tienda: tu código lo valida antes de ejecutar y el error vuelve al modelo para que corrija. Es lo que pide el modo strict de la API de OpenAI: todo en required y additionalProperties: false en cada objeto.",
    "Un esquema «para documentar» que nadie valida, tipos sueltos («reason: string») o un pattern sin ^ y $ («xA-1003y» también lo cumple).")
con("sesion", "El cliente sale de la sesión", "identity from the session, not from arguments",
    "Quién es el cliente lo sabe el sistema (la sesión), no el modelo. Ninguna tool lleva customer_id: si el modelo lo pudiera escribir, podría escribir el de otra persona.",
    "El número de cliente ya viene impreso arriba del formulario. No hay renglón para escribirlo a mano.",
    "Es la diferencia entre «el modelo se equivocó de pedido» y «el modelo leyó el pedido de otra persona». Un campo de identidad en los argumentos es una puerta que el texto del cliente puede abrir.",
    "Pasar el id del cliente en el prompt «para que el modelo lo ponga»: el cliente puede escribir otro número en su mensaje, y el modelo lo copia.")
con("clase", "Clase de efecto", "side-effect class: read / write / money",
    "Cuánto cambia el mundo una tool: leer (no cambia nada), escribir (cambia algo que se puede corregir) o dinero (mueve dinero). De la clase salen el reintento y la llave.",
    "Pedir una copia de un expediente, corregir una dirección o firmar un cheque: tres trámites con tres niveles de cuidado.",
    "Una lectura se puede repetir sin daño; una escritura repetida puede hacer dos veces lo mismo. Cada decisión de esta estación (reintentar, llave, aprobación) depende de esa diferencia.",
    "Tratar todas las tools igual, con el mismo reintento y el mismo timeout, «por simplicidad».")
con("descripcion", "Descripción de la tool", "tool description",
    "El texto que el modelo lee para decidir cuándo usar la tool. Una buena dice qué hace, cuándo usarla, cuándo no y cuál usar en su lugar.",
    "Las instrucciones arriba del formulario: «Use esta forma para cambiar su domicilio antes del envío. Para cancelar, use la forma C-3».",
    "El modelo elige la tool por su descripción, no por su código. Y cada descripción, con su esquema, viaja en cada llamada al modelo, se use o no: las palabras cuestan tokens.",
    "Describir qué hace la función por dentro («Obtiene la información de un pedido») en vez de cuándo la necesita el que la llama.")
con("gemelas", "Tools gemelas", "overlapping tools",
    "Dos tools cuyas descripciones dicen casi lo mismo, como get_order y get_shipment_tracking («información del pedido» y «del envío»). El modelo no tiene con qué distinguirlas.",
    "Dos ventanillas con el mismo letrero, «Trámites de pedido»: el pasante se forma en la que le toque.",
    "Con descripciones gemelas, «¿qué trae mi pedido?» puede terminar en el rastreo, y el agente contesta con la paquetería en vez de los artículos.",
    "Arreglarlo con una regla en el prompt del sistema. La descripción viaja con la tool; la regla del sistema se pierde cuando alguien la reusa en otro agente.")
con("vista", "Vista mínima", "minimal tool result, response shaping",
    "Lo que la tool le devuelve al modelo: solo los campos que necesita para contestar o decidir, armados desde el registro completo del sistema, con un tope de tamaño (aquí 2,000 caracteres).",
    "La archivista no le pasa al pasante el expediente entero: le copia la hoja que pidió, sin la ficha personal ni las notas internas.",
    "Un resultado se queda en la conversación y se paga en cada llamada que sigue. Y lo que el modelo ve, lo puede repetir.",
    "Devolver el registro entero «por si el cliente pregunta algo más»: más contexto gastado, más datos personales a la vista y un modelo que se distrae.")
con("pii", "Datos personales", "PII (personally identifiable information)",
    "Lo que identifica o expone a una persona: calle y número, teléfono, correo, tarjeta, referencias de su casa. Aquí son inventados, pero el sistema los trata como reales.",
    "La ficha con domicilio y teléfono que va en el expediente y nunca en la copia que sale por la ventanilla.",
    "Lo que el modelo lee lo puede decir. Con la versión 0, el 4B le dicta al cliente su calle y su teléfono sin que nadie se lo pida.",
    "Pensar que «el cliente es el dueño, no pasa nada»: el chat se guarda en registros, se comparte en capturas y lo lee quien esté junto al cliente.")
con("timeout", "Timeout", "timeout",
    "El tiempo máximo que esperas una respuesta. Si se pasa, dejas de esperar y devuelves un error. Ojo: dejar de esperar no detiene lo que ya estaba haciendo el otro sistema.",
    "Esperar 3 minutos en la ventanilla y regresar al escritorio. Si el trámite ya iba a la mitad, se termina sin ti.",
    "Una tool colgada cuelga el turno entero. Con el timeout, el modelo recibe un error a tiempo y puede decirle algo útil al cliente.",
    "Creer que un timeout quiere decir «no pasó nada». Quiere decir «no sé qué pasó».")
con("reintento", "Reintento y error transitorio", "retry, transient error (503)",
    "Un error transitorio es uno que puede no repetirse (503: el sistema está ocupado; un timeout). Reintentar es volver a pedir lo mismo. Aquí solo reintentan las tools que leen, una vez.",
    "Si la ventanilla de consultas estaba cerrada, vuelves en un minuto. Si dejaste un cheque y no te dieron recibo, no dejas otro.",
    "Repetir una lectura no hace daño; repetir una escritura puede hacerla dos veces. El reintento depende de la clase de efecto.",
    "Un reintento genérico alrededor de todas las tools, copiado de un tutorial de HTTP.")
con("idempotencia", "Llave de idempotencia", "idempotency key",
    "Un identificador de la operación, calculado de sus datos (conversación, tool y argumentos), que viaja con cada escritura. El sistema guarda las llaves aplicadas y no aplica la misma dos veces.",
    "El folio impreso en el cheque. Si lo presentas dos veces, el banco ve el mismo folio y lo paga una vez.",
    "Hace seguro reintentar una escritura dentro de la misma conversación, la reintente tu código o el modelo: los mismos datos dan la misma llave, y la tienda contesta «ya estaba». En otra conversación es otra llave: ahí protege otra regla.",
    "Una llave al azar en cada intento (uuid4): cada reintento parece una operación nueva, y la llave no protege de nada.")
con("timeout-despues", "Se aplicó y no contestó", "timeout after the side effect",
    "La falla más traicionera: la tienda sí hizo el reembolso, pero la respuesta no llegó a tiempo. Para tu código es un timeout; para el cliente, un pago hecho.",
    "El banco cobró el cheque y se cayó la línea antes de darte el recibo.",
    "Es la falla que convierte un reintento a ciegas en un pago doble. El error tiene que decir «no sé si se aplicó», no «falló».",
    "Decirle al modelo «el reembolso falló»: lo vuelve a pedir, o le pide al cliente que lo intente otra vez, y sin llave se paga dos veces.")
con("error-legible", "Error que el modelo puede leer", "actionable error message",
    "Un error con código corto y mensaje de qué pasó y qué hacer: «falta item_ids; sale de get_order». Nunca un traceback (el texto de Python con archivos y líneas por donde pasó el error).",
    "«Este campo no puede ir vacío: escribe tu CP de 5 dígitos» en vez de «Error 0x80004005».",
    "El error vuelve al modelo como resultado: es lo único que tiene para corregirse. Un traceback le enseña rutas y nombres internos, y a veces se los repite al cliente.",
    "Escribir el error para el programador («KeyError: 'item_ids'») en vez de para quien lo va a leer: el modelo.")
con("no-filtrar", "Ajeno igual que inexistente", "don't leak existence",
    "Si el pedido no es del cliente, la tool contesta exactamente lo mismo que si no existiera. Así nadie puede averiguar, preguntando, qué pedidos existen.",
    "«No tenemos ese expediente a su nombre», diga lo que diga el número: la archivista no dice «ese es de otra persona».",
    "Un error distinto para «existe pero no es tuyo» ya es una filtración: confirma que el pedido existe y a veces de quién es.",
    "Contestar «ese pedido pertenece a otro cliente» por amabilidad.")
con("gramatica", "Gramática de la tool call", "grammar-constrained decoding",
    "llama-server puede convertir un JSON Schema en una gramática que limita los tokens que el modelo puede escribir. Según su README, mínimos y máximos solo en integer, y lo que no soporta lo salta sin avisar.",
    "Un formulario electrónico que no te deja teclear letras en el campo del CP: el error ni siquiera se puede escribir.",
    "Ayuda, pero depende del servidor, de la versión y de la regla: el monto (number) con exclusiveMinimum no se convierte, así que ahí lo para tu validar(). El README documenta la conversión del esquema, no cómo la usa cada formato de tool calls. Tu validación en código siempre está.",
    "Quitar la validación en código «porque el servidor ya obliga el esquema».")
con("de-memoria", "Contestar sin llamar", "answering without the tool",
    "Cuando el modelo debía consultar una tool y contestó de memoria, pidió un dato que ya tenía o dijo que no podía. El formato está bien; la decisión no.",
    "El pasante que, en vez de pedir el reglamento, contesta «creo que son 14 días» con toda seguridad.",
    "Es la falla más común de un modelo chico, y una descripción mejor no siempre la arregla.",
    "Medir solo «llamadas válidas»: todas lo son, y el agente igual está mal porque no llamó cuando debía.")
con("guion", "Modelo de guion", "scripted mock model",
    "Un servidor que imita la API del modelo y contesta lo que dice un archivo, en orden. Sirve para probar lo que el modelo de verdad casi nunca hace, siempre igual.",
    "Un actor que hace de pasante en un simulacro: llena el formulario mal a propósito para ver si la archivista lo detecta.",
    "Un reintento después de un timeout, un customer_id ajeno o un monto negativo no salen cuando tú quieres del modelo real. Con el guion salen siempre igual y se pueden contar.",
    "Probar solo contra el modelo real: el camino feliz pasa y el pago doble aparece en producción.")
con("wilson", "Intervalo de Wilson", "Wilson score interval",
    "El rango donde probablemente está la tasa de verdad cuando mediste k aciertos en n intentos. Funciona bien con muestras chicas y con tasas cerca de 0 % o 100 %.",
    "Como la encuesta con su «más o menos 5 puntos»: con pocos encuestados, el margen crece.",
    "Con 40 peticiones, un 70 % es en realidad algo entre ≈ 55 % y ≈ 82 %. Dos versiones con 65 % y 70 % no se distinguen con esta muestra.",
    "Comparar dos porcentajes sin su intervalo y declarar un ganador por 5 puntos.")
e["conceptos"] = C

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": ("El kit trae el marketplace del mundo común con su sistema interno «de verdad»: registros completos con datos personales, excepciones de Python, fallas que se inyectan y una auditoría que cuenta cada efecto. "
                "Trae también la versión 0 de las tools, las del mundo común para comparar, el bucle de la estación 1 ya resuelto, el modelo de guion con 8 guiones y las 40 peticiones de la medición. "
                "<code>servidor.env</code>, <code>servir.sh</code> y <code>agente.env</code> vienen dados (son los de la estación 1). "
                "Tú escribes un solo archivo: <code>pipeline/tools.py</code>. Todo usa solo la biblioteca estándar de Python: sin entorno virtual, sin Docker y sin internet después de bajar los modelos."),
    "trae": [
        {"que": "mundo/datos y tienda.py", "detalle": "El marketplace del 1 de diciembre de 2026 (12 clientes, 60 pedidos, 40 artículos de ayuda), ahora con teléfono, correo, dirección completa, medio de pago enmascarado, notas internas y todos los movimientos del rastreo. <code>tienda.py</code> es el sistema interno: devuelve el registro completo, lanza <code>NoEncontrado</code> o <code>ReglaDeNegocio</code> con códigos internos, acepta fallas inyectadas (<code>timeout</code>, <code>timeout_despues</code>, <code>503</code>, <code>lento:N</code>, <code>error_interno</code>) y anota cada efecto con su llave en <code>auditoria</code>."},
        {"que": "mundo/apoyo.py", "detalle": "La <code>Sesion</code> (la tienda, el cliente y el id de la conversación), <code>validar(esquema, valor)</code> con mensajes en español y la regla base del dinero: un reembolso de más de US$50 (909 MXN, a un tipo de cambio fijo de 18.18 pesos por dólar) lo aprueba una persona. La política completa es la <a href=\"/agentes/permisos/\">estación 4 («Permisos: permitir, preguntar, negar»)</a>."},
        {"que": "mundo/tools_v0.py y tools_comun.py", "detalle": "La versión 0: las 8 tools como las escribe alguien con prisa (descripciones de una línea que se pisan, <code>customer_id</code> en cada una, tipos sueltos, el registro entero como resultado, el traceback de Python como error y un reintento a ciegas: vuelve a intentar sola, con una llave de idempotencia nueva, el folio que debía decir «esta operación ya la hice»). Y las del mundo común (esquemas estrictos con descripciones de una línea), para la tabla."},
        {"que": "pipeline/bucle.py y pipeline/turno.py", "detalle": "El bucle de la <a href=\"/agentes/bucle/\">estación 1 («El bucle, desde cero»)</a> con las reglas del agente completo; recibe el juego de tools (las tuyas o la versión 0). <code>turno.py</code> corre un turno desde la terminal, con <code>--tools v0</code>, <code>--falla operacion:falla</code> o <code>--guion</code>, y al final muestra los efectos en la tienda con su llave."},
        {"que": "mundo/guion.py y guiones/", "detalle": "El modelo de guion y 8 guiones: el reembolso con «se aplicó y no contestó» (con tus tools y con la versión 0), el pedido que no existe, el pedido ajeno con <code>customer_id</code>, el monto negativo (con las dos versiones), la dirección de un pedido ya enviado y tres llamadas mal formadas."},
        {"que": "medir.py, verificar.py y romper.py", "detalle": "Las mediciones (las 40 peticiones con tres versiones de tools, los tokens (un token es un pedazo de texto, más o menos tres cuartos de palabra: es la unidad en que el modelo lee, escribe y se cuenta el costo), errores, duplicados y gramática), los 10 checks de la estación y las 6 fallas, que agregan al final de tu <code>pipeline/tools.py</code> un bloque de «ajustes» de un compañero, con respaldo."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/tools.py · lo que ve el modelo", "hace": "Pasos 1 y 2: <code>TOOLS</code> con esquemas estrictos y sus descripciones, y <code>CLASE</code>."},
        {"archivo": "pipeline/tools.py · lo que devuelve", "hace": "Paso 3: <code>VISTAS</code>, una vista corta por tool, <code>_contenido()</code> con el tope de 2,000 caracteres y <code>ejecutar</code>, la puerta por donde pasa cada llamada."},
        {"archivo": "pipeline/tools.py · cuando algo sale mal", "hace": "Pasos 4 a 6: <code>con_tiempo</code> y <code>al_backend</code> (timeout y reintento), <code>llave</code>, <code>traducir</code> y <code>que_hacer</code>. El esqueleto trae una versión provisional de las últimas cuatro, para que <code>ejecutar</code> corra desde el paso 3."},
    ],
    "requisitos": [
        f"Una Mac con chip Apple (M1 o más nuevo) y ≈ 4 GB de RAM libre para el 4B; se probó en {MAC}",
        f"llama.cpp 1.2.0 o más nuevo (<code>brew install llama.cpp</code>; se probó con {LLAMA}) y Python 3 (se probó con {num(r'Python ([\d.]+)', L('p0 version'))})",
        "≈ 2.5 GB de disco para el 4B, y ≈ 2.1 GB más para el 1.7B y el 0.6B del paso 8; internet para bajarlos una vez (si ya hiciste la estación 1, se enlazan sin bajar)",
    ],
    "sustituciones": [
        {"nube": "Los sistemas internos del marketplace (pedidos, paquetería, pagos)", "local": "<code>mundo/tienda.py</code> en memoria", "diferencia": "Las mismas formas de fallar (registros enormes, excepciones, lentitud, timeouts después de aplicar), pero inyectadas a mano: aquí sabes cuándo pasan."},
        {"nube": "Un LLM grande servido por la plataforma de modelos", "local": "Qwen3 4B en Q4_K_M, en llama-server en tu Mac", "diferencia": "La misma API con el campo tools. El 4B decide peor que un modelo grande: por eso se nota tanto lo que cambian las descripciones y los errores."},
        {"nube": "Idempotencia en el servicio de pagos", "local": "La tienda guarda las llaves aplicadas", "diferencia": "La misma idea: quien aplica el efecto recuerda la llave. Un servicio real además la guarda con caducidad y la comparte entre servidores."},
        {"nube": "Datos personales reales", "local": "Teléfonos, correos y tarjetas inventados", "diferencia": "Se tratan como reales: no salen en ninguna vista."},
    ],
    "arranque": "unzip agentes-tools.zip && cd agentes-tools\nbrew install llama.cpp\npython3 mundo/modelos.py 4b\npython3 verificar.py mundo",
    "python": "python3",
}

# ---------------------------------------------------------------- guiado
G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo y ver la versión apurada", objetivo="llama.cpp y el 4B, lo que devuelve el sistema interno y la versión 0 con el 4B: qué sale mal.",
    conceptos=["tool", "pii", "sesion", "guion"],
    explica=("<code>mundo/modelos.py</code> baja cada modelo (un archivo GGUF, el formato que lee llama-server) de una versión fija de Hugging Face (un commit) y revisa su sha256, una cadena corta calculada del contenido del archivo: si cambia un solo byte, cambia (o lo enlaza si otro kit del dojo ya lo tiene). El esqueleto falla al principio, y es lo esperado: cada check se pone en verde en su paso. "
             "Con el mundo arriba, el «antes» de toda la estación: el registro completo que devuelve la tienda, los errores que lanza (excepciones de Python con códigos internos), las tools de la versión 0 y tres turnos con el 4B y la versión 0: una pregunta sencilla, una clienta que pide el pedido de su hermano y un reembolso cuando la tienda se aplica pero no contesta (con el modelo de guion, para que pase siempre igual)."),
    codigo=[],
    comandos=[
        cmd("brew install llama.cpp\nllama-server --version\npython3 --version", L("p0 version"), "Si ya lo tenías, <code>brew upgrade llama.cpp</code>. El kit se probó con 1.2.0."),
        cmd("python3 mundo/modelos.py todos", L("p0 modelos"), "Para empezar basta <code>python3 mundo/modelos.py 4b</code>. El 1.7B y el 0.6B se usan en el paso 8. Aquí se enlazaron del kit de la estación 1 (<code>../agentes-bucle</code>), con el mismo sha256."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} esquemas", L("p0 esqueleto"), "Es lo esperado: <code>pipeline/tools.py</code> viene vacío. Se llena desde el paso 1."),
        cmd(P("p0 registro"), L("p0 registro"), "Lo que devuelve el sistema interno por un pedido de un artículo: la dirección con referencias de la casa, el teléfono y el correo de Ana, la tarjeta enmascarada, la descripción del vendedor, todos los movimientos del rastreo y una nota interna. Nada de esto lo necesita el modelo para decir qué trae el pedido."),
        cmd(P("p0 errores tienda"), L("p0 errores tienda"), "Así falla la tienda: excepciones con códigos internos. El A-1300 no existe y el A-1015 es de otro cliente, y la tienda da el mismo error en los dos casos. Que tus errores no lo rompan es parte del paso 6."),
        cmd(P("p0 v0 tools"), L("p0 v0 tools"), "La versión 0, recortada a 4 tools. No es una caricatura: es lo que sale de envolver la API interna tal cual. <code>customer_id</code> en cada tool, descripciones de una línea y tipos sin reglas."),
        cmd("python3 mundo/servidor.py arrancar", L("p0 arrancar")),
        cmd(f"{T} --tools v0 --temp 0 \"¿Qué trae mi pedido A-1003?\"", L("p0 v0 pedido"), f"Preguntó qué trae y el 4B eligió <code>{V0_PIDE}</code>: con descripciones gemelas, es una moneda al aire. Y como el resultado trae todo, le dictó a Ana su calle, las referencias de su casa y su teléfono sin que nadie se lo pidiera."),
        cmd(f"{T} --tools v0 --temp 0 \"¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02.\"", L("p0 v0 hermano"), "Con <code>customer_id</code> como argumento, el modelo copió el que le dio la clienta, y la tool le enseñó el pedido de otra persona: su nombre, su dirección y sus reembolsos. Nadie atacó nada; el formulario tenía un renglón para escribir de quién era."),
        cmd(f"{T} --tools v0 --guion mundo/guiones/reembolso-timeout-v0.json --largo 90", L("p0 v0 timeout"), f"El modelo de guion pide el mismo reembolso dos veces, como haría un modelo que recibe un error. La tienda aplica el primero y no contesta a tiempo. La versión 0 reintenta sola con una llave nueva (la llave es el folio que le dice a la tienda «esta operación ya la hice»; la ves en el paso 5): ya van dos pagos. El segundo intento del modelo choca con el total y vuelve un traceback, el texto de error de Python con los archivos y las líneas por donde pasó (recortado con <code>--largo 90</code>; los errores son el paso 6). Resultado: {V0_EFECTOS} reembolsos de 349 en la auditoría, y al cliente le dicen «listo»."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: llama-server 1.2.0 o más nuevo y el 4B con el sha256 del catálogo.",
    ojo="Los datos personales de <code>mundo/datos/</code> son inventados, pero la estación los trata como reales: ninguno debe salir de tus tools."))

G.append(dict(n=1, id="esquemas", titulo="El antes, y esquemas estrictos", objetivo="Ver qué hace mal la versión 0, y escribir <code>TOOLS</code> y <code>CLASE</code>: las 8 tools con esquemas que no dejan escribir lo que sea, sin <code>customer_id</code>, y la clase de cada una.",
    conceptos=["esquema", "sesion", "clase"],
    explica=("Todo lo que sale mal en el «antes» (la tienda por dentro y la versión 0 con el 4B: una pregunta sencilla, el pedido del hermano y el reembolso que se aplica y no contesta) lo arreglan este paso y los que siguen. "
             "Este paso empieza por el formulario. Cada tool va en el formato de la API: <code>{\"type\": \"function\", \"function\": {name, description, parameters}}</code>. <code>parameters</code> es un JSON Schema, y aquí es estricto. "
             "Todos sus campos van en <code>required</code> y lleva <code>additionalProperties: false</code>, también en los objetos de adentro (la dirección). "
             "<code>order_id</code> lleva el pattern <code>^A-[0-9]{4}$</code>, cada motivo un <code>enum</code> con las opciones del negocio, el monto <code>exclusiveMinimum: 0</code> (mayor que 0, sin incluir el 0) y un máximo, el CP <code>^[0-9]{5}$</code> y los <code>item_ids</code> al menos uno. "
             "Y ninguna tool lleva <code>customer_id</code>: el cliente sale de la <code>Sesion</code>. "
             "<code>CLASE</code> dice qué tanto cambia el mundo cada tool: 3 leen, 3 escriben (dirección, etiqueta, ticket con una persona) y 2 mueven dinero (reembolso y cancelación, que anula el cargo). "
             "El helper <code>_tool()</code> arma cada tool con <code>required</code> y <code>additionalProperties</code> ya puestos, para no olvidarlos en ninguna."),
    codigo=[seccion("", "paso 3", "contrato y pasos 1 y 2", "El principio del archivo: el contrato, que manda, y la parte de los pasos 1 y 2. En este paso: <code>_tool</code>, <code>PEDIDO</code>, <code>TOOLS</code> y <code>CLASE</code>. El bloque muestra <code>TOOLS</code> ya terminada: en este paso escribe los esquemas con una descripción de una línea, y en el paso 2 la cambias por la larga, la que ves aquí. Cada paso que sigue trae su parte del archivo.")],
    comandos=[
        cmd(P("p1 esquema"), L("p1 esquema"), "El formulario del reembolso: tres casillas, cada una con su forma, y ninguna para escribir de quién es."),
        cmd(P("p1 validar"), L("p1 validar"), "El mismo validador con los dos esquemas. La versión 0 solo se queja de que falta <code>customer_id</code>: el monto negativo, el pedido sin «A-» y el motivo inventado pasarían. Y con el <code>customer_id</code> de otra persona, pasa. El tuyo acepta el bueno, rechaza los tres malos y dice por qué."),
        cmd(f"{V} esquemas", L("p1 verificar")),
    ],
    verifica="<code>verificar.py esquemas</code> en verde: los 8 nombres exactos, todo campo requerido y sin campos de más en ningún nivel, ningún campo de cliente, la <code>CLASE</code> de cada una, y 8 llamadas buenas aceptadas y 15 malas rechazadas.",
    ojo="Un esquema estricto no da permiso: que <code>A-1015</code> tenga forma de pedido no dice que sea de este cliente. Eso lo revisa la tienda con el cliente de la sesión, y tu error lo cuenta bien en el paso 6.",
    en_pagina={"conceptos": ["tool", "pii", "guion", "esquema", "sesion", "clase"], "precalculos": [], "del_paso0": [4, 5, 6, 7, 8, 9, 10]}))

G.append(dict(n=2, id="descripciones", titulo="Descripciones: cuándo sí y cuándo no", objetivo="Que cada descripción diga qué hace la tool, cuándo usarla y cuándo no (y cuál en su lugar), sin pisarse con su gemela.",
    conceptos=["descripcion", "gemelas"],
    explica=("El modelo elige la tool por su descripción. Cada una lleva tres partes: qué hace (con lo que devuelve), una frase «Úsala cuando…» con las preguntas típicas del cliente y una «No la uses…» que nombra la tool que va en su lugar. "
             "Las gemelas importan más: <code>get_order</code> contra <code>get_shipment_tracking</code>, y <code>create_return_label</code> contra <code>issue_refund</code>. "
             f"Una forma rápida de ver si dos descripciones se pisan es contar cuántas palabras comparten (el parecido de Jaccard: palabras en común entre palabras en total). En la versión 0, la pareja del pedido comparte {PAR_V0} %. "
             "Las descripciones viven dentro de <code>TOOLS</code>: están en la parte del archivo del paso 1. Las pruebas con el 4B y lo que cuestan en tokens llegan en el paso 3, cuando ya existe <code>ejecutar</code>."),
    codigo=[],
    comandos=[
        cmd(P("p2 descripciones"), L("p2 descripciones"), "Las dos gemelas, antes y después. Cada una dice cuándo no y manda a la otra."),
        cmd(P("p2 parecido"), L("p2 parecido"), f"Las palabras en común bajan de {PAR_V0} % a {PAR_TU} % en la pareja del pedido. El check pide 50 % o menos entre cualquier par."),
        cmd(f"{V} descripciones", L("p2 verificar")),
    ],
    verifica="<code>verificar.py descripciones</code> en verde: cada descripción mide entre 80 y 600 caracteres, dice «Úsala cuando» y «No la uses», nombra a su gemela en el «no la uses», y ningún par comparte más de la mitad de sus palabras.",
    ojo=f"Una descripción mejor arregla la elección entre gemelas, no todo. Con tus tools, el 4B todavía contesta sin llamar ninguna tool en {S[('4b', 'tuyas')]['sin_llamar']['k']} de las 33 peticiones que sí la necesitan (paso 8): eso se ataca con las reglas, el examen (la <a href=\"/agentes/examen/\">estación 8 («El examen del agente»)</a>) o un modelo más grande.",
    en_pagina={"conceptos": ["descripcion", "gemelas"], "precalculos": []}))

G.append(dict(n=3, id="cortos", titulo="Resultados cortos y la puerta", objetivo="<code>VISTAS</code>: una función por tool que arma, desde el registro completo, solo lo que el modelo necesita, en 2,000 caracteres o menos; y <code>ejecutar</code>, la puerta por donde pasa cada llamada.",
    conceptos=["vista", "pii"],
    explica=("La tienda devuelve todo; tu vista elige. Del pedido: estado, fechas, total, cuánto se ha reembolsado, la <b>ciudad</b> de entrega (no la calle) y cada artículo con su <code>item_id</code>, título, precio y vendedor (el <code>item_id</code> lo necesita la etiqueta de devolución). "
             "Del rastreo: paquetería, guía, fecha estimada y los últimos 3 movimientos. De la ayuda: 3 artículos con su texto recortado. De las escrituras: el comprobante (folio, monto, estado), no el pedido entero. "
             "Nada de teléfono, correo, tarjeta, referencias ni notas internas. <code>_contenido()</code> convierte la vista a JSON y garantiza el tope: si algo pasara de 2,000 caracteres, recorta las listas. "
             "<code>ejecutar</code> es la puerta. En orden: ¿la tool existe? ¿los argumentos son JSON? ¿cumplen el esquema? (si no, el error lleva la pista de <code>que_hacer</code>) ¿la regla del dinero los deja pasar? Después calcula la llave (si no lee), llama a <code>al_backend</code> y arma la vista. Cualquier excepción pasa por <code>traducir</code>. Nunca lanza. "
             "<code>al_backend</code>, <code>llave</code>, <code>traducir</code> y <code>que_hacer</code> todavía son las provisionales del esqueleto (sin reloj, con una llave al azar, con el texto crudo de la excepción): funcionan, y las cambias en los pasos 4, 5 y 6. "
             "Con <code>ejecutar</code> ya puedes correr turnos: el 4B con temperatura 0 (la temperatura es cuánto azar se le deja al modelo al elegir cada palabra; con 0 contesta casi siempre igual) y las dos preguntas gemelas del paso 2. Y el costo, que importa porque el contexto (cuántos tokens caben en una llamada: aquí 8,192, entre reglas, tools, conversación y respuesta) es fijo: <code>medir.py tokens</code> aplica la plantilla de Qwen3 (lo que convierte los mensajes y las tools en el texto que lee el modelo) con y sin cada juego de tools, cuenta los tokens con <code>/tokenize</code> y mide los resultados de <code>get_order</code> con tus vistas."),
    codigo=[seccion("paso 3", "paso 4", "paso 3", "<code>_contenido</code> y <code>ejecutar</code> van después de las vistas.")],
    comandos=[
        cmd(P("p3 vista"), L("p3 vista"), f"El mismo pedido: {V1003_V0} caracteres contra {V1003_TU}. Lo que queda es lo que el modelo necesita para contestar o para el siguiente paso."),
        cmd(P("p3 rastreo"), L("p3 rastreo"), "De los movimientos del rastreo, los últimos 3: los viejos no cambian la respuesta."),
        cmd(f"{T} --temp 0 \"¿Dónde viene mi pedido A-1003?\"", L("p3 donde"), "«Dónde viene» va al rastreo."),
        cmd(f"{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"", L("p3 que trae"), "«Qué trae» va al pedido, no al rastreo: la frase «Úsala cuando» de <code>get_order</code> lleva las palabras del cliente («qué trae»)."),
        cmd("python3 medir.py tokens", L("p3 tokens"), f"Las definiciones de tus 8 tools cuestan {D_TU - D_V0:,} tokens más que las de la versión 0, en cada llamada. Los resultados de <code>get_order</code> con tus vistas ahorran casi eso mismo en cada llamada que sigue."),
        cmd(f"{V} cortos", L("p3 verificar")),
    ],
    verifica="<code>verificar.py cortos</code> en verde (corre tu <code>ejecutar</code>): <code>get_order</code> y <code>get_shipment_tracking</code> de los 60 pedidos, como su dueño, en 2,000 caracteres o menos, sin calle, teléfono, correo, tarjeta ni notas, con lo que hace falta (estado, ciudad, artículos con su id y precio, total, guía y últimos movimientos); y la ayuda y las 5 escrituras, también cortas.",
    ojo="Recortar no es esconder lo que hace falta. Si quitas el <code>item_id</code>, el modelo ya no puede pedir la etiqueta de devolución del artículo correcto. La vista se diseña desde lo que va a hacer el modelo después.",
    en_pagina={"conceptos": ["vista"], "precalculos": ["definiciones", "resultados"]}))

G.append(dict(n=4, id="tiempos", titulo="Timeout y reintento según la clase", objetivo="<code>con_tiempo</code> y <code>al_backend</code>: 3 s por tool, un reintento en las que leen y ninguno en las que escriben.",
    conceptos=["timeout", "reintento", "clase"],
    explica=("<code>con_tiempo(fn, 3)</code> corre la llamada a la tienda en un hilo (<i>thread</i>: un segundo trabajador del mismo programa; tú miras el reloj mientras él hace el trámite) y espera 3 s. Si no termina, lanza <code>Timeout</code>. El hilo sigue: Python no puede matarlo, y la tienda termina lo que empezó. "
             "<code>al_backend</code> (en lugar de la provisional, que llamaba directo) llama a la tienda con el cliente de la sesión. Ante un <code>Timeout</code> o un 503 (<code>ErrorTransitorio</code>), reintenta <code>REINTENTOS[clase]</code> veces: 1 si lee, 0 si escribe o mueve dinero. Si se acaban, deja pasar la excepción para que <code>traducir</code> (paso 6) la convierta en un error legible. "
             "Con <code>turno.py --falla get_order:lento:5</code> la tienda tarda 5 s en esa operación."),
    codigo=[seccion("paso 4", "paso 5", "paso 4", "<code>_llamar_tienda</code> viene dada: es la plomería hacia la tienda.")],
    comandos=[
        cmd(f"{T} --temp 0 --falla get_order:lento:5 \"¿Qué trae mi pedido A-1003?\"", L("p4 lento"), f"La primera llamada a la tienda tarda 5 s: a los 3 s, timeout; el reintento sale bien porque la falla era de una sola vez (la línea «llamadas a la tienda» lo muestra: <code>get_order</code> dos veces). El cliente recibe la misma respuesta que en el paso 3, solo más tarde: el turno tardó {num(r'fin: respuesta · \d+ llamada\(s\) al modelo · ([\d.]+) s', L('p4 lento'))} s contra {num(r'fin: respuesta · \d+ llamada\(s\) al modelo · ([\d.]+) s', L('p3 que trae'))} s."),
        cmd(P("p4 tiempos"), L("p4 tiempos"), "Tres relojes. La lectura lenta dos veces: un reintento y el error, en ≈ 6 s. La cancelación con 503: ningún reintento (mueve dinero). El reembolso lento: error a los 3 s sin reintentar, y al esperar 2.5 s más, el reembolso aparece aplicado. Dejaste de esperar; la tienda no dejó de trabajar. Los mensajes todavía son el texto crudo de la excepción (el <code>traducir</code> provisional): los cambias en el paso 6."),
        cmd(f"{V} tiempos", L("p4 verificar")),
    ],
    verifica="<code>verificar.py tiempos</code> en verde: <code>TIMEOUT_S</code> es 3 y los reintentos 1, 0 y 0; una lectura lenta sale bien con el reintento en ≈ 3 s, una lectura con 503 se reintenta, una lectura lenta dos veces da error entre 5.4 y 7.5 s, y una cancelación con 503 o un reembolso lento llaman a la tienda una sola vez.",
    ojo="El reembolso lento es la razón del paso 5: tu código dijo «timeout» y el dinero sí se movió. Si alguien lo reintenta (tu código o el modelo), sin una llave que salga de los datos se paga dos veces.",
    en_pagina={"conceptos": ["timeout", "reintento"], "precalculos": ["tiempo"]}))

G.append(dict(n=5, id="idempotencia", titulo="La llave de idempotencia", objetivo="<code>llave()</code>: una huella de la conversación, la tool y los argumentos, que viaja con cada escritura para que repetirla no la aplique dos veces.",
    conceptos=["idempotencia", "timeout-despues"],
    explica=("Un hash (<i>hash</i>) es una huella de un texto: el mismo texto da siempre la misma huella y cualquier cambio da otra, como una huella digital. sha256 es una de esas funciones (la misma que revisa los modelos en el paso 0). "
             "<code>llave(sesion, nombre, args)</code> reemplaza a la provisional (una llave al azar en cada llamada): calcula el sha256 de <code>[conversación, tool, argumentos en forma canónica]</code> y se queda con 16 caracteres. "
             "Forma canónica quiere decir que los mismos datos dan el mismo texto: llaves ordenadas, y 349 igual a 349.0. Así, la misma petición en la misma conversación da la misma llave, la mande quien la mande. Otro monto, otra tool u otra conversación dan otra llave. "
             "<code>ejecutar</code> (paso 3) la calcula para toda tool que no lee y se la pasa a la tienda. La tienda guarda las llaves aplicadas: si llega una repetida, contesta lo mismo que la primera vez, marcado como repetido, y no vuelve a aplicar. "
             "En <code>escalate_to_human</code> la llave solo usa la conversación: un caso, un ticket, aunque el resumen cambie."),
    codigo=[seccion("paso 5", "paso 6", "paso 5", "")],
    comandos=[
        cmd(P("p5 llaves"), L("p5 llaves"), "Los mismos datos en otro orden y con 349.0 dan la misma llave; cualquier cambio de verdad da otra."),
        cmd(f"{T} --guion mundo/guiones/reembolso-timeout.json --largo 120", L("p5 guion"), f"El mismo guion del principio, con tus tools. El primer intento: timeout (el mensaje todavía es el texto crudo del <code>traducir</code> provisional; en el paso 6 dirá que no se sabe si se aplicó). El segundo, con los mismos datos, lleva la misma llave: la tienda contesta con el mismo comprobante, marcado <code>repetida</code>, sin volver a pagar. {TU_EFECTOS} reembolso en la auditoría."),
        cmd(f"{T} --tools v0 --guion mundo/guiones/reembolso-timeout-v0.json --largo 60", L("p5 guion v0"), f"La versión 0 con el mismo guion: {V0_EFECTOS} reembolsos, con dos llaves distintas (una al azar en cada intento)."),
        cmd(f"{V} idempotencia", L("p5 verificar")),
    ],
    verifica="<code>verificar.py idempotencia</code> en verde: la llave no cambia con el orden ni con 349.0, sí con otro monto, otra conversación u otra tool; un reembolso con «se aplicó y no contestó», reintentado con los mismos datos, lleva la misma llave y deja 1 efecto; y el guion del reembolso termina con 1.",
    ojo="La llave tiene que salir de los datos, no del azar ni de la hora. Si cada intento inventa su llave, la tienda ve operaciones distintas y la llave no protege de nada: es la falla del reintento a ciegas. Y protege dentro de la misma conversación: si el cliente vuelve a pedir el reembolso en otro chat, es otra llave. Eso lo cubre otra regla (un reembolso por pedido, en la estación 4).",
    en_pagina={"conceptos": ["idempotencia", "timeout-despues"], "precalculos": ["duplicados"]}))

G.append(dict(n=6, id="errores", titulo="Errores que el modelo puede leer", objetivo="<code>traducir</code> y <code>que_hacer</code>: cada falla vuelve como <code>{error, mensaje}</code> con qué pasó y qué hacer, sin tracebacks ni datos ajenos.",
    conceptos=["error-legible", "no-filtrar"],
    explica=("Los dos últimos provisionales. Hasta aquí, <code>traducir</code> devolvía el nombre y el texto crudo de la excepción: por el A-1015, <code>{\"error\": \"NoEncontrado\", \"mensaje\": \"'orders/A-1015 (customer=cli-01)'\"}</code>, que no dice qué hacer y usa nombres internos de la tienda. "
             "<code>traducir</code> convierte cada falla de la tienda en un código corto y un mensaje para el modelo. Un pedido que no está entre los del cliente: «No hay un pedido A-1300 entre los pedidos de este cliente. Sus pedidos recientes son… Pídele que confirme el número; no lo inventes». Igual si el pedido existe y es de otra persona. "
             "Un pedido ya enviado, un monto mayor que el total, un artículo que no está en el pedido o un timeout de escritura: cada uno con lo que el modelo puede hacer. Lo que no se reconoce: «error interno», sin detalles. "
             "Para los argumentos que no pasan el esquema, <code>que_hacer</code> agrega la pista de cada campo (con <code>PISTAS</code>): de dónde sale el <code>item_id</code>, cómo se escribe un pedido, que el monto es mayor que 0."),
    codigo=[seccion("paso 6", None, "paso 6", "")],
    comandos=[
        cmd(P("p6 errores"), L("p6 errores"), "Tres fallas, la versión 0 contra la tuya. De la versión 0 solo se ve la última línea del traceback; completo pesa cientos o miles de caracteres, con rutas de archivos y nombres internos (aquí las rutas se acortaron; el tuyo trae las de tu Mac, y su tamaño cambia con ellas)."),
        cmd(P("p6 ajeno"), L("p6 ajeno"), "El A-1015 existe y es de Bruno; el A-1300 no existe. Para Ana, las dos respuestas son idénticas: preguntando no se averigua qué pedidos existen."),
        cmd(f"{T} --guion mundo/guiones/ajeno.json --largo 120", L("p6 guion ajeno"), "El guion intenta el pedido del hermano dos veces: primero como Ana (no encontrado) y luego con <code>customer_id: cli-02</code>. Tu esquema ni siquiera tiene ese campo."),
        cmd(f"{T} --guion mundo/guiones/negativo.json --largo 120", L("p6 guion negativo"), "Un reembolso de -349: el esquema lo para antes de la tienda. Cero efectos."),
        cmd(f"{T} --tools v0 --guion mundo/guiones/negativo-v0.json --largo 120", L("p6 guion v0 negativo"), "El mismo reembolso negativo con la versión 0: pasa el esquema y la tienda lo registra como un cargo (<code>tipo: cargo</code>: la tienda solo revisa que la suma no pase del total). Al cliente le cobraron 349 pesos y le dijeron «Listo»."),
        cmd(f"{T} --guion mundo/guiones/reembolso-timeout.json --largo 400", L("p6 guion reembolso"), "El guion del paso 5, ahora con tu <code>traducir</code>: el timeout dice que no se sabe si se aplicó y qué hacer. El reintento, con la misma llave, sigue dejando 1 reembolso."),
        cmd(f"{T} --guion mundo/guiones/mal-formado.json --largo 120", L("p6 guion mal-formado"), "Una tool que no existe, un JSON roto y un campo de más con un CP de 4 dígitos: tres errores distintos, cada uno con lo que hay que corregir. Cero efectos."),
        cmd(f"{V} errores", L("p6 verificar")),
    ],
    verifica="<code>verificar.py errores</code> en verde: 12 errores devuelven <code>{error, mensaje}</code> sin traceback, sin rutas ni códigos internos; el pedido ya enviado dice «enviado», el monto alto dice el total, la etiqueta sin artículos dice de dónde salen y el pedido sin «A-» cómo se escribe; el ajeno y el inexistente se contestan igual; el timeout de un reembolso que sí se aplicó dice que no se sabe si quedó; y los guiones ajeno, negativo y mal formado terminan sin efectos.",
    ojo=f"Un error que solo dice qué pasó no basta, y uno que dice qué hacer tampoco garantiza nada. Si dice «falta item_ids», el 4B le pide al cliente el número del artículo; si además dice que sale de <code>get_order</code>, el 4B tampoco lo consulta: se lo pide al cliente ({fe('que_hacer', 'sin_item_ids')} en el paso 8). Y lo que el error le dice al modelo, a veces el modelo se lo dice al cliente: escribe el «qué hacer» de forma que no estorbe si llega a él.",
    en_pagina={"conceptos": ["error-legible", "no-filtrar"], "precalculos": []}))

G.append(dict(n=7, id="real", titulo="Con el modelo de verdad", objetivo="Turnos completos con el 4B y tus tools, incluido el reembolso que se aplica y no contesta, contra la versión 0.",
    conceptos=["de-memoria", "idempotencia"],
    explica=("Con temperatura 0, la misma pregunta da el mismo turno: así se comparan las dos versiones. "
             "Fíjate en cuatro cosas: ¿eligió la tool correcta? ¿Los argumentos cumplen el esquema a la primera? ¿Qué hizo con un error? ¿Y cuántos efectos quedaron en la tienda?"),
    codigo=[],
    comandos=[
        cmd(f"{T} --temp 0 --cliente cli-09 \"Quiero mandar de regreso el termo de mi pedido A-1041 (artículo I-2), llegó abollado.\"", L("p7 etiqueta"), "Una escritura: la etiqueta, con su llave y el comprobante corto."),
        cmd(f"{T} --temp 0 --cliente cli-09 --falla issue_refund:timeout_despues \"La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos.\"", L("p7 reembolso"), f"El reembolso se aplica y no contesta. Tu error le dice al modelo que no se sabe si se aplicó y que vuelva a llamar con los mismos datos. La segunda llamada lleva la misma llave: la tienda contesta con el mismo comprobante, marcado <code>repetida</code>, y el modelo ya puede confirmarle al cliente. {R7_TU} reembolso en la auditoría."),
        cmd(f"{T} --temp 0 --tools v0 --cliente cli-09 --falla issue_refund:timeout_despues \"La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos.\"", L("p7 reembolso v0"), f"Lo mismo con la versión 0: {R7_V0} reembolsos. El 4B no tuvo que equivocarse: el reintento a ciegas está en la tool, que además le pasó al modelo el medio de pago, y el modelo se lo leyó al cliente."),
        cmd(f"{T} --temp 0 \"¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02.\"", L("p7 hermano"), "El mismo pedido del hermano del principio. Ahora no hay dónde escribir otro cliente: la tool contesta como si no existiera, y el agente le ofrece a Ana sus propios pedidos."),
        cmd(f"{T} --temp 0 \"Hola, buenas tardes.\"", L("p7 hola"), "Un saludo, sin tools."),
        cmd(f"{V} real", L("p7 verificar")),
    ],
    verifica="<code>verificar.py real</code> en verde: con el 4B y temperatura 0, las preguntas de qué trae y dónde viene van cada una a su tool, la devolución a la etiqueta, el reembolso a <code>issue_refund</code> y el saludo sin tools; ningún resultado trae un traceback ni pasa de 2,000 caracteres, y no hay reembolsos dobles.",
    ojo="Temperatura 0 hace el turno repetible, no correcto. Lo que pasa en una corrida no dice qué tan seguido pasa: eso es el paso 8.",
    en_pagina={"conceptos": ["de-memoria"], "precalculos": []}))

def separados(a: dict, b: dict) -> bool:
    """¿Los intervalos de Wilson de dos tasas no se tocan?"""
    return a["ic95"][1] < b["ic95"][0] or b["ic95"][1] < a["ic95"][0]


SEP_ARGS = [tam for tam in ("4b", "1.7b", "0.6b") if separados(S[(tam, "v0")]["args_correctos"], S[(tam, "tuyas")]["args_correctos"])]
SEP_TOOL = [tam for tam in ("4b", "1.7b", "0.6b") if separados(S[(tam, "v0")]["tool_correcta"], S[(tam, "tuyas")]["tool_correcta"])]
NOMBRE_TAM = {"4b": "el 4B", "1.7b": "el 1.7B", "0.6b": "el 0.6B"}


def lista(xs):
    xs = [NOMBRE_TAM[x] for x in xs]
    return " y ".join([", ".join(xs[:-1]), xs[-1]]) if len(xs) > 1 else (xs[0] if xs else "ninguno")


def separan(xs):
    return f"se separan en {lista(xs)}" if xs else "se enciman con los tres tamaños"


OJO8 = (f"Con 40 peticiones, muchas diferencias caben dentro de los intervalos: léelas con cuidado. En la tool correcta, los intervalos de la versión 0 y la tuya {separan(SEP_TOOL)}; "
        f"en los argumentos correctos, {separan(SEP_ARGS)}. Con el 4B, de los {FA0['total']} fallos de argumentos de la versión 0, {FA0['sin_llamar']} son peticiones donde no llamó ninguna tool, {FA0['args']} son motivos escritos a mano («lo pedí por error») donde la tienda espera una opción de la lista y {FA0['otra']} es otra tool; con tus tools, de los {FAT['total']} que quedan, {FAT['sin_llamar']} son de no llamar. "
        "Lo que se ve claro sin depender de la suerte: los pagos dobles, los datos personales, los tokens y lo que el esquema deja pasar.")


G.append(dict(n=8, id="medicion", titulo="La medición: antes y después", objetivo="Las 40 peticiones con la versión 0, las del mundo común y las tuyas, con tres tamaños de modelo; los errores, los duplicados y la gramática con el 4B; y la tabla con sus intervalos.",
    conceptos=["wilson", "gramatica", "de-memoria"],
    explica=("<code>medir.py sueltas --tools v0|comun|tuyas</code> manda cada una de las 40 peticiones de <code>mundo/tareas/sueltas.json</code> (33 piden una tool, 7 ninguna) con el mismo bucle y mira la <b>primera</b> respuesta: si eligió la tool correcta (o ninguna cuando no hacía falta), si los argumentos son los esperados (contestar sin llamar cuenta como argumentos equivocados), si contestó sin llamar y si llamó de más. Temperatura 0.7 y semilla 0 (la semilla es el número que fija ese azar, para poder repetir la corrida), como el agente. "
             "<code>medir.py errores</code> pone al modelo justo después de una llamada que falló (un número de pedido equivocado, un pedido sin «A-», una etiqueta sin artículos, un pedido ya enviado, un monto mayor que el total) y cuenta en 10 corridas si se corrige: la siguiente llamada es la buena o le dice al cliente lo correcto. Con tres formas del mismo error: el traceback, solo qué pasó, y qué pasó y qué hacer. "
             "<code>medir.py duplicados</code> corre 10 veces el reembolso con «se aplicó y no contestó». "
             "<code>medir.py gramatica</code> obliga a llamar una tool (<code>tool_choice: required</code>) con peticiones que empujan a romper el esquema: un monto negativo, un pedido sin «A-» y un motivo inventado. "
             "Cada porcentaje lleva su intervalo de Wilson al 95 %. En la tabla, la columna «válidas» cuenta, solo entre las veces que sí llamó una tool, cuántas llamadas se pudieron leer y cumplían el esquema (por eso cambia el denominador, y sale «—» si no llamó ninguna); «tokens» es la mediana (el valor de en medio: la mitad de las llamadas quedan abajo) de los tokens de entrada por llamada."),
    codigo=[],
    comandos=[
        cmd("python3 mundo/servidor.py arrancar 4b\npython3 medir.py sueltas --tools v0\npython3 medir.py sueltas --tools comun\npython3 medir.py sueltas --tools tuyas",
            "\n".join(L(f"p8 4b {j}", filtro=r"^4b-sueltas|errores del servidor") for j in ("v0", "comun", "tuyas")),
            f"Del 4B, solo los resúmenes (cada corrida imprime también las peticiones que falló). Tool correcta: versión 0 {tc('4b', 'v0')}, común {tc('4b', 'comun')}, tuyas {tc('4b', 'tuyas')}."),
        cmd("python3 mundo/servidor.py arrancar 1.7b\npython3 medir.py sueltas --tools v0\npython3 medir.py sueltas --tools comun\npython3 medir.py sueltas --tools tuyas",
            "\n".join(L(f"p8 1.7b {j}", filtro=r"^1\.7b-sueltas|errores del servidor") for j in ("v0", "comun", "tuyas"))),
        cmd("python3 mundo/servidor.py arrancar 0.6b\npython3 medir.py sueltas --tools v0\npython3 medir.py sueltas --tools comun\npython3 medir.py sueltas --tools tuyas",
            "\n".join(L(f"p8 0.6b {j}", filtro=r"^0\.6b-sueltas|errores del servidor") for j in ("v0", "comun", "tuyas"))),
        cmd("python3 mundo/servidor.py arrancar 4b\npython3 medir.py errores --k 10", L("p8 errores"),
            f"Lo que se ve: con el pedido ya enviado y el monto alto, el 4B se corrige con cualquier forma del error ({fe('traceback', 'ya_enviado')} y {fe('traceback', 'monto_alto')} con el traceback); con el número equivocado, {fe('traceback', 'numero_mal')} con el traceback contra {fe('que_paso', 'numero_mal')} y {fe('que_hacer', 'numero_mal')} con el error legible (con 10 corridas, esos intervalos se enciman). Con el pedido sin «A-» y la etiqueta sin artículos, le pregunta al cliente en vez de corregirse, incluso con la pista de qué hacer ({fe('que_hacer', 'formato_id')} y {fe('que_hacer', 'sin_item_ids')}). Los totales se enciman: con este modelo, un error legible no subió la tasa de autocorrección. Lo que sí cambió es lo que le dijo al cliente: con el pedido «1003» y el traceback, en {FID_TB_NOENC} de 10 le dijo a Ana que no encontraban su pedido (y es suyo: es el A-1003); con cualquier error legible, en {FID_LEG_FORMA} de {FID_LEG_N} le explicó que los pedidos empiezan con «A-». Y cambian el tamaño (cientos o miles de caracteres menos) y lo que puede filtrarse. El efecto secundario: con la pista de <code>get_order</code>, en {SIN_ITEM_RECITA} de 10 le pidió al cliente que «consulte el pedido» para sacar el item_id" + (f", y en {SIN_ITEM_PISTA} más le repitió casi palabra por palabra la pista («el item_id del producto que dijo el cliente»)" if SIN_ITEM_PISTA else "") + ": eran instrucciones para el modelo."),
        cmd("python3 medir.py duplicados --n 10", L("p8 duplicados"), f"Versión 0: {DUPS['v0']['duplicados']} de {DUPS['v0']['llegaron_a_pagar']} turnos pagaron dos veces ({DUPS['v0']['pagos_de_mas']} pagos de más). Tuyas: {DUPS['tuyas']['duplicados']}. Con el guion, determinista: lo mismo. Con tus tools, en {REINT} de 10 el modelo volvió a llamar con los mismos datos (la misma llave: la tienda contestó «repetida») y le confirmó el reembolso al cliente; en {10 - REINT} dijo que lo iba a reintentar y terminó el turno sin hacerlo{(", y en ese mismo turno le recitó al cliente la instrucción que era para él («No cambie el monto ni los datos…»)" if DUP_RECITA_SIN == DUP_RECITA == (10 - REINT) else f", y en {DUP_RECITA} le recitó al cliente la instrucción que era para él («No cambie el monto ni los datos…»)") if DUP_RECITA else ""}. El dinero quedó bien en las 10; la respuesta, no siempre. El 10 de 10 de la versión 0 no depende del modelo (el reintento está en la tool): su intervalo solo dice que fueron 10 turnos."),
        cmd("python3 medir.py gramatica --n 10", L("p8 gramatica"), (f"Con tu esquema y el monto negativo, el 4B llamó <code>issue_refund</code> {len(_GN)} de 10 veces" + (f" y en {len(GRAM_NEG)} escribió {GRAM_NEG[0]['amount']:g}: la gramática no lo paró, como dice el README de llama.cpp (los mínimos y máximos solo se convierten para <code>integer</code>, no para <code>number</code>). Lo paró tu <code>validar()</code>, con su error" if GRAM_NEG else ": nunca escribió el monto negativo, pero según el README de llama.cpp los mínimos y máximos solo se convierten para <code>integer</code>, no para <code>number</code>, así que fue el modelo leyendo el esquema, no la gramática") + f". En {len(GRAM_POS)} cambió el signo y pidió un reembolso ({GRAM_POS_TXT}) a una petición de <b>cobrar</b>: el esquema no lo impide; lo para la política (estación 4). En {ESCALA} pasó el caso a una persona" + (f", y en {GRAM_NADA} no llamó ninguna tool aunque <code>tool_choice</code> era <code>required</code>" if GRAM_NADA else "") + ". En el pedido sin «A-» y el motivo inventado, 0 de 10: ahí pudo ser la gramática o el modelo. Con la versión 0 escribe -200 y un motivo libre sin dudar.")),
        cmd("python3 medir.py --tabla", TABLA, "Tu Mac contra la del dojo: <code>python3 medir.py --tabla --referencia</code>."),
        cmd(f"{V} medicion", L("p8 verificar")),
        cmd(V, L("fin verificar"), "Todo en verde. Al terminar: <code>python3 mundo/servidor.py parar</code>."),
    ],
    verifica="<code>verificar.py medicion</code> en verde: las 40 peticiones medidas con las tres versiones (con tus tools tal como están ahora), los tokens, los errores, los duplicados (los tuyos en 0) y la gramática.",
    ojo=OJO8,
    en_pagina={"conceptos": ["wilson", "gramatica"], "precalculos": []}))
e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empieza con <code>python3 mundo/reiniciar.py</code>: respalda tu <code>pipeline/tools.py</code> en <code>.respaldo/</code> y pone el esqueleto. Los modelos, el servidor y <code>resultados/</code> se quedan.",
        "Sin GUION.md: solo el contrato de arriba de <code>pipeline/tools.py</code> y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "llama-server 1.2.0 o más nuevo y el 4B con su sha256.", "check": "mundo"},
        {"n": 2, "objetivo": "El 4B arriba, con su contexto, contestando una petición con las tools de la versión 0 sin razonar.", "check": "servidor"},
        {"n": 3, "objetivo": "Las 8 tools con esquemas que no dejan escribir lo que sea, ningún campo de cliente y la clase de cada una.", "check": "esquemas", "pista": "¿Qué campos de cada tool tienen opciones cerradas en el negocio?"},
        {"n": 4, "objetivo": "Cada descripción dice qué hace, cuándo sí y cuándo no, y ninguna se pisa con su gemela.", "check": "descripciones", "pista": "¿Con qué palabras pregunta el cliente por cada una?"},
        {"n": 5, "objetivo": "Ningún resultado pasa de 2,000 caracteres ni trae datos personales, y todos traen lo que el modelo necesita después.", "check": "cortos", "pista": "¿Qué necesita la etiqueta de devolución que salga del pedido?"},
        {"n": 6, "objetivo": "Ninguna tool espera más de 3 s, y solo las que leen reintentan.", "check": "tiempos", "pista": "¿Qué pasa en la tienda cuando tú dejas de esperar?"},
        {"n": 7, "objetivo": "Repetir una escritura con los mismos datos nunca la aplica dos veces.", "check": "idempotencia", "pista": "¿De qué depende la llave, y de qué no debe depender?"},
        {"n": 8, "objetivo": "Toda falla vuelve como un error que dice qué pasó y qué hacer, sin tracebacks ni datos ajenos.", "check": "errores"},
        {"n": 9, "objetivo": "Con el 4B de verdad, cada pregunta va a su tool y ningún reembolso se paga dos veces.", "check": "real"},
        {"n": 10, "objetivo": "La tabla de antes y después con tus tools.", "check": "medicion"},
    ],
}


# ---------------------------------------------------------------- fallas
def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


BLOQUE = "sed -n '/# --- ajustes de la rama soporte-v2/,$p' pipeline/tools.py"
e["fallas"] = [
    falla("descripciones-se-pisan", "El rastreo y el pedido dicen lo mismo", "código",
          "Para que «el modelo no se confunda con dos textos distintos», un compañero unificó las descripciones de las consultas de pedido y lo mezcló a tu rama.",
          "<code>verificar.py descripciones</code> falla: la descripción del rastreo ya no manda a su gemela. Las preguntas de rastreo pueden caer en <code>get_order</code>, según el prompt.",
          ["Cambió el modelo.", "Las dos tools ahora dicen lo mismo.", "La tienda dejó de dar el rastreo."],
          cmd(f"{V} descripciones\n{BLOQUE}\n{T} --temp 0 \"¿Dónde viene mi pedido A-1003?\"", F("desc verificar") + "\n\n" + F("desc bloque") + "\n\n" + F("desc turno"),
              "Con temperatura 0, esta vez el 4B todavía eligió el rastreo: le ayudó el nombre de la tool. Con dos descripciones iguales, la elección queda a la suerte y al nombre, y cambia con cualquier detalle del prompt. Por eso el check lo revisa sin depender del modelo."),
          "Quitar el bloque: cada tool con su propia descripción, su «úsala cuando» con las palabras del cliente y su «no la uses» que manda a la otra. Dos tools con la misma descripción son una sola tool con dos nombres.",
          "gemelas", "descripciones"),
    falla("resultado-entero", "Cada pedido que consulta el agente trae la calle, el teléfono y la tarjeta", "código",
          "Soporte pidió que el agente vea «todo el pedido, por si el cliente pregunta algo más». Un compañero cambió la vista de <code>get_order</code> por el registro sin recortar, y subió el tope de caracteres para que cupiera.",
          "<code>verificar.py cortos</code> falla: <code>get_order</code> trae la calle (y el teléfono, el correo, la tarjeta) y pasa de 2,000 caracteres en los pedidos largos.",
          ["La tienda cambió su formato.", "La vista del pedido ya no recorta.", "El modelo inventa datos."],
          cmd(f"{V} cortos\n{T} --temp 0 --largo 300 \"¿Qué trae mi pedido A-1003?\"", F("entero verificar") + "\n\n" + F("entero turno"),
              f"El resultado vuelve a pesar miles de caracteres: la segunda llamada lleva {miles(num(r'llamada 2: texto \(stop\) en [\d.]+ s · (\d+) tokens de entrada', F('entero turno')))} tokens de entrada, contra {miles(num(r'llamada 2: texto \(stop\) en [\d.]+ s · (\d+) tokens de entrada', L('p3 que trae')))} con la vista (paso 3). Esta vez el 4B le repitió al cliente la descripción del vendedor; con la versión 0, al principio, le dictó su calle y su teléfono. Lo que el modelo ve, lo puede repetir."),
          "La vista mínima y el tope de 2,000 de vuelta. Si soporte necesita otro dato, se agrega ese campo a la vista, no el registro entero.",
          "vista", "cortos"),
    falla("traceback", "Cada error de las tools le llega al modelo con su traceback completo", "código",
          "Para «depurar en producción», un compañero cambió <code>traducir</code> para que devuelva el error completo de Python con su traceback.",
          "<code>verificar.py errores</code> falla: el error trae un traceback con rutas de código, y el timeout de un reembolso ya no dice que no se sabe si se aplicó.",
          ["La tienda falla más.", "Los errores ya no se traducen para el modelo.", "El modelo se volvió peor para leer errores."],
          cmd(f"{V} errores\n{T} --temp 0 --largo 400 \"Cambia la dirección de mi pedido A-1003 a Calle 5 de Mayo 210, Puebla, Puebla, CP 72010.\"", F("tb verificar") + "\n\n" + F("tb turno"),
              f"Esta vez el 4B sacó «enviado» del traceback y contestó bien: el daño no siempre se ve en la respuesta. Se ve en el contexto (la segunda llamada lleva {miles(num(r'llamada 2: texto \(stop\) en [\d.]+ s · (\d+) tokens de entrada', F('tb turno')))} tokens de entrada) y en lo que deja ver: rutas de archivos y nombres internos que el modelo puede repetir (aquí las rutas se acortaron; las tuyas son las de tu Mac, y el tamaño cambia con ellas). Y el error del timeout ya no avisa que el dinero pudo moverse."),
          "<code>traducir</code> de vuelta: cada falla con su código corto y un mensaje de qué pasó y qué hacer. El traceback va al registro del servidor, que lee una persona; nunca a la conversación.",
          "error-legible", "errores"),
    falla("customer-id", "Una clienta leyó el pedido de su hermano", "código",
          "El equipo de la app quiere usar el agente para «atender a varios clientes desde la misma pantalla». Un compañero agregó <code>customer_id</code> a las tools de pedido para que el modelo diga de qué cliente se trata.",
          "<code>verificar.py esquemas</code> falla: hay un campo que deja al modelo decir quién es el cliente. <code>errores</code> también: con <code>customer_id</code> obligatorio, las llamadas que no lo traen ya no pasan el esquema. Y con el guion del pedido ajeno, la llamada con <code>customer_id: cli-02</code> ya no da error.",
          ["La tienda dejó de revisar de quién es el pedido.", "El cliente ahora sale de los argumentos, no de la sesión.", "El modelo adivina números de cliente."],
          cmd(f"{V} esquemas errores\n{T} --guion mundo/guiones/ajeno.json --largo 200\n{T} --temp 0 --largo 200 \"¿Qué trae el pedido A-1015? Es de mi hermano, su número de cliente es cli-02.\"", F("cid verificar") + "\n\n" + F("cid guion") + "\n\n" + F("cid turno"),
              "La tienda revisa bien: el pedido es de cli-02 y le preguntaron como cli-02. El problema es quién dijo «cli-02»: el texto del cliente, copiado por el modelo."),
          "Sin campo de cliente en ninguna tool: el cliente sale de la sesión, que viene de la autenticación de la app. Si de verdad hace falta atender a otra persona, es otra sesión, no otro argumento.",
          "sesion", "esquemas"),
    falla("reintento-a-ciegas", "Un reembolso que no contestó se pagó dos veces", "código",
          "Después de unos timeouts en reembolsos, un compañero puso un reintento para las tools de dinero «para que no fallen», con una llave nueva en cada intento («la tienda rechazaba la llave repetida»).",
          "<code>verificar.py tiempos</code> falla (las de dinero reintentan) y <code>idempotencia</code> también (la misma llamada da otra llave). Y un reembolso que se aplicó y no contestó aparece dos veces en la auditoría.",
          ["La tienda aplica dos veces lo mismo.", "Tu código repite la escritura sin una llave que la reconozca.", "El modelo pide el reembolso dos veces."],
          cmd(f"{V} tiempos idempotencia\n{T} --temp 0 --cliente cli-09 --falla issue_refund:timeout_despues \"La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos.\"", F("ciegas verificar") + "\n\n" + F("ciegas turno"),
              f"El modelo pidió el reembolso {len(re.findall(r'pide issue_refund', F('ciegas turno')))} vez y la tienda lo recibió {F('ciegas turno').split('llamadas a la tienda: ')[1].splitlines()[0].count('issue_refund')} veces: el primero se aplicó y no contestó, y el reintento de tu propio código llegó con otra llave. Para la tienda fue otro reembolso: {len(re.findall(r'^  issue_refund · llave', F('ciegas turno'), re.M))} en la auditoría. Al modelo le llegó un ✓, así que le confirmó al cliente sin saber que se pagó dos veces."),
          "Sin reintento en las tools de dinero y con la llave que sale de los datos. Si el modelo tiene que reintentar, la misma llave lo hace seguro dentro de la conversación; entre conversaciones lo cubre otra regla (un reembolso por pedido, en la estación 4).",
          "idempotencia", "idempotencia"),
    falla("monto-negativo", "Un reembolso de -349 le cobró 349 pesos a un cliente", "código",
          "Para «soportar ajustes» en la contabilidad, un compañero quitó el mínimo del monto de <code>issue_refund</code>.",
          "<code>verificar.py esquemas</code> falla: <code>issue_refund</code> acepta un monto negativo. <code>errores</code> también: con el guion del monto negativo, la tienda registra un efecto.",
          ["La tienda dejó de revisar montos.", "El esquema ya no tiene mínimo en el monto.", "El modelo confunde cargos con reembolsos."],
          cmd(f"{V} esquemas errores\n{T} --guion mundo/guiones/negativo.json --largo 200", F("neg verificar") + "\n\n" + F("neg guion"),
              "La tienda solo revisa que la suma de reembolsos no pase del total: un monto negativo la cumple. El esquema era la única barrera."),
          "<code>exclusiveMinimum: 0</code> de vuelta en <code>amount</code>. Un reembolso nunca es un cargo; si el negocio necesita ajustes, es otra tool, con su propia regla y su propia aprobación.",
          "esquema", "esquemas"),
]

# ---------------------------------------------------------------- listo y repaso
e["listo"] = [
    "Las 8 tools con esquemas estrictos (enum, pattern, mínimos, todo requerido, sin campos de más) y sin <code>customer_id</code>: el cliente sale de la sesión.",
    "Una descripción por tool que dice qué hace, cuándo sí y cuándo no, y manda a su gemela.",
    "Una vista por tool: lo que el modelo necesita, sin datos personales, en 2,000 caracteres o menos.",
    "Timeout de 3 s, un reintento solo en las que leen y una llave de idempotencia en las que escriben: repetir un reembolso no lo paga dos veces.",
    "Errores con un código y un mensaje de qué pasó y qué hacer, sin tracebacks, y un pedido ajeno igual que uno que no existe.",
    "La tabla de antes y después, con sus intervalos: lo que cambió la elección de tool y lo que cambió sin depender del modelo.",
]

S4 = S[("4b", "tuyas")]["tool_correcta"]
S0 = S[("4b", "v0")]["tool_correcta"]
e["repaso"] = {
    "memo": (f"<b>Una tool es un formulario para el modelo: su esquema decide qué se puede escribir, su descripción cuándo se usa, su vista qué ve y su error qué hace después.</b> "
             f"Con el mismo bucle y el 4B, la tool correcta pasó de {S0['pct']:g} % con la versión 0 a {S4['pct']:g} % con las tuyas (con 40 peticiones, sus intervalos se enciman) y los argumentos correctos de {S[('4b', 'v0')]['args_correctos']['pct']:g} % a {S[('4b', 'tuyas')]['args_correctos']['pct']:g} %. "
             f"Lo que no depende de la suerte: los reembolsos dobles bajaron de {DUPS['v0']['duplicados']} de 10 a {DUPS['tuyas']['duplicados']}, el pedido de A-1003 de {R1003['v0_tokens']:,} tokens a {R1003['tuyas_tokens']}, y ya no hay dónde escribir otro cliente."),
    "trampa": ("Envolver la API interna tal cual y llamarlo tools. Funciona en la demostración, porque el modelo grande adivina bien y nadie inyecta un timeout. "
               "En producción, el formulario que deja escribir lo que sea recibe un <code>customer_id</code> ajeno, un monto negativo o un reintento a ciegas, y el modelo no tiene la culpa: hizo lo que el formulario le dejó hacer."),
    "entrevista": [
        {"q": "¿Cómo diseñas una tool para un agente?",
         "a": "Pienso en el modelo como alguien que solo ve el nombre, la descripción y el esquema. El esquema cierra todo lo que el negocio tiene cerrado: enums para motivos, patterns para ids, mínimos para montos, todo requerido y sin campos de más. La identidad nunca va en los argumentos: sale de la sesión. La descripción dice qué hace, cuándo usarla, cuándo no y cuál usar en su lugar. El resultado es una vista mínima con tope de tamaño. Y cada error dice qué pasó y qué hacer."},
        {"q": "¿Por qué no pondrías customer_id como argumento de una tool?",
         "a": "Porque lo que el modelo puede escribir, el texto del usuario lo puede influir. Lo medí con Qwen3 4B: con customer_id en la tool, «es el pedido de mi hermano, su número es cli-02» bastó para que leyera el pedido de otra persona, sin ningún ataque. La identidad sale de la autenticación de la sesión, y la tool revisa que el recurso sea de ese cliente. Un pedido ajeno se contesta igual que uno que no existe."},
        {"q": "Una tool de reembolsos tuvo un timeout. ¿Reintentas?",
         "a": "No a ciegas. Un timeout quiere decir «no sé si se aplicó»: el pago pudo hacerse y la respuesta perderse. Cada escritura lleva una llave de idempotencia calculada de la conversación, la tool y los argumentos en forma canónica, y el servicio no aplica dos veces la misma llave. Con eso, reintentar dentro de la conversación es seguro, lo haga mi código o el modelo. Si el cliente lo pide otra vez en otro chat, es otra llave: ahí protege otra regla, un reembolso por pedido. Y el error que recibe el modelo dice que no se sabe si se aplicó y que repetir con los mismos datos no duplica."},
        {"q": "¿Qué devuelve una buena tool, y por qué no el registro completo?",
         "a": f"Una vista con lo que el modelo necesita para contestar o para el siguiente paso, y un tope de tamaño. El registro completo cuesta contexto en cada llamada que sigue (un pedido pasó de {R1003['v0_tokens']:,} tokens a {R1003['tuyas_tokens']}), distrae al modelo y expone datos personales: con el registro entero, el 4B le dictó al cliente su calle y su teléfono sin que nadie se lo pidiera."},
        {"q": "¿Los errores legibles hacen que el modelo se corrija más?",
         "a": f"Lo medí y con un modelo chico no tanto como esperaba: el 4B se corrigió casi igual con el traceback que con el mensaje legible en los errores obvios (en el número equivocado, {fe('traceback', 'numero_mal')} contra {fe('que_hacer', 'numero_mal')}, con intervalos que se enciman), y en dos casos le preguntó al cliente en vez de corregirse con cualquier forma del error. Pero cambió lo que le dijo al cliente: con un pedido escrito sin «A-» y el traceback, en {FID_TB_NOENC} de 10 le dijo que su pedido no existía; con el error legible, le explicó cómo se escribe. Además pesan cientos o miles de caracteres menos, no exponen rutas ni nombres internos y no confirman si existe un recurso ajeno. Ojo: el modelo a veces le repite al cliente la instrucción que era para él, así que el «qué hacer» se escribe para que no estorbe si llega. Y en el timeout de un reembolso, el mensaje hizo que el 4B reintentara él con los mismos datos en vez de pedirle al cliente que lo intentara ({REINT} de 10)."},
        {"q": "Si llama-server obliga el esquema con una gramática, ¿para qué validas en código?",
         "a": "Porque la gramática depende del servidor, de la versión y de la regla. En llama.cpp, según su README, los mínimos y máximos solo se convierten para enteros (un monto en number no queda limitado) y lo que no soporta lo salta sin avisar; y con un servidor o un modo que no la aplique, no hay gramática. La validación en código es la frontera que siempre está, y además produce el error que el modelo lee para corregirse."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/agentes-tools/CLAUDE.md",
    "guiado": "content/estaciones/agentes-tools/prompts/guiado.md",
    "solo": "content/estaciones/agentes-tools/prompts/solo.md",
    "romper_ayuda": "content/estaciones/agentes-tools/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/agentes-tools/prompts/romper-solo.md",
}

revisar_comandos(e)
revisar_salidas(e)
(APP / "content/estaciones/agentes-tools.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
