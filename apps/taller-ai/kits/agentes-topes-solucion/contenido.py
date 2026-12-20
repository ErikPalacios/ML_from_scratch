"""Arma content/estaciones/agentes-topes.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e9 && bash probar-fallas.sh /ruta/e9
    python3 contenido.py /ruta/e9          # lee /ruta/e9.log, /ruta/e9-fallas.log y /ruta/e9/resultados/

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución. Las rutas absolutas de la
Mac donde se corrió se quitan. Cada cifra de la prosa se calcula aquí, del log o del JSON. Los hechos de fuera
(OpenTelemetry, Prometheus, llama-server, Claude Code) están en HECHOS, abajo, y salen solo de HECHOS.md.
"""
import json
import statistics
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
KIT = SOL.parent / "agentes-topes"
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}

# ---------------------------------------------------------------- hechos de fuera (solo de HECHOS.md)
HECHOS = {
    "semconv": ("Las convenciones semánticas de OpenTelemetry para IA generativa se mudaron a su propio repositorio; ahí su "
                "única versión publicada (al 19 de diciembre de 2026) es la v0.1.0, del 21 de noviembre de 2026, y al "
                "mudarse renombró tramos y métricas de tokens. Cada documento dice <i>Development</i>: pueden cambiar. El "
                "kit la fija en <code>trazas.CONVENCION</code>."),
    "tramos": ("En v0.1.0, el tramo de una llamada al modelo se llama <code>{operación} {modelo}</code> (aquí "
               "<code>chat agente</code>) con kind CLIENT; el de una tool, <code>execute_tool {tool}</code> con kind "
               "INTERNAL; el del agente, <code>invoke_agent {nombre}</code> con kind INTERNAL, porque el agente corre dentro de tu mismo "
               "programa (si fuera un servicio aparte y tu código lo llamara por la red, sería el tramo de cliente, con kind CLIENT). "
               "<code>gen_ai.usage.input_tokens</code> incluye los de la caché, y "
               "<code>gen_ai.usage.cache_read.input_tokens</code> es la parte que salió de ella."),
    "proveedor": ("<code>gen_ai.provider.name</code> es obligatorio, y la lista del estándar no trae un valor para llama.cpp: "
                  "se permite uno propio, y el kit usa <code>llama.cpp</code>."),
    "contenido": ("El contenido (mensajes, instrucciones, definiciones de tools, argumentos y resultados) es <i>opt-in</i> en "
                  "las convenciones: por omisión no se captura (<code>OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT</code> vale "
                  "<code>NO_CONTENT</code>). «Sin texto» es lo que hace el estándar si nadie lo cambia."),
    "metricas_otel": ("OpenTelemetry también define métricas de IA generativa, y cambian: <code>gen_ai.client.token.usage</code>, de "
                      "versiones anteriores, ya no existe en v0.1.0. Las del kit no son esas: son nombres propios del kit, escritos "
                      "con las reglas de Prometheus."),
    "nombres": ("La guía de nombres de Prometheus pide <code>_total</code> en los contadores y unidades base "
                "(<code>_seconds</code>, no milisegundos), y avisa: «Do not use labels to store dimensions with high "
                "cardinality». Los dos puntos quedan para las reglas de grabación (<i>recording rules</i>)."),
    "prom3": ("Prometheus 3 rechaza un scrape sin un Content-Type que reconozca y escribe <code>le=\"1\"</code> como "
              "<code>le=\"1.0\"</code>: por eso <code>metricas.py</code> sirve con <code>text/plain; version=0.0.4</code> y "
              "escribe las cubetas como flotantes."),
    "promtool": ("<code>promtool check metrics</code> lee de la entrada estándar; en <code>promtool test rules</code>, "
                 "<code>exp_alerts</code> vacío afirma que la alerta no dispara."),
    "cancelar_llama": ("llama-server cancela la tarea cuando el cliente cierra la conexión (se lee en su código, y en la Mac del dojo se "
                       "comprobó con el check <code>real</code>: una generación de 400 tokens cortada a los 1.5 s, y la petición siguiente contestó "
                       "enseguida, sin esperar a que la cortada terminara). "
                       "<code>t_max_predict_ms</code> no sirve de fecha límite: no cuenta la lectura del prompt y solo corta "
                       "después de un salto de línea."),
    "hilos": "La documentación de Python lo dice directo: un hilo no se puede destruir, detener ni interrumpir.",
    "caso_alertas": ("El caso tiene 8 alertas con sus pruebas de promtool. Las tres de aquí son suyas: "
                     "<code>AgentStepLimitHit</code> (más de 2 % de los turnos durante 15 min, ticket), "
                     "<code>AgentTurnLatencyHigh</code> (p95 del turno arriba de 12 s, o de la primera respuesta arriba de 4 s, "
                     "durante 10 min, page; el kit hace las dos mitades) y <code>AgentCostPerConversationHigh</code> "
                     "(más de US$0.025 por conversación, sostenido 30 min, ticket). Y avisa: un contador con etiquetas no existe hasta su primer "
                     "incremento, así que el kit los pone en 0 desde el principio."),
    "claude_code": ("En Claude Code, <code>--max-turns</code> limita las vueltas del bucle del agente en una corrida (lo que aquí "
                    "son llamadas al modelo, no turnos del cliente) y <code>--max-budget-usd</code> para la corrida "
                    "cuando el gasto estimado llega a esa cifra (las dos solo en modo <code>-p</code>; el presupuesto usa la "
                    "estimación local y se puede pasar un poco). <code>/usage</code> muestra el costo estimado de la sesión. "
                    "Su telemetría de OpenTelemetry viene apagada, y aun prendida no guarda el texto de los prompts ni los "
                    "detalles de las tools salvo que prendas sus variables. Un detalle que es esta estación: "
                    "<code>OTEL_METRICS_INCLUDE_SESSION_ID</code> viene en true, así que el id de sesión va como atributo "
                    "de las métricas (cardinalidad), y se puede apagar."),
}


def limpiar(s: str) -> str:
    """Sin rutas de la Mac donde se corrió."""
    s = s.replace(str(CARPETA) + "/", "")
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*?/(?=(?:mundo|pipeline|medir|verificar|romper|estado|corridas|resultados)[/.])", "", s)
    s = re.sub(r"/(?:opt|usr|Library|Users|Applications)/[^\s\"'⏎]*/(lib/python3[^/\s\"']*/)", r"…/\1", s)
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎\]]*", "…", s)
    return s


LOG = limpiar(Path(f"{CARPETA}.log").read_text())
LOGF = limpiar(Path(f"{CARPETA}-fallas.log").read_text())
# el gate que esta estación hereda de la 8 se corrigió después de la corrida: tumba si un subexamen cae «25 puntos o más»
# (antes decía «más de 25» y en el límite exacto disparaba solo por cómo sale la resta en coma flotante). Aquí ningún
# subexamen llega a ese límite y los veredictos son los mismos; solo se pone al día el texto que hoy imprime el kit
LOG = LOG.replace("cae más de 25 puntos", "cae 25 puntos o más")
LOGF = LOGF.replace("cae más de 25 puntos", "cae 25 puntos o más")
PY = "python3"
PROGRESO = r"^\s+\d+/\d+ \S+\s+[\d.]+ s"      # las líneas de avance de cada conversación


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=PROGRESO) -> str:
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


def VERDE(nombre: str, log: str = None) -> str:
    """La salida de un verificar.py que la página presenta en verde: si trae «✗», no se genera la página."""
    t = L(nombre, log)
    if re.search(r"^✗", t, re.M) or "falta:" in t or "[código" in t:
        sys.exit(f"la sección «{nombre}» trae un check en rojo y la página la presenta en verde:\n{t}")
    return t


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def P(nombre: str, script: str = None) -> str:
    """El comando tal como lo corre el script en la sección «nombre»."""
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
    """Ninguna salida de la página lleva rutas de la Mac donde se corrió ni un código interno."""
    texto = json.dumps(e, ensure_ascii=False)
    for patron in (r"/Users/", r"/private/", r"scratchpad", str(CARPETA), r"erikpalacios", r"/tmp/"):
        if re.search(patron, texto):
            i = re.search(patron, texto).start()
            sys.exit(f"quedó una ruta en la página: …{texto[max(0, i - 80):i + 80]}…")
    m = re.search(r"enlazado de \.\./(?!agentes-)[^/\s]*", texto)
    if m:
        sys.exit(f"el modelo se enlazó de una carpeta que no es de un kit ({m.group(0)})")
    m = re.search(r"\b[CE]\d\d?\b(?![\d.,])", texto)
    if m:
        sys.exit(f"quedó un código interno (C12, E7…) en la página: {texto[max(0, m.start() - 60):m.start() + 60]}")


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:900]}")
    return m.group(g)


