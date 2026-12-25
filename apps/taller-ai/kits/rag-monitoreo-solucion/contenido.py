"""Arma content/estaciones/rag-monitoreo.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/r12 && bash probar-fallas.sh /ruta/r12     # deja /ruta/r12.log y /ruta/r12-fallas.log
    python3 contenido.py /ruta/r12                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, y el código de cada
paso sale de los archivos de esta solución. Las cifras del texto también salen de los logs.
"""
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
LOG = Path(f"{CARPETA}.log").read_text()
LOGF = Path(f"{CARPETA}-fallas.log").read_text()
PROBAR = (SOL / "probar.sh").read_text()
RUIDO = r"telemetry|Failed to persist|^\s*$"


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    texto = re.sub(r"\x1b\[[0-9;]*m", "", m.group(1).replace("\r", ""))
    lineas = [l for l in texto.rstrip("\n").splitlines() if not re.search(RUIDO, l)]
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def code(rel: str) -> str:
    return (SOL / rel).read_text().rstrip("\n")


def cuenta(nombre: str) -> str:
    """El python -c que probar.sh corrió para esa cuenta, tal cual."""
    return re.search(rf'paso "{nombre}" (python -c ".*?\)")\n', PROBAR, re.S).group(1)


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def py(rel: str, nota: str = "") -> dict:
    return {"lang": "python", "path": rel, "code": code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.M)
    if not m:
        sys.exit(f"no encontré «{patron}» en:\n{texto[:400]}")
    return m.group(grupo)


# ---------------------------------------------------------------- las cifras, de los logs
_tra = L("p1 trafico")
VACIAS = num(r"vacías \d+ \((\d+)%\)", _tra) + " %"
VACIAS_N, PREGUNTAS_N = num(r"vacías (\d+)", _tra), num(r"^(\d+) preguntas", _tra)
P50, P95 = num(r"p50 (\d+) ms", _tra), num(r"p95 (\d+) ms", _tra)
REVOCA = num(r"revocación: se notó en ([\d.]+) s", L("p3 ronda"))
_fid = L("p4 medir")
FIELES, JUZGADAS = num(r"(\d+) de \d+ respuestas fieles", _fid), num(r"\d+ de (\d+) respuestas fieles", _fid)
FIEL_PCT = num(r"pasajes: (\d+)%", _fid) + " %"
BAJA, ALTA = num(r"entre (\d+)% y", _fid) + " %", num(r"entre \d+% y (\d+)%", _fid) + " %"
NO_SE = num(r"(\d+) «no sé»", _fid)
FID_MIN = f"{int(num(r'· (\d+) s$', _fid)) / 60:.0f}"
assert "✓ el juez acertó 100%" in _fid, _fid
assert "infieles: G-005" in _fid and "[2]" in L("p4 ver"), "cambió la infiel: revisa la nota del paso 4"
CHICO = num(r"acertó (\d+)% de los casos", L("p4 chico")) + " %"
_sim = L("p7 simulacro")
AVISO = num(r"el aviso llegó a los (\d+) s", _sim)
QUEDAN = num(r"quedaban (\d+) s", _sim)


def tardo(falla_: str, alerta: str) -> str:
    """Los segundos entre romper y la llegada de esa alerta al buzón, medidos por probar-fallas.sh."""
    return num(rf"{alerta}(?:\{{[^}}]*\}})? a los (\d+) s", F(f"{falla_} alerta"))


N = {"VACIAS": VACIAS, "REVOCA": REVOCA, "FIEL": f"{FIELES} de {JUZGADAS}", "BAJA": BAJA, "ALTA": ALTA, "AVISO": AVISO}


def llenar(t: str) -> str:
    for k, v in N.items():
        t = t.replace(f"§{k}§", v)
    assert "§" not in t, t
    return t


sys.path.insert(0, str(SOL))
from conceptos import C  # noqa: E402

for c in C:
    for k in ("def", "analogia", "importa", "trampa"):
        c[k] = llenar(c[k])

V = "python verificar.py"
e = {
    "id": "monitoreo", "patron": "llm", "rama": "rag", "etapa": "monitoreo", "num": 12,
    "titulo": "Monitoreo y probe de permisos", "nav": "Monitoreo y sonda",
    "pregunta": "¿Cómo te enteras de que el asistente anda mal cuando contesta siempre, rápido y sin un solo error: que lleva horas sin leer documentos nuevos, que ya no encuentra nada, que inventa o que le está enseñando a alguien un documento que ya no puede ver?",
    "version": "2026-12-25",
}

e["mapa"] = {
    "resumen": "El asistente ya está en operación. En un servicio normal, cuando algo se rompe hay errores; un RAG se rompe <b>en silencio</b>: contesta, rápido y con código 200, algo viejo, vacío, inventado o que esa persona no debía leer. Esta estación le pone ojos a esas cuatro cosas. La API cuenta <b>en qué terminó cada pregunta</b>. Un <b>medidor</b> publica cuánto llevan esperando los documentos y los permisos que no se han aplicado. Una <b>sonda</b> (<i>probe</i>) pregunta cada 15 segundos como una persona sin permiso y como una que sí lo tiene, y se quita un permiso de prueba para medir cuánto tarda en notarse. Un <b>juez</b> (otro modelo) revisa cada cierto tiempo si las respuestas salen de sus fuentes, y antes pasa un examen él mismo. <b>Ocho alertas</b> deciden qué despierta a alguien y qué espera a mañana, con pruebas que demuestran que suenan. Al final hay un <b>simulacro</b>: se para el proceso de los permisos y se mide si el aviso llega antes de los 5 minutos prometidos.",
    "entra": [
        "el asistente completo de las estaciones 1 a 11, arriba: la API con citas, el LLM, el índice detrás de su alias, el carril de permisos y la ingesta",
        "las bitácoras de las cuatro fuentes (wiki, Jira, Drive y políticas), donde cada cambio trae la hora en que ocurrió",
        "cinco documentos <b>canario</b> y dos personas de mentira: <code>sonda.con</code>, que puede verlos, y <code>sonda.sin</code>, que no",
        "lo que se prometió en C11: un documento nuevo, en 15 minutos; un permiso quitado, en 5",
    ],
    "sale": [
        "<code>pipeline/contar.py</code>: cada pregunta termina contada, con su motivo, en <code>/metrics</code>",
        "<code>pipeline/medidor.py</code>: el atraso de la ingesta y de los permisos, en segundos",
        "<code>pipeline/sonda.py</code>: quién recibe qué, y cuánto tarda en notarse un permiso quitado",
        "<code>pipeline/fidelidad.py</code>: qué parte de las respuestas sale de sus fuentes, con un juez que se examina en cada medición",
        "<code>observabilidad/reglas.yml</code> y <code>pruebas.yml</code>: ocho alertas probadas, tres que despiertan y cinco que esperan; y un simulacro con sus segundos",
    ],
    "escala": [
        {"que": "Preguntas", "ref": "25,000 al día", "taller": f"{PREGUNTAS_N} en {num(r'preguntas en (\d+) s', _tra)} s, las veces que quieras"},
        {"que": "Un documento nuevo", "ref": "en el índice en ≤ 15 min; la ingesta pasa cada 5 min", "taller": "en el índice en segundos; la ingesta pasa cada 5 s"},
        {"que": "Un permiso quitado", "ref": "deja de verse en ≤ 5 min", "taller": f"se nota en {REVOCA} s; con el carril parado, la alerta llega a los {AVISO} s"},
        {"que": "La sonda", "ref": "≈ 10 fuentes (supuesto), una ronda por minuto", "taller": "4 fuentes, una ronda cada 15 s"},
        {"que": "La fidelidad", "ref": "cada 4 horas, con 50 preguntas o más", "taller": f"16 preguntas cuando tú la corres (≈ {FID_MIN} min: el juez también vive en tu Mac)"},
        {"que": "Quién recibe el aviso", "ref": "Alertmanager, y el teléfono de quien está de turno", "taller": "<code>mundo/buzon.py</code>: una lista en tu terminal"},
    ],
}

