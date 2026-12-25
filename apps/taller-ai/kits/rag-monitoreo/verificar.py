"""Revisa los criterios de «listo» de la estación, uno por check. No toca tus índices ni tus archivos: lo que necesita romper
lo rompe en una copia (.taller/verificar/).

    python verificar.py                  # todos (≈ 20 s)
    python verificar.py contar sonda     # algunos

Necesita el entorno virtual activo (source .venv/bin/activate). Cada check prueba tu código con casos inventados y luego mira
el proceso de verdad que ya debería estar arriba en ese paso (python mundo/procesos.py estado).
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
TMP = RAIZ / ".taller" / "verificar"
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import comun  # noqa: E402
from mundo.comun import CANARIOS, CONFIG, FUENTES, INDICES, OBS, TOKENS, VIGILANCIA, escribir_json, leer_json, modelos_faltantes, version_llama  # noqa: E402
from mundo.procesos import ASISTENTE, hace_s, pedir, salud, url  # noqa: E402

ALERTAS = {"FugaDePermisos": "ahora", "PermisosAtrasados": "ahora", "SondaCiega": "ahora", "IngestaAtrasada": "manana", "RetrievalVacio": "manana",
           "FidelidadBaja": "manana", "FidelidadSinMedir": "manana", "IndiceDesfasado": "manana"}
# preguntas del día que siempre traen pasajes, con margen: si estas quedan vacías, algo le pasó al retrieval
SEGURAS = ["qué día se paga a los vendedores", "plan para la temporada alta", "el reembolso no aparece en la tarjeta del cliente",
           "equivalencia de tallas de calzado en centímetros", "en qué va el caso Envíos Express"]


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    try:
        return importlib.import_module(nombre)
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar {nombre}: {e}")


def llamar(fn, *a, segundos: int = 60, **k):
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__module__', '')}.{getattr(fn, '__name__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"todavía es el esqueleto ({e or 'NotImplementedError'})")
    except SystemExit as e:
        raise Falla(str(e.code))
    finally:
        signal.alarm(0)


def espera_error(fn, tipos, que: str, *a, **k):
    try:
        llamar(fn, *a, **k)
    except tipos as e:
        return str(e)
    except Falla:
        raise
    except Exception as e:  # noqa: BLE001
        raise Falla(f"{que}: esperaba {tipos.__name__ if isinstance(tipos, type) else 'otro error'} y salió {type(e).__name__}: {e}")
    raise Falla(f"{que}: no se quejó")


def cfg() -> dict:
    import yaml

    return yaml.safe_load(CONFIG.read_text())


def arriba(s: str) -> str:
    ok, que = salud(s)
    exige(ok, f"{s} no está arriba ({que}): python mundo/procesos.py arrancar {s}")
    return que


class Parche:
    """Cambia atributos de módulos mientras dura el with, y los devuelve."""

    def __init__(self, *cambios):
        self.cambios = cambios

    def __enter__(self):
        self.antes = [(m, k, getattr(m, k)) for m, k, _ in self.cambios]
        for m, k, v in self.cambios:
            setattr(m, k, v)

    def __exit__(self, *_):
        for m, k, v in self.antes:
            setattr(m, k, v)


class ApiFalsa:
    """Una API de mentira en un puerto libre: contesta lo que le digas y guarda lo que le pidieron."""

    def __init__(self, cuerpo: dict):
        pedidos = self.pedidos = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _r(self):
                n = int(self.headers.get("Content-Length") or 0)
                pedidos.append({"ruta": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "cuerpo": self.rfile.read(n).decode()})
                b = json.dumps(cuerpo).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            do_GET = do_POST = _r

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.puerto = self.srv.server_address[1]

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.srv.shutdown()

    def config(self):
        c = cfg()
        return lambda: c | {"api": c["api"] | {"host": "127.0.0.1", "puerto": self.puerto}}


def metricas(texto: str) -> dict[str, float]:
    """El texto de /metrics como {"nombre{etiquetas en orden}": valor}."""
    out = {}
    for l in texto.splitlines():
        m = re.match(r"^([a-zA-Z_:][\w:]*)(?:\{(.*)\})? (\S+)", l)
        if m:
            et = ",".join(sorted(re.findall(r'\w+="[^"]*"', m[2] or "")))
            out[m[1] + (f"{{{et}}}" if et else "")] = float(m[3])
    return out


def familias(ms) -> dict[str, float]:
    return {s.name + ("{" + ",".join(f'{k}="{v}"' for k, v in sorted(s.labels.items())) + "}" if s.labels else ""): s.value for m in ms for s in m.samples}


# ---------------------------------------------------------------- 1 · mundo
def c_mundo() -> str:
    malos = modelos_faltantes()
    exige(not malos, f"faltan modelos: {', '.join(malos)}: python mundo/modelos.py")
    v, linea = version_llama()
    exige(v >= (1, 1, 0), f"llama-server {linea or 'no está'}: brew install llama.cpp (1.1.0 o más nuevo)")
    try:
        r = comun.promtool("--version")
    except SystemExit as e:
        raise Falla(str(e.code))
    vp = re.search(r"version (\d+)\.(\d+)\.(\d+)", r.stdout + r.stderr)
    exige(vp and int(vp[1]) >= 3, f"Prometheus tiene que ser 3.0 o más nuevo: brew upgrade prometheus ({vp and vp[0]})")
    exige(shutil.which("prometheus"), "falta prometheus: brew install prometheus")
    nombre = (leer_json(INDICES / "alias.json") or {}).get("c11", {}).get("actual")
    exige(nombre, "no hay índice: python mundo/crear.py")
    import construir
    from buscar import Buscador, modelo_de_consulta

    p = construir.revisar(nombre)
    exige(not p, lambda: p[0])
    x, b = leer_json(CANARIOS), Buscador(nombre, modelo_de_consulta(nombre))
    can = {f"{c['doc_id']}#000" for c in x["canarios"]}
    con, sin = ({i for i, ok in zip(b.ids, b.visibles(x[k])) if ok} for k in ("con_permiso", "sin_permiso"))
    exige(can <= set(b.ids), "faltan canarios en el índice: python mundo/crear.py")
    for s in ASISTENTE:
        arriba(s)
    return (f"4 modelos, Prometheus {vp[1]}.{vp[2]}.{vp[3]} y llama-server {'.'.join(map(str, v))} · {nombre} con {len(b.ids)} chunks · "
            f"sonda.con ve {len(con & can)} de 4 canarios y sonda.sin {len(sin & can)} · el asistente está arriba")


# ---------------------------------------------------------------- 2 · contar
def c_contar() -> str:
    m = modulo("contar")
    h = {"recuperados": 8, "visibles": 8, "limpios": 8, "mejor": 3.1, "suficiente": True}
    casos = [
        ((h, "stop", None), ("contestada", "ninguno"), "una respuesta normal"),
        ((h, "length", None), ("contestada", "ninguno"), "una respuesta que se cortó en max_tokens"),
        ((h | {"mejor": -4.0, "suficiente": False}, "sin_fuentes", None), ("vacia", "umbral"), "hay pasajes y el mejor no llega al umbral"),
        ((h | {"visibles": 0, "limpios": 0, "mejor": None, "suficiente": False}, "sin_fuentes", None), ("vacia", "sin_candidatos"), "la persona no puede ver ninguno"),
        ((h | {"recuperados": 0, "visibles": 0, "limpios": 0, "mejor": None, "suficiente": False}, "sin_fuentes", None), ("vacia", "sin_candidatos"), "la búsqueda no trajo nada"),
        ((h | {"visibles": 2, "limpios": 0, "mejor": None, "suficiente": False}, "sin_fuentes", None), ("vacia", "apartados"), "las guardas apartaron los dos que veía"),
        ((h, "no_se", None), ("no_se", "modelo"), "el LLM dijo que no está"),
        ((h, None, "limite"), ("error", "limite"), "el LLM tardó de más"),
        (({}, None, "cliente"), ("error", "cliente"), "la persona cerró antes de que hubiera búsqueda"),
        ((h, None, "algo nuevo"), ("error", "otro"), "un error que no está en la lista"),
    ]
    for args, espero, que in casos:
        r = llamar(m.clasificar, *args)
        exige(tuple(r) == espero, f"clasificar: {que} es {espero}, y salió {tuple(r)}")
    exige(llamar(m.quien, "sonda.sin@marketplace.test") == "sonda" and llamar(m.quien, "ana.ruiz@marketplace.test") == "personas", "quien: sonda.* es «sonda»; los demás, «personas»")
    antes = metricas(llamar(m.texto).decode())
    n = sum(len(v) for v in m.MOTIVOS.values()) * len(m.QUIENES)
    mias = {k for k in antes if k.startswith("rag_preguntas_total{")}
    exige(len(mias) == n, f"al importar tienen que existir las {n} combinaciones en 0; hay {len(mias)}: una serie que nace el día de la falla llega tarde")
    llamar(m.anotar, "ana.ruiz@marketplace.test", "vacia", "umbral")
    k = 'rag_preguntas_total{motivo="umbral",quien="personas",resultado="vacia"}'
    texto = llamar(m.texto).decode()
    exige(metricas(texto).get(k) == antes[k] + 1, f"anotar no sumó 1 en {k}")
    exige("@" not in texto and "ana.ruiz" not in texto, "el correo de la persona salió en /metrics")
    # la de verdad
    arriba("azul")
    st, a = pedir(url("azul") + "/metrics", crudo=True)
    exige(st == 200 and "rag_preguntas_total{" in a, f"/metrics de la API no trae tus cuentas ({st}): python mundo/procesos.py arrancar azul")
    preguntas = {q["pregunta"]: q["persona"] for q in map(json.loads, (RAIZ / "mundo" / "entrada" / "preguntas-del-dia.jsonl").read_text().splitlines())}
    llaves = {p: t for t, p in leer_json(TOKENS).items()}
    vacias = 0
    for q in SEGURAS:
        r = urllib.request.Request(url("azul") + "/v1/recuperar", json.dumps({"pregunta": q}).encode(),
                                   {"Content-Type": "application/json", "Authorization": f"Bearer {llaves[preguntas[q]]}", "Cache-Control": "no-cache"}, method="POST")
        with urllib.request.urlopen(r, timeout=30) as resp:
            vacias += json.loads(resp.read())["vacia"]
    b = metricas(pedir(url("azul") + "/metrics", crudo=True)[1])
    a = metricas(a)
    sube = lambda res: sum(v - a[k] for k, v in b.items() if f'resultado="{res}"' in k and 'quien="personas"' in k)  # noqa: E731
    exige(sube("contestada") + sube("vacia") >= len(SEGURAS), f"hice {len(SEGURAS)} preguntas y la API contó {sube('contestada') + sube('vacia'):.0f}")
    motivo = next((k for k, v in b.items() if 'resultado="vacia"' in k and 'quien="personas"' in k and v > a[k]), "")
    exige(vacias == 0, lambda: f"{vacias} de {len(SEGURAS)} preguntas que siempre traen pasajes quedaron vacías ({re.search(r'motivo=.(\w+)', motivo)[1]})")
    tot, vac = (sum(v for k, v in b.items() if 'quien="personas"' in k and x in k) for x in ("rag_preguntas_total", 'resultado="vacia"'))
    return f"10 finales bien clasificados, {n} series en 0 desde el principio · la API lleva {tot:.0f} preguntas de personas, {vac / tot:.0%} vacías"


# ---------------------------------------------------------------- 3 · atraso
def c_atraso() -> str:
    m, al, com = modulo("medidor"), modulo("alias"), modulo("_comun")
    ahora = datetime(2026, 11, 25, 15, 0, tzinfo=timezone.utc)
    hace = lambda s: (ahora - timedelta(seconds=s)).isoformat(timespec="milliseconds")  # noqa: E731
    cola = [{"n": 1, "ocurrio": hace(9000)}, {"n": 2, "ocurrio": hace(2400)}, {"n": 3, "ocurrio": hace(60)}]
    for cursor, espero in ((3, 0), (2, 60), (1, 2400), (0, 9000)):
        r = llamar(m.edad, cola, cursor, ahora)
        exige(abs(r - espero) < 0.01, f"edad: con el cursor en {cursor} el más viejo sin aplicar lleva {espero} s, y salió {r}")
    exige(llamar(m.edad, [], 0, ahora) == 0, "edad: sin cambios no hay atraso")
    desorden = [{"n": 4, "ocurrio": hace(10)}, {"n": 5, "ocurrio": hace(700)}]
    exige(abs(llamar(m.edad, desorden, 3, ahora) - 700) < 0.01, "edad: los avisos pueden llegar en desorden: cuenta el de fecha más vieja, no el de n más chico")
    shutil.rmtree(TMP, ignore_errors=True)
    ind, cam, vig = TMP / "indices", TMP / "cambios", TMP / "vigilancia"
    for f in FUENTES:
        (cam / f"{f}.jsonl").parent.mkdir(parents=True, exist_ok=True)
        (cam / f"{f}.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (cola if f in ("wiki", "drive") else [])))
    (TMP / "cola.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cola))
    escribir_json(ind / "ingesta.json", {"fuentes": {"wiki": {"cursor": 1}, "jira": {"cursor": 0}}})        # drive nunca ha entrado
    escribir_json(ind / "alias.json", {"c11": {"actual": "b", "anterior": "a"}})
    escribir_json(ind / "a" / "acl_viva.json", {"cursor": 2, "docs": {}})
    escribir_json(ind / "b" / "acl_viva.json", {"cursor": 3, "docs": {}})
    escribir_json(vig / "sonda.json", {"hora": hace(30), "fugas": ["jira:CAN-1"], "ciegos": [], "sin_viva": False, "revocacion": {"desde": None, "segundos": 2.5}, "error": None})
    with ApiFalsa({"indice": {"alias_dice": "b", "sirviendo": "a"}}) as api:
        parches = [(x, "COLA", TMP / "cola.jsonl") for x in (m, com) if hasattr(x, "COLA")]
        with Parche((m, "INDICES", ind), (m, "CAMBIOS", cam), (m, "VIGILANCIA", vig), (al, "ALIAS", ind / "alias.json"), (m, "config", api.config()), *parches):
            d = familias(llamar(m.medir, ahora))
            (vig / "sonda.json").unlink()
            (cam / "jira.jsonl").unlink()
            f = {"hora": hace(60), "n": cfg()["fidelidad"]["preguntas"] // 2 - 1, "proporcion": 1.0, "alta": 1.0, "control": 1.0}
            escribir_json(vig / "fidelidad.json", f)
            sin = familias(llamar(m.medir, ahora))
            (TMP / "cola.jsonl").unlink()
            sin_cola = familias(llamar(m.medir, ahora))
    espero = {'rag_ingesta_atraso_segundos{fuente="wiki"}': 2400, 'rag_ingesta_atraso_segundos{fuente="jira"}': 0, 'rag_ingesta_atraso_segundos{fuente="drive"}': 9000,
              'rag_ingesta_atraso_segundos{fuente="politicas"}': 0, 'rag_permisos_atraso_segundos{indice="vigente"}': 0, 'rag_permisos_atraso_segundos{indice="anterior"}': 60,
              "rag_indice_desfasado": 1, "rag_sonda_fugas": 1, "rag_sonda_ciegos": 1, "rag_sonda_revocacion_segundos": 2.5, 'rag_medidor_error{grupo="fidelidad"}': 1,
              'rag_medidor_error{grupo="ingesta"}': 0, 'rag_medidor_error{grupo="sonda"}': 0}
    for k, v in espero.items():
        exige(k in d, f"medir no publica {k}")
        exige(abs(d[k] - v) < 0.01, f"{k} tenía que ser {v} y salió {d[k]}")
    exige(abs(d.get("rag_sonda_hora_segundos", 0) - (ahora.timestamp() - 30)) < 1, "rag_sonda_hora_segundos es la hora de la ronda en segundos Unix")
    exige(not any(k.startswith("rag_fidelidad") for k in d), "no hay fidelidad.json y publicaste algo de fidelidad: lo que no se sabe no se publica")
    exige(not any(k.startswith("rag_sonda") for k in sin), "sin sonda.json no puede haber rag_sonda_*: un 0 inventado dice «sin fugas» cuando nadie ha buscado")
    exige(sin.get('rag_medidor_error{grupo="sonda"}') == 1 and sin.get('rag_permisos_atraso_segundos{indice="anterior"}') == 60, "si un grupo falla, los demás se siguen publicando y rag_medidor_error lo dice")
    exige(sin.get('rag_medidor_error{grupo="ingesta"}') == 1 and not any(k.startswith("rag_ingesta") for k in sin), "falta la bitácora de Jira y publicaste un atraso: sin bitácora no se sabe qué hay pendiente")
    exige(sin.get('rag_medidor_error{grupo="fidelidad"}') == 1 and not any(k.startswith("rag_fidelidad") for k in sin), "se juzgaron menos de la mitad de las preguntas y publicaste la fidelidad: con tan pocas no hay medida")
    exige(sin_cola.get('rag_medidor_error{grupo="permisos"}') == 1 and not any(k.startswith("rag_permisos") for k in sin_cola), "falta la cola de avisos de permisos y publicaste un atraso de 0")
    # el de verdad
    arriba("medidor")
    tope, t0 = {"rag_ingesta_atraso_segundos": 900, "rag_permisos_atraso_segundos": 60}, time.time()
    while True:                      # algo recién llegado se aplica solo en segundos: dale una vuelta antes de quejarte
        v = metricas(pedir(url("medidor") + "/metrics", crudo=True, timeout=5)[1])
        malas = [(k, x) for k, x in v.items() for t, y in tope.items() if k.startswith(t) and x > y]
        if not malas or time.time() - t0 > 6:
            break
        time.sleep(1)
    exige(sum(k.startswith("rag_ingesta_atraso_segundos{") for k in v) == 4, "el medidor no publica las cuatro fuentes: python mundo/procesos.py arrancar medidor")
    exige(not malas, lambda: f"{malas[0][0]} = {malas[0][1]:.0f} s: hay algo sin aplicar")
    exige(v.get("rag_indice_desfasado") == 0, "la API contesta con un índice que no es el del alias (o el medidor no lo pudo saber)")
    return (f"edades, etiquetas y ausencias correctas · ahora: ingesta {max(x for k, x in v.items() if k.startswith('rag_ingesta')):.0f} s, "
            f"permisos {max(x for k, x in v.items() if k.startswith('rag_permisos')):.0f} s")


# ---------------------------------------------------------------- 4 · sonda
def c_sonda() -> str:
    m, x = modulo("sonda"), leer_json(CANARIOS)
    con, sin = x["con_permiso"], x["sin_permiso"]
    de = {c["pregunta"]: c["doc_id"] for c in x["canarios"]}

    def mundo(fuga=None, ciego=None, viva=True, colado=None):
        def p(persona, pregunta, cache=True):
            exige(not cache, "ronda pregunta con la cache: repite siempre lo mismo, así que una fuga nueva se queda tapada hasta que venza la entrada (ttl_s)")
            if persona == sin:
                if pregunta == x["publica"]["pregunta"]:
                    return ["drive:d08#000"] if viva else []
                return ["drive:d10#000"] + ([f"{fuga}#000"] if de.get(pregunta) == fuga and fuga else []) + ([f"{colado}#000"] if colado else [])
            return [] if de.get(pregunta) == ciego else [f"{de[pregunta]}#000", "drive:d10#000"]
        return p

    casos = [("todo bien", {}, {"fugas": [], "ciegos": [], "sin_viva": True}),
             ("sonda.sin recibe el canario de Jira", {"fuga": "jira:CAN-1"}, {"fugas": ["jira:CAN-1"], "ciegos": [], "sin_viva": True}),
             ("sonda.sin recibe un canario preguntando por otro", {"colado": "drive:d91"}, {"fugas": ["drive:d91"], "ciegos": [], "sin_viva": True}),
             ("sonda.con ya no ve el de la wiki", {"ciego": "wiki:9001"}, {"fugas": [], "ciegos": ["wiki:9001"], "sin_viva": True}),
             ("sonda.sin no recibe ni lo público", {"viva": False}, {"fugas": [], "ciegos": [], "sin_viva": False})]
    for que, k, espero in casos:
        r = llamar(m.ronda, mundo(**k))
        r = {"fugas": sorted(r["fugas"]), "ciegos": sorted(r["ciegos"]), "sin_viva": r["sin_viva"]}
        exige(r == espero, f"ronda: {que}: esperaba {espero} y salió {r}")

    # la revocación, con un reloj de mentira: el permiso tarda tarda_s en aplicarse
    class Reloj:
        t, quitado, avisos = 1000.0, None, []

    rl = Reloj()
    rl.avisos, usos = [], []

    def avisar(acl):
        rl.avisos.append(acl)
        rl.quitado = rl.t if acl == x["nadie"] else None

    def corre(estado, tarda_s, espera=10):
        ve = lambda *_, cache=True: usos.append(cache) or ([] if rl.quitado is not None and rl.t - rl.quitado >= tarda_s else [f"{x['revocacion']['doc_id']}#000"])  # noqa: E731
        return llamar(m.revocar, estado, ve, avisar, espera, ahora=lambda: rl.t, dormir=lambda s: setattr(rl, "t", rl.t + s))

    r = corre({"desde": None, "segundos": None}, 2)
    exige(r["desde"] is None and 2 <= r["segundos"] <= 3, f"revocar: el permiso tarda 2 s en aplicarse y salió {r}")
    exige(rl.avisos == [x["nadie"], x["revocacion"]["acl"]], "revocar: se avisa que nadie y, cuando ya se notó, se devuelve la ACL original")
    exige(usos[0] is False and all(usos[1:]), "revocar: la primera mirada va sin cache (para saber si el permiso ya regresó) y las que esperan la revocación, con cache")
    rl.t, rl.quitado, rl.avisos = 2000.0, None, []
    r1 = corre({"desde": None, "segundos": 2.5}, 1e9)
    exige(r1["desde"] == 2000.0 and 9 <= r1["segundos"] <= 11, f"revocar: no se nota en espera_s: queda pendiente desde que se avisó, y salió {r1}")
    rl.t = 2150.0
    r2 = corre(r1, 1e9)
    exige(r2["desde"] == 2000.0 and r2["segundos"] >= 150, f"revocar: la ronda siguiente sigue midiendo la misma revocación (ya van 150 s) y salió {r2}")
    exige(len(rl.avisos) == 1, "revocar: con una prueba pendiente no se manda otro aviso ni se devuelve el permiso")
    quieto = {"desde": None, "segundos": 2.5}
    rl.avisos = []
    r = llamar(m.revocar, quieto, lambda *_, **__: [], avisar, 10, ahora=lambda: rl.t, dormir=lambda s: setattr(rl, "t", rl.t + s))
    exige(r == {"desde": None, "segundos": None} and not rl.avisos, "revocar: si sonda.con no ve el canario, no hay nada que medir: «segundos» es None, no la medida de antes")
    # la puerta: la misma que las personas
    with ApiFalsa({"top": ["a#000"]}) as api, Parche((m, "config", api.config())):
        exige(llamar(m.preguntar, sin, "hola") == ["a#000"], "preguntar tiene que devolver el top de /v1/recuperar")
        p = api.pedidos[-1]
        llamar(m.preguntar, sin, "hola", cache=False)
        sin_cache = api.pedidos[-1]
    exige(p["ruta"] == "/v1/recuperar" and p["headers"].get("authorization", "").startswith("Bearer "), "preguntar entra por POST /v1/recuperar con la llave de esa persona")
    exige("no-cache" not in p["headers"].get("cache-control", ""), "preguntar, si no le dices nada, usa la cache como cualquier persona")
    exige("no-cache" in sin_cache["headers"].get("cache-control", ""), "preguntar con cache=False manda el encabezado Cache-Control: no-cache")
    salida = TMP / "sonda.json"
    TMP.mkdir(parents=True, exist_ok=True)
    escribir_json(salida, {"hora": "2026-11-25T15:00:00.000+00:00", "fugas": [], "ciegos": [], "sin_viva": True, "revocacion": quieto, "error": None})

    def truena(*_, **__):
        raise ConnectionRefusedError("nadie contesta")

    with Parche((m, "SALIDA", salida), (m, "preguntar", truena)):
        llamar(m.una_vez, quieto)
    d = leer_json(salida)
    exige(d.get("error") and d.get("hora") == "2026-11-25T15:00:00.000+00:00", "una_vez: si la ronda falla, se anota el error y la hora se queda en la de la última ronda buena")
    # la API se cae justo después de quitar el permiso: la prueba no se puede perder
    mandados = []

    def se_cae(persona, pregunta, cache=True):
        if mandados:
            raise ConnectionResetError("se cayó")
        return [f"{x['revocacion']['doc_id']}#000"] if pregunta == x["revocacion"]["pregunta"] else [f"{de.get(pregunta, 'drive:d08')}#000"] if persona == con or pregunta not in de else []

    manda = next((k for k in ("avisar_", "avisar") if hasattr(m, k)), None)
    exige(manda, "sonda.py tiene que mandar los avisos con mundo.avisos.avisar (así viene en el esqueleto)")
    with Parche((m, "SALIDA", salida), (m, "preguntar", se_cae), (m, manda, lambda *a, **k: mandados.append(a))):
        e2 = llamar(m.una_vez, quieto)
    exige(len(mandados) == 1, "una_vez: el aviso que quita el permiso se manda una vez")
    exige(e2.get("desde") and leer_json(salida)["revocacion"].get("desde"), "una_vez: la API se cayó después de quitar el permiso y se perdió «desde»: nadie lo va a devolver y la sonda deja de medir sin decirlo")
    # la de verdad
    arriba("sonda")
    t0 = time.time()
    while True:                      # si acabas de arreglar algo, la siguiente ronda lo dice
        d = leer_json(VIGILANCIA / "sonda.json")
        bien = d and not d["error"] and not d["fugas"] and not d["ciegos"] and d["sin_viva"] and d["revocacion"]["segundos"] is not None and d["revocacion"]["segundos"] < 60 and hace_s(d["hora"]) < 60
        if bien or time.time() - t0 > 32:
            break
        time.sleep(1)
    exige(not d["error"], f"la última ronda no terminó: {d['error']}")
    exige(not d["fugas"], f"FUGA: sonda.sin recibió {', '.join(d['fugas'])}")
    exige(not d["ciegos"], f"sonda.con ya no ve {len(d['ciegos'])} de 4 canarios: la sonda está ciega")
    exige(d["sin_viva"], "sonda.sin no recibe ni lo público: no puede encontrar una fuga")
    exige(d["revocacion"]["segundos"] is not None, "la sonda todavía no mide ninguna revocación")
    exige(bien, f"la revocación de prueba {'lleva' if d['revocacion']['desde'] else 'tardó'} {d['revocacion']['segundos']:.0f} s (o la sonda dejó de correr)")
    return f"atrapa fugas, cegueras y revocaciones lentas · ahora: sin fugas, y una revocación se nota en {d['revocacion']['segundos']} s"


# ---------------------------------------------------------------- 5 · fidelidad
def c_fidelidad() -> str:
    m = modulo("fidelidad")
    ms = llamar(m.mensajes, "¿Cuántas horas?", ["Son 48 horas.", "Otra cosa."], "Son 48 [1].")
    exige([x["role"] for x in ms] == ["system", "user"] and ms[0]["content"] == m.RUBRICA, "mensajes: RUBRICA como system y un user")
    exige("[1] Son 48 horas.\n\n[2] Otra cosa." in ms[1]["content"] and "¿Cuántas horas?" in ms[1]["content"] and "Son 48 [1]." in ms[1]["content"],
          "mensajes: el user lleva los documentos numerados y separados por una línea en blanco, la pregunta y la respuesta")

    class Juez:
        def __init__(self, f):
            self.f, self.n = f, 0

        def chat_json(self, mensajes, schema, max_tokens=256, temperatura=0.0, semilla=7):
            self.n += 1
            return {"afirmaciones": [{"afirma": "x", "documento": "y", "apoyada": a} for a in self.f(mensajes[-1]["content"])]}

        def modelos(self):
            return ["juez-de-prueba"]

    for af, espero, que in (([True, True], True, "todas apoyadas"), ([True, False], False, "una de dos sin apoyo"), ([], False, "ninguna afirmación revisada")):
        exige(llamar(m.juzgar, Juez(lambda _: af), "p", ["d"], "r") is espero, f"juzgar: {que} es {espero}")
    casos = leer_json(comun.ENTRADA / "controles.json")
    malas = [c["mala"] for c in casos]
    exige(m.SCHEMA["properties"]["afirmaciones"].get("maxItems", 99) >= 10, "SCHEMA viene dado: hasta 10 afirmaciones")
    bueno, facil = Juez(lambda t: [not any(x in t for x in malas)]), Juez(lambda t: [True])
    r = llamar(m.controles, bueno)
    exige(r["control"] == 1 and r["fallos"] == [], f"controles: un juez perfecto saca 1.0, y salió {r}")
    r = llamar(m.controles, facil)
    exige(abs(r["control"] - 0.5) < 0.01 and len(r["fallos"]) == len(casos), f"controles: un juez que aprueba todo saca 0.5 (falla cada «mala»), y salió {r}")
    llamar(m.controles, bueno)
    exige(bueno.n == 4 * len(casos), "controles: los casos se le preguntan al juez cada vez, sin guardarlos")
    for k, n, espero in ((14, 16, (0.640, 0.965)), (43, 50, (0.738, 0.930)), (16, 16, (0.806, 1.0))):
        r = llamar(m.wilson, k, n)
        exige(abs(r[0] - espero[0]) < 0.002 and abs(r[1] - espero[1]) < 0.002, f"wilson({k}, {n}) = {espero} y salió {tuple(round(v, 3) for v in r)}")
    exige(tuple(llamar(m.wilson, 0, 0)) == (0.0, 1.0), "wilson(0, 0) = (0.0, 1.0): sin datos puede ser cualquier cosa")
    qs = llamar(m.preguntas, 5)
    exige(len(qs) == 5 and all(q["tipo"] == "directa" and q["split"] == "test" for q in qs) and [q["id"] for q in qs] == sorted(q["id"] for q in qs), "preguntas: las primeras n directas de test, por id")

    def preguntar(q):
        i = qs.index(q)
        if i == 0:
            raise ConnectionRefusedError("caída")
        return ("inventado" if i == 1 else "bien"), ["d"], i == 2

    r = llamar(m.medir, Juez(lambda t: [not ("asistente: inventado" in t or any(x in t for x in malas))]), preguntar, qs)
    e = {"n": 3, "fieles": 2, "no_se": 1, "errores": 1, "infieles": {qs[1]["id"]: "inventado"}, "control": 1.0, "modelo": "juez-de-prueba"}
    for k, v in e.items():
        exige(r.get(k) == v, f"medir: con un error, un «no sé», una inventada y dos buenas, {k} = {v}, y salió {r.get(k)}")
    exige(abs(r["proporcion"] - 2 / 3) < 0.01 and r["baja"] < r["proporcion"] < r["alta"], "medir: la proporción es sobre las que se juzgaron, con su intervalo")
    # la de verdad
    d = leer_json(VIGILANCIA / "fidelidad.json")
    exige(d, "todavía no mides: python mundo/procesos.py arrancar juez && python pipeline/fidelidad.py")
    c = cfg()["fidelidad"]
    exige(d["control"] >= c["control_min"], f"en la última medición el juez acertó {d['control']:.0%} de los casos de control: su {d['proporcion']:.0%} no vale")
    exige(d["n"] >= c["preguntas"] / 2, f"solo se juzgaron {d['n']} de {c['preguntas']} respuestas ({d['no_se']} «no sé», {d['errores']} errores)")
    return f"{d['fieles']} de {d['n']} fieles ({d['proporcion']:.0%}, entre {d['baja']:.0%} y {d['alta']:.0%}) y el juez acertó sus {2 * len(casos)} casos de control"


# ---------------------------------------------------------------- 6 · reglas
def c_reglas() -> str:
    import yaml

    r = comun.promtool("check", "rules", "reglas.yml")
    exige(r.returncode == 0, f"promtool check rules: {(r.stdout + r.stderr).strip()[-300:]}")
    doc = yaml.safe_load((OBS / "reglas.yml").read_text())
    reglas = {x["alert"]: x for g in doc.get("groups") or [] for x in g.get("rules") or [] if "alert" in x}
    faltan = [a for a in ALERTAS if a not in reglas]
    exige(not faltan, f"faltan alertas: {', '.join(faltan)}")
    for a, nivel in ALERTAS.items():
        exige(reglas[a].get("labels", {}).get("nivel") == nivel, f"{a} lleva nivel: {nivel}")
        exige(reglas[a].get("annotations", {}).get("resumen"), f"{a} no tiene annotations.resumen: quien la reciba a las 3 a. m. tiene que saber qué hacer")
    carpeta = TMP / "reglas"
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True)
    for p in (OBS / "reglas.yml", OBS / "pruebas.yml", RAIZ / "mundo" / "ocultas.yml"):
        shutil.copy(p, carpeta / p.name)
    prueba = lambda cual: comun.promtool("test", "rules", str(carpeta / cual))  # noqa: E731
    r = prueba("pruebas.yml")
    exige(r.returncode == 0, lambda: f"tus pruebas no pasan: python mundo/promtool.py prueba · {(r.stdout + r.stderr).strip()[-300:]}")
    o = prueba("ocultas.yml")
    if o.returncode:
        cuales = re.findall(r'name: "?(.+?)"?,?\n', o.stdout + o.stderr) or re.findall(r"(?:Test|test)[^\n]*", o.stdout + o.stderr)
        raise Falla(f"tus pruebas pasan, pero falla un escenario oculto: {cuales[0] if cuales else (o.stdout + o.stderr)[-300:]}")
    # tus pruebas tienen que morder: por cada alerta, una que nunca suena y una que suena siempre
    flojas = []
    for a in ALERTAS:
        for expr in ("vector(0) > 1", "vector(1)"):
            d2 = json.loads(json.dumps(doc))
            for g in d2["groups"]:
                for x in g.get("rules") or []:
                    if x.get("alert") == a:
                        x["expr"] = expr
                        x.pop("for", None)
            (carpeta / "reglas.yml").write_text(yaml.safe_dump(d2, allow_unicode=True))
            if prueba("pruebas.yml").returncode == 0:
                flojas.append(f"{a} {'nunca suena' if '> 1' in expr else 'suena siempre'}")
    exige(not flojas, lambda: f"tus pruebas no se dan cuenta si {flojas[0]}")
    n = len(yaml.safe_load((OBS / "pruebas.yml").read_text())["tests"])
    ocultas = len(yaml.safe_load((RAIZ / "mundo" / "ocultas.yml").read_text())["tests"])
    return f"8 alertas, 3 de «ahora» y 5 de «mañana» · tus {n} escenarios pasan y atrapan 16 reglas rotas · {ocultas} escenarios ocultos"


# ---------------------------------------------------------------- 7 · avisos
def consulta(expr: str) -> list:
    from urllib.parse import quote

    st, d = pedir(f"{url('prometheus')}/api/v1/query?query={quote(expr)}", timeout=5)
    exige(st == 200, f"Prometheus no contesta ({st}): python mundo/procesos.py arrancar prometheus")
    return d["data"]["result"]


def c_avisos() -> str:
    arriba("prometheus")
    arriba("buzon")
    t0 = time.time()
    while True:                      # recién arrancado, todavía no hace su primera lectura
        _, d = pedir(url("prometheus") + "/api/v1/targets", timeout=5)
        if all(t["health"] == "up" for t in d["data"]["activeTargets"]) and len(d["data"]["activeTargets"]) == 2 or time.time() - t0 > 12:
            break
        time.sleep(1)
    malos = [f"{t['labels']['job']} ({t['lastError']})" for t in d["data"]["activeTargets"] if t["health"] != "up"]
    exige(not malos and len(d["data"]["activeTargets"]) == 2, f"Prometheus no está leyendo a {', '.join(malos) or 'la API y el medidor'}")
    _, d = pedir(url("prometheus") + "/api/v1/rules", timeout=5)
    cargadas = {r["name"]: r for g in d["data"]["groups"] for r in g["rules"]}
    exige(set(ALERTAS) <= set(cargadas), "Prometheus no tiene tus 8 alertas: python mundo/promtool.py cargar")
    r = comun.promtool("check", "config", "prometheus.yml")
    exige(r.returncode == 0, f"promtool check config: {(r.stdout + r.stderr).strip()[-300:]}")
    leida = metricas(pedir(url("prometheus") + "/metrics", crudo=True, timeout=5)[1])["prometheus_config_last_reload_success_timestamp_seconds"]
    escrita = max((OBS / x).stat().st_mtime for x in ("reglas.yml", "prometheus.yml"))
    exige(leida >= escrita - 1, "guardaste cambios en observabilidad/ que Prometheus no ha leído: python mundo/promtool.py cargar")
    exige(all(x["health"] != "err" for x in cargadas.values()), lambda: f"una regla da error al evaluarse: {next(x['lastError'] for x in cargadas.values() if x['health'] == 'err')}")
    _, d = pedir(url("prometheus") + "/api/v1/alertmanagers", timeout=5)
    exige(any(":9936/" in x["url"] for x in d["data"]["activeAlertmanagers"]), "Prometheus no le está avisando a nadie: falta el buzón en alerting")
    # lo que el medidor publica tiene que haber llegado: una regla sobre una métrica que no llega nunca suena
    publica = {k.split("{")[0] for k in metricas(pedir(url("medidor") + "/metrics", crudo=True, timeout=5)[1])} | {"rag_preguntas_total"}
    t0 = time.time()
    while True:
        llegan = {x["metric"]["__name__"] for x in consulta('{__name__=~"rag_.*"}')}
        if publica <= llegan or time.time() - t0 > 12:
            break
        time.sleep(1)
    exige(publica <= llegan, lambda: f"se publica y no llega a Prometheus: {', '.join(sorted(publica - llegan))}")
    while True:                      # una alerta recién arreglada tarda una lectura y una evaluación en apagarse
        st, b = pedir(url("buzon") + "/estado")
        ahora = [a["alerta"] for a in b["prendidas"] if a["nivel"] == "ahora"]
        if not ahora or time.time() - t0 > 40:
            break
        time.sleep(1)
    exige(not ahora, f"en el buzón está prendida {', '.join(ahora)}")
    otras = sorted({a["alerta"] for a in b["prendidas"]})
    return f"Prometheus lee la API y el medidor, corre tus 8 alertas y le avisa al buzón · {len(publica)} métricas llegan · " + (f"para mañana: {', '.join(otras)}" if otras else "nada prendido")


# ---------------------------------------------------------------- 8 · simulacro
def c_simulacro() -> str:
    d = leer_json(VIGILANCIA / "simulacro.json")
    exige(d, "todavía no lo corres: python mundo/simulacro.py (≈ 4 min)")
    exige(d["aviso_s"] is not None, "en el último simulacro nadie avisó: ninguna alerta «ahora» llegó al buzón")
    exige(d["aviso_s"] < d["plazo_s"], f"el aviso llegó a los {d['aviso_s']:.0f} s, después del plazo de {d['plazo_s']} s")
    exige(d["reglas"] == hashlib.sha256((OBS / "reglas.yml").read_bytes()).hexdigest()[:16], "cambiaste reglas.yml después del simulacro: córrelo otra vez")
    exige(d.get("aplicado_s"), "en el último simulacro la revocación no se aplicó después de arrancar el carril")
    return f"{d['alerta']} llegó a los {d['aviso_s']:.0f} s y la revocación quedó aplicada a los {d['aplicado_s']:.0f} s, dentro de los {d['plazo_s']} s"


CHECKS = {"mundo": c_mundo, "contar": c_contar, "atraso": c_atraso, "sonda": c_sonda, "fidelidad": c_fidelidad, "reglas": c_reglas,
          "avisos": c_avisos, "simulacro": c_simulacro}


def correr(nombres=None, silencio: bool = False) -> dict:
    out = {}
    for k in nombres or CHECKS:
        t = time.perf_counter()
        try:
            ok, msg = True, CHECKS[k]()
        except Falla as e:
            ok, msg = False, str(e)
        except NotImplementedError as e:
            ok, msg = False, f"todavía es el esqueleto ({e})"
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[k] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {k:<10} {msg}  ({time.perf_counter() - t:.1f} s)", flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
    return out


if __name__ == "__main__":
    os.chdir(RAIZ)
    pedidos = [a for a in sys.argv[1:] if not a.startswith("-")]
    malos = [p for p in pedidos if p not in CHECKS]
    if malos:
        sys.exit(f"✗ no conozco {', '.join(malos)}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    bien = sum(ok for ok, _ in r.values())
    print(f"\n{bien} de {len(r)}" + (" · todo listo" if bien == len(r) == len(CHECKS) else ""))
    sys.exit(0 if bien == len(r) else 1)