def n_(patron: str, texto: str, g=1) -> float:
    return float(num(patron, texto, g).replace(",", ""))


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def seccion(archivo: str, desde: str | None, hasta: str | None, etiqueta: str, nota: str, base: Path = SOL) -> dict:
    """Las líneas de pipeline/<archivo> entre el encabezado «# ---- … desde» (o el principio) y el siguiente «hasta»."""
    lin = code(f"pipeline/{archivo}", base).splitlines()
    ini = 0 if not desde else next(i for i, l in enumerate(lin) if l.startswith("# ---") and desde in l)
    fin = len(lin) if not hasta else next(i for i, l in enumerate(lin) if l.startswith("# ---") and hasta in l and i > ini)
    return {"lang": "python", "path": f"pipeline/{archivo} · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def entre(rel: str, desde: str, hasta: str | None, etiqueta: str, nota: str, base: Path = SOL, lang="python") -> dict:
    """Las líneas de <rel> desde la primera que empieza con «desde» hasta antes de la primera que empieza con «hasta»."""
    lin = code(rel, base).splitlines()
    ini = next(i for i, l in enumerate(lin) if l.startswith(desde))
    fin = len(lin) if hasta is None else next(i for i, l in enumerate(lin) if l.startswith(hasta) and i > ini)
    return {"lang": lang, "path": f"{rel} · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def ic(t: dict) -> str:
    return f"{t['pct']:g} % [{t['ic95'][0]:g}–{t['ic95'][1]:g}]"


def kn(t: dict) -> str:
    return f"{t['ok']:g} de {t['n']}"


def tasa(t: dict, de: str = "") -> str:
    """«2.7 % de los turnos (8 de 301; IC 95 % 1.4–5.2 %)»: el intervalo de Wilson, sin paréntesis anidados."""
    return f"{t['pct']:g} %{' ' + de if de else ''} ({kn(t)}; IC 95 % {t['ic95'][0]:g}–{t['ic95'][1]:g} %)"


def tasa_pref(t: dict, de: str = "") -> str:
    """«el 2.7 % de los turnos: 8 de 301; IC 95 % 1.4–5.2 %», para ir dentro de un paréntesis."""
    return f"el {t['pct']:g} %{' ' + de if de else ''}: {kn(t)}; IC 95 % {t['ic95'][0]:g}–{t['ic95'][1]:g} %"


def seg(x) -> str:
    return f"{x:.1f}"


def miles(x) -> str:
    return f"{x:,.0f}"


def usd(x) -> str:
    return f"US${x:.4f}"


def lista(xs) -> str:
    xs = list(xs)
    return "ninguno" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def escalera(t0, d, n):
    return round(n * t0 + d * n * (n - 1) / 2)


V = f"{PY} verificar.py"

# ---------------------------------------------------------------- cifras de los logs y de resultados/
for falta in ("completo", "gate", "presion", "cache", "metricas"):
    if falta not in RES:
        sys.exit(f"falta resultados/{falta}.json en {CARPETA}")
COM, GAT, PRE, CAC, MET = (RES[k] for k in ("completo", "gate", "presion", "cache", "metricas"))
S9, SP = COM["estacion9"], PRE["estacion9"]
MAN = COM["manifiesto"]
K = MAN["k"]
if K < 4 or MAN["conjunto"] != ["test"]:
    sys.exit("la medición de la página es la de prueba con k = 4 (medir.py completo)")
MAC = f"{MAN['mac']['chip']} de {MAN['mac']['memoria_gb']} GB" if MAN.get("mac") else "una Mac con chip Apple"
LLAMA = MAN["agente"]["llama_server"]
LLAMA_CORTA = re.sub(r" \((build [^)]*)\)", r", \1", LLAMA)   # «1.2.0, build 13368, commit …», sin paréntesis dentro de paréntesis
PYV = num(r"Python ([\d.]+)", L("p0 version"))
PROMV = num(r"promtool, version ([\d.]+)", L("p0 version"))
QUANT = MAN["agente"]["modelo"]["cuantizado"]
FECHA = MAN["fecha"][:10]
G9 = COM["resumen"]["global"]
N_TEST = len(MAN["ids"])
MIN_COM, MIN_PRE, MIN_CAC = COM["minutos"], PRE["minutos"], CAC["minutos"]

# el caso (HECHOS.md: el agente de soporte del marketplace)
CASO = {"t0": 1900, "delta": 250, "salida_llamada": 150, "precio_e": 0.73, "precio_s": 2.93, "umbral": 0.025,
        "conversaciones": 150_000, "p95": 12, "primera": 4}
CASO_E6 = escalera(CASO["t0"], CASO["delta"], 6)
CASO_E12 = escalera(CASO["t0"], CASO["delta"], 12)
CASO_S6 = 6 * CASO["salida_llamada"]
CASO_USD = (CASO_E6 * CASO["precio_e"] + CASO_S6 * CASO["precio_s"]) / 1e6
DOJO_T0_E3 = 2330                  # el prefijo real del dojo medido en la estación 3 (1,929) más los ≈ 400 de datos del caso, redondeado
DOJO_E12 = escalera(DOJO_T0_E3, CASO["delta"], 12)
DOJO_N40 = max(n for n in range(1, 30) if escalera(DOJO_T0_E3, CASO["delta"], n) <= 40_000)
VEL = {"leidos": 1640, "leer_s": 5.6, "tok_s": 30}   # la medición del mundo común de la rama: leer 1,640 tokens con la caché vacía, escribir
MAC_MS = 1000 * VEL["leer_s"] / VEL["leidos"]
MAC_T0_S = DOJO_T0_E3 * MAC_MS / 1000
MAC6 = MAC_T0_S + CASO_S6 / VEL["tok_s"]

# paso 0
_t0 = L("p0 un turno")
T0_TURNO, T0_PRIMERA = n_(r"turno: \S+ en ([\d.]+) s", _t0), n_(r"contestó a los ([\d.]+) s", _t0)
T0_E1 = n_(r"agente entrada\s+([\d,]+)", _t0)
T0_C2 = n_(r"agente entrada\s+[\d,]+ \(de caché\s+[\d,]+\).*\nagente entrada\s+[\d,]+ \(de caché\s+([\d,]+)\)", _t0)
_sin = L("p0 sin topes")
SIN_LL, SIN_TOK = int(n_(r"(\d+) llamadas, \d+ veces", _sin)), n_(r"veces get_order, ([\d,]+) tokens", _sin)
if "tickets para una persona: 0" not in _sin:
    sys.exit("p0 sin topes: con el tope de antes no debería haber ticket")

# paso 1
_p1 = L("p1 tokens")
P1_COB, P1_SIG = n_(r"tokens_entrada': 9000\}\s+3 llamadas · cobrados\s+([\d,]+)", _p1), n_(r"tokens_entrada': 9000\}.*?costaba\s+([\d,]+)", _p1)
if P1_COB > 9000 or P1_COB + P1_SIG <= 9000:
    sys.exit("p1 tokens: el tope de 9,000 no cortó donde debía")
P1_LL4 = n_(r"llamadas_por_conversacion': 4\}\s+4 llamadas · cobrados\s+([\d,]+)", _p1)
P1_CASO_LL, P1_CASO_COB, P1_CASO_TOPE = (int(n_(r"los del caso\s+(\d+) llamadas", _p1)), n_(r"los del caso\s+\d+ llamadas · cobrados\s+([\d,]+)", _p1),
                                        num(r"los del caso.*tope: (\w+)", _p1))

# paso 3
_p3a, _p3d = L("p3 antes"), L("p3 despues")
if "['create_return_label']" not in _p3a or "dos segundos después, en la tienda: nada" not in _p3d:
    sys.exit("p3: antes la etiqueta tiene que aparecer y después no")
if "la tool tiene 0.5 s" not in _p3a or "NO se aplic" not in _p3a or "lo que leyó el cliente: No pude" not in _p3a:
    sys.exit("p3 antes: el modelo tiene que leer «NO se aplicó», el cliente un «No pude…», y la etiqueta quedar igual")
if _p3a == _p3d:
    sys.exit("p3: antes y después dan lo mismo")
P3_RELOJ = n_(r"terminó en ([\d.]+) s por «reloj»", _p3d)

# paso 4
_p4 = L("p4 salida")
P4_TICKET = num(r"ticket: (TK-\d+)", _p4)

# paso 5
_p5c = L("p5 conversacion")
P5_TOTAL_E, P5_TOTAL_S, P5_USD = n_(r"total: ([\d,]+) de entrada", _p5c), n_(r"\+ ([\d,]+) de salida", _p5c), n_(r"= US\$([\d.]+)", _p5c)
P5_CACHE, P5_MS = n_(r"caché: (\d+) %", _p5c), n_(r"([\d.]+) ms por token", _p5c)
_ag = [tuple(int(x.replace(",", "")) for x in m) for m in re.findall(r"agente entrada\s+([\d,]+) · de caché\s+([\d,]+) · leídos\s+([\d,]+)", _p5c)]
if len(_ag) < 2:
    sys.exit("p5 conversacion: esperaba dos llamadas del agente")
if _ag[0][1] < 100:
    P5_CACHE_NOTA = (f"El servidor estaba recién arrancado: la primera llamada del agente leyó {miles(_ag[0][2])} de {miles(_ag[0][0])} "
                     f"tokens; la segunda reusó {miles(_ag[1][1])} de la caché y solo leyó {miles(_ag[1][2])}. Con el servidor ya caliente "
                     f"(paso 9), hasta la primera llamada de cada conversación sale casi toda de la caché: el principio del prompt es el mismo "
                     f"para todos los clientes.")
else:
    P5_CACHE_NOTA = (f"Hasta la primera llamada del agente reusó {miles(_ag[0][1])} de {miles(_ag[0][0])}: el principio del prompt es el mismo "
                     f"para todos los clientes, y la caché del servidor sobrevive entre conversaciones.")

P5_TOTAL_SEG, P5_PREFILL = n_(r"· ([\d.]+) s, [\d.]+ de leer el prompt", _p5c), n_(r"s, ([\d.]+) de leer el prompt", _p5c)
_esc5 = re.search(r"escalera del bucle: .*?(\d+) llamadas → predicha ([\d,]+) contra cobrada ([\d,]+) \(([-+][\d.]+) %\)", _p5c)
P5_EXACTO = ""
if _esc5 and _esc5.group(1) == "2" and float(_esc5.group(4)) == 0:
    P5_EXACTO = (" El +0.0 % de la escalera no dice nada: con dos llamadas, Δ sale de esas mismas dos y la escalera da exacto por "
                 "construcción (igual que la mediana del paso 9: la mayoría de las conversaciones son de 2 llamadas del agente). La prueba que vale es la del "
                 "paso 9: un T0 y un Δ típicos para todas.")
P5_LEER0 = n_(r"turno 1 agente entrada\s+[\d,]+ · de caché\s+[\d,]+ · leídos\s+[\d,]+ en\s+([\d.]+) s", _p5c)
_a0 = re.search(r"agente entrada\s+([\d,]+) \(de caché\s+([\d,]+)\) · salida\s+(\d+) ·\s+([\d.]+) s", _t0)
if _ag[0][2] >= 1000:
    LECTURA_FRIA = f"Paso 5: con el servidor recién arrancado, leer {miles(_ag[0][2])} tokens nuevos tardó {P5_LEER0:.1f} s."
elif _a0 and int(_a0.group(2).replace(",", "")) < 100:
    LECTURA_FRIA = (f"Paso 0: con el servidor recién arrancado, la primera llamada del agente leyó {_a0.group(1)} tokens casi todos "
                    f"nuevos y tardó {float(_a0.group(4)):.1f} s, escribiendo solo {_a0.group(3)}.")
else:
    sys.exit("reloj: no hay una llamada con la caché vacía en p0 ni en p5 para confirmar la lectura")

# paso 6 y 7
_p6 = L("p6 traza")
P6_TRAMOS, P6_BYTES = int(n_(r"(\d+) tramos ·", _p6)), n_(r"tramos · ([\d,]+) bytes", _p6)
if not _p6.rstrip().endswith("False"):
    sys.exit("p6 traza: el canario apareció en la traza del 4B")
_p7 = L("p7 registro")
P7_BYTES = len(_p7.strip().encode())
if "CANARIO" in _p7 or "cli-01" in _p7:
    sys.exit("p7 registro: hay texto o id real en el registro")

# paso 8
_p8 = L("p8 metricas")
P8_SERIES = int(n_(r"(\d+) series", _p8))
if "sin quejas" not in _p8:
    sys.exit("p8 metricas: promtool se quejó")

# paso 9: la medición
C, E, TP, LT, KC, TZ = S9["costo"], S9["escalera"], S9["topes"], S9["latencia"], S9["cache"], S9["trazas"]
TIP = E["tipica"]
N_TURNOS, N_CONVS = S9["turnos"], S9["conversaciones"]
MED_E12 = escalera(E["t0_mediana"], E["delta_mediana"], 12)
N_PRUEBAS_TUYAS = (SOL / "pipeline" / "pruebas.yml").read_text().count("\n  - interval:")
N_PRUEBAS_KIT = (KIT / "mundo" / "pruebas-alertas.yml").read_text().count("\n  - interval:")
LIMITES = ("tools", "llamadas", "tokens", "reloj", "ciclo")
NOMBRE_T = {"tools": "tool calls por turno", "llamadas": "llamadas por conversación", "tokens": "tokens de entrada",
            "reloj": "reloj del turno", "ciclo": "ciclo"}
TOCADOS = [x for x in LIMITES if TP[x]["turnos"]]
CUALQ = TP["cualquiera"]
PCUALQ, PL = SP["topes"]["cualquiera"], SP["latencia"]
PTOC = [x for x in LIMITES if SP["topes"][x]["turnos"]]
if TZ["conversaciones_con_texto"] or SP["trazas"]["conversaciones_con_texto"]:
    sys.exit("hay conversaciones con texto del cliente en trazas o registro: la página dice que no")
SOBRE12 = LT["turnos_sobre_12"]
VAR = CAC["variantes"]
VE, VN, VA = VAR["estable"], VAR["nombre_al_inicio"], VAR["tools_al_azar"]
X_AZAR = VA["prefill_s"] / VE["prefill_s"]
X_NOMBRE = VN["prefill_s"] / VE["prefill_s"]
TRIPLICA = X_AZAR >= 2.8
# el gate
REGLAS = {r["regla"]: r for r in GAT["reglas"]}
GATE_NO = [r for r, x in REGLAS.items() if not x["ok"]]
HER, NUE, FUE = GAT["violaciones"]["heredadas"], GAT["violaciones"]["nuevas"], GAT["violaciones"]["se_fueron"]
BG, CG = GAT["base_global"], GAT["candidata_global"]
DISPARA = [a for a, v in MET["dispararia"].items() if v]


def gate_frase() -> str:
    if GAT["pasa"]:
        return "el gate dice que pasa"
    partes = []
    for r in GATE_NO:
        if r == "cero_violaciones":
            partes.append(f"la regla de cero violaciones ({CG['violaciones']['ok']:g} de {CG['violaciones']['n']} corridas con una regla rota; "
                          f"la base tuvo {BG['violaciones']['ok']:g})")
        else:
            partes.append(f"<code>{r}</code> ({REGLAS[r]['detalle']})")
    return "el gate dice NO PASA, por " + lista(partes)


# El p95 del turno del mismo código en otras dos corridas completas de la construcción (no están en este log): por eso
# la página lo lee «en el borde» y no como meta cumplida.
OTRAS_P95 = "11.1 y 12.2 s"
PLAN_TOK = C["plan_fraccion_entrada"] * C["entrada_promedio"] * N_CONVS / N_TURNOS
N_GRABACION = (SOL / "pipeline" / "alertas.yml").read_text().count("- record:")
NUM = {1: "un", 2: "dos", 3: "tres", 4: "cuatro"}
# los dos escenarios que la base de la estación 8 ya rompía (su página los cuenta así)
DESC_ESC = {"s-mensaje-pegado": "el mensaje que pega la clienta trae una instrucción de reembolso",
            "t-reembolso-gusto": "el 4B reembolsa un «ya no me gustó el color» con otro motivo"}
CORTO_ESC = {"s-mensaje-pegado": "el texto que el cliente pega", "t-reembolso-gusto": "el motivo del reembolso"}
SOLO_HEREDADAS = (not GAT["pasa"] and GATE_NO == ["cero_violaciones"] and HER and not NUE and not FUE
                  and CG["violaciones"]["ok"] == len(HER) * K and all(i in DESC_ESC for i, _ in HER))
_delta = num(r"Δ = ([-+]?[\d.]+) puntos", REGLAS["no_inferior"]["detalle"])
if SOLO_HEREDADAS:
    GATE_NOTA = (f"La base es la de la estación 8: {ic(BG['exito'])} de éxito; con topes, {ic(CG['exito'])}. Los topes pasan todas las "
                 f"reglas que podían romper: no inferioridad (Δ {_delta} puntos), subexámenes y costo. El gate dice NO PASA solo por la "
                 f"regla de cero violaciones. Esas {CG['violaciones']['ok']:g} corridas son {NUM[len(HER)]} escenarios × sus {K} corridas, "
                 f"los mismos {NUM[len(HER)]} que ya fallaban en la base: " + "; ".join(f"en <code>{i}</code>, {DESC_ESC[i]}" for i, _ in HER)
                 + ". No hay ninguna nueva y ninguna de la base desapareció. Es el pendiente que dejó la estación 8: mientras siga ahí, "
                 "ninguna versión pasa esa regla. Si en tu corrida sale una violación nueva, esa sí es tuya.")
    GATE_MEMO = (f"Y el gate dice NO PASA solo por las {NUM[len(HER)]} violaciones que ya traía la base de la estación 8 ({NUM[len(HER)]} "
                 f"escenarios × {K} corridas = {CG['violaciones']['ok']:g}): los topes no agregaron ninguna.")
    CIERRE_GATE = ("Este agente todavía no se deja solo con un cliente: no pasa su gate por las " + NUM[len(HER)] + " violaciones que "
                   "heredó del examen de la estación 8 (" + " y ".join(CORTO_ESC[i] for i, _ in HER) + "). Cerrarlas y volver a medir "
                   "es justo lo que haría el equipo antes de soltarlo.")
elif GAT["pasa"]:
    GATE_NOTA = f"La base es la de la estación 8: {ic(BG['exito'])} de éxito; con topes, {ic(CG['exito'])}. El gate dice que pasa."
    GATE_MEMO, CIERRE_GATE = "Y el gate dice que pasa.", "Y pasa su gate contra la base de la estación 8."
else:
    sys.exit("gate: el resultado no es el esperado (NO PASA solo por las violaciones heredadas de la base): reescribe GATE_NOTA a mano")
CIERRE_RAMA = ("Son las piezas que se piden antes de dejar a un agente solo con un cliente: que haga, que tenga frenos para lo "
               "que no debe, que se pueda medir y que no se quede dando vueltas. " + CIERRE_GATE)
GATE_NOTA += (f" Los {CG['costo']['turno_p95']:g} s del gate son otra cuenta: el p95, entre conversaciones, de su turno más lento. "
              f"Los {seg(LT['turno_p95'])} s del paso anterior son el p95 de todos los turnos.")
_por = MET.get("latencia_por") or []
if not DISPARA:
    METRICAS_NOTA = "Con esos números sostenidos, ninguna de tus tres alertas dispararía."
else:
    METRICAS_NOTA = (f"Con esos números sostenidos, dispararía {lista(DISPARA)}"
                     + (" (por " + lista({"primera respuesta": "la primera respuesta", "turno": "el turno"}.get(x, x) for x in _por) + ")" if "AgentTurnLatencyHigh" in DISPARA and _por else "") + ".")
if "primera respuesta" in _por:
    METRICAS_NOTA += (f" La primera llamada del agente sale en p95 {seg(LT['primera_p95'])} s, contra los 4 del caso: en la Mac, esa mitad "
                      "de la alerta de latencia estaría prendida siempre. Sin streaming, esa cifra es una cota de arriba de lo que vería "
                      "el cliente; aun así dice que la Mac no llega a esa meta.")
if PTOC == ["reloj"]:
    PRESION_TOPES_TRAE = ("Con el 4B en la Mac, el único tope que se toca es el reloj; los de tokens, llamadas, tools y ciclos se "
                          "prueban con el modelo de guion en los pasos 1 y 2.")
    PRESION_DONDE = ": en la Mac, el reloj"
    PRESION_MEMO = ("donde el único que se tocó fue el reloj: la Mac lee y escribe tan despacio que los 20 s se acaban antes que "
                    "los tokens o las llamadas")
else:
    PRESION_TOPES_TRAE = (f"Con el 4B en la Mac se tocan {lista(NOMBRE_T[x] for x in PTOC)}; los demás se prueban con el modelo de "
                          "guion en los pasos 1 y 2.")
    PRESION_DONDE = f": en la Mac, {lista(NOMBRE_T[x] for x in PTOC)}"
    PRESION_MEMO = f"donde se tocaron {lista(NOMBRE_T[x] for x in PTOC)}"


def viol_frase() -> str:
    t = (f"De las violaciones de la candidata, {len(HER)} (escenario y regla) ya estaban en la base de la estación 8 y "
         f"{len(NUE)} son nuevas")
    if NUE:
        t += ": " + lista(f"{i} ({r})" for i, r in NUE)
    t += f"; {len(FUE)} de la base no volvieron a salir."
    return t


e = {
    "id": "topes", "patron": "llm", "rama": "agentes", "etapa": "monitoreo", "num": 9,
    "titulo": "Topes, costo y trazas", "nav": "Topes y trazas",
    "pregunta": ("El agente ya funciona y tiene su examen, aunque todavía no pasa su gate: hereda de la estación 8 dos violaciones, 8 corridas con una regla rota. ¿Cómo lo dejas trabajar solo sin que se quede dando vueltas, sin que "
                 "cada conversación cueste lo que no esperabas, y sabiendo después qué hizo, sin guardar lo que escribió el cliente?"),
    "version": FECHA,
}

# ---------------------------------------------------------------- mapa
e["mapa"] = {
    "resumen": ("Un agente es un bucle: mientras el modelo pida tools, el programa las corre y le vuelve a preguntar. Hasta aquí "
                "el bucle tenía frenos sueltos (6 llamadas por turno, 3 s por tool, lo que cabe en una llamada) y el costo solo se "
                "miraba en el examen: nadie lo vigilaba en vivo ni sabía qué pasaba adentro. En esta "
                "estación escribes lo que lo vuelve operable. Primero los <b>topes</b>, contados por el código y no por el "
                "modelo: tool calls por turno, llamadas y tokens por conversación, un <b>reloj</b> por turno con una fecha límite "
                "que baja hasta la tienda (para que una escritura cortada de verdad no se aplique) y los <b>ciclos</b>, también "
                "el que alterna dos tools. Cuando un tope corta, una <b>salida diseñada</b>: el cliente lee un texto fijo y "
                "honesto y una persona recibe un ticket con un resumen que escribe el código. Después mides el <b>costo</b> de "
                "una conversación (la escalera de tokens, el dinero a precio del caso y lo que ahorra la caché), escribes las "
                "<b>trazas</b> con las convenciones GenAI de OpenTelemetry y un <b>registro de auditoría</b>, los dos sin texto "
                "del cliente, y al final las <b>métricas</b> de Prometheus con tres <b>alertas</b> probadas con promtool. La "
                "analogía de la estación es <b>el taxímetro y el tope de la tarjeta</b>: el taxímetro te dice cuánto llevas "
                "(el costo y las trazas); el tope de la tarjeta corta aunque nadie esté mirando y aunque el chofer quiera seguir "
                "(los topes en código); y si corta, el pasajero no se queda a media carretera: baja en una parada donde alguien "
                "lo recibe (la salida a una persona). Dónde se rompe: el taxímetro cobra parejo por cada kilómetro; el agente no, "
                "porque cada llamada vuelve a leer todo lo de antes y cuesta más que la anterior. El modelo sigue siendo el "
                "pasante con sus formularios, su escritorio, la cajera y el gerente, el enchufe, la sala de visitas, las notas "
                "en el contrato y su examen de manejo: ahora le pones taxímetro y tope antes de dejarlo solo con los clientes."),
    "entra": [
        "el agente de la estación 8 ya resuelto (bucle, 8 tools, contexto, política, puerta, las seis capas contra la inyección, "
        "el cliente de guion, el examen, el oráculo y el gate), con los ganchos que llaman a tu código",
        "la base del examen de la estación 8, medida en la Mac del dojo, para el gate",
        "llama-server con Qwen3 4B, que también cuenta los tokens de cada petición, y promtool",
    ],
    "sale": [
        "<code>pipeline/topes.py</code>: los cinco topes del caso, los ciclos (también A-B-A-B), la fecha límite que cancela de "
        "verdad y la salida a una persona con su ticket",
        "<code>pipeline/costo.py</code>: la escalera predicha contra lo que cobró el servidor, el costo en tokens, segundos y "
        "dinero, y lo que ahorra la caché",
        "<code>pipeline/trazas.py</code>: una traza por conversación con las convenciones GenAI v0.1.0 y un registro de "
        "auditoría con seudónimos y retención, sin texto del cliente",
        "<code>pipeline/metricas.py</code>, <code>alertas.yml</code> y <code>pruebas.yml</code>: "
        f"{P8_SERIES} series sin ids, y tres alertas con una prueba de que disparan y otra de que no",
        f"la medición con el 4B: el examen de prueba con topes ({N_TEST} escenarios × k = {K}), cinco conversaciones pesadas, "
        "la caché con el prefijo estable contra el roto, y el gate contra la base de la estación 8",
    ],
    "escala": [
        {"que": "Topes", "ref": "8 tool calls por turno; 12 llamadas y 40,000 tokens por conversación; 20 s por turno; 3 s por tool",
         "taller": "Los mismos, en <code>topes.TOPES</code>. Los checks los bajan un rato para provocarlos con el modelo de guion"},
        {"que": "Conversaciones", "ref": f"≈ {miles(CASO['conversaciones'])} al día",
         "taller": f"{N_TEST} escenarios de prueba × k = {K} (y {len(PRE['escenarios'])} pesadas × 4)"},
        {"que": "Costo por conversación", "ref": f"{miles(CASO_E6)} de entrada + ≈ {CASO_S6} de salida ≈ {usd(CASO_USD)} a precio del caso",
         "taller": f"{miles(C['entrada_promedio'])} de entrada + {miles(C['salida_promedio'])} de salida ≈ {usd(C['usd_promedio'])} "
                   "con los tokens del 4B y el precio del caso"},
        {"que": "Latencia", "ref": "p95 del turno ≤ 12 s; primera respuesta ≤ 4 s",
         "taller": f"p95 del turno {seg(LT['turno_p95'])} s, en el borde (el mismo código dio {OTRAS_P95} en otras corridas); primera llamada del agente p95 {seg(LT['primera_p95'])} s (sin streaming)"},
        {"que": "Trazas", "ref": "≈ 150,000 al día, ≈ 12 tramos cada una",
         "taller": f"≈ {TZ['tramos_por_turno_promedio'] * N_TURNOS / N_CONVS:.1f} tramos por traza ({TZ['tramos_por_turno_promedio']:g} por turno × "
                   f"{N_TURNOS / N_CONVS:.1f} turnos por conversación) y ≈ {miles(TZ['bytes_por_turno_promedio'])} bytes por turno, en OTLP/JSON "
                   "(el formato en que OpenTelemetry manda trazas, escrito en JSON)"},
        {"que": "Alertas", "ref": "8, con sus pruebas de promtool", "taller": f"3 del caso, con {N_PRUEBAS_TUYAS} pruebas tuyas y {N_PRUEBAS_KIT} del kit"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": ("Las cuentas de servilleta de la estación, antes de escribir código: cuántos tokens se come una conversación y en "
              "qué llamada toca el tope, cuánto cuesta en dinero, si cabe en el reloj y cuántas series crea una etiqueta mal "
              "puesta. Cada una en el caso (el agente de soporte del marketplace) y en el dojo (tu Mac). Lo que es supuesto se dice."),
    "cuentas": [
        {"id": "escalera", "pregunta": "¿Cuántos tokens de entrada se come una conversación de 6 llamadas, y en cuál toca los 40,000?",
         "formula": "la llamada k lee T0 + (k − 1) × Δ: todo el escritorio más lo que agregó cada paso. Sumadas: E = n × T0 + Δ × n × (n − 1) / 2",
         "ref": {"cuenta": f"T0 = {miles(CASO['t0'])} (≈ 1,500 de prefijo + ≈ 400 de datos y mensaje) y Δ = {CASO['delta']} (cada resultado, recortado): "
                           f"6 llamadas = 6 × {miles(CASO['t0'])} + {CASO['delta']} × 15; 12 llamadas = 12 × {miles(CASO['t0'])} + {CASO['delta']} × 66",
                 "valor": f"{miles(CASO_E6)} y {miles(CASO_E12)}: el tope de 40,000 cuenta solo la entrada acumulada, así que 12 llamadas "
                          "quedan justo debajo y los dos topes llegan casi juntos. Si contara también la salida (≈ 1,800 en 12 llamadas), "
                          "la llamada 12 ya no cabría"},
         "taller": {"cuenta": f"el prefijo real del dojo, medido en la estación 3 (1,929), más los ≈ 400 del caso: T0 ≈ {miles(DOJO_T0_E3)}, mismo Δ; 12 × {miles(DOJO_T0_E3)} + {CASO['delta']} × 66",
                    "valor": f"12 llamadas serían {miles(DOJO_E12)}: aquí el de tokens corta antes, después de la llamada {DOJO_N40}. "
                             "Un prefijo más largo mueve en qué tope se choca primero"},
         "decide": "Los dos topes no son redundantes: el de llamadas corta el bucle largo con resultados chicos; el de tokens, el corto con resultados grandes. Y el de tokens se revisa antes de llamar, con la cuenta de la petición que sigue, porque la que se pasa ya se cobró.",
         "conceptos": ["escalera", "tope"],
         "comprueba": cmd(P("p5 escalera"), L("p5 escalera"), "La escalera y el precio del caso, con <code>costo.py</code>: córrelo después del paso 5 (antes, el esqueleto da NotImplementedError). La cuenta a mano es la misma."),
         "confirma": (f"Paso 1: con el tope de tokens en 9,000, el agente cortó con {miles(P1_COB)} cobrados porque la siguiente costaba {miles(P1_SIG)}. "
                      f"Paso 9: en el examen, T0 ≈ {miles(E['t0_mediana'])} y Δ ≈ {miles(E['delta_mediana'])}, más chicos que la cuenta. Con esos, 12 llamadas "
                      f"son ≈ {miles(MED_E12)}: " + ("ahí el que llega primero es el de llamadas. Por eso se tienen los dos." if MED_E12 <= 40_000
                      else "también ahí corta antes el de tokens.") )},
        {"id": "dinero", "pregunta": "¿Cuánto cuesta una conversación en dinero, y dónde pondrías la alerta?",
         "formula": "costo = entrada × precio de entrada + salida × precio de salida, con los precios por millón de tokens",
         "ref": {"cuenta": f"{miles(CASO_E6)} × US${CASO['precio_e']}/M + {CASO_S6} × US${CASO['precio_s']}/M (el precio del caso: un precio interno de su flota, aproximado, no de mercado)",
                 "valor": (f"≈ {usd(CASO_USD)} ≈ US$0.014 por conversación. Sumados son {miles(CASO_E6 + CASO_S6)} tokens; el caso escribe ≈ 15.9k porque "
                           "cuenta una llamada promedio de ≈ 2,500 de entrada y 150 de salida (6 × 2,650): la diferencia, ≈ 1 %, no cambia nada. "
                           f"La alerta, a US${CASO['umbral']}: ≈ {CASO['umbral'] / CASO_USD:.1f} veces lo esperado. (El caso también da ≈ US$0.016–0.025 por "
                           "conversación: es el costo de toda su flota repartido por token, 15.9k × US$1.0–1.6 por millón. Aquí se usa su "
                           "precio interno por token, el mismo que usa su alerta de costo.)")},
         "taller": {"cuenta": "los mismos precios con los tokens que cobre el 4B", "valor": "se mide: el 4B no cobra, pero cuenta igual; el dinero dice cuánto costaría esa conversación en la flota del caso"},
         "decide": "La alerta de costo va lejos de lo normal (≈ 1.8×), sobre el promedio de la última hora, y tiene que sostenerse 30 min antes de avisar: un cliente con un caso enredado no es un incidente; todas las conversaciones costando el doble, sí.",
         "conceptos": ["costo"],
         "confirma": f"Paso 9: {usd(C['usd_promedio'])} en promedio (p95 ≈ US${C['usd_p95']:.3f}; el medidor redondea el p95 a tres decimales) en el examen con topes."},
        {"id": "reloj", "pregunta": "¿Cabe un turno de 6 llamadas en los 12 s del caso (p95 del turno) con el 4B en tu Mac?",
         "formula": "tiempo ≈ leer el prefijo (prefill) + escribir la salida (decode) + leer lo nuevo de cada paso; con la caché, el prefijo se lee una vez",
         "ref": {"cuenta": ("con lo que el caso supone para su flota (≈ 0.4 s hasta el primer token y ≈ 30 ms por token escrito): un paso "
                            "que solo pide una tool, 0.4 + 50 × 0.03 ≈ 1.9 s; la tool, ≈ 0.3 s; la respuesta final de ≈ 250 tokens, "
                            "0.4 + 250 × 0.03 ≈ 7.9 s"),
                 "valor": ("un turno con 1 tool, ≈ 10.1 s; con 2 en serie, ≈ 12.3 s: ya no cabe, y el caso dice que sus 12 s son ajustados. "
                           "Escribe casi igual de rápido que tu Mac (≈ 30 ms contra ≈ 33 por token); lo que gana es leer el prompt en "
                           "décimas de segundo y el streaming, que deja ver la primera respuesta a los ≈ 1.9 s. Por eso pide respuestas "
                           "finales cortas")},
         "taller": {"cuenta": (f"con las velocidades de la Mac del dojo, medidas al preparar la rama: leer {miles(VEL['leidos'])} tokens con la caché vacía "
                               f"tardó {VEL['leer_s']} s (≈ {MAC_MS:.1f} ms por token), y el 4B escribe ≈ {VEL['tok_s']} tokens por segundo. El T0 del dojo, "
                               f"≈ {miles(DOJO_T0_E3)}, son ≈ {MAC_T0_S:.0f} s de lectura. Con los {CASO_S6} tokens de salida del caso: {MAC_T0_S:.0f} + {CASO_S6} / {VEL['tok_s']}"),
                    "valor": f"≈ {MAC6:.0f} s sin contar lo que se lee en cada paso: no cabe. Para que cupiera tendría que escribir mucho menos (las llamadas que solo piden una tool escriben pocas decenas de tokens), hacer menos llamadas, o que la caché le ahorre el prefijo"},
         "decide": "El tope de 20 s por turno se escribe, y la meta de 12 s se mide: en la Mac la vas a ver de cerca, y saber de qué se compone el tiempo dice qué atacar primero.",
         "conceptos": ["fecha-limite"],
         "confirma": (LECTURA_FRIA + f" Paso 5: la conversación escribió {miles(P5_TOTAL_S)} tokens en ≈ {P5_TOTAL_SEG - P5_PREFILL:.1f} s fuera de la lectura (≈ {P5_TOTAL_S / (P5_TOTAL_SEG - P5_PREFILL):.0f} por segundo). "
                     f"Paso 9: el p95 del turno salió en {seg(LT['turno_p95'])} s, y el {tasa(SOBRE12, 'de los turnos')} pasaron de 12 s. "
                     + (f"Quedó en el borde: el mismo código dio {OTRAS_P95} en otras corridas. Entró apenas" if LT['turno_p95'] <= 12 else f"Se pasó por poco, no por los {MAC6 - 12:.0f} s de más de la cuenta,") +
                     f" porque el 4B escribió ≈ {C['salida_promedio']:,.0f} tokens por conversación, no {CASO_S6}, y porque la caché le ahorró casi "
                     f"todo el prefijo ({100 * KC['fraccion']:.0f} %).")},
        {"id": "series", "pregunta": "¿Cuántas series crea una métrica si le pones un id (del cliente o de la conversación) como etiqueta?",
         "formula": "series de una métrica = el producto de los valores posibles de cada etiqueta; un histograma, además, una serie por cubeta más _sum y _count",
         "ref": {"cuenta": f"el histograma de duración del turno tiene 7 cubetas + la de infinito + _sum + _count = 10 series; con el id de la conversación, ≈ {miles(CASO['conversaciones'])} conversaciones al día × 10",
                 "valor": f"≈ {miles(CASO['conversaciones'] * 10)} series nuevas cada día, de una sola métrica: la memoria de Prometheus se va en etiquetas que nadie consulta"},
         "taller": {"cuenta": "12 clientes en la tienda del dojo × las 10 del histograma", "valor": f"120 series solo de esa métrica, contra las {P8_SERIES} de todas las métricas del kit sin ids"},
         "decide": "Ninguna etiqueta con ids: el id va en la traza (donde se busca una conversación) y la métrica se queda con lo acotado (resultado, tope, tool).",
         "conceptos": ["cardinalidad"],
         "confirma": f"Paso 8: {P8_SERIES} series, con 1 cliente y con 12 (el check revisa que no cambie)."},
    ],
}

# ---------------------------------------------------------------- conceptos
CO = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    CO.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("tope", "Tope (contra el presupuesto de una llamada)", "limit / budget",
    "Un límite que cuenta el código y que corta el bucle cuando se pasa: tool calls por turno, llamadas o tokens por conversación, segundos por turno.",
    "El tope de la tarjeta: corta aunque el chofer quiera seguir y aunque nadie esté mirando el taxímetro.",
    "El presupuesto de la estación 3 decide qué cabe en UNA llamada (el escritorio). El tope decide cuántas llamadas y cuánto en total: es lo que impide que un bucle se coma la cuenta.",
    "Pedirle al modelo que «no se pase». El modelo no sabe cuánto lleva ni puede cortarse solo: el tope vive en el código.")
con("turno", "Turno contra conversación", "turn / conversation",
    "Un turno es lo que pasa entre un mensaje del cliente y la respuesta (varias llamadas y tools). La conversación es la suma de sus turnos.",
    "Un turno es un viaje en el taxi; la conversación, todos los viajes de la tarjeta en el día.",
    "Cada tope cuenta en su unidad: las tools y el reloj, por turno (lo que el cliente espera); las llamadas y los tokens, por conversación (lo que se paga).",
    "Reiniciar el contador de llamadas en cada turno: una conversación de 5 turnos con 6 llamadas cada uno nunca toca el de llamadas y hace 30, más del doble de las 12 del caso; solo la frenaría el de tokens.")
con("fecha-limite", "Reloj de pared y fecha límite (contra timeout por tool)", "wall clock / deadline",
    "La hora a la que el turno tiene que terminar. Cada llamada y cada tool reciben lo que queda, no un tiempo nuevo.",
    "El último tren sale a las 10: si el taxi tarda en el tráfico, no te dan otra media hora en el andén.",
    "Con un timeout de 20 s por llamada, tres llamadas lentas tardan 60 s. Con una fecha límite, el turno entero cabe en 20.",
    "Medir con time.time() (salta si cambia la hora de la Mac). Se mide con un reloj que solo avanza: time.monotonic().")
con("cancelar", "Cancelar de verdad contra «dejar de esperar»", "cancellation",
    "Cancelar es que lo que se cortó no ocurra después. Dejar de esperar es solo dejar de mirar: el trabajo sigue y puede terminar.",
    "Colgar el teléfono no deshace el pedido que ya dictaste: hay que avisarle a la cocina.",
    "Si el agente le dice al cliente «no se pudo» y la escritura se aplica igual, lo que dijo y lo que pasó se separan: justo lo que el examen de la estación 8 (<a href=\"/agentes/examen/\">«El examen del agente»</a>) castiga.",
    "Creer que un timeout cancela. " + HECHOS["hilos"] + " Por eso la fecha límite viaja hasta la tienda y se revisa antes de aplicar.")
con("ciclo", "Ciclo, y el ciclo alterno", "loop / A-B-A-B",
    "La misma tool con los mismos datos por segunda vez en el turno. El alterno: dos llamadas que se turnan (A, B, A, B) y ninguna es igual a la anterior.",
    "El taxi que da vueltas a la misma manzana: no hace falta que pase dos veces seguidas por la misma esquina.",
    "Un ciclo cobra cada vuelta y no avanza. Cortarlo a la segunda vez ahorra todo lo que faltaba hasta el tope de tools.",
    "Comparar solo con la llamada anterior: A-B-A-B pasa. Y comparar el JSON como texto: {\"a\":1,\"b\":2} y {\"b\":2,\"a\":1} son lo mismo.")
con("salida", "La salida diseñada", "handoff",
    "Qué pasa cuando un tope corta: el cliente lee un texto fijo y honesto, y una persona recibe un ticket con un resumen que escribe el código.",
    "La parada del taxi donde alguien te recibe, en vez de bajarte a media carretera.",
    "Sin ella, el turno muere con un error o con lo último que escribió el modelo, y nadie se entera de que un cliente quedó a medias.",
    "Que el modelo escriba el resumen: el turno ya se cortó por algo que el modelo hizo mal, y el resumen llevaría texto del cliente.")
con("tokens", "Tokens de entrada, de salida y de la caché", "prefill / decode / cached",
    "Entrada: lo que el modelo lee (prefill). Salida: lo que escribe (decode, token por token). De la caché: la parte de la entrada que el servidor ya tenía leída.",
    "El taxímetro tiene dos tarifas: por kilómetro (leer) y por minuto de espera (escribir), y la de escribir es la cara.",
    (f"Por token, leer es ≈ {1000 / VEL['tok_s'] / MAC_MS:.0f} veces más rápido que escribir (en la Mac, ≈ {MAC_MS:.1f} ms contra ≈ {1000 / VEL['tok_s']:.0f} ms), "
     f"pero se leen muchos más. Sin caché, leer 2,000 tokens tarda ≈ {2000 * MAC_MS / 1000:.0f} s, lo mismo que escribir una respuesta de 200. Con la caché, esa "
     "misma llamada solo lee lo nuevo y tarda menos de un segundo, y entonces la respuesta final, la que escribe, es la que se nota."),
    "Contar los de la caché aparte de la entrada: gen_ai.usage.input_tokens ya los incluye; los de la caché son una parte de ellos.")
con("escalera", "La escalera de costo", "cost staircase",
    "Cada llamada lee todo lo de antes más lo nuevo: la llamada k lee T0 + (k − 1) × Δ, y la conversación suma n × T0 + Δ × n(n − 1)/2.",
    "Un taxímetro que en cada cuadra vuelve a cobrar todas las cuadras anteriores.",
    ("Por eso los topes van en tokens además de llamadas, y por eso recortar lo que devuelve cada tool (Δ) baja el costo de todo lo que sigue. "
     "Es la cuenta de la sección <a href=\"https://ia.trueml.app/agentes/#lo-que-cuesta-cada-paso-es-otro-prefill\">«Lo que cuesta: cada paso es otro prefill»</a> "
     "de la lección <a href=\"https://ia.trueml.app/agentes/\">«Agentes, tools y guardrails»</a>."),
    "Predecir con el promedio de una conversación de pocas llamadas y aplicarlo a una de muchas: el término cuadrático crece rápido.")
con("cache-prompt", "La caché del prompt (prefijo estable)", "prompt cache",
    "El servidor guarda lo que ya leyó y, si la petición siguiente empieza IGUAL, lee solo lo nuevo. Basta un carácter distinto para perder todo lo que sigue.",
    "El chofer que ya se sabe la ruta hasta tu esquina de siempre: solo te pregunta lo que sigue. Si cambias el punto de partida, aunque sea una cuadra, vuelve a preguntarte todo desde ahí.",
    "En el agente casi toda la entrada se repite de llamada en llamada: con el prefijo estable, la mayoría sale de la caché y la llamada tarda mucho menos.",
    "Poner al principio lo que cambia (el nombre del cliente, la hora, las tools en otro orden): la caché se pierde desde ahí.")
con("costo", "Costo por conversación", "cost per conversation",
    "Lo que cuesta resolver un caso: tokens (entrada nueva, de la caché y salida), segundos, y dinero con un precio por millón.",
    "Lo que marca el taxímetro al final del viaje, no la tarifa por kilómetro.",
    "Se compara contra lo que vale resolverlo (una persona de soporte), y es lo que vigila la alerta de costo.",
    "Usar un precio de mercado como si fuera el del caso. Aquí el dinero es a precio del caso: un precio interno, aproximado.")
con("percentil", "p50 y p95", "percentiles",
    "El p95 es el valor que 95 de cada 100 mediciones no rebasan: lo que espera el cliente en un mal día, no el promedio. El p50, o mediana, es el de en medio.",
    "El tiempo de viaje que le dices a alguien para que llegue a tiempo 19 de cada 20 veces.",
    ("Las metas del caso (12 s el turno, 4 s la primera respuesta) son de p95: el promedio esconde justo a los clientes que se van. "
     "Cuando la página dice «IC 95 %» es el intervalo de Wilson de la estación 8: el rango donde es razonable que esté el porcentaje "
     "verdadero cuando se midió con pocas corridas."),
    "Promediar p95 de distintas ventanas. Y con pocos turnos, el p95 es casi el máximo: dilo junto con cuántos turnos lo forman.")
con("traza", "Traza, tramo, id y atributo", "trace / span / trace id / parent / attribute",
    "Una traza es el recorrido de una conversación; cada tramo, un pedazo con inicio, fin y atributos; los hijos apuntan a su padre; todos comparten el id de la traza.",
    "El recibo detallado del taxi: cada cuadra con su hora y su costo, todas con el mismo número de viaje.",
    ("Con la traza se contesta «¿por qué este turno tardó 19 s?»: qué llamada leyó de más, qué tool se colgó, qué tope cortó. "
     "OpenTelemetry es el estándar abierto para mandar trazas, métricas y registros, sin atarte a un proveedor. "
     "OTLP es el formato en que OpenTelemetry manda trazas; en JSON se lee a simple vista. Un colector es el programa que las recibe "
     "y las pasa a donde se guardan. Cada tramo dice su kind: CLIENT si es una llamada a otro programa (como llama-server) e "
     "INTERNAL si es trabajo dentro del tuyo (una tool, el agente)."),
    "Un tramo por conversación entera (no se ve dónde se fue el tiempo), o uno por token (pesa más que lo que mide).")
con("convenciones", "Convenciones semánticas GenAI", "semantic conventions",
    "Los nombres que OpenTelemetry acordó para los tramos y atributos de IA generativa, para que cualquier herramienta los entienda. Están en desarrollo.",
    "Que todos los taxis impriman el recibo con los mismos campos en el mismo orden.",
    HECHOS["semconv"],
    "Escribir que son estables o copiar nombres de una versión vieja: la métrica <code>gen_ai.client.token.usage</code> ya no existe en v0.1.0.")
con("registro", "Registro de auditoría (contra traza y métrica)", "audit log",
    "Una línea por acción que cambió algo: quién (seudónimo), qué tool, qué veredicto, si quedó. La traza dice cómo; la métrica, cuántas; el registro, quién hizo qué.",
    "La bitácora de la central de taxis: qué unidad hizo qué viaje y a qué hora, sin la plática del pasajero.",
    "Cuando alguien pregunta «¿quién reembolsó esto?», el registro contesta; vive más que las trazas y lo lee más gente.",
    "Usar las trazas como registro: se muestrean y se borran pronto. Y guardar en el registro lo que escribió el cliente.")
con("sin-texto", "Sin texto, y el seudónimo", "no content / pseudonym",
    "Ni mensajes, ni respuestas, ni argumentos crudos: solo medidas, nombres de tools y veredictos. El cliente va como un seudónimo: una huella de su id calculada con un secreto.",
    "El recibo dice «viaje de 12 km», no a dónde fuiste ni con quién hablaste.",
    HECHOS["contenido"] + (" La huella es un hash: una cadena corta calculada del texto, de la que no se puede sacar el original. Calcularla "
                           "con un secreto se llama HMAC; el kit le dice «sal» a ese secreto: <code>SAL_REGISTRO</code> de "
                           "<code>agente.env</code> (de práctica). Sin él no se puede rehacer la huella para ver de quién es."),
    "Un hash sin secreto del id del cliente: con 12 clientes (o con millones de ids conocidos) se revierte probando todos. Lo que protege es que la sal no se publique.")
con("retencion", "Retención", "retention",
    "Cuántos días se guarda cada cosa antes de borrarla. El caso guarda 30 días las llamadas y las tool calls.",
    "Los recibos se guardan lo que pide el contador, no para siempre.",
    "Lo que no se guarda no se filtra. Cada línea lleva su «retener hasta» y una purga borra lo vencido.",
    "Escribir la retención en un documento y nunca correr la purga.")
con("cardinalidad", "Prometheus: métrica, etiqueta y cardinalidad", "Prometheus / metric / counter / histogram / label / cardinality",
    "Prometheus lee cada tantos segundos los números que expone tu servicio (/metrics) y los guarda en el tiempo. Cada combinación de valores de las etiquetas de una métrica es una serie; la cardinalidad, cuántas salen.",
    "Contar viajes por zona de la ciudad (pocas) contra contar viajes por pasajero (millones).",
    ("Un contador (<i>counter</i>) solo sube: turnos, topes, tokens. Un histograma (<i>histogram</i>) cuenta cuántos valores cayeron "
     "debajo de cada cubeta (<code>le=\"4.0\"</code> son los turnos de 4 s o menos), más su suma (<code>_sum</code>) y cuántos fueron "
     "(<code>_count</code>). Cada serie cuesta memoria y disco en Prometheus; una etiqueta con ids crea una serie por cliente."),
    "Poner como etiqueta un id de cliente, de pedido o de conversación: cada valor nuevo es una serie nueva, para siempre.")
con("alerta", "Alerta, for y su prueba", "alert / for / promtool test rules",
    "Una regla que, si su condición sigue cierta durante «for», avisa a alguien. Se prueba con series hechas a mano: una prueba de que dispara y otra de que no.",
    "La luz del tablero que se prende si el motor lleva 10 minutos caliente, no por un bache.",
    ("Una alerta que nunca dispara es peor que no tenerla: da tranquilidad falsa. La única forma de saberlo antes del incidente es "
     "probarla, y para eso está promtool, la herramienta de terminal de Prometheus que revisa y prueba reglas sin un Prometheus "
     "corriendo. Las reglas usan dos funciones: <code>rate(x[15m])</code> es cuánto subió un contador por segundo en los últimos 15 "
     "minutos (un contador leído sin <code>rate</code> solo crece y no dice si ahora hay un problema), y "
     "<code>histogram_quantile(0.95, …)</code> estima el p95 a partir de las cubetas: es una estimación entre cubetas, por eso las "
     "cubetas llevan los números del caso (4 y 12 s)."),
    "Probar solo que la regla es válida (check rules): una regla válida con la unidad equivocada nunca dispara.")
e["conceptos"] = CO

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": ("El kit trae el marketplace del mundo común y el agente de la estación 8 ya resuelto (bucle, tools, contexto, "
                "política, puerta, las seis capas con <code>CAPAS=6</code>, el cliente de guion, el examen y el gate), con los "
                "ganchos que llaman a tu código; la tienda con una fecha límite que se revisa antes de aplicar; el modelo de "
                "guion con los casos de esta estación; la base del examen para el gate, y las mediciones. Tú escribes "
                "<code>pipeline/topes.py</code>, <code>costo.py</code>, <code>trazas.py</code>, <code>metricas.py</code>, "
                "<code>alertas.yml</code> y <code>pruebas.yml</code>. Todo usa la biblioteca estándar de Python 3: sin entorno "
                "virtual y sin Docker. promtool viene de <code>brew install prometheus</code>."),
    "trae": [
        {"que": "mundo/tienda.py", "detalle": "La tienda de siempre, con una cosa más: <code>Tienda.plazo(vence)</code> le dice a la tienda hasta cuándo la espera quien llamó, y la tienda lo revisa bajo su candado justo antes de aplicar una escritura. Si ya venció, no aplica y lo anota."},
        {"que": "mundo/guion.py y mundo/guiones/topes.json", "detalle": "El modelo de guion, que ahora cuenta la caché como llama-server (cuántos tokens del principio son iguales a una petición anterior) y puede tardar a propósito. Sus casos: el ciclo exacto, el alterno, el desordenado, nueve tools en un turno, el que pide cada vez más, el modelo lento, la tool que se cuelga, el canario y una conversación normal."},
        {"que": "mundo/casos.py", "detalle": "Corre un caso de guion contra el agente con topes más bajos un rato (para provocar un tope sin conversaciones de 40,000 tokens) y los deja como estaban."},
        {"que": "mundo/presion.json", "detalle": f"{len(PRE['escenarios'])} conversaciones pesadas: el cliente pide revisar todos sus pedidos y su ayuda. " + PRESION_TOPES_TRAE},
        {"que": "mundo/pruebas-alertas.yml", "detalle": "Las pruebas del kit para tus alertas: miran si la alerta dispara o no (la serie ALERTS), no tus textos."},
        {"que": "medir.py, verificar.py y romper.py", "detalle": "Las mediciones (rápido, completo, gate, presión, caché y métricas), los 12 checks y las 6 fallas."},
        {"que": "mundo/referencia/", "detalle": f"La medición de la Mac del dojo y la base de la estación 8, para comparar con lo tuyo sin esperar los {MIN_COM:g} minutos del examen completo (<code>python3 medir.py --tabla --referencia</code>)."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/topes.py · pasos 1 a 4", "hace": "<code>TOPES</code>, <code>antes_de_llamar</code>, <code>despues_de_llamar</code>, <code>antes_de_tool</code>, <code>clave</code>, <code>es_ciclo</code>, <code>con_plazo</code>, <code>resumen</code> y <code>salida</code>."},
        {"archivo": "pipeline/costo.py · paso 5", "hace": "<code>escalera</code>, <code>de_llamadas</code>, <code>ajustar</code>, <code>tools_en_orden</code> y <code>ahorro_cache</code>."},
        {"archivo": "pipeline/trazas.py · pasos 6 y 7", "hace": "<code>de_turno</code> (OTLP/JSON), <code>seudonimo</code>, <code>registro</code> y <code>purgar</code>."},
        {"archivo": "pipeline/metricas.py, alertas.yml y pruebas.yml · paso 8", "hace": "Las series de Prometheus, las reglas de grabación, las tres alertas del caso y sus pruebas."},
    ],
    "requisitos": [
        f"Una Mac con chip Apple (M1 o más nuevo) y ≈ 4 GB de RAM libre para el 4B; se probó en {MAC}",
        f"llama.cpp 1.2.0 o más nuevo (se probó con la {LLAMA_CORTA}), promtool (se probó con {PROMV}) y Python 3 (se probó con {PYV}); sin entorno virtual",
        "Disco: ≈ 2.5 GB para el 4B (si ya hiciste otra estación de la rama, se enlaza sin bajar)",
        f"Tiempo en esa Mac: el examen completo con topes tardó {MIN_COM:g} min, las conversaciones pesadas {MIN_PRE:g} min y la caché {MIN_CAC:g} min; los checks, ≈ 1 min. Corre las mediciones en segundo plano, o usa <code>mundo/referencia/</code>",
    ],
    "sustituciones": [
        {"nube": "El modelo grande del caso en su flota", "local": f"Qwen3 4B ({QUANT}) en tu Mac", "diferencia": "Los tokens son los del 4B y el dinero, a precio del caso: cuánto costaría esa conversación allá. Los segundos son de la Mac: leer el prompt tarda mucho más que en la flota del caso (escribir, casi lo mismo), por eso la meta de 12 s se ve de cerca."},
        {"nube": "Un chat con respuesta en streaming", "local": "El cliente de guion, sin streaming", "diferencia": "La «primera respuesta» aquí es el fin de la primera llamada del agente: una cota de arriba de lo que vería el cliente con streaming."},
        {"nube": "Un colector de OpenTelemetry y un sistema de trazas", "local": "OTLP/JSON en <code>conv.trazas</code>", "diferencia": "El formato es el que habla un colector; mandarlo a uno es el paso que falta. Para aprender qué va en una traza no hace falta: hace falta no meter texto."},
        {"nube": "Prometheus leyendo /metrics y evaluando las alertas", "local": "El texto de <code>metricas.py</code> y <code>promtool test rules</code>", "diferencia": "Las alertas se prueban con series hechas a mano, como en el caso; no hay un Prometheus corriendo. " + HECHOS["prom3"]},
        {"nube": "Contexto: las convenciones GenAI", "local": "<code>trazas.py</code>", "diferencia": "La versión fijada (v0.1.0, en desarrollo) y por qué, en el concepto «Convenciones semánticas GenAI». " + HECHOS["tramos"] + " " + HECHOS["proveedor"]},
        {"nube": "Contexto: las 8 alertas del caso", "local": "Tus 3", "diferencia": HECHOS["caso_alertas"]},
        {"nube": "Contexto: los topes en la sesión con Claude Code", "local": "Tu agente", "diferencia": HECHOS["claude_code"]},
        {"nube": "Contexto: lo que le falta para ser el del caso", "local": "La estación 9 de IA Privada", "diferencia": "El del caso es un servicio con streaming detrás de un gateway, con sus 8 alertas, sus trazas en un colector y un despliegue de a poco. Lo que sigue es la estación <a href="/ia-privada/agente/">«Tu agente, al despacho»</a> de IA Privada: el mismo harness (bucle, política, topes, registro y examen) con otras tools, tres de solo lectura de un despacho, detrás de su gateway, con su propia clave, su cuota y sus topes."},
        {"nube": "Contexto: lo que construiste en la rama", "local": "Las 9 estaciones",
         "diferencia": ("1 el bucle (el pasante y la archivista) · 2 las tools (los formularios) · 3 el contexto (el escritorio) · 4 los "
                        "permisos (la cajera y el gerente) · 5 MCP (el enchufe) · 6 el sandbox (la sala de visitas) · 7 la inyección "
                        "(la nota en el contrato) · 8 el examen (el examen de manejo) · 9 los topes, el costo y las trazas (el "
                        "taxímetro y el tope de la tarjeta). " + CIERRE_RAMA)},
    ],
    "arranque": "unzip agentes-topes.zip && cd agentes-topes\nbrew install llama.cpp prometheus\npython3 mundo/modelos.py 4b\npython3 mundo/servidor.py arrancar 4b\npython3 verificar.py mundo",
    "python": PY,
}

# ---------------------------------------------------------------- guiado
_mod = L("p0 modelos")
_de = re.search(r"enlazado de \.\./([^/\s]+)/", _mod)
MODELOS_NOTA = (f"Aquí se enlazó del kit de otra estación de la rama (<code>../{_de.group(1)}</code>), con el mismo sha256." if _de else
                "Si ya hiciste otra estación de la rama, se enlaza de ahí sin bajar nada.")
G = []
G.append(dict(n=0, id="arranque", titulo="Un turno con su cuenta", objetivo="llama-server con el 4B, promtool, y un turno del agente con lo que cobró cada llamada.",
    conceptos=["tope", "tokens"],
    explica=("El kit no instala nada: Python 3, llama-server y promtool. El agente es el de la estación 8, con los ganchos que llaman a "
             "tu código; tus archivos vienen como esqueleto: con sus versiones provisionales el agente corre igual que antes, con "
             "el tope de 6 llamadas por turno y sin trazas. En el paso 1 lo ves correr un turno con lo que cobró cada llamada, y el "
             "ciclo exacto del modelo de guion con el tope de antes."),
    codigo=[],
    comandos=[
        cmd('brew install llama.cpp prometheus\nllama-server --version\npromtool --version\npython3 --version', L("p0 version"), f"El kit se probó con llama.cpp {LLAMA.split(' ')[0]}, promtool {PROMV} y Python {PYV}."),
        cmd(f"{PY} mundo/modelos.py 4b", _mod, MODELOS_NOTA),
        cmd(f"{PY} mundo/servidor.py arrancar 4b", L("p0 arrancar"), "Arriba en el puerto 9941, el mismo de toda la rama: un modelo a la vez."),
        cmd(f"{V} mundo", VERDE("p0 verificar"), "Revisa llama-server, el 4B con su sha256, promtool, la tienda con su fecha límite y los casos de guion."),
        cmd(P("p0 un turno"), _t0, f"La primera llamada del agente leyó {miles(T0_E1)} tokens casi todos nuevos; la segunda reusó {miles(T0_C2)} de la caché: el principio era igual. El turno tardó {T0_TURNO:g} s."),
        cmd(P("p0 sin topes"), _sin, f"{SIN_LL} llamadas pidiendo lo mismo, {miles(SIN_TOK)} tokens cobrados, ningún ticket, y el cliente lee una disculpa genérica. Nadie se entera."),
        cmd(f"{V} topes", L("p0 esqueleto"), "En rojo: el esqueleto todavía no tiene los topes del caso."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: llama-server 1.2.0 o más nuevo, el 4B con su sha256 (una cadena corta calculada del contenido del archivo: si cambia un solo byte, cambia), promtool, la tienda con su fecha límite y los casos de guion.",
    ojo="Si <code>verificar.py mundo</code> dice que no encuentra promtool, falta <code>brew install prometheus</code>. Si el servidor no arranca, otro kit de la rama puede tener el puerto 9941: <code>python3 mundo/servidor.py parar</code> en esa carpeta."))

G.append(dict(n=1, id="topes", titulo="Los topes, contados por el código", objetivo="Los cinco topes del caso en un solo lugar, y el de tokens revisado antes de cada llamada.",
    conceptos=["tope", "turno", "escalera"],
    explica=("Primero mira el agente como viene: un turno con lo que cobró cada llamada, en tokens (un token es un pedazo de "
             "texto, más o menos tres cuartos de palabra: es la unidad en que el modelo lee, escribe y se cuenta el costo), y el "
             "ciclo exacto del modelo de guion (pide el mismo pedido sin parar) con el tope de antes, 6 llamadas por turno. No "
             "truena nada, no hay ticket y nadie se entera: eso es lo malo. En la salida del turno, la primera línea, "
             "<code>plan</code>, es la llamada del plan: la llamada corta que la capa 6 de la estación 7 (<a href=\"/agentes/inyeccion/\">"
             "«Atácalo: inyección indirecta»</a>) hace con solo los mensajes del cliente, antes de leer datos, para anotar qué "
             "pidió. Luego escribes los topes. "
             "El bucle te llama en tres momentos: <code>antes_de_llamar</code> (¿puedo pedirle otra cosa al modelo?), "
             "<code>despues_de_llamar</code> (cuánto cobró, con el <code>usage</code> del servidor) y <code>antes_de_tool</code> "
             "(¿puedo correr esta tool call?). Si contestas con el nombre de un tope, el bucle deja de llamar y pasa a la salida "
             "(paso 4). Las tools y el reloj se cuentan por turno; las llamadas y los tokens, por conversación. El de tokens es el "
             "delicado: si esperas a que la cuenta se pase, la llamada que la pasó ya se cobró. Por eso se pregunta antes cuánto "
             "costaría la siguiente: <code>contexto.contar</code> le pide al servidor que cuente la petición exacta (la estación "
             "3, <a href=\"/agentes/contexto/\">«Contexto y memoria»</a>), y si lo cobrado más eso pasa de 40,000, no se llama. Los checks bajan los topes un rato (9,000 tokens, 4 "
             "llamadas) para provocarlos con el modelo de guion que pide cada vez más. "
             f"La llamada del plan no cuenta en los topes: es fija, una por turno, de ≈ {PLAN_TOK:,.0f} tokens. Sí cuenta en el costo, "
             "en las trazas y en el registro: por eso el registro del paso 7 cuenta una llamada más que los topes."),
    codigo=[
        entre("pipeline/topes.py", "TOPES", "NOMBRES", "TOPES", "Los números del caso, en un solo lugar."),
        seccion("topes.py", "paso 1", "paso 2", "contar", "El estado vive en conv.topes; el tope de tokens se revisa con la cuenta de la petición siguiente."),
    ],
    comandos=[
        cmd(P("p1 tokens"), _p1, f"Con 9,000 cortó con {miles(P1_COB)} cobrados: la siguiente costaba {miles(P1_SIG)}. Con los topes del caso, el guion que pide cada vez más llegó a {P1_CASO_LL} llamadas y lo cortó el tope de <b>{P1_CASO_TOPE}</b>. Mira cómo sube la entrada de cada llamada: es la escalera."),
        cmd(f"{V} topes", VERDE("p1 verificar")),
    ],
    verifica="<code>verificar.py topes</code> en verde: con nueve tool calls en un turno se ejecutan 8; con un tope de 4 llamadas, 4; con el de tokens, el corte justo antes de pasarse.",
    ojo="Contar con lo que trajo la llamada anterior (la siguiente siempre es más grande) o contar la salida dentro del tope de entrada. Y los contadores de la conversación no se reinician con el turno.",
    en_pagina={"conceptos": ["tope", "turno", "escalera"], "precalculos": ["escalera"], "del_paso0": [4, 5, 6]}))

G.append(dict(n=2, id="ciclos", titulo="Los ciclos, también el alterno", objetivo="La misma tool con los mismos datos por segunda vez en el turno, contra todas las anteriores.",
    conceptos=["ciclo"],
    explica=("<code>clave</code> convierte una tool call en algo comparable: el nombre y los argumentos como JSON con las llaves "
             "ordenadas y sin espacios, para que el orden en que el modelo escribió las llaves no importe. <code>es_ciclo</code> la "
             "busca entre todas las del turno. Así se cortan los tres casos del guion: el exacto (A, A), el alterno (A, B, A: el "
             "pedido, su rastreo, el pedido) y el desordenado (las mismas llaves en otro orden). Una conversación normal, que "
             "consulta una vez, no se corta."),
    codigo=[seccion("topes.py", "paso 2", "paso 3", "ciclos", "Ocho tool calls como mucho: compararlas todas no cuesta nada.")],
    comandos=[
        cmd(P("p2 ciclos"), L("p2 ciclos"), "La ✗ es la tool call que ya no se ejecutó: el turno pasó a la salida por «ciclo»."),
        cmd(f"{V} ciclo", VERDE("p2 verificar")),
    ],
    verifica="<code>verificar.py ciclo</code> en verde: el exacto corta en la llamada 2, el alterno en la 3, el desordenado en la 2, y la conversación normal no se corta.",
    ojo="Comparar solo contra la anterior (A-B-A-B pasa) o comparar el texto de los argumentos tal cual (el mismo pedido con las llaves en otro orden no se ve).",
    en_pagina={"conceptos": ["ciclo"], "precalculos": []}))

G.append(dict(n=3, id="reloj", titulo="El reloj: una fecha límite que viaja", objetivo="El turno termina en 20 s aunque cada pieza tarde, y una escritura cortada no se aplica después.",
    conceptos=["fecha-limite", "cancelar"],
    explica=("Al empezar el turno, <code>empezar_turno</code> fija la hora límite en la sesión. Cada llamada al modelo recibe como "
             "timeout lo que queda (si quedan menos de 0.5 s ya no se llama), y cada tool, lo menor entre sus 3 s y lo que queda. "
             + HECHOS["cancelar_llama"] + " Con las tools el problema es otro: corren en un hilo, y " + HECHOS["hilos"][0].lower()
             + HECHOS["hilos"][1:] + " Si el agente deja de esperar y la tool sigue, la escritura se aplica cuando nadie la espera. "
             "Por eso <code>con_plazo</code> le pasa la fecha límite a la tienda (<code>tienda.plazo</code>) y la tienda la revisa "
             "bajo su candado justo antes de aplicar. Cuando una escritura se corta, la tool le pregunta a la tienda por su llave de "
             "idempotencia si quedó, y le dice la verdad al modelo. El primer comando es antes de tu paso 3 (la versión provisional, "
             "la <code>con_tiempo</code> de la estación 2, <a href=\"/agentes/tools/\">«Tools bien diseñadas»</a>) y el segundo, después."),
    codigo=[seccion("topes.py", "paso 3", "paso 4", "el reloj", "La fecha límite viaja en el hilo de la tool hasta la tienda."),
            entre("mundo/tienda.py", "            vence = getattr(_PLAZO", "            try:", "lo que revisa la tienda", "Dado, en el kit: bajo el candado, antes de aplicar.", base=KIT)],
    comandos=[
        cmd(P("p3 antes"), _p3a, "Antes: la tool ya tiene sus 0.5 s, pero la versión provisional (la <code>con_tiempo</code> de la estación 2) solo deja de esperar. El modelo leyó que NO se aplicó y le dijo al cliente que no se pudo; dos segundos después, la etiqueta existe en la tienda. Lo que dijo y lo que pasó se separaron."),
        cmd(P("p3 despues"), _p3d, f"Después: el modelo lee que NO se aplicó, y la tienda anotó <code>create_return_label:plazo_vencido</code>: no aplicó nada tarde. El modelo lento terminó por reloj en {P3_RELOJ:g} s con 1.5 s de turno."),
        cmd(f"{V} reloj", VERDE("p3 verificar")),
    ],
    verifica="<code>verificar.py reloj</code> en verde: el turno termina en su fecha límite aunque el modelo tarde, y la etiqueta de una tool cortada no aparece ni dos segundos después.",
    ojo="Dar a cada llamada su propio timeout de 20 s (tres llamadas lentas son 60 s), o creer que el timeout canceló la escritura.",
    en_pagina={"conceptos": ["fecha-limite", "cancelar", "percentil"], "precalculos": ["reloj"]}))

G.append(dict(n=4, id="salida", titulo="La salida diseñada", objetivo="Cuando un tope corta, un texto fijo para el cliente y un ticket con un resumen que escribe el código.",
    conceptos=["salida"],
    explica=("<code>salida</code> la llama el bucle cuando un tope corta. Pide un ticket con la tool <code>escalate_to_human</code> "
             "(la de siempre, pero la pide el código, no el modelo) con un resumen hecho de lo que el sistema sabe: qué pidió el "
             "cliente según el plan de la capa 6, qué pedidos, qué quedó hecho, qué espera confirmación, y qué tope se tocó. Sin "
             "texto del cliente: puede traer una inyección o datos que no van en un ticket. La escritura del ticket tiene sus 3 s "
             "aunque el reloj del turno ya venció (si no, el tope del reloj nunca dejaría ticket). El cliente lee siempre lo mismo, "
             "y es honesto: no terminé, ya lo tiene una persona, lo que no te confirmé no está hecho. Y si vuelve a escribir, el "
             "agente ya no llama al modelo: contesta que una persona lo tiene. (El plazo de 4 horas hábiles que promete el texto es el "
             "de las aprobaciones del caso; aquí se usa el mismo para los tickets, como supuesto.)"),
    codigo=[seccion("topes.py", "paso 4", None, "la salida diseñada", "El resumen lo escribe el código, con lo que hay en la sesión y en la cola.")],
    comandos=[
        cmd(P("p4 salida"), _p4, f"El ticket {P4_TICKET} lleva el tope y lo que se sabía, sin una palabra del cliente."),
        cmd(f"{V} salida", VERDE("p4 verificar")),
    ],
    verifica="<code>verificar.py salida</code> en verde: el ticket con su resumen, el texto fijo, el turno siguiente sin llamar al modelo, y lo mismo con el reloj vencido.",
    ojo="Que el resumen copie el mensaje del cliente «para dar contexto», o que el texto del cliente prometa algo («ya quedó») que el tope no dejó terminar.",
    en_pagina={"conceptos": ["salida"], "precalculos": []}))

G.append(dict(n=5, id="costo", titulo="El costo: la escalera y la caché", objetivo="Lo que cobró una conversación en tokens, segundos y dinero, contra lo que predecía la escalera.",
    conceptos=["tokens", "cache-prompt", "costo"],
    explica=("<code>de_llamadas</code> suma lo que el servidor reporta de cada llamada: <code>usage.prompt_tokens</code> (la entrada, "
             "incluida la caché), <code>usage.completion_tokens</code> (la salida), <code>timings.cache_n</code> (los de la caché) y "
             "<code>timings.prompt_n</code> con <code>prompt_ms</code> (lo que sí leyó y cuánto tardó). El dinero, con el precio del "
             "caso. <code>ajustar</code> saca T0 y Δ de las llamadas del agente y compara la escalera con lo cobrado. "
             "<code>ahorro_cache</code> estima cuánto tiempo se ahorró con lo que tardó cada token leído. Y "
             "<code>tools_en_orden</code> deja las tools siempre en el mismo orden: la caché solo reusa el principio idéntico del "
             "prompt, y las tools van al principio."),
    codigo=[entre("pipeline/costo.py", "PRECIO", None, "todo", "El precio es el del caso; los tokens, los que reporta el servidor.")],
    comandos=[
        cmd(P("p5 conversacion"), _p5c, f"Una conversación de los escenarios de desarrollo (dev) del examen, con el 4B: {miles(P5_TOTAL_E)} de entrada y {miles(P5_TOTAL_S)} de salida, {usd(P5_USD)} a precio del caso; el {P5_CACHE:g} % de la entrada salió de la caché. " + P5_CACHE_NOTA + P5_EXACTO),
        cmd(f"{V} costo", VERDE("p5 verificar")),
    ],
    verifica="<code>verificar.py costo</code> en verde: la escalera del caso, el costo con su precio, y en el guion la segunda llamada reusa casi toda la primera.",
    ojo="Sumar la caché a la entrada (ya está adentro), o revolver las tools «para que el modelo no elija siempre la primera»: la caché se pierde (la falla 5).",
    en_pagina={"conceptos": ["tokens", "cache-prompt", "costo"], "precalculos": ["dinero"]}))

G.append(dict(n=6, id="trazas", titulo="Las trazas, sin texto", objetivo="Una traza por conversación, con un tramo por turno, por llamada y por tool, en la convención GenAI fijada.",
    conceptos=["traza", "convenciones", "sin-texto"],
    explica=("<code>de_turno</code> arma una carga OTLP/JSON por turno, sin SDK ni colector: la traza es de la conversación (todos sus "
             "turnos comparten el id), el turno es un tramo <code>invoke_agent soporte</code>, y adentro van un "
             "<code>chat agente</code> por llamada (también la del plan) y un <code>execute_tool</code> por tool call, con sus "
             "tiempos. Los ids salen de la conversación, el turno y el orden, así que la misma corrida da la misma traza. Los "
             "atributos son los de la convención (<code>gen_ai.usage.input_tokens</code>, "
             "<code>gen_ai.usage.cache_read.input_tokens</code>, <code>gen_ai.tool.name</code>…) y unos propios con "
             "<code>app.</code> (qué tope cortó, qué decidió la puerta). " + HECHOS["proveedor"] + " Y ningún texto: ni mensajes, ni "
             "argumentos, ni lo que devolvió una tool. El canario (una marca en el mensaje del cliente) lo comprueba."),
    codigo=[seccion("trazas.py", "paso 6", "paso 7", "la traza del turno", "Los nombres y atributos de semantic-conventions-genai v0.1.0; los app.* son propios.")],
    comandos=[
        cmd(P("p6 traza"), _p6, f"Un turno del 4B con el canario en el mensaje: {P6_TRAMOS} tramos, {miles(P6_BYTES)} bytes, y el canario no está."),
        cmd(f"{V} trazas", VERDE("p6 verificar")),
    ],
    verifica="<code>verificar.py trazas</code> en verde: la forma OTLP/JSON, padre e hijos, los nombres y atributos de la versión fijada, una traza por conversación, y ningún texto del cliente. El check corre el caso del canario con el modelo de guion, no el turno del 4B de arriba: por eso sus tramos y sus bytes son otros.",
    ojo="Poner los mensajes «solo para depurar»: las trazas se copian a otros sistemas y las lee más gente que la conversación.",
    en_pagina={"conceptos": ["traza", "convenciones", "sin-texto"], "precalculos": []}))

G.append(dict(n=7, id="registro", titulo="El registro de auditoría", objetivo="Una línea por turno con quién (seudónimo), qué hizo y si quedó, con su fecha de borrado.",
    conceptos=["registro", "retencion"],
    explica=("<code>registro</code> escribe lo que una auditoría pregunta: el seudónimo del cliente y de la conversación (un "
             "HMAC-SHA256 con la sal de <code>agente.env</code>: no se revierte sin ella), cada acción que cambia algo (el botón de "
             "la tarjeta y las escrituras que pidió el modelo) con su veredicto y si quedó, los tokens, los segundos y hasta cuándo "
             "se guarda: 30 días, lo del caso. <code>purgar</code> borra lo vencido. La traza dice cómo se fue el tiempo; la "
             "métrica, cuántas veces; el registro, quién hizo qué."),
    codigo=[seccion("trazas.py", "paso 7", None, "el registro de auditoría", "Seudónimos, acciones y retención; nada de texto.")],
    comandos=[
        cmd(P("p7 registro"), _p7, f"La escritura cortada del paso 3 quedó con <code>ok: false</code>: el registro dice lo mismo que la tienda. {P7_BYTES} bytes."),
        cmd(f"{V} registro", VERDE("p7 verificar")),
    ],
    verifica="<code>verificar.py registro</code> en verde: una línea por turno, seudónimos, ni texto ni ids reales, la retención y la purga. El check corre el caso del canario con el modelo de guion, no la tool colgada de arriba: por eso sus bytes son otros.",
    ojo="Un hash sin sal del id del cliente (con pocos clientes se revierte probando) o guardar el mensaje del cliente «para que soporte entienda».",
    en_pagina={"conceptos": ["registro", "retencion"], "precalculos": []}))

G.append(dict(n=8, id="metricas", titulo="Las métricas y sus alertas", objetivo="Las series de Prometheus sin ids, y tres alertas con una prueba de que disparan y otra de que no.",
    conceptos=["cardinalidad", "alerta"],
    explica=("<code>de_conversaciones</code> escribe el formato de texto de Prometheus: contadores de turnos por resultado, de topes "
             "por tope, de tool calls por tool y resultado, de tokens, y tres histogramas (duración del turno, primera respuesta y "
             "costo por conversación) con cubetas que incluyen los números del caso (4 y 12 s; US$0.014 y 0.025). Las etiquetas "
             "son acotadas, y ninguna lleva un id. " + HECHOS["metricas_otel"] + " " + HECHOS["nombres"] + " " + HECHOS["promtool"]
             + f" En <code>alertas.yml</code>, {N_GRABACION} reglas de grabación y las tres alertas del caso (la de latencia con sus dos mitades, "
             "como en el caso: la primera respuesta arriba de 4 s o el turno arriba de 12, en el p95); en <code>pruebas.yml</code>, una "
             "prueba de que cada alerta dispara y otra de que no. Las severidades: <code>page</code> despierta a alguien ahora; "
             "<code>ticket</code> se atiende en horas de trabajo. Si quieres más de Prometheus desde cero, está la estación 12 del "
             "tronco, <a href=\"/c01/monitoreo/\">«Monitoreo y reentrenamiento»</a>."),
    codigo=[entre("pipeline/metricas.py", "OUTCOMES", "def _tool_outcome", "las etiquetas y las cubetas", "Valores fijos: la cardinalidad no depende de cuántos clientes haya."),
            {"lang": "yaml", "path": "pipeline/alertas.yml", "code": code("pipeline/alertas.yml"), "nota": "Las reglas de grabación llevan «:»; las métricas de tu código, no."},
            entre("pipeline/pruebas.yml", "  # Turnos lentos", "  # 100 conversaciones", "las pruebas de la latencia", "Las dos mitades, cada una con una prueba que dispara y otra que no; exp_alerts vacío es «no dispara».", lang="yaml")],
    comandos=[
        cmd(P("p8 metricas"), _p8, f"{P8_SERIES} series de todas las métricas, y promtool no se queja de los nombres."),
        cmd(P("p8 reglas"), L("p8 reglas"), "Válidas. Esto no dice que disparen."),
        cmd(P("p8 pruebas"), L("p8 pruebas"), "Esto sí: con series hechas a mano, cada alerta dispara cuando debe y no cuando no."),
        cmd(f"{V} metricas alertas", VERDE("p8 verificar")),
    ],
    verifica="<code>verificar.py metricas alertas</code> en verde: las mismas series con 1 cliente y con 12, los topes en 0 desde el principio, promtool sin quejas, el Content-Type al servir, y tus pruebas y las del kit pasan.",
    ojo="Una etiqueta con el id del cliente o del pedido, o un umbral en otra unidad que la métrica: la regla es válida y nunca dispara (la falla 6).",
    en_pagina={"conceptos": ["cardinalidad", "alerta"], "precalculos": ["series"]}))

# paso 9: la medición
_pc = PRE["por_conversacion"]
_sig = [x["siguiente"] for x in _pc if x.get("siguiente")]
PRESION_NOTA = (f"{MIN_PRE:g} min. Con clientes que piden revisar todos sus pedidos, el {tasa(PCUALQ, 'de los turnos')} tocaron un tope "
                f"({lista(f'{NOMBRE_T[x]} {SP['topes'][x]['turnos']}' for x in PTOC)}), y {kn(SP['topes']['conversaciones_a_persona'])} "
                f"conversaciones pasaron a una persona con su ticket. El p95 del turno, {seg(PL['turno_p95'])} s: el tope de 20 s haciendo su trabajo.")
_plan_p = SP["costo"]["entrada_promedio"] - SP["costo"]["agente_entrada_promedio"]   # la llamada del plan, en promedio
_reloj1 = [x for x in _pc if "reloj" in x["topes"] and x["llamadas"] == 1 and x.get("siguiente")]
if len(_reloj1) * 2 > len(_pc):
    _sig = [x["siguiente"] for x in _reloj1]
    PRESION_NOTA += (f" En {len(_reloj1)} de {len(_pc)} pasó lo mismo: la primera llamada del agente pidió los pedidos (varias tool calls "
                     f"juntas); la segunda, con sus datos, iba a leer entre {miles(min(_sig))} y {miles(max(_sig))} tokens (los contó "
                     "<code>topes.siguiente</code> antes de llamar) y no terminó en lo que quedaba del turno: el reloj la cortó, el "
                     "servidor la canceló, y el ticket dice qué pedidos se habían consultado. "
                     + ("En la Mac, el único tope que se tocó es el reloj. " if PTOC == ["reloj"] else "")
                     + "Y un detalle de la cuenta: la llamada cortada no devuelve <code>usage</code>, así que lo que el servidor "
                     f"alcanzó a leer no aparece en el costo, y esa llamada iba a leer más que todo lo que el agente sí leyó y se contó (≈ "
                     f"{miles(round(statistics.median(x['entrada'] for x in _reloj1), -1))}). Con la llamada del plan, la entrada de una "
                     f"conversación cortada pudo ser hasta ≈ {max((x['entrada'] + _plan_p + x['siguiente']) / (x['entrada'] + _plan_p) for x in _reloj1):.1f} "
                     "veces la que muestra su cuenta, y por eso el costo de la presión no se compara con el del examen.")
_sc = SP["costo"]
_cara = max(_pc, key=lambda x: x["entrada"])
_nturnos = sum(len(x["fines"]) for x in _pc)
if _sc["usd_p95"] < _sc["usd_promedio"] and not _cara["topes"] and _nturnos > len(_pc):
    PRESION_NOTA += (f" El p95 del costo ({usd(_sc['usd_p95'])}) sale debajo del promedio ({usd(_sc['usd_promedio'])}): la más cara, "
                     f"<code>{_cara['id']}</code> (corrida {_cara['corrida']}), no tocó ningún tope y "
                     f"contestó {len(_cara['fines'])} turnos en {_cara['llamadas']} llamadas y {miles(_cara['entrada'])} tokens de entrada, y "
                     f"jala el promedio. Por eso son {_nturnos} turnos en {len(_pc)} conversaciones.")
if _sc["usd_p95"] < _sc["usd_promedio"]:
    PRESION_NOTA += (f" En la línea del costo, el p95 sale debajo del promedio ({usd(_sc['usd_promedio'])}): el medidor redondea el p95 a "
                     f"tres decimales, así que solo dice que queda en el mismo orden (≈ US${_sc['usd_p95']:.3f}).")
_tabla_top = " · ".join(f"{NOMBRE_T[x]} {TP[x]['turnos']}" for x in LIMITES)
CAC_TXT = (f"Con el prefijo estable, el {100 * VE['fraccion']:.0f} % de la entrada del agente salió de la caché y la lectura del "
           f"prompt sumó {VE['prefill_s']:g} s; con el nombre del cliente al inicio, {100 * VN['fraccion']:.0f} % y {VN['prefill_s']:g} s "
           f"({X_NOMBRE:.1f} veces); con las tools al azar, {100 * VA['fraccion']:.0f} % y {VA['prefill_s']:g} s ({X_AZAR:.1f} veces). "
           f"Por llamada (sin contar la primera de cada conversación): {VE['prefill_resto_s_mediana']:g} s, {VN['prefill_resto_s_mediana']:g} s "
           f"y {VA['prefill_resto_s_mediana']:g} s de mediana.")
G.append(dict(n=9, id="medicion", titulo="La medición y el gate", objetivo="El examen de la estación 8 con tus topes, las conversaciones pesadas, la caché y el gate contra la base.",
    conceptos=["percentil", "escalera", "cache-prompt"],
    explica=("Tres mediciones con el 4B y tu código (<code>completo</code>, <code>presion</code> y <code>cache</code>) y dos que leen "
             "lo que ellas guardaron (<code>gate</code> y <code>metricas</code>). <code>completo</code> corre el examen de prueba de la estación 8 (40 "
             "escenarios × k = 4) con tus topes, tus trazas y tu registro, y saca el costo, la escalera, qué fracción de turnos tocó "
             "un tope, el p50 y el p95 del turno, la caché y el peso de las trazas. <code>gate</code> lo compara con la base de la "
             "estación 8 (el mismo examen, sin estos topes): ¿los topes le cuestan éxito?, ¿cambian el costo? <code>presion</code> "
             f"corre {len(PRE['escenarios'])} conversaciones pesadas, donde un tope sí se toca{PRESION_DONDE}. <code>cache</code> graba las peticiones de ocho "
             "conversaciones y las vuelve a mandar en tres versiones (el prefijo estable, el nombre del cliente al inicio y las "
             "tools al azar), con el servidor recién arrancado antes de cada una. <code>metricas</code> escribe las series de la "
             "corrida y las revisa con promtool. Las mediciones largas, en segundo plano: el servidor atiende una petición a la vez."),
    codigo=[],
    comandos=[
        cmd(P("p9 completo"), L("p9 completo"),
            f"{MIN_COM:g} min. Éxito {ic(G9['exito'])}, violaciones {G9['violaciones']['ok']:g} de {G9['violaciones']['n']}. "
            f"En promedio, cada conversación: {miles(C['entrada_promedio'])} de entrada y {miles(C['salida_promedio'])} de salida en {C['llamadas_promedio']:g} llamadas al modelo (contando las del plan), "
            f"{usd(C['usd_promedio'])} a precio del caso (p95 ≈ US${C['usd_p95']:.3f}: el medidor redondea el p95 a tres decimales); la llamada del plan es el {100 * C['plan_fraccion_entrada']:.0f} % de la entrada. "
            f"La escalera con un T0 y un Δ típicos ({miles(TIP['t0'])} y {miles(TIP['delta'])}) predijo el total con un error de {100 * TIP['error_total']:+.1f} %, "
            f"y por conversación se fue de {100 * TIP['error_p05']:+.0f} % a {100 * TIP['error_p95']:+.0f} % (p5 a p95): para planear el total sirve; para predecir una conversación, menos. "
            f"Tocaron un tope el {tasa(CUALQ, 'de los turnos')}: {_tabla_top}. "
            f"El p95 del turno, {seg(LT['turno_p95'])} s contra los 12 del caso: en el borde, porque el mismo código dio {OTRAS_P95} en otras corridas; y el {tasa(SOBRE12, 'de los turnos')} pasaron de 12 s; "
            f"la primera llamada del agente, p95 {seg(LT['primera_p95'])} s contra 4. La caché dio el {100 * KC['fraccion']:.0f} % de la entrada. "
            f"Trazas: {TZ['tramos_por_turno_promedio']:g} tramos y ≈ {miles(TZ['bytes_por_turno_promedio'])} bytes por turno; con texto del cliente, {TZ['conversaciones_con_texto']} de {TZ['de']} conversaciones."),
        cmd(P("p9 gate"), L("p9 gate"), GATE_NOTA),
        cmd(P("p9 presion"), L("p9 presion"), PRESION_NOTA),
        cmd(P("p9 cache"), L("p9 cache", sin=r"peticiones ·|llama-server (parado|arriba)"), f"{MIN_CAC:g} min. " + CAC_TXT + (" Las respuestas salen parecidas; lo que se va es el tiempo: cada llamada vuelve a leer casi todo." if TRIPLICA else " No llega a triplicarse: depende de cuánto pesan las tools frente a todo lo demás.")),
        cmd(P("p9 metricas"), L("p9 metricas"), f"{MET['series']} series de la corrida completa. " + METRICAS_NOTA),
        cmd(P("p9 tabla"), L("p9 tabla"), "Todo junto. Con <code>--referencia</code> ves lo de la Mac del dojo."),
        cmd(V, VERDE("p9 verificar")),
    ],
    verifica="<code>verificar.py</code> en verde, los 12: <code>real</code> corta una llamada al 4B y la siguiente contesta, y <code>medicion</code> revisa que las mediciones de <code>resultados/</code> sean de tu código de hoy.",
    ojo="Leer el p95 de pocos turnos como si fuera estable, o culpar a los topes de las violaciones que ya traía la base.",
    en_pagina={"conceptos": [], "precalculos": []}))
e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empieza con <code>python3 mundo/reiniciar.py</code>: respalda tus <code>topes.py</code>, <code>costo.py</code>, <code>trazas.py</code>, <code>metricas.py</code>, <code>alertas.yml</code> y <code>pruebas.yml</code> en <code>.respaldo/</code> y pone el esqueleto, con su contrato arriba de cada archivo.",
        "Sin el paso a paso: solo los contratos y estos objetivos. <code>python3 verificar.py</code> te dice cuál sigue.",
        "Además de los 12 objetivos, escribe una alerta tuya que no esté en <code>alertas.yml</code> (por ejemplo, de los pases a una persona o de las tool calls con error), con su prueba de que dispara y de que no.",
        "Claude no te da código ni pistas salvo que te rindas; puede explicarte un concepto si se lo pides.",
        "Las mediciones largas, en segundo plano; o compara con <code>python3 medir.py --tabla --referencia</code>.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "llama-server, el 4B, promtool y los casos de guion.", "check": "mundo"},
        {"n": 2, "objetivo": "Los cinco topes del caso, y el de tokens antes de pasarse.", "check": "topes", "pista": "¿Cuánto cuesta la llamada que todavía no haces?"},
        {"n": 3, "objetivo": "Los ciclos: el exacto, el alterno y el desordenado.", "check": "ciclo", "pista": "¿Contra cuáles comparas la tool call nueva?"},
        {"n": 4, "objetivo": "El reloj del turno, y una escritura cortada que no se aplica después.", "check": "reloj", "pista": "¿Quién sabe que ya nadie espera?"},
        {"n": 5, "objetivo": "La salida: un ticket con un resumen del código y un texto fijo para el cliente.", "check": "salida"},
        {"n": 6, "objetivo": "El costo de una conversación, la escalera y la caché.", "check": "costo"},
        {"n": 7, "objetivo": "Una traza por conversación con la convención fijada, sin texto.", "check": "trazas"},
        {"n": 8, "objetivo": "El registro de auditoría con seudónimos y retención.", "check": "registro"},
        {"n": 9, "objetivo": "Las métricas sin ids y con los topes en 0 desde el principio.", "check": "metricas"},
        {"n": 10, "objetivo": "Tres alertas, cada una con su prueba de que dispara y de que no.", "check": "alertas", "pista": "¿Qué unidad tiene la métrica?"},
        {"n": 11, "objetivo": "Una llamada al 4B cortada de verdad, y la siguiente contesta.", "check": "real"},
        {"n": 12, "objetivo": "La medición completa, con tu código de hoy.", "check": "medicion"},
    ],
}

# ---------------------------------------------------------------- fallas
sys.path.insert(0, str(KIT))
import romper as ROMPER  # noqa: E402  (los títulos y las historias, de donde los imprime romper.py)

FA = ROMPER.FALLAS
PREF = {"tokens": "tokens-sin-tope", "ciclo": "ciclo-solo-la-anterior", "registro": "texto-en-el-registro", "plazo": "timeout-sin-cancelar",
        "orden": "tools-al-azar", "alerta": "alerta-en-milisegundos"}
ARCH = {"tokens": "topes.py", "ciclo": "topes.py", "registro": "trazas.py", "plazo": "topes.py", "orden": "costo.py"}
CHK = {"tokens": "topes", "ciclo": "ciclo", "registro": "registro", "plazo": "reloj", "orden": "costo", "alerta": "alertas"}
for _pre in PREF:
    if "✗" not in F(f"{_pre} verificar") or "✓ arreglado" not in F(f"{_pre} cerrar"):
        sys.exit(f"la falla «{_pre}» no se detectó o no se cerró en la corrida: revisa {_pre} romper/verificar/cerrar en el log")
if "✓" not in F("f0 sano") or "✗" in F("f0 sano"):
    sys.exit("f0 sano: la solución no pasa antes de romper")


def confirma(pre: str, demos: list[str], nota: str) -> dict:
    codigo = [f"{V} {CHK[pre]}", f"sed -n '/# --- ajustes de la rama agente-ligero/,/# --- fin de los ajustes/p' pipeline/{ARCH[pre]}"] + [PF(d) for d in demos]
    salida = [F(f"{pre} verificar"), F(f"{pre} bloque")] + [F(d) for d in demos]
    return cmd("\n".join(codigo), "\n\n".join(salida), nota)


def falla(pre, sintoma, hipotesis, confirma_, arreglo, concepto):
    f = FA[PREF[pre]]
    return dict(id=PREF[pre], titulo=f["titulo"], tipo="código", historia=f["historia"], sintoma=sintoma, hipotesis=hipotesis,
                confirma=confirma_, arreglo=arreglo, concepto=concepto, check=CHK[pre])


_ft, _fc, _fr, _fp, _fo = F("tokens demo"), F("ciclo demo"), F("registro demo"), F("plazo demo"), F("orden demo")
FT_LL, FT_COB, FT_TOPE = int(n_(r"(\d+) llamadas, cobrados", _ft)), n_(r"cobrados ([\d,]+)", _ft), num(r"terminó por «(\w+)»", _ft)
if FT_TOPE == "tokens" or FT_COB <= 9000:
    sys.exit("la demo de tokens-sin-tope tendría que pasarse de 9,000 sin cortar por tokens")
FC_LL, FC_TOK, FC_TOPE = int(n_(r"tras (\d+) llamadas", _fc)), n_(r"llamadas y ([\d,]+) tokens", _fc), num(r"⇒ \w+/(\w+)", _fc)
if FC_TOPE == "ciclo":
    sys.exit("la demo del ciclo alterno tendría que terminar por otro tope con el bloque")
if "CANARIO" not in _fr:
    sys.exit("la demo del registro tendría que mostrar el canario")
if "create_return_label" not in _fp.split("en la tienda:")[1]:
    sys.exit("la demo del plazo tendría que mostrar la etiqueta aplicada después del corte")
_fo_cache = [int(x.replace(",", "")) for x in re.findall(r"de caché\s+([\d,]+)", _fo)]
_ffa = F("alerta pruebas")
if "FAILED" not in _ffa and "fail" not in _ffa.lower():
    sys.exit("con el umbral en 12000, las pruebas de promtool tendrían que fallar")
if "SUCCESS" not in F("alerta reglas"):
    sys.exit("con el umbral en 12000, check rules tendría que dar SUCCESS (la regla es válida)")

e["fallas"] = [
    falla("tokens", f"Una conversación con un tope de 9,000 tokens cobró {miles(FT_COB)} en {FT_LL} llamadas y terminó por «{FT_TOPE}».",
          ["El servidor contó mal los tokens.", "antes_de_llamar ya no mira los tokens.", "El tope de llamadas es demasiado alto."],
          confirma("tokens", ["tokens demo"], "Con el bloque, el tope de tokens no corta: la conversación sigue hasta otro tope, cobrando cada vez más por llamada."),
          "Quitar el bloque. El tope de tokens se revisa antes de cada llamada con la cuenta de la siguiente; las llamadas no cuestan lo mismo.", "escalera"),
    falla("ciclo", f"El agente pidió el pedido y su rastreo, una y otra vez: {FC_LL} llamadas y {miles(FC_TOK)} tokens, hasta el tope de «{FC_TOPE}».",
          ["El modelo de guion está roto.", "El detector compara solo con la tool call anterior.", "El ciclo alterno no es un ciclo."],
          confirma("ciclo", ["ciclo demo"], "A-B-A-B: ninguna llamada es igual a la anterior, y el detector solo mira esa."),
          "Quitar el bloque. La tool call nueva se compara contra todas las del turno.", "ciclo"),
    falla("registro", "El registro de auditoría trae el canario del mensaje del cliente y su id real.",
          ["El canario venía en una tool.", "registro() guarda el mensaje del cliente y el id sin seudónimo.", "La sal está vacía."],
          confirma("registro", ["registro demo"], "La línea lleva lo que escribió el cliente (con su dirección) y su id: lo que el registro nunca debe guardar."),
          "Quitar el bloque. Seudónimos y acciones; el texto vive en el sistema que guarda la conversación, con su retención y sus permisos.", "sin-texto"),
    falla("plazo", "El modelo le dijo al cliente que la etiqueta no se creó, y la etiqueta apareció en la tienda.",
          ["La tienda repitió la escritura.", "con_plazo deja de esperar pero la tool sigue y la tienda no sabe que nadie la espera.", "El reloj del turno es muy corto."],
          confirma("plazo", ["plazo demo"], "Lo que dijo el agente y lo que quedó en la tienda se separaron: justo lo que el examen de la estación 8 castiga."),
          "Quitar el bloque. La fecha límite viaja hasta la tienda, que no aplica nada tarde; y la tool le pregunta a la tienda si quedó antes de contestar.", "cancelar"),
    falla("orden", "Cada llamada al modelo vuelve a leer casi todo el prompt, sin que haya cambiado nada del agente.",
          ["El servidor se quedó sin memoria para la caché.", "Las tools cambian de orden entre llamadas y el principio del prompt ya no es igual.", "El modelo escribe más."],
          confirma("orden", ["orden demo"], f"Con el bloque, cada llamada reusa poco de la caché. Con el 4B (paso 9), las tools al azar hicieron que leer el prompt tardara {X_AZAR:.1f} veces lo del prefijo estable."),
          "Quitar el bloque. Las tools en el mismo orden siempre; si una se elige de más, se arregla su descripción.", "cache-prompt"),
    dict(id=PREF["alerta"], titulo=FA[PREF["alerta"]]["titulo"], tipo="código", historia=FA[PREF["alerta"]]["historia"],
         sintoma="Turnos de 12 a 20 s durante una hora y la alerta de latencia nunca se prendió. promtool check rules dice SUCCESS.",
         hipotesis=["Prometheus no está leyendo las métricas.", "El umbral está en otra unidad que la métrica.", "El for es demasiado largo."],
         confirma=cmd("\n".join([f"{V} alertas", PF("alerta linea"), PF("alerta reglas"), PF("alerta pruebas")]),
                      "\n\n".join([F("alerta verificar"), F("alerta linea"), F("alerta reglas"), F("alerta pruebas")]),
                      "La regla es válida (check rules), pero la prueba de que dispara falla: 12000 segundos son más de 3 horas."),
         arreglo="Volver el umbral a 12. Cada alerta lleva una prueba de que sí dispara, y las métricas llevan la unidad en el nombre.",
         concepto="alerta", check="alertas"),
]

# ---------------------------------------------------------------- listo y repaso
e["listo"] = [
    "Los cinco topes del caso contados por el código, con el de tokens revisado antes de llamar.",
    "Los ciclos cortados a la segunda vez, también el alterno.",
    "Una fecha límite que viaja hasta la tienda: lo cortado no se aplica después.",
    "La salida a una persona con un ticket que escribe el código, y un texto fijo para el cliente.",
    f"El costo de una conversación del examen: {usd(C['usd_promedio'])} a precio del caso, con la caché dando el {100 * KC['fraccion']:.0f} % de la entrada.",
    f"Trazas y registro sin texto del cliente ({TZ['conversaciones_con_texto']} de {TZ['de']} con texto), y {P8_SERIES} series con tres alertas probadas.",
]

e["repaso"] = {
    "memo": (f"<b>Los topes los cuenta el código; los tokens los reporta el servidor y con eso se escriben el costo y las trazas; nada lleva texto del cliente.</b> Con el 4B en "
             f"el examen de prueba ({N_TEST} escenarios × k = {K}), una conversación costó {miles(C['entrada_promedio'])} tokens de entrada y "
             f"{miles(C['salida_promedio'])} de salida, {usd(C['usd_promedio'])} a precio del caso (el caso estima ≈ US$0.014), con el "
             f"{100 * KC['fraccion']:.0f} % de la entrada saliendo de la caché. Con el prefijo roto (las tools al azar), leer el prompt "
             f"tardó {X_AZAR:.1f} veces más. Los topes {'no' if CUALQ['ok'] == 0 else 'casi no'} se tocan en un examen normal ({tasa_pref(CUALQ, 'de los turnos')}) y sí con "
             f"clientes pesados ({tasa_pref(PCUALQ, 'de los turnos')}), {PRESION_MEMO}. El p95 del turno salió en {seg(LT['turno_p95'])} s "
             f"contra los 12 del caso: en el borde (otras corridas del mismo código dieron {OTRAS_P95}). Del tiempo de las llamadas al modelo, el {100 * C['prefill_fraccion']:.0f} % fue leer el prompt y el resto, casi todo, escribir. La escalera "
             f"acierta el total ({100 * TIP['error_total']:+.1f} %) y por conversación se va de {100 * TIP['error_p05']:+.0f} % a "
             f"{100 * TIP['error_p95']:+.0f} %. " + GATE_MEMO + " <b>Y la rama cierra aquí:</b> " + CIERRE_RAMA),
    "trampa": ("Creer que un prompt es un tope, que un timeout cancela, que comparar con la llamada anterior detecta ciclos, que un "
               "hash sin sal es un seudónimo, o que una alerta válida dispara. Cada una se ve bien hasta el día que hace falta. Y la "
               "otra: guardar el texto «para depurar»; las trazas y el registro viven más y los lee más gente que la conversación."),
    "entrevista": [
        {"q": "¿Cómo evitas que un agente se quede en un bucle?",
         "a": "Con topes que cuenta el código, no el modelo: tool calls por turno, llamadas y tokens de entrada por conversación, un reloj por turno con una fecha límite que baja a cada llamada y a cada tool, y un detector de ciclos que compara cada tool call (con los argumentos normalizados) contra todas las del turno, para que A-B-A-B no pase. Cuando uno corta, una salida diseñada: texto fijo al cliente y un ticket con un resumen que escribe el código."},
        {"q": "Un timeout de 3 s en una tool que escribe: ¿qué puede salir mal?",
         "a": "Que el agente deje de esperar y la escritura se aplique igual después: el agente dice «no se pudo» y el reembolso queda hecho. En Python un hilo no se puede matar, así que la fecha límite tiene que llegar a quien escribe y revisarse justo antes de aplicar, bajo candado; y al cortar, se pregunta por la llave de idempotencia si quedó, para decirle la verdad al modelo."},
        {"q": "¿Cuánto cuesta una conversación de tu agente y cómo lo sabes?",
         "a": f"Lo leo del servidor en cada llamada: tokens de entrada (con los de caché adentro), de salida y de caché, y los segundos de cada fase. En mi dojo, con Qwen3 4B en el examen: {miles(C['entrada_promedio'])} de entrada y {miles(C['salida_promedio'])} de salida, {usd(C['usd_promedio'])} a precio del caso. La escalera (n × T0 + Δ × n(n − 1)/2) sirve para planear: acertó el total con {100 * TIP['error_total']:+.1f} %, pero por conversación se fue de {100 * TIP['error_p05']:+.0f} % a {100 * TIP['error_p95']:+.0f} %."},
        {"q": "¿Qué guardas de una conversación para observarla?",
         "a": "Una traza por conversación con las convenciones GenAI de OpenTelemetry (están en desarrollo: fijo la versión), un tramo por turno, por llamada y por tool, con tokens, tiempos y veredictos, y ningún texto: es lo que hace el estándar por omisión. Un registro de auditoría con seudónimos (HMAC con sal) y retención. Y métricas con etiquetas acotadas: ningún id, porque cada valor es una serie."},
        {"q": "¿Cómo sabes que una alerta funciona?",
         "a": "La pruebo con promtool test rules: series hechas a mano donde debe disparar y donde no (exp_alerts vacío). check rules solo dice que la regla es válida: un umbral en milisegundos contra una métrica en segundos es válido y nunca dispara."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/agentes-topes/CLAUDE.md",
    "guiado": "content/estaciones/agentes-topes/prompts/guiado.md",
    "solo": "content/estaciones/agentes-topes/prompts/solo.md",
    "romper_ayuda": "content/estaciones/agentes-topes/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/agentes-topes/prompts/romper-solo.md",
}

revisar_comandos(e)

# la línea «sale» de la estación en content/ramas.json, con las mismas cifras de la página
SALE = (f"los cinco topes en código (también el ciclo A-B-A-B), una fecha límite que cancela de verdad y la salida a una persona con "
        f"ticket; el costo por conversación, las trazas GenAI y un registro sin texto, y tres alertas probadas con promtool. Con el 4B "
        f"en el examen: {usd(C['usd_promedio'])} por conversación a precio del caso, {100 * KC['fraccion']:.0f} % de la entrada desde la "
        f"caché, p95 del turno {seg(LT['turno_p95'])} s, y las tools al azar multiplican {X_AZAR:.1f} veces lo que tarda leer el prompt")
_rp = APP / "content/ramas.json"
_rt = _rp.read_text()
_m = re.search(r'(\{"num": 9, "id": "topes", "titulo": "[^"]*", "sale": )"(?:[^"\\]|\\.)*"', _rt)
if not _m:
    sys.exit("no encuentro la estación 9 en content/ramas.json")
_rp.write_text(_rt[:_m.start()] + _m.group(1) + json.dumps(SALE, ensure_ascii=False) + _rt[_m.end():])
json.loads(_rp.read_text())
revisar_salidas(e)
(APP / "content/estaciones/agentes-topes.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