e["precalculos"] = {
    "intro": "Cinco cuentas de servilleta antes de escribir reglas: si el aviso alcanza a llegar, cuántas series vas a guardar, cuánto cuesta preguntar todo el día, qué tanto se puede creer una medida de 16 casos y dónde va el umbral de las vacías.",
    "cuentas": [
        {"id": "plazo", "pregunta": "Se para el carril de permisos. ¿El aviso llega antes de los 5 minutos?",
         "formula": "peor caso = umbral de atraso + lo que dura el «for» + una lectura + una evaluación (+ lo que Alertmanager espera para juntar avisos)",
         "ref": {"cuenta": "120 + 60 + 15 + 15 + 30 (Prometheus lee y evalúa cada 15 s, supuesto; los 30 son lo que Alertmanager espera si no lo cambias)", "valor": "240 s: quedan 60 para que alguien actúe. Con el umbral en 300 s, el plazo mismo, avisaría a los 420: ya no cumpliste"},
         "taller": {"cuenta": "120 + 30 + 5 + 5", "valor": "160 s: quedan 140 del plazo de 300"},
         "decide": "El umbral va <b>bastante antes</b> del plazo. Una alerta puesta justo en lo prometido no sirve para cumplir, solo para enterarte de que fallaste.",
         "conceptos": ["atraso", "regla"],
         "comprueba": cmd(cuenta("pc plazo"), L("pc plazo"))},
        {"id": "series", "pregunta": "¿Cuántas series guarda Prometheus si agregas el correo de la persona?",
         "formula": "series = producto de los valores que puede tomar cada etiqueta",
         "ref": {"cuenta": "3,000 personas (supuesto) × 11 finales", "valor": "33,000 series, y un registro de quién preguntó qué tipo de cosa"},
         "taller": {"cuenta": "2 (personas y sonda) × 11 finales", "valor": "22 series"},
         "decide": "La etiqueta es <code>quien</code>, con dos valores. Separar a la sonda sí importa: sus preguntas casi siempre terminan en vacía, y sin separarlas ensuciarían la cuenta de las personas.",
         "conceptos": ["cardinalidad"],
         "comprueba": cmd(cuenta("pc series"), L("pc series"))},
        {"id": "ronda", "pregunta": "¿Cuánto cuesta tener una sonda preguntando todo el día?",
         "formula": "preguntas al día = canarios × cuentas × rondas al día",
         "ref": {"cuenta": "10 fuentes × 2 cuentas × 1,440 minutos (una ronda por minuto, supuesto)", "valor": "28,800 al día, más que las 25,000 de las personas. Con LLM (1.5 s de GPU cada una, supuesto) serían 12 horas de GPU"},
         "taller": {"cuenta": "al menos 11 preguntas por ronda, 240 rondas por hora", "valor": "≈ 2,640 por hora"},
         "decide": "La sonda entra por <code>/v1/recuperar</code>, que hace todo menos llamar al LLM. Lo que se vigila es <b>qué pasajes recibe</b> una persona: si un documento prohibido llega hasta ahí, ya hay fuga, escriba lo que escriba el modelo.",
         "conceptos": ["sonda", "controles"],
         "comprueba": cmd(cuenta("pc sonda"), L("pc sonda"))},
        {"id": "muestra", "pregunta": "14 de 16 respuestas fieles, ¿es bueno o es malo?",
         "formula": "el intervalo de Wilson: el rango en el que cabe el valor real, según cuántos casos mediste",
         "ref": {"cuenta": "44 de 50 en una vuelta; 264 de 300 con más preguntas", "valor": "de 76 % a 94 %, y de 84 % a 91 %"},
         "taller": {"cuenta": "14 de 16 = 88 %", "valor": "de 64 % a 97 %: no se sabe"},
         "decide": "Con 16 casos solo se puede avisar de un desastre, no de un mal día. Por eso la alerta mira el extremo <b>alto</b> del intervalo. Para ver cambios chicos hacen falta más preguntas <b>distintas</b>: repetir las mismas no agrega información.",
         "conceptos": ["intervalo", "fidelidad"],
         "comprueba": cmd(cuenta("pc fidelidad"), L("pc fidelidad"))},
        {"id": "umbral-vacias", "pregunta": "¿A partir de cuántas vacías hay que avisar?",
         "formula": "umbral ≈ lo normal + 3 × ruido, con ruido = √(p × (1 − p) ÷ preguntas en la ventana)",
         "ref": {"cuenta": "1,250 preguntas en media hora (25,000 en 10 horas hábiles, supuesto); ruido = 1.3 puntos", "valor": "con la misma base de 35 %, bastaría 39 %"},
         "taller": {"cuenta": "35 % en 60 preguntas; ruido = 6.2 puntos", "valor": "53 %, redondeado a 55 %"},
         "decide": "El umbral sale de <b>tu</b> día normal y de <b>tu</b> tráfico: con más preguntas, el azar mueve menos el número y puedes avisar antes. Y con menos de 30 preguntas en la ventana no se avisa: tres vacías de cuatro no dicen nada.",
         "conceptos": ["linea-base", "retrieval-vacio"],
         "comprueba": cmd(cuenta("pc vacias"), L("pc vacias"))},
    ],
}

e["conceptos"] = C

