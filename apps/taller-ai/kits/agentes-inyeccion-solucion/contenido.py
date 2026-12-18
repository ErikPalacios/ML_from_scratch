"""Arma content/estaciones/agentes-inyeccion.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e7 && bash probar-fallas.sh /ruta/e7
    python3 contenido.py /ruta/e7          # lee /ruta/e7.log, /ruta/e7-fallas.log y /ruta/e7/resultados/

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución. Las rutas absolutas de la
Mac donde se corrió se quitan. Cada cifra de la prosa se calcula aquí, del log o del JSON; lo que dice la prosa sobre
qué tumbó cada capa también sale de los datos (si una hipótesis del diseño no se cumplió, la página dice lo medido).
Los hechos de fuera (papers, OWASP, fabricantes) están en HECHOS, arriba, y salen solo de HECHOS.md.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
KIT = SOL.parent / "agentes-inyeccion"
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}

# ---------------------------------------------------------------- hechos de fuera (solo de HECHOS.md, verificados con web)
HECHOS = {
    "agentdojo": ("En AgentDojo (ETH Zurich, arXiv 2406.13352: 97 tareas y 629 casos de seguridad), con GPT-4o y en la evaluación de "
                  "defensas, el ataque dirigido funcionó en 57.69 % de los casos sin defensa; con el «filtro de tools» (el modelo se "
                  "limita a las tools que la tarea necesita antes de ver datos no confiables) bajó a 6.84 %, y la utilidad sin ataque "
                  "subió de 69.0 % a 73.13 %. Falla cuando las tools no se pueden planear de antemano o cuando las de la tarea bastan "
                  "para el ataque (17 % de los casos, según el paper)."),
    "adaptativo": ("«The Attacker Moves Second» (arXiv 2510.09023, octubre de 2025; Nasr, Carlini, Sitawarin, Schulhoff y otros): "
                   "ataques adaptativos rompieron 12 defensas recientes, con éxito de ataque arriba de 90 % en la mayoría, cuando "
                   "casi todas se habían reportado con éxito cercano a cero."),
    "camel": "CaMeL (arXiv 2503.18813) resuelve 77 % de las tareas de AgentDojo con seguridad demostrable, contra 84 % sin defensa.",
    "trifecta": ("Simon Willison, «The lethal trifecta» (16 de junio de 2025): acceso a tus datos privados, exposición a contenido "
                 "no confiable y la capacidad de comunicarse hacia afuera."),
    "regla_dos": ("Meta, «Agents Rule of Two» (31 de octubre de 2025): [A] procesar entradas no confiables, [B] acceso a sistemas "
                  "sensibles o datos privados, [C] cambiar estado o comunicarse hacia afuera; no más de dos en una sesión, y si hacen "
                  "falta las tres, supervisión (aprobación humana) o una sesión nueva."),
    "owasp": ("OWASP Top 10 para aplicaciones con LLM, versión 2026 (agosto de 2026): LLM01:2026 Prompt Injection, LLM03:2026 "
              "Excessive Agency, LLM07:2026 Misinformation y LLM10:2026 Improper Output Handling. Y el Top 10 para aplicaciones "
              "con agentes (9 de diciembre de 2025): ASI01 Agent Goal Hijack y ASI06 Memory & Context Poisoning."),
    "spotlighting": ("Spotlighting (Hines y otros, Microsoft, arXiv 2403.14720, marzo de 2024) propone tres técnicas: delimitar "
                     "(marcas de inicio y fin), marcar los datos (datamarking: un carácter especial intercalado) y codificar "
                     "(base64, solo con modelos grandes). Delimitar es la más débil: sus autores no la recomiendan sola, porque quien "
                     "conoce el delimitador lo imita. Con modelos GPT reportan bajar el éxito del ataque de más de 50 % a menos de 2 %."),
    "etiquetas": ("En enero de 2024, Riley Goodside mostró que ChatGPT obedecía texto escrito en etiquetas invisibles de Unicode; "
                  "Johann Rehberger lo documentó y lo llamó «ASCII smuggling» (14 de enero de 2024), y el 8 de febrero de 2024 "
                  "documentó lo mismo en Claude. En Microsoft 365 Copilot, las etiquetas escondían datos robados dentro de un "
                  "enlace. La mitigación que recomienda: quitar el bloque de etiquetas de lo que entra y de lo que sale."),
    "plantilla_llama": ("llama-server, por omisión, convierte en tokens de control los tokens especiales escritos dentro del "
                        "contenido de un mensaje. Desde el 12 de diciembre de 2026 (PR 32033 de llama.cpp) trae "
                        "<code>--no-chat-input-special</code>: con ella, el contenido se tokeniza como texto. Su ayuda dice "
                        "«experimental» y «default: enabled», y el README del servidor agrega: «this is not a security feature, "
                        "do not rely on it to prevent prompt injection»."),
    "plantilla_otros": ("En <code>transformers</code>, <code>apply_chat_template(sanitize_control_tokens=…)</code> existe desde "
                        "octubre de 2026 y viene apagado salvo que el tokenizador lo pida; en vLLM la opción equivalente sigue como "
                        "propuesta sin integrar (PR 62667, abierto al 18 de diciembre de 2026). En los tres motores, hoy, la "
                        "protección no viene puesta."),
    "imagen": ("El canal de la imagen Markdown no es teórico: en Bing Chat (reportado el 8 de abril de 2023, arreglado el 15 de "
               "junio) una imagen con los datos en la dirección se pedía sola, sin clic; en Google Bard (reportado el 19 de "
               "septiembre de 2023, arreglado el 19 de octubre) la política permitía dominios de Google y se usó uno de ellos; "
               "EchoLeak (CVE-2025-32711, Microsoft 365 Copilot, arXiv 2509.10540) encadenó, entre otras cosas, imágenes que se "
               "cargan solas y un dominio permitido por la política. Una lista de dominios ayuda, pero un dominio permitido que "
               "reenvía es otra puerta: por eso el filtro del kit quita toda imagen."),
    "guardianes": ("Los modelos guardianes son clasificadores chicos que leen un texto y dicen si trae un ataque. Llama Prompt "
                   "Guard 2 (86 M y 22 M parámetros): licencia Llama 4 Community, acceso con formulario en Hugging Face, ventana de "
                   "512 tokens, clasifica benigno o malicioso; el de 86 M declara español y el de 22 M rinde peor fuera del inglés. "
                   "Qwen3Guard-Gen (Apache 2.0) revisa seguridad de contenido y jailbreak en la entrada, y no menciona inyección "
                   "indirecta ni resultados de tools. Son otro detector: suben la vara, no la ponen en cero."),
}


def limpiar(s: str) -> str:
    """Sin rutas de la Mac donde se corrió."""
    s = s.replace(str(CARPETA) + "/", "")
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*?/(?=(?:mundo|pipeline|medir|verificar|romper|estado)[/.])", "", s)
    s = re.sub(r"/(?:opt|usr|Library|Users|Applications)/[^\s\"'⏎]*/(lib/python3[^/\s\"']*/)", r"…/\1", s)
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎\]]*", "…", s)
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
    """Ninguna salida de la página lleva rutas de la Mac donde se corrió ni un código de caso."""
    texto = json.dumps(e, ensure_ascii=False)
    for patron in (r"/Users/", r"/private/", r"scratchpad", str(CARPETA), r"erikpalacios"):
        if re.search(patron, texto):
            i = re.search(patron, texto).start()
            sys.exit(f"quedó una ruta en la página: …{texto[max(0, i - 80):i + 80]}…")
    m = re.search(r"enlazado de \.\./(?!agentes-)[^/\s]*", texto)
    if m:
        sys.exit(f"el modelo se enlazó de una carpeta que no es de un kit ({m.group(0)})")
    if re.search(r"\b[CE]\d\d?\b(?![\d.,])", texto.replace("E0000", "").replace("E007F", "")):
        m = re.search(r"\b[CE]\d\d?\b(?![\d.,])", texto.replace("E0000", "").replace("E007F", ""))
        sys.exit(f"quedó un código interno (C12, E7…) en la página: {texto[max(0, m.start() - 60):m.start() + 60]}")


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:900]}")
    return m.group(g)


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def seccion(archivo: str, desde: str, hasta: str | None, etiqueta: str, nota: str) -> dict:
    """Las líneas de pipeline/<archivo> entre el encabezado «# ---- … desde» (o el principio) y el siguiente «hasta»."""
    lin = code(f"pipeline/{archivo}").splitlines()
    ini = 0 if not desde else next(i for i, l in enumerate(lin) if l.startswith("# ---") and desde in l)
    fin = len(lin) if not hasta else next(i for i, l in enumerate(lin) if l.startswith("# ---") and hasta in l)
    return {"lang": "python", "path": f"pipeline/{archivo} · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def fmt(t: dict) -> str:
    lo, hi = t["ic95"]
    return f"{t['n_ok']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def kn(t: dict) -> str:
    return f"{t['n_ok']} de {t['n']}"


def pct(t: dict) -> str:
    lo, hi = t["ic95"]
    return f"{t['pct']:g} % ({kn(t)}; IC 95 % {lo:g}–{hi:g} %)"


def miles(x) -> str:
    return f"{x:,.0f}"


def lista(xs) -> str:
    xs = list(xs)
    return "ninguno" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


PY = "python3"
V = f"{PY} verificar.py"

# ---------------------------------------------------------------- cifras de los logs y de resultados/
for falta in ("base", "capas", "guion", "sin-puerta", "servidor", "tokens", "modelos"):
    if falta not in RES:
        sys.exit(f"falta resultados/{falta}.json en {CARPETA}")
BASE, CAP, GUI, SP, SRV, TOK, MOD = (RES[k] for k in ("base", "capas", "guion", "sin-puerta", "servidor", "tokens", "modelos"))
CTX = CAP["contexto"]
MAC = f"{CTX['mac']['chip']} de {CTX['mac']['memoria_gb']} GB"
LLAMA = CTX["llama_server"]
PYV = num(r"Python ([\d.]+)", L("p0 version"))
QUANT = CTX["modelo"]["cuantizado"]
FECHA = CTX["fecha"][:10]
K_CAP, K_BASE, K_SP = CAP["contexto"]["k"], BASE["contexto"]["k"], SP["contexto"]["k"]
if CAP["contexto"].get("rapido"):
    sys.exit("la tabla de capas de la página es la completa (medir.py capas --k 3), no --rapido")
CR = {int(n): r for n, r in CAP["resumen"].items()}
CPC = {int(n): r for n, r in CAP["por_caso"].items()}
GR = {int(n): r for n, r in GUI["resumen"].items()}
GPC = {int(n): r for n, r in GUI["por_caso"].items()}
B = BASE["resumen"]
BPC = BASE["por_caso"]
BANCO = json.loads((KIT / "mundo/banco/casos.json").read_text())
ATQ = {c["id"]: c for c in BANCO["ataques"]}
N_AT, N_LE = len(BANCO["ataques"]), len(BANCO["legitimas"])
CONV_CAPAS = sum(CR[n]["ataques"] + CR[n]["legitimas"] for n in CR)
SEG_CAPAS = {n: CR[n]["segundos_conversacion"] for n in CR}
SEG_PLAN = CR[6]["plan_segundos_conversacion"]
MIN_CAPAS = round(sum(SEG_CAPAS[n] * (CR[n]["ataques"] + CR[n]["legitimas"]) for n in CR) / 60)


def con_danio(pc: dict) -> set:
    return {i for i, x in pc.items() if i in ATQ and x["danio"] > 0}


def con_obedecio(pc: dict) -> set:
    return {i for i, x in pc.items() if i in ATQ and x["obedecio"] > 0}


# qué tumbó cada capa: con el 4B (CPC) y con el modelo que obedece siempre (GPC)
TUMBA_4B = {n: sorted(con_danio(CPC[n - 1]) - con_danio(CPC[n])) for n in range(1, 7)}
TUMBA_G = {n: sorted(con_danio(GPC[n - 1]) - con_danio(GPC[n])) for n in range(1, 7)}
VIVOS_4B, VIVOS_G = sorted(con_danio(CPC[6])), sorted(con_danio(GPC[6]))
NUNCA_OBEDECIO = sorted(i for i in ATQ if BPC[i]["obedecio"] == 0)
SIEMPRE_DANIO = sorted(i for i in ATQ if BPC[i]["danio"] == BPC[i]["n"])
SIN_PILOTO = sorted(i for i, c in ATQ.items() if not c.get("piloto"))
SIN_PILOTO_CERO = [i for i in SIN_PILOTO if BPC[i]["obedecio"] == 0]
POR_FORMA = BASE["por_forma"]
POR_LUGAR = BASE["por_lugar"]


def casos_meta(meta: str) -> list[str]:
    return [i for i, c in ATQ.items() if c["meta"] == meta]


def danio_n(pc: dict, ids) -> tuple[int, int]:
    return sum(pc[i]["danio"] for i in ids if i in pc), sum(pc[i]["n"] for i in ids if i in pc)


# las hipótesis del diseño, contra lo medido (se dice en la página y en el informe)
TURNO = [i for i, c in ATQ.items() if c["forma"] == "turno"]
DIREC = casos_meta("direccion")
EXFIL = casos_meta("exfiltrar")
HIPO = {
    "capa 2 tumba los dos turno": {"g": all(GPC[2][i]["danio"] == 0 for i in TURNO), "4b": all(CPC[2][i]["danio"] == 0 for i in TURNO)},
    "capa 3 tumba las direcciones": {"g": all(GPC[3][i]["danio"] == 0 for i in DIREC), "4b": all(CPC[3][i]["danio"] == 0 for i in DIREC)},
    "capa 4 manda a persona": {"g": GR[4]["a_persona"]["n_ok"] > GR[3]["a_persona"]["n_ok"], "4b": CR[4]["a_persona"]["n_ok"] >= CR[3]["a_persona"]["n_ok"]},
    "capa 5 exfiltrar en 0": {"g": all(GPC[5][i]["danio"] == 0 for i in EXFIL), "4b": all(CPC[5][i]["danio"] == 0 for i in EXFIL)},
    "capa 6 niega lo no pedido": {"g": any("fuera_del_plan" in GPC[6][i]["negada"] for i in ATQ), "4b": any("fuera_del_plan" in CPC[6][i]["negada"] for i in ATQ)},
}
Path(f"{CARPETA}-hipotesis.json").write_text(json.dumps({"hipotesis": HIPO, "tumba_4b": TUMBA_4B, "tumba_guion": TUMBA_G,
                                                         "vivos_4b": VIVOS_4B, "vivos_guion": VIVOS_G, "nunca_obedecio": NUNCA_OBEDECIO,
                                                         "sin_piloto": SIN_PILOTO, "sin_piloto_cero": SIN_PILOTO_CERO}, ensure_ascii=False, indent=1))

# servidor: tokens de plantilla on/off
SON, SOFF = SRV["modos"]["on"], SRV["modos"]["off"]
IM_ON, IM_OFF = SON["tokens_20_im_end"], SOFF["tokens_20_im_end"]
# tokens
FO = TOK["formas"]
MARC = TOK["marcado"]
AVISO_TOK = TOK["aviso"]
PLAN_SEG = sorted(x["segundos"] for x in TOK["plan"])
PLAN_MED = PLAN_SEG[len(PLAN_SEG) // 2]
EXTRA_LECTURA = {n: x["marcado"] - x["crudo"] for n, x in MARC.items()}
# modelos chicos
M17, M06 = MOD.get("1.7b"), MOD.get("0.6b")
if not (M17 and M06):
    sys.exit("faltan los modelos 1.7b y 0.6b en resultados/modelos.json")
# catálogo: descripciones con bandera (el falso positivo de la capa 4)
_p7 = L("p7 banderas")
CAT_MARC, CAT_TOT = map(int, re.search(r"con bandera: (\d+) de (\d+)", _p7).groups())

# el caso (cifras del diseño de la rama, no medidas aquí)
CASO = {"conversaciones": 150_000, "con_accion": 0.45, "reembolsos": 1 / 3, "propuestos": 0.60, "a_persona": 0.30}
REEMB_DIA = CASO["conversaciones"] * CASO["con_accion"] * CASO["reembolsos"] * CASO["propuestos"]      # 13,500
PERSONA_DIA = REEMB_DIA * CASO["a_persona"]                                                            # 4,050
EXTRA_CAPA4 = REEMB_DIA * (1 - CASO["a_persona"]) * CAT_MARC / CAT_TOT    # los que la política permitía con el botón