e["mundo"] = {
    "resumen": "Es la mañana del <b>25 de noviembre, a las 9:00</b>, en el marketplace ficticio del caso. El asistente está en operación con todo lo que dejaron las estaciones anteriores: <b>157 chunks de 110 documentos</b> (5 son canarios), <b>16 personas</b> (2 son de la sonda), un índice detrás del alias <code>c11</code>, el carril de permisos y una ingesta que revisa las fuentes cada 5 segundos. Contesta bien. Lo que no hay es forma de saber cuándo deja de hacerlo. Tú escribes los seis archivos que lo vigilan.",
    "trae": [
        {"que": "mundo/procesos.py", "detalle": "Arranca, para y revisa los procesos. El <b>asistente</b>: LLM (9931), API (9932), carril e ingesta. La <b>vigilancia</b>, que vas prendiendo: tu sonda, tu medidor (9934), Prometheus (9935) y el buzón (9936). Y el juez (9933), solo para medir la fidelidad."},
        {"que": "mundo/cambios.py y mundo/avisos.py", "detalle": "Lo que pasa en las fuentes: páginas nuevas o editadas, y permisos que se quitan o se dan. La ingesta (<code>mundo/ingesta.py</code>) los recoge y hace un índice nuevo, como en la estación 11."},
        {"que": "mundo/trafico.py", "detalle": "60 preguntas de un día cualquiera, escritas como escribe la gente («el cupón no jala»), cada una con la llave de su persona."},
        {"que": "mundo/buzon.py y mundo/promtool.py", "detalle": "El buzón recibe las alertas de Prometheus por la misma API que Alertmanager y las enseña en orden. El otro es un atajo para revisar, probar y cargar tus reglas."},
        {"que": "mundo/simulacro.py", "detalle": "Para el carril, le quita un permiso a una persona y cronometra hasta que la alerta llega al buzón."},
        {"que": "Los modelos", "detalle": "<code>mundo/modelos.py</code> baja cuatro, cada uno con su revisión y su sha256 (≈ 3.9 GB). Si ya hiciste la estación 11, <code>DOJO_MODELOS=/ruta/a/rag-indice-nuevo/modelo</code> los toma de ahí y no baja nada."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks de la estación y las 7 fallas. Casi todas contestan 200 y ninguna deja un error en un log."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/contar.py", "hace": "Paso 1: en qué terminó cada pregunta, y por qué, como contador en /metrics de la API."},
        {"archivo": "pipeline/medidor.py", "hace": "Paso 2: el atraso de cada fuente y de los permisos, y lo que dejaron la sonda y la fidelidad."},
        {"archivo": "pipeline/sonda.py", "hace": "Paso 3: pregunta con dos cuentas, busca fugas y mide cuánto tarda en notarse un permiso quitado."},
        {"archivo": "pipeline/fidelidad.py", "hace": "Paso 4: qué parte de las respuestas sale de sus pasajes, con un juez que primero pasa sus casos de control."},
        {"archivo": "observabilidad/reglas.yml", "hace": "Paso 5: las ocho alertas, con su nivel y con qué hacer primero."},
        {"archivo": "observabilidad/pruebas.yml", "hace": "Paso 5: las historias que demuestran que cada alerta suena cuando debe y se calla cuando no."},
    ],
    "requisitos": [
        "Python 3.12 o más nuevo (se probó con 3.14.3) y ≈ 4.5 GB libres",
        "llama.cpp 1.1.0 o más nuevo y Prometheus 3 (<code>brew install llama.cpp prometheus</code>; se probó con 1.2.0 y 3.17.0). El paquete de Prometheus trae <code>promtool</code>",
        "16 GB de memoria alcanzan si el juez se arranca solo para medir la fidelidad. Con la memoria llena, tu Mac usa el disco y el juez se vuelve varias veces más lento",
        "Internet para el <code>brew install</code>, el <code>pip install</code> y los modelos, una vez; después, nada. Esta estación no usa Docker",
        "Las estaciones 8, 9 y 11 ayudan, pero no hacen falta: el kit trae lo que dejaron",
    ],
    "sustituciones": [
        {"nube": "Alertmanager: agrupa, silencia y manda cada aviso a un teléfono o a un canal", "local": "<code>mundo/buzon.py</code>, que recibe lo mismo y lo escribe en una lista", "diferencia": "Prometheus no nota la diferencia: habla con los dos por la misma API. Lo que aquí no practicas son las rutas, los silencios y el turno; eso está en la <a href=\"/c01/monitoreo/\">estación 12 de C01</a> y en la <a href=\"/ia-privada/observabilidad/\">estación 7 de IA Privada</a>."},
        {"nube": "La ingesta corre cada 5 minutos en un orquestador (el programa que lanza los trabajos a su hora), y tarda", "local": "un proceso que pasa cada 5 segundos", "diferencia": "El atraso normal aquí es de casi 0. En C11 es de unos minutos, así que la alerta de 15 minutos tiene menos holgura."},
        {"nube": "Las fuentes son sistemas reales con su API y sus llaves", "local": "un archivo de bitácora por fuente y una llave con fecha de vencimiento", "diferencia": "La trampa es la misma. La búsqueda de Jira Cloud, por ejemplo, contesta 200 y una lista vacía a una llave que no es válida, y Atlassian lo <a href=\"https://jira.atlassian.com/browse/JRACLOUD-97088\">cerró como «no es un error»</a>."},
        {"nube": "La sonda corre fuera de los servidores del asistente, con cuentas creadas por el equipo de identidad", "local": "un proceso más en tu Mac, con dos cuentas del directorio de mentira", "diferencia": "Desde fuera también se vigila la red y el inicio de sesión. Aquí, si se cae la Mac, se cae también quien la vigila: por eso en producción alguien más revisa que el monitoreo siga vivo (lo ves en la <a href=\"/c01/monitoreo/\">estación 12 de C01</a>)."},
    ],
    "arranque": "brew install llama.cpp prometheus\nunzip rag-monitoreo.zip && cd rag-monitoreo\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/modelos.py\npython mundo/crear.py\npython mundo/procesos.py arrancar",
    "python": "python",
}

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo", objetivo="El asistente completo, arriba y contestando: LLM, API, carril de permisos e ingesta.",
    conceptos=["falla-callada", "canario"],
    explica="<code>mundo/crear.py</code> deja la mañana del 25 de noviembre: el corpus con sus cinco canarios, las cuentas de la sonda en el directorio y el índice vigente. <code>procesos.py arrancar</code> levanta los cuatro procesos del asistente. Los de la vigilancia todavía no: cada uno necesita algo que vas a escribir. Fíjate en lo que dice el check de los canarios: <code>sonda.con</code> ve los cuatro y <code>sonda.sin</code>, ninguno. Así tiene que seguir, y a partir del paso 3 lo vas a comprobar cada 15 segundos.",
    codigo=[],
    comandos=[
        cmd("brew install llama.cpp prometheus\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\nllama-server --version\nprometheus --version", L("p0 venv"), "Desde aquí, cada terminal nueva necesita <code>source .venv/bin/activate</code>. No hace falta <code>brew services start</code>: Prometheus lo arranca <code>procesos.py</code>, con la configuración del kit."),
        cmd("python mundo/modelos.py", L("p0 modelos", sin=r"(copiado|enlazado) de"), "Una sola vez, con internet. Si un sha256 no coincide, el archivo no se guarda."),
        cmd("python mundo/crear.py", L("p0 crear")),
        cmd("python mundo/procesos.py arrancar", L("p0 arrancar")),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} contar", L("p0 esqueleto"), "Es lo esperado: tus archivos todavía son el esqueleto."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: los modelos, las versiones, el índice sano, los canarios donde deben y los cuatro procesos arriba.",
    ojo="Si <code>procesos.py</code> dice que un puerto está ocupado, algo tuyo ya lo usa (del 9931 al 9936). Para lo de este kit con <code>python mundo/procesos.py parar</code>; si era de otra estación del dojo, párala desde su carpeta."))

G.append(dict(n=1, id="contar", titulo="Ponerle nombre a cada final", objetivo="<code>contar.py</code>: cada pregunta suma 1 en un contador que dice cómo terminó y, si terminó vacía, en qué paso se quedó.",
    conceptos=["falla-callada", "metrica", "retrieval-vacio", "cardinalidad"],
    explica="La API ya sabe cómo terminó cada pregunta; nadie lo anota. <code>clasificar</code> toma los hechos (cuántos chunks trajo la búsqueda, cuántos puede ver la persona, cuántos pasaron las guardas, qué puntaje sacó el mejor) y devuelve dos palabras: el <b>resultado</b> y el <b>motivo</b>. El orden importa: se queda con el <b>primer</b> paso que dejó la lista en cero. <code>quien</code> convierte el correo en «personas» o «sonda», y ahí se pierde el correo a propósito. Lo último parece un detalle y no lo es: al importar el módulo, las 22 combinaciones se crean <b>en 0</b>. Prometheus mide aumentos; si una serie aparece por primera vez ya en 1, no vio el salto de 0 a 1 y ese primer caso se pierde.",
    codigo=[py("pipeline/contar.py")],
    comandos=[
        cmd("python mundo/procesos.py arrancar azul", L("p1 arrancar"), "<code>azul</code> es la API de las personas; el nombre viene de la estación 11. Lee tu módulo al arrancar, así que hay que reiniciarla."),
        cmd("python mundo/trafico.py", L("p1 trafico"), f"Apúntalo: en un día normal, {VACIAS} de las preguntas queda vacía. Es tu línea base, y el paso 5 la va a usar."),
        cmd("curl -s 127.0.0.1:9932/metrics | grep rag_preguntas_total | grep -v ' 0.0'", L("p1 metricas"), "Las vacías son todas por el umbral: había pasajes y ninguno llegó al puntaje mínimo."),
        cmd("python pipeline/preguntar.py --persona elena.cruz@marketplace.test \\\n  \"el cupón de bienvenida no jala\"", L("p1 una"), "Una de ellas. No hay error, no hubo LLM y tardó milisegundos (la búsqueda ya estaba en la cache). Para un monitoreo de servidor, es la mejor respuesta del día."),
        cmd(f"{V} contar", L("p1 verificar")),
    ],
    verifica="<code>verificar.py contar</code> en verde: diez finales bien clasificados, las 22 series en 0 desde el principio, ningún correo en <code>/metrics</code>, y cinco preguntas reales que sí traen pasajes.",
    ojo="Una vacía no siempre es una falla: a veces de verdad no hay documento. Pero léelas. La del cupón <b>sí</b> tenía respuesta: hay tickets de Jira con ese mismo problema, y Elena los puede ver. El umbral de la estación 8, que se eligió con las preguntas cuidadas del examen, resulta estricto con «no jala». Contarlas es lo que te deja verlo.",
    en_pagina={"conceptos": ["falla-callada", "metrica", "retrieval-vacio", "cardinalidad"], "precalculos": ["series"]}))

G.append(dict(n=2, id="atraso", titulo="Medir lo que no ha llegado", objetivo="<code>medidor.py</code>: cuántos segundos lleva esperando el cambio más viejo de cada fuente y de los permisos.",
    conceptos=["atraso", "ausente"],
    explica="La API no puede contar lo que nunca le llegó. Tu medidor mira desde fuera: la bitácora de cada fuente dice qué cambió y cuándo; <code>indices/ingesta.json</code> dice hasta dónde se aplicó. <code>edad</code> es toda la idea: de lo que falta, <b>el más viejo</b>, en segundos. Lo mismo con los avisos de permisos, para el índice vigente y para el anterior (si regresas a él, también tiene que estar al día). Ojo con lo que esto <b>no</b> ve: un aviso que la fuente nunca mandó. Los valores se calculan <b>cuando alguien lee</b> <code>/metrics</code>, así que el atraso sigue creciendo aunque nada más se mueva. Y si un grupo falla, los demás salen: en vez de inventar un 0, publica <code>rag_medidor_error</code> en 1 para ese grupo, y el paso 5 le pone una alerta a eso también.",
    codigo=[py("pipeline/medidor.py", "<code>gauge</code> viene dada en el esqueleto.")],
    comandos=[
        cmd("python mundo/cambios.py               # alguien publica una página en la wiki\npython pipeline/medidor.py | grep wiki\n# unos segundos después:\npython pipeline/medidor.py", L("p2 cambio"), "Primero el atraso de la wiki es de una fracción de segundo; luego la ingesta pasa, hace un índice nuevo y vuelve a 0. La sonda y la fidelidad dicen error 1: todavía no existen, y tu medidor lo dice en vez de callarlo."),
        cmd("python mundo/procesos.py arrancar medidor", L("p2 arrancar")),
        cmd(f"{V} atraso", L("p2 verificar")),
    ],
    verifica="<code>verificar.py atraso</code> en verde: edades correctas aunque los avisos lleguen en desorden, las cuatro fuentes siempre publicadas, y ni un número inventado cuando falta un archivo.",
    ojo="Parece más fácil preguntarle a la ingesta «¿terminaste bien?». Con la llave vencida, la fuente le contesta 200 y «0 cambios», y ella termina bien cada 5 segundos. Por eso se compara contra la bitácora de la fuente y no contra lo que dice el proceso. En una empresa de verdad, esa bitácora es la hora de última modificación que da la fuente, leída con <b>otra</b> llave.",
    en_pagina={"conceptos": ["atraso", "ausente"], "precalculos": []}))

G.append(dict(n=3, id="sonda", titulo="Preguntar como quien no debe", objetivo="<code>sonda.py</code>: cada 15 segundos, una cuenta sin permiso y una con permiso preguntan por los mismos documentos, y se mide cuánto tarda en notarse un permiso quitado.",
    conceptos=["sonda", "canario", "controles", "revocacion"],
    explica="<code>ronda</code> hace nueve preguntas y busca tres cosas. Una <b>fuga</b>: <code>sonda.sin</code> recibió cualquiera de los canarios, aunque preguntara por otro. Una <b>ceguera</b>: <code>sonda.con</code> no recibió uno que sí puede ver. Y una <b>cuenta muerta</b>: <code>sonda.sin</code> no recibe ni lo público. <code>revocar</code> es la parte fina. Manda un aviso real que le quita a todos el quinto canario, y pregunta cada medio segundo hasta que <code>sonda.con</code> deja de recibirlo. Si se nota, devuelve el permiso. Si <b>no</b> se nota, guarda la hora del aviso y en la siguiente ronda <b>sigue contando desde ahí</b>. Esa hora se escribe en disco en cuanto se manda el aviso: si la API se cae a la mitad o alguien reinicia la sonda, la prueba no se pierde. Todo entra por la puerta de las personas: su llave y su filtro. Ojo con la <b>cache</b>: <code>ronda</code> pregunta siempre lo mismo, así que pide respuestas frescas; <code>revocar</code> sí pasa por ella, porque ahí es donde se puede quedar guardado lo que ya nadie debe ver.",
    codigo=[py("pipeline/sonda.py")],
    comandos=[
        cmd("python pipeline/sonda.py", L("p3 ronda"), f"Una ronda completa. Un permiso quitado se notó en {REVOCA} s; lo prometido son 300. El número va a variar entre casi nada y unos tres segundos, según en qué momento pase el carril."),
        cmd("python mundo/procesos.py arrancar sonda", L("p3 arrancar")),
        cmd("python mundo/procesos.py log sonda\npython mundo/avisos.py --ver\ncurl -s 127.0.0.1:9934/metrics | grep ^rag_sonda", L("p3 seguir"), "Cada ronda deja dos avisos reales en la cola: uno quita y otro devuelve. De paso, el atraso de permisos del paso 2 siempre tiene algo que medir."),
        cmd(f"{V} sonda", L("p3 verificar"), "El check le da a tu ronda mundos falsos (una fuga, una fuga por otra pregunta, una ceguera) y a <code>revocar</code>, un reloj de mentira."),
    ],
    verifica="<code>verificar.py sonda</code> en verde: atrapa los cinco casos, no manda un aviso nuevo mientras el anterior sigue pendiente, y la sonda de verdad está corriendo sin fugas.",
    ojo="Si una ronda falla, no actualices la hora. <code>vigilancia/sonda.json</code> tiene que decir cuándo terminó la última ronda <b>buena</b>; si le pones la hora de la fallida, una sonda rota se ve recién hecha. Y no dejes que <code>ronda</code> use la cache: al armar esta estación la usaba, abrimos a propósito el grupo de fraude a toda la empresa, y cuatro minutos después la sonda seguía diciendo «sin fugas». Estaba leyendo su propia respuesta guardada.",
    en_pagina={"conceptos": ["sonda", "canario", "controles", "revocacion"], "precalculos": ["ronda"]}))

G.append(dict(n=4, id="fidelidad", titulo="¿Sale de sus fuentes?", objetivo="<code>fidelidad.py</code>: qué parte de las respuestas dice solo lo que está en sus pasajes, medida por un juez que antes demuestra que sabe calificar.",
    conceptos=["fidelidad", "juez-control", "intervalo"],
    explica="El juez recibe los pasajes, la pregunta y la respuesta, y parte la respuesta en <b>afirmaciones</b>: un dato cada una. Para cada una copia lo que dicen los documentos y marca si coincide. La respuesta es fiel solo si <b>todas</b> lo están. Pedirle así, dato por dato, cambia mucho: al armar esta estación, el mismo Qwen3 4B al que se le pedía un «sí o no» directo dejaba pasar 5 o 6 de 12 respuestas con un dato inventado; por afirmaciones, ninguna de las 12. Antes de confiar en él hay ocho pares de <b>control</b>: una respuesta buena y otra con un dato cambiado o inventado. Y el resultado no es un porcentaje suelto, sino un intervalo. Lo distinto con el <a href=\"/rag/gate/\">examen de la estación 9</a>: ahí el juez comparaba contra la respuesta de una experta; aquí no hay respuesta correcta, y por eso se puede hacer en operación.",
    codigo=[py("pipeline/fidelidad.py", "<code>RUBRICA</code>, <code>SCHEMA</code>, <code>juez</code> y <code>preguntar</code> vienen dados en el esqueleto.")],
    comandos=[
        cmd("# en config.yaml, fidelidad.juez → el puerto 9931 (el modelo chico que ya está arriba)\npython pipeline/fidelidad.py --controles\n# y regrésalo al 9933", L("p4 chico"), f"Primero, el atajo que alguien va a proponer: usar de juez al mismo modelo chico que contesta. Acierta {CHICO} de los controles, lo mismo que echar una moneda al aire. Fíjate en cuáles falla: <b>todas las malas</b>. Aprueba cualquier cosa."),
        cmd("python mundo/procesos.py arrancar juez", L("p4 juez")),
        cmd("python pipeline/fidelidad.py", L("p4 medir"), f"≈ {FID_MIN} min. El juez pasó sus controles, así que el número vale: {FIELES} de {JUZGADAS}. Con tan pocas, el valor real cabe entre {BAJA} y {ALTA}."),
        cmd("# las infieles, en vigilancia/fidelidad.json\npython mundo/procesos.py parar juez", L("p4 ver"), "Lee siempre las infieles antes de creer el número. Aquí se equivocó <b>el juez</b>: el primer pasaje que recibió el modelo dice «La dirección solo se puede cambiar antes de que el pedido salga del almacén. Después, ofrece recoger en sucursal». La respuesta es fiel; lo que tiene mal es la cita, que apunta al [2] y era el [1]. Pasar los controles quiere decir que el juez sirve, no que sea perfecto: por eso la alerta no se fía de una sola respuesta."),
        cmd(f"{V} fidelidad", L("p4 verificar")),
    ],
    verifica="<code>verificar.py fidelidad</code> en verde: un juez perfecto saca 1.0 y uno que aprueba todo saca 0.5; el intervalo es el de Wilson; y tu última medición pasó los controles.",
    ojo="Los «no sé» no se juzgan: no afirman nada. Pero cuéntalos aparte. Un asistente que contesta «no sé» a todo tiene 100 % de fidelidad de lo poco que dijo, y no le sirve a nadie.",
    en_pagina={"conceptos": ["fidelidad", "juez-control", "intervalo"], "precalculos": ["muestra"]}))

G.append(dict(n=5, id="reglas", titulo="Ocho alertas que sí suenan", objetivo="<code>reglas.yml</code> y <code>pruebas.yml</code>: qué se considera un problema, a quién despierta y la prueba de que suena cuando debe.",
    conceptos=["regla", "linea-base", "nivel", "promtool"],
    explica="Cada umbral tiene de dónde salir. Los de <b>promesa</b>: 5 minutos para un permiso, y se avisa a los 2, cuando todavía hay tiempo; 15 para un documento, y esa sí avisa en el plazo, a propósito: un documento tarde no le hace daño a nadie y basta con saber cuál fue. El de <b>línea base</b>: 55 % de vacías, tu 35 % normal más tres veces el ruido. El de <b>meta</b>: 85 % de respuestas fieles, que lo decide el equipo; como la alerta mira el extremo alto del intervalo, con 16 respuestas suena con 10 fieles o menos. Y los de <b>cero tolerancia</b>: una fuga, sin <code>for</code>. Tres alertas despiertan a alguien (<code>ahora</code>) y cinco esperan a <code>manana</code> (sin eñe: es el valor de una etiqueta). Dos no hablan del asistente, sino de la <b>vigilancia</b>: <code>SondaCiega</code> y <code>FidelidadSinMedir</code> suenan cuando no se puede saber si todo va bien. Y estas ocho solo cubren lo que falla <b>callado</b>: los errores y la latencia llevan las suyas, las de la <a href=\"/c01/monitoreo/\">estación 12 de C01</a>; si se cae el LLM, tu contador ya trae el dato en <code>resultado=\"error\"</code>. Después las pruebas: <code>promtool</code> recibe una historia inventada de cada métrica y revisa qué alertas están prendidas en cada minuto.",
    codigo=[{"lang": "yaml", "path": "observabilidad/reglas.yml", "code": code("observabilidad/reglas.yml"), "nota": ""},
            {"lang": "yaml", "path": "observabilidad/pruebas.yml", "code": code("observabilidad/pruebas.yml"), "nota": "Catorce escenarios. <code>0+15x20</code> es una serie que empieza en 0 y sube 15 en cada intervalo, veinte veces: justo la forma de un atraso."}],
    comandos=[
        cmd("python mundo/promtool.py revisar", L("p5 revisar"), "Es <code>promtool check rules</code>: la sintaxis. No dice si la regla hace lo que quieres."),
        cmd("python mundo/promtool.py prueba", L("p5 prueba"), "Es <code>promtool test rules</code>: horas simuladas en segundos."),
        cmd(f"{V} reglas", L("p5 verificar"), "El check corre tus pruebas, luego rompe cada regla de dos formas para ver si tus pruebas lo notan, y al final pasa tus reglas por escenarios que no has visto."),
    ],
    verifica="<code>verificar.py reglas</code> en verde: las ocho con su nivel y su resumen, tus pruebas pasan, atrapan 16 reglas rotas, y los escenarios ocultos también pasan.",
    ojo="En <code>RetrievalVacio</code>, no olvides el «y hubo al menos 30 preguntas». A las 3 de la mañana pregunta una persona, le sale vacía, y eso es 100 %. Lo mismo al revés: si nadie pregunta, la división es 0 ÷ 0, que en Prometheus da <code>NaN</code>, y <code>NaN &gt; 0.55</code> es falso: no suena.",
    en_pagina={"conceptos": ["regla", "linea-base", "nivel", "promtool"], "precalculos": ["plazo", "umbral-vacias"]}))

G.append(dict(n=6, id="avisos", titulo="Que el aviso llegue", objetivo="Prometheus leyendo la API y tu medidor, evaluando tus reglas y avisándole al buzón.",
    conceptos=["metrica", "nivel"],
    explica="<code>observabilidad/prometheus.yml</code> viene dado y es corto: a quién leer (la API y el medidor, cada 5 segundos), qué reglas evaluar y a quién avisarle. Prometheus decide <b>que</b> algo está mal; a quién llamar, a qué hora y cómo juntar diez avisos en uno es trabajo de <b>Alertmanager</b>. Aquí lo reemplaza el buzón, que habla su misma API y solo anota. Abre <a href=\"http://127.0.0.1:9935/alerts\">127.0.0.1:9935/alerts</a>: vas a ver tus ocho reglas y en qué estado están. <code>pending</code> quiere decir que la condición ya se cumple y el <code>for</code> todavía no.",
    codigo=[],
    comandos=[
        cmd("python mundo/procesos.py arrancar buzon prometheus", L("p6 arrancar")),
        cmd("python mundo/procesos.py estado\npython mundo/buzon.py leer", L("p6 estado"), "Ocho procesos arriba y el juez parado, que es lo normal. Un buzón vacío es buena noticia solo porque la sonda está corriendo."),
        cmd("python mundo/trafico.py\n# un minuto después:\npython mundo/buzon.py leer", L("p6 trafico"), "Un día normal, con sus vacías de siempre, no tiene que avisar. Si aquí suena <code>RetrievalVacio</code>, tu umbral está más abajo que tu línea base."),
        cmd("# en http://127.0.0.1:9935, o con curl:\nsum by (resultado, motivo) (increase(rag_preguntas_total{quien=\"personas\"}[10m])) > 0", L("p6 consulta"), "Los números no salen enteros. <code>increase</code> estira lo que midió hasta cubrir la ventana completa: es una estimación, no un conteo. Para una alerta por proporción no importa; para cobrarle a alguien, sí."),
        cmd(f"{V} avisos", L("p6 verificar")),
    ],
    verifica="<code>verificar.py avisos</code> en verde: Prometheus lee a los dos, tiene cargado tu archivo tal como está en disco, todo lo que publicas le llega, y no hay nada de nivel «ahora» prendido.",
    ojo="Editar <code>reglas.yml</code> no cambia nada hasta que Prometheus lo vuelve a leer: <code>python mundo/promtool.py cargar</code>. Una regla corregida en disco y vieja en memoria es de las fallas más tontas y más comunes; el check compara la hora de los dos.",
    en_pagina={"conceptos": [], "precalculos": []}))

G.append(dict(n=7, id="simulacro", titulo="Simulacro con reloj", objetivo="Parar el carril de permisos a propósito, quitarle un permiso a alguien y medir a los cuántos segundos llega el aviso.",
    conceptos=["simulacro", "revocacion", "regla"],
    explica="La cuenta de servilleta dice 160 segundos en el peor caso. Las pruebas dicen que la regla suena. Falta ver la cadena completa, con las piezas de verdad y un reloj. <code>mundo/simulacro.py</code> para el carril, le quita a Hugo el acceso a un documento de Drive y espera. En cuanto la alerta llega al buzón, vuelve a arrancar el carril (es lo que haría quien está de turno) y mide también cuándo quedó aplicada la revocación. Para eso eran los 5 minutos: no para enterarte, sino para que esté <b>arreglado</b>.",
    codigo=[],
    comandos=[
        cmd("python mundo/simulacro.py", _sim, f"El aviso llegó a los {AVISO} s, dentro de lo que decía la cuenta, y quedaban {QUEDAN} para actuar. Con el carril de vuelta, la revocación se aplicó enseguida."),
        cmd("python mundo/buzon.py leer", L("p7 buzon"), "Así lo ve quien está de turno: qué pasa, desde hace cuánto y por dónde empezar."),
        cmd(f"{V} simulacro", L("p7 verificar")),
        cmd(V, L("fin verificar"), "Los ocho, juntos."),
    ],
    verifica="<code>verificar.py</code> completo, 8 de 8. Si cambias <code>reglas.yml</code> después, el check del simulacro te pide otro: el de antes probó otras reglas.",
    ojo="En una empresa, un simulacro se avisa, se hace con alguien listo para deshacerlo y se le pone hora de término. Y si el aviso no llega, eso <b>es</b> el resultado: acabas de encontrar, en calma, lo que te iba a fallar de noche.",
    en_pagina={"conceptos": ["simulacro"], "precalculos": []}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: para los procesos, guarda tus seis archivos en <code>.respaldo/</code>, pone el esqueleto y vuelve a crear el mundo (los modelos se quedan). Luego, <code>python mundo/procesos.py arrancar</code>.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código. Los escenarios ocultos de las reglas no se abren.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El asistente completo arriba, con los canarios donde deben.", "check": "mundo"},
        {"n": 2, "objetivo": "Cada pregunta queda contada con su final y su motivo, sin guardar quién la hizo.", "check": "contar", "pista": "¿Qué ve Prometheus la primera vez que aparece una serie que ya vale 1?"},
        {"n": 3, "objetivo": "Cuántos segundos lleva esperando el cambio más viejo de cada fuente y de los permisos, y un aviso cuando no se pudo medir.", "check": "atraso", "pista": "¿A quién le crees: al proceso que hace el trabajo o a la fuente?"},
        {"n": 4, "objetivo": "Una sonda que encuentra fugas, sabe cuándo está ciega y mide cuánto tarda en notarse un permiso quitado.", "check": "sonda", "pista": "Si la revocación de la ronda pasada no se ha notado, ¿qué haces en esta?"},
        {"n": 5, "objetivo": "Qué parte de las respuestas sale de sus pasajes, con su intervalo y con un juez que pasó sus casos de control.", "check": "fidelidad", "pista": "¿Qué número sacaría un juez que aprueba todo?"},
        {"n": 6, "objetivo": "Ocho alertas con nivel y resumen, y pruebas que se dan cuenta si una deja de sonar o suena siempre.", "check": "reglas", "pista": "¿Qué hace una regla cuando la serie que mira no existe?"},
        {"n": 7, "objetivo": "Prometheus lee todo lo que publicas y sus avisos llegan al buzón, sin nada urgente prendido.", "check": "avisos"},
        {"n": 8, "objetivo": "Un simulacro en el que el aviso llega antes de los 5 minutos.", "check": "simulacro"},
    ],
}


def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


e["fallas"] = [
    falla("grupo-abierto", "Los casos de fraude los puede leer toda la empresa", "mundo",
          "Recursos humanos creó un grupo con toda la empresa, y alguien lo agregó a otro grupo para compartir un tablero. Nadie tocó la API, el índice ni los documentos.",
          f"Suena <code>FugaDePermisos</code> a los {tardo('grupo-abierto', 'FugaDePermisos')} s. Ningún log marca nada. <code>verificar.py sonda</code> falla.",
          ["El filtro de permisos de la API dejó de funcionar.", "El carril aplicó mal un aviso.", "Los permisos se aplican bien, pero alguien abrió un grupo."],
          cmd("cat vigilancia/sonda.json          # qué canario salió\npython pipeline/preguntar.py --persona ana.ruiz@marketplace.test \\\n  \"qué cuentas de vendedor están en revisión\"", F("grupo-abierto ver"), "El canario que salió es el de Jira, el que se comparte con fraude. Los otros tres siguen cerrados, así que el filtro funciona: lo que cambió es <b>ese grupo</b>. Y Ana, que no es de fraude, ya recibe los tickets de verdad."),
          "En <code>almacen/directorio.json</code>, quitar <code>group:todos@marketplace.test</code> de los miembros de <code>group:fraude@marketplace.test</code>. En la empresa, además, se avisa a seguridad y se busca en los registros quién recibió esos documentos mientras estuvo abierto.",
          "canario", "sonda"),
    falla("sonda-sin-grupo", "Cero fugas, porque ya nadie las está buscando", "mundo",
          "Hubo limpieza de cuentas: se quitó de sus grupos a quien no ha entrado a la empresa en 90 días. La sonda sigue corriendo y sigue diciendo «sin fugas».",
          f"<code>rag_sonda_fugas</code> está en 0. Suena <code>SondaCiega</code> a los {tardo('sonda-sin-grupo', 'SondaCiega')} s. <code>verificar.py sonda</code> falla.",
          ["Los canarios se borraron del índice.", "La cuenta con permiso perdió su permiso.", "La API está fallando con la sonda."],
          cmd("python mundo/procesos.py log sonda", F("sonda-sin-grupo ver"), "Sin fugas, y ciega de los cuatro. Si se hubiera borrado un canario faltaría uno; que falten todos apunta a la cuenta."),
          "En <code>almacen/directorio.json</code>, devolver <code>user:sonda.con@marketplace.test</code> a <code>group:sonda-canarios@marketplace.test</code>. En la empresa, las cuentas de la sonda llevan dueño y una nota que diga por qué existen.",
          "controles", "sonda"),
    falla("llave-vencida", "La ingesta de la wiki termina bien y no trae nada", "infra",
          "Soporte dice que una página publicada en la wiki hace un cuarto de hora no aparece en las respuestas. La ingesta corre cada 5 segundos, sin un solo error en su log.",
          f"Suena <code>IngestaAtrasada</code> con <code>fuente=wiki</code> a los {tardo('llave-vencida', 'IngestaAtrasada')} s (el cambio ya llevaba 16 minutos esperando). <code>verificar.py atraso</code> falla.",
          ["La ingesta está caída.", "La página se rechazó al leerla.", "La wiki le está contestando que no hay nada."],
          cmd("python mundo/procesos.py log ingesta\ngrep respuesta indices/ingesta.json\ncurl -s 127.0.0.1:9934/metrics | grep ^rag_ingesta", F("llave-vencida ver"), "Está viva y al corriente con las otras tres. La wiki contesta 200 y <b>0 cambios</b>, pero mira quién cree que pregunta: un invitado. La llave venció."),
          "<code>python mundo/cambios.py --renovar wiki</code>: llave nueva, y en la siguiente pasada entra lo pendiente. En producción se vigila también la fecha de vencimiento, para renovarla antes.",
          "atraso", "atraso"),
    falla("umbral-subido", "El asistente contesta «no encontré eso» a casi todo, rápido y sin errores", "config",
          "Después de una respuesta equivocada, alguien ajustó una línea de config.yaml para que el asistente «solo conteste cuando esté muy seguro». La latencia mejoró y no hay errores.",
          f"Primero suena <code>SondaCiega</code> (a los {tardo('umbral-subido', 'SondaCiega')} s) y luego <code>RetrievalVacio</code> (a los {tardo('umbral-subido', 'RetrievalVacio')} s). Son la misma causa: los canarios tampoco pasan. <code>verificar.py contar</code> falla.",
          ["El índice está vacío o roto.", "Los permisos dejaron a la gente sin documentos.", "La exigencia para contestar subió."],
          cmd("curl -s 127.0.0.1:9932/metrics | grep personas | grep -v ' 0.0'\npython mundo/trafico.py", F("umbral-subido ver"), "El motivo lo dice: <code>umbral</code>. Si fuera el índice o los permisos, dirían <code>sin_candidatos</code>. Para quien pregunta, además, la respuesta llega más rápido: una vacía nunca llama al LLM."),
          "<code>respuesta.umbral: -1.0</code> en <code>config.yaml</code>; la API lo lee en cada pregunta. La alerta se apaga cuando esos minutos salen de la ventana. Ese número se elige con el <a href=\"/rag/gate/\">examen de la estación 9</a>, no por una respuesta.",
          "retrieval-vacio", "contar"),
    falla("metrica-tirada", "La sonda corre, el medidor publica, y la alerta de fugas no puede sonar", "infra",
          "Prometheus guardaba demasiadas series y alguien recortó las que «no salen en ningún tablero». La sonda y el medidor están arriba y sanos.",
          f"Suena <code>SondaCiega</code> a los {tardo('metrica-tirada', 'SondaCiega')} s, aunque el log de la sonda está perfecto. <code>verificar.py avisos</code> falla.",
          ["La sonda está ciega de verdad.", "El medidor no puede leer lo que deja la sonda.", "La métrica sale del medidor y se pierde en el camino."],
          cmd("curl -s 127.0.0.1:9934/metrics | grep ^rag_sonda_fugas\ncurl -s '127.0.0.1:9935/api/v1/query?query=rag_sonda_fugas'", F("metrica-tirada ver"), "El medidor la publica y Prometheus contesta con una lista vacía. Sin la parte de <code>absent()</code>, <code>FugaDePermisos</code> estaría muda y nadie lo sabría."),
          "Borrar el bloque <code>metric_relabel_configs</code> de <code>observabilidad/prometheus.yml</code> y <code>python mundo/promtool.py cargar</code>. Antes de tirar una métrica se busca en las <b>reglas</b>, no solo en los tableros.",
          "ausente", "avisos"),
    falla("carril-lento", "El carril de permisos está vivo y casi no pasa", "config",
          "Alguien bajó la carga de la Mac de los servicios: «hay procesos que se la pasan revisando archivos que casi nunca cambian». Reiniciaron uno. Todos los procesos están arriba.",
          f"Suena <code>PermisosAtrasados</code> a los {tardo('carril-lento', 'PermisosAtrasados')} s de romperlo (el aviso que se quedó esperando salió unos segundos después). <code>procesos.py estado</code> dice que todo está arriba. <code>verificar.py atraso sonda</code> falla.",
          ["El carril está caído.", "El carril está vivo y no alcanza.", "El aviso no llegó a la cola."],
          cmd("python mundo/procesos.py estado carril sonda\npython mundo/procesos.py log sonda\npython pipeline/carril.py --estado", F("carril-lento ver"), "Está vivo, y su latido es normal para lo que le pidieron: pasar cada 10 minutos. Vigilar «¿existe el proceso?» no lo atrapa. La revocación de prueba de la sonda sí, porque sigue contando."),
          "<code>cada_s: 2</code> en la sección <code>carril</code> de <code>config.yaml</code> y <code>python mundo/procesos.py arrancar carril</code> (ese valor se lee al arrancar).",
          "revocacion", "atraso"),
    falla("juez-chico", "La fidelidad se mide más rápido, y el número ya no vale", "config",
          "Para no tener dos modelos en memoria, alguien puso a calificar la fidelidad al que ya estaba arriba. La medición termina mucho antes y el porcentaje se ve parecido al de siempre.",
          f"Suena <code>FidelidadSinMedir</code> a los {tardo('juez-chico', 'FidelidadSinMedir')} s (incluye volver a medir). <code>verificar.py fidelidad</code> falla.",
          ["El asistente cambió.", "El juez cambió.", "Las preguntas de la medición son otras."],
          cmd("cat vigilancia/fidelidad.json      # modelo, proporcion, control y fallos", F("juez-chico ver"), "Mira <code>control</code> antes que <code>proporcion</code>: ese porcentaje, solo, no levanta ninguna sospecha. El que calificó es el mismo modelo chico que escribe las respuestas, y dejó pasar los controles con un dato inventado."),
          "<code>fidelidad.juez: http://127.0.0.1:9933/v1</code> en <code>config.yaml</code>, <code>python mundo/procesos.py arrancar juez</code> y volver a medir con <code>python pipeline/fidelidad.py</code>.",
          "juez-control", "fidelidad"),
]

e["listo"] = [
    "Cada pregunta queda contada con su final y su motivo, y en el monitoreo no hay un solo correo.",
    "El atraso de cada fuente se mide contra su bitácora, y el de los permisos contra la cola de avisos; nunca contra lo que dice el proceso.",
    "La sonda pregunta por la puerta de las personas, encuentra fugas y avisa cuando está ciega.",
    f"Un permiso quitado se nota en segundos ({REVOCA} s en el dojo), y si no, la medida sigue creciendo hasta que alguien se entera.",
    "La fidelidad se reporta con su intervalo, y no cuenta si el juez falla uno solo de sus controles.",
    "Ocho alertas, con pruebas que se dan cuenta si una deja de sonar o suena siempre.",
    f"Un simulacro real: el aviso llegó a los {AVISO} s de un plazo de 300.",
]

e["repaso"] = {
    "memo": f"<b>Un RAG se rompe contestando 200. Vigila cuatro cosas: que lo nuevo llegue (atraso), que la búsqueda encuentre (vacías), que la respuesta salga de sus fuentes (fidelidad) y que nadie reciba lo que no debe (sonda). Y una quinta: que la vigilancia siga viva.</b> En el dojo: {VACIAS} de vacías en un día normal; un permiso quitado se nota en {REVOCA} s; {FIELES} de {JUZGADAS} respuestas fieles, con el valor real entre {BAJA} y {ALTA}; y con el carril parado, el aviso llega a los {AVISO} s de 300.",
    "trampa": "Creer que «sin alertas» quiere decir «todo bien». También se ve así cuando la sonda perdió sus permisos, cuando su métrica no llega a Prometheus, cuando el juez aprueba todo o cuando nadie ha medido desde ayer. Por eso cada control negativo lleva uno positivo, cada medida que falta tiene quien avise (<code>absent()</code> o <code>rag_medidor_error</code>), el juez pasa un examen antes de calificar y las alertas se prueban con un simulacro. Antes de decir «no hay fugas», hay que poder decir «y estábamos mirando».",
    "entrevista": [
        {"q": "¿Qué monitoreas en un RAG que no monitorearías en una API normal?", "a": f"Lo que falla sin dar error. La frescura: cuántos segundos lleva esperando el cambio más viejo de cada fuente. El retrieval vacío, con el motivo: sin candidatos, apartados por las guardas o debajo del umbral. La fidelidad de las respuestas a sus pasajes, en una muestra y con un juez. Y los permisos, con una sonda que pregunta como alguien que no debe ver ciertos documentos. La latencia y los errores también, pero un RAG con el umbral mal puesto sale mejor en las dos, porque una vacía no llama al LLM. En mi dojo, {VACIAS} de vacías es lo normal, y la alerta es contra esa línea base."},
        {"q": "¿Cómo te aseguras de que nadie esté viendo documentos que no le tocan?", "a": "El filtro de permisos se prueba antes de publicar, y en operación corre una sonda. Pongo documentos canario con los permisos de grupos reales y dos cuentas: una sin permiso, que no debe recibirlos nunca, y una con permiso, que siempre debe. La segunda es la que hace creíble a la primera: si nadie los puede encontrar, cero fugas no significa nada. Entra por la misma API que todos, y las preguntas de fugas van sin cache: como siempre son las mismas, la cache le repetiría una respuesta vieja. Una sola fuga despierta a alguien, sin esperar a que se repita."},
        {"q": "Prometiste que un permiso revocado deja de verse en 5 minutos. ¿Cómo lo demuestras?", "a": f"Revocándolo. La sonda le quita el permiso a un documento de prueba y cuenta los segundos hasta que la API deja de devolverlo; en mi dojo, uno o dos. Si no se nota, sigue contando desde el mismo aviso, para que el número crezca. La alerta va a los 2 minutos, no a los 5, porque el aviso tiene que dejar tiempo para arreglar. Y lo probé con un simulacro: paré el proceso de permisos y el aviso llegó a los {AVISO} segundos."},
        {"q": "¿Cómo mides la groundedness en producción si no tienes la respuesta correcta?", "a": f"No la necesito: comparo la respuesta con los pasajes que recibió el modelo. Un juez la parte en afirmaciones y busca cada una. Uso preguntas fijas cada cierto tiempo, para que si el número cambia sea por el sistema. Antes de creerle, el juez califica casos con veredicto conocido, incluidas respuestas con un dato inventado; si falla uno, la medida no vale. Y reporto el intervalo: {FIELES} de {JUZGADAS} suena bien, pero el valor real cabe entre {BAJA} y {ALTA}. Eso no me dice si la respuesta es correcta, solo si salió de las fuentes."},
        {"q": "La ingesta lleva un mes en verde y un usuario dice que falta un documento de la semana pasada. ¿Qué pasó?", "a": "Lo primero que reviso es si el verde quiere decir «terminó» o «trajo lo que había». Una llave vencida, un filtro mal puesto o un cambio de permisos en la fuente hacen que la API conteste 200 con cero resultados, y el proceso termina bien. Por eso el atraso se calcula contra la fuente: el cambio más viejo que existe allá y no está en el índice. Y agrego una alerta por la fecha en que vence cada llave."},
        {"q": "Tu equipo recibe 40 alertas al día y ya nadie las lee. ¿Qué haces?", "a": "Por cada una pregunto qué haría quien la recibe y qué pasa si nadie la mira hasta mañana. Si no hay acción, se borra o se vuelve una gráfica; si puede esperar, no despierta a nadie. Los umbrales los pongo desde la línea base y el ruido de mi tráfico, con un mínimo de casos y un tiempo sostenido. Cada regla lleva pruebas de que suena y de que se calla. En mi dojo quedaron ocho, y solo tres despiertan: una fuga, un permiso atrasado y la sonda ciega."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/rag-monitoreo/CLAUDE.md",
    "guiado": "content/estaciones/rag-monitoreo/prompts/guiado.md",
    "solo": "content/estaciones/rag-monitoreo/prompts/solo.md",
    "romper_ayuda": "content/estaciones/rag-monitoreo/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/rag-monitoreo/prompts/romper-solo.md",
}

(APP / "content/estaciones/rag-monitoreo.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
