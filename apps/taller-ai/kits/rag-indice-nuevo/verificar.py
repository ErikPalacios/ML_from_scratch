"""Revisa los criterios de «listo» de la estación, uno por check. No mueve tus alias ni toca tus índices: lo que
necesita romper lo rompe en una copia (.taller/verificar/).

    python verificar.py                  # todos (≈ 5 s)
    python verificar.py carril vivo      # algunos

Necesita el entorno virtual activo (source .venv/bin/activate). Los checks de carril, vivo, sombra, gate, publicar y
regreso miran además los procesos que ya deberían estar arriba en ese paso (python mundo/procesos.py estado).
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
TMP = RAIZ / ".taller" / "verificar"
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import CONFIG, CORRIDAS, INDICES, TOKENS, VIGENTE, alias as alias_json, escribir_json, leer_json, leer_jsonl, modelos_faltantes, version_llama  # noqa: E402
from mundo.procesos import pedir, salud, url, vivo as proceso_vivo  # noqa: E402

VIVA = "acl_viva.json"
ELENA, HUGO = "elena.cruz@marketplace.test", "hugo.salas@marketplace.test"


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


def candidato() -> str | None:
    return alias_json().get("c11-candidato", {}).get("actual")


def vigente() -> str | None:
    return alias_json().get("c11", {}).get("actual")


def post(cual: str, pregunta: str, persona: str, cache: bool = False) -> dict:
    llave = next(t for t, p in leer_json(TOKENS).items() if p == persona)
    h = {"Content-Type": "application/json", "Authorization": f"Bearer {llave}"} | ({} if cache else {"Cache-Control": "no-cache"})
    r = urllib.request.Request(url(cual) + "/v1/recuperar", json.dumps({"pregunta": pregunta}).encode(), h, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise Falla(f"la API {cual} contestó {e.code}: {e.read().decode(errors='replace')[:200]}")
    except OSError as e:
        raise Falla(f"la API {cual} no contesta en {url(cual)} ({e}): python mundo/procesos.py arrancar {cual}")


# ---------------------------------------------------------------- una copia del mundo para romper cosas
class Copia:
    """Los índices y la cola en una carpeta aparte, y los módulos del pipeline apuntando ahí mientras dura el with."""

    MODULOS = ("_comun", "alias", "construir", "buscar", "carril", "candidato", "vivo", "publicar")

    def __enter__(self):
        shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir(parents=True)
        self.indices, self.cola = TMP / "indices", TMP / "eventos.jsonl"
        self.indices.mkdir()
        self.antes, mods = [], []
        for m in self.MODULOS:         # primero todos: uno que se importe a la mitad se quedaría apuntando a la copia
            try:
                mods.append(importlib.import_module(m))
            except Exception as e:  # noqa: BLE001
                raise Falla(f"no puedo importar pipeline/{m}.py: {type(e).__name__}: {e}")
        for mod in mods:
            for k, v in (("INDICES", self.indices), ("ALIAS", self.indices / "alias.json"), ("COLA", self.cola)):
                if hasattr(mod, k):
                    self.antes.append((mod, k, getattr(mod, k)))
                    setattr(mod, k, v)
        return self

    def __exit__(self, *_):
        for mod, k, v in self.antes:
            setattr(mod, k, v)

    def eventos(self, evs: list[dict]) -> None:
        self.cola.write_text("".join(json.dumps(e) + "\n" for e in evs))

    def indice(self, nombre: str, cursor: int | None = 0) -> None:
        origen = INDICES / (vigente() or VIGENTE)
        exige(origen.exists(), f"no está {origen.relative_to(RAIZ)}/, el índice del alias c11: python mundo/crear.py")
        shutil.copytree(origen, self.indices / nombre, ignore=shutil.ignore_patterns(VIVA))
        m = leer_json(self.indices / nombre / "manifiesto.json")
        escribir_json(self.indices / nombre / "manifiesto.json", m | {"nombre": nombre})
        if cursor is not None:
            escribir_json(self.indices / nombre / VIVA, {"cursor": cursor, "docs": {}})

    def viva(self, nombre: str) -> dict:
        return leer_json(self.indices / nombre / VIVA)


def ev(n: int, doc: str, acl: list, seg: int) -> dict:
    t = datetime(2026, 11, 24, 12, tzinfo=timezone.utc) + timedelta(seconds=seg)
    return {"n": n, "fuente": "x", "doc_id": doc, "acl": acl, "que": "prueba", "ocurrio": t.isoformat(timespec="milliseconds")}


A, B, C3 = [["user:a@x.test"]], [["user:b@x.test"]], [["user:c@x.test"]]


# ---------------------------------------------------------------- los checks
def c_mundo() -> str:
    exige(sys.version_info >= (3, 12), "hace falta Python 3.12 o más nuevo")
    for m in ("onnxruntime", "numpy", "tokenizers", "yaml", "fastapi", "uvicorn"):
        modulo(m)
    v, linea = version_llama()
    exige(v >= (1, 1, 0), f"hace falta llama-server 1.1.0 o más nuevo (hay: {linea or 'ninguno'}): brew install llama.cpp")
    malos = modelos_faltantes()
    exige(not malos, f"faltan modelos o no son los del catálogo: {', '.join(malos)}: python mundo/modelos.py")
    exige(alias_json().get("c11"), "no hay alias c11: python mundo/crear.py")
    construir = modulo("construir")
    p = construir.revisar(vigente())
    exige(not p, lambda: p[0])
    return f"los cinco modelos · llama-server {'.'.join(map(str, v))} · c11 → {vigente()}"


def c_carril() -> str:
    carril = modulo("carril")
    e0 = {"cursor": 1, "docs": {}}
    evs = [ev(1, "d:0", A, 0), ev(2, "d:1", A, 10), ev(3, "d:1", B, 5), ev(4, "d:2", B, 20)]
    est, ap = llamar(carril.poner_al_dia, e0, evs)
    exige(e0 == {"cursor": 1, "docs": {}}, "poner_al_dia cambió el estado que recibió: tiene que devolver otro")
    exige("d:0" not in est["docs"], "poner_al_dia aplicó un aviso que ya estaba contado (n ≤ cursor)")
    exige(est["docs"].get("d:1", {}).get("acl") == A, "llegaron en desorden dos avisos del mismo documento y ganó el que ocurrió antes: gana el más nuevo por «ocurrio»")
    exige(est["cursor"] == 4 and [e["n"] for e in ap] == [2, 4], lambda: f"cursor {est['cursor']} y aplicados {[e['n'] for e in ap]}: esperaba 4 y [2, 4]")
    with Copia() as c:
        for n in ("ix-vigente", "ix-candidato", "ix-anterior"):
            c.indice(n, 0)
        c.indice("ix-sin-carril", None)
        escribir_json(c.indices / "alias.json", {"c11": {"actual": "ix-vigente", "anterior": "ix-anterior", "historial": []}})
        c.eventos(evs)
        exige(llamar(carril.inscritos) == ["ix-anterior", "ix-candidato", "ix-vigente"], lambda: f"inscritos() da {carril.inscritos()}: son los que tienen acl_viva.json")
        exige(llamar(carril.atraso, "ix-candidato") == 4, "atraso() no cuenta los avisos que faltan")
        espera_error(carril.atraso, ValueError, "atraso de un índice sin inscribir", "ix-sin-carril")
        llamar(carril.pasada)
        for n in ("ix-vigente", "ix-candidato", "ix-anterior"):
            exige(c.viva(n)["cursor"] == 4, f"prueba con tres índices en una copia: después de una pasada, el {n.removeprefix('ix-')} se quedó en el aviso {c.viva(n)['cursor']} de 4: una revocación tiene que llegar a todos los índices vivos (config carril.indices)")
        antes = (c.indices / "ix-vigente" / VIVA).stat().st_mtime_ns
        lineas = len(leer_jsonl(c.indices / "carril.jsonl"))
        exige(not any(llamar(carril.pasada).values()) and (c.indices / "ix-vigente" / VIVA).stat().st_mtime_ns == antes, "una segunda pasada sin avisos nuevos volvió a escribir")
        exige(lineas == 9, f"carril.jsonl tiene {lineas} líneas: una por aviso aplicado y por índice (son 9)")
        ap = llamar(carril.inscribir, "ix-sin-carril", 1)
        exige(c.viva("ix-sin-carril")["cursor"] == 4 and [e["n"] for e in ap] == [2, 4], "inscribir(nombre, 1) tiene que aplicar los avisos 2 y 4 antes de escribir el archivo")
        llamar(carril.inscribir, "ix-sin-carril", 2)
        exige(c.viva("ix-sin-carril")["docs"].get("d:1", {}).get("acl") == A, "inscribir(nombre, 2): el aviso 3 ocurrió antes que el 2, que la foto ya traía, y le ganó. inscribir tiene que guardar la hora de los avisos que ya venían en el corpus")
        exige(llamar(carril.aplicar, "ix-que-ya-no-esta") == [], "aplicar() a un índice que acaban de retirar tiene que devolver []: si truena, el carril se cae para todos")
    ok, que = salud("carril")
    exige(ok, f"el proceso del carril no está vivo ({que}): python mundo/procesos.py arrancar carril")
    atrasos = {n: llamar(carril.atraso, n) for n in llamar(carril.inscritos)}
    if any(atrasos.values()):
        time.sleep(2 * cfg()["carril"]["cada_s"] + 1)
        atrasos = {n: carril.atraso(n) for n in carril.inscritos()}
    exige(not any(atrasos.values()), lambda: "atrasados: " + ", ".join(f"{n} ({k} avisos)" for n, k in atrasos.items() if k))
    tarde = [(datetime.fromisoformat(f["aplicado"]) - datetime.fromisoformat(f["ocurrio"])).total_seconds()
             for f in leer_jsonl(INDICES / "carril.jsonl") if f["indice"] == vigente() and f["ocurrio"] > "2026-11-25"]
    return f"{len(atrasos)} índice(s) al día" + (f" · en el vigente, el último aviso tardó {tarde[-1]:.1f} s" if tarde else "")


def c_candidato() -> str:
    cand = modulo("candidato")
    carril = modulo("carril")
    import _comun
    import construir

    with Copia() as c:
        c.indice("ix-vigente", 9)
        escribir_json(c.indices / "alias.json", {"c11": {"actual": "ix-vigente", "anterior": None, "historial": []}})
        c.eventos([ev(1, "d:0", A, 0), ev(2, "d:0", A, 1), ev(3, "wiki:1001", A, 2)])
        real, corpus_real = construir.construir, _comun.corpus

        def falso(clave=None, nombre=None):                 # construye «rápido» y, a la mitad, llega otro aviso
            falso.clave = clave
            nombre = nombre or "ix-nuevo"
            c.indice(nombre, None)
            m = leer_json(c.indices / nombre / "manifiesto.json")
            escribir_json(c.indices / nombre / "manifiesto.json", m | {"corpus": falso.version})
            with open(c.cola, "a") as f:
                f.write(json.dumps(ev(4, "wiki:1002", B, 3)) + "\n")
            return nombre

        falso.version = corpus_real()["version"]
        construir.construir = falso
        quien = [(m, getattr(m, "construir")) for m in (cand,) if callable(getattr(m, "construir", None))]
        for m, _ in quien:
            m.construir = falso
        try:
            nombre, ap = llamar(cand.preparar)
            exige(falso.clave == cfg()["candidato"]["modelo"], f"construyó con {falso.clave}: el modelo sale de config candidato.modelo")
            exige((c.indices / nombre / VIVA).exists(), "el índice nuevo no quedó inscrito en el carril (falta acl_viva.json)")
            v = c.viva(nombre)
            exige({"wiki:1001", "wiki:1002"} <= set(v["docs"]), lambda: f"el índice nuevo solo tiene {sorted(v['docs']) or 'nada'}: le faltan avisos posteriores a la foto del corpus (la cuenta empieza en corpus()['cola'], no en el último de la cola)")
            exige([e["n"] for e in ap] == [3, 4] and v["cursor"] == 4, lambda: f"aplicó los avisos {[e['n'] for e in ap]} y quedó en el {v['cursor']}: el corpus ya traía hasta el 2, así que son el 3 y el 4")
            al = leer_json(c.indices / "alias.json")
            exige(al.get("c11-candidato", {}).get("actual") == nombre, "el alias del candidato no apunta al índice nuevo")
            exige(al["c11"]["actual"] == "ix-vigente", "movió el alias de las personas (c11): el candidato todavía no pasa ninguna prueba")
            shutil.rmtree(c.indices / nombre)
            falso.version = "corpus-de-manana"
            espera_error(cand.preparar, RuntimeError, "el corpus cambió a media construcción")
            exige(not (c.indices / "ix-nuevo").exists(), "el corpus cambió a media construcción y el índice quedó ahí: hay que borrarlo")
        finally:
            construir.construir = real
            for m, f in quien:
                m.construir = f
    n = candidato()
    exige(n, "todavía no hay candidato: python mundo/tarde.py")
    p = construir.revisar(n)
    exige(not p, lambda: p[0])
    man, base = leer_json(INDICES / n / "manifiesto.json"), leer_json(INDICES / VIGENTE / "manifiesto.json") or {}
    exige(man["modelo"]["clave"] == cfg()["candidato"]["modelo"], f"{n} es de {man['modelo']['clave']}, no de {cfg()['candidato']['modelo']}")
    exige((INDICES / n / VIVA).exists(), f"{n} no está inscrito en el carril")
    return f"{n}: {man['n']} chunks, {man['dimension']} dimensiones" + (f" (el de antes, {base['dimension']})" if base else "") + f" · en el aviso {leer_json(INDICES / n / VIVA)['cursor']}"


class _Rec:
    """Un recuperador de mentira: sirve para ver qué hace tu Vivo sin cargar modelos."""

    def __init__(self, nombre):
        self.buscador = type("B", (), {"nombre": nombre})()
        self.preguntas = []

    def recuperar(self, pregunta, persona, modo="completo"):
        self.preguntas.append((pregunta, persona))
        return {"top": [], "pool": 0, "ms": {"buscar": 0, "reranker": 0}}


def c_vivo() -> str:
    vivo = modulo("vivo")
    abiertos, puerta = [], threading.Event()
    puerta.set()

    def abrir(nombre):
        puerta.wait(10)
        abiertos.append(nombre)
        if nombre == "ix-malo":
            raise ValueError("no se deja abrir")
        abrir.ultimo = _Rec(nombre)
        return abrir.ultimo

    with Copia() as c:
        poner = lambda n: escribir_json(c.indices / "alias.json", {"c11": {"actual": n, "anterior": None, "historial": []}})  # noqa: E731
        poner("ix-1")
        v = llamar(vivo.Vivo, "c11", abrir)
        exige(v.tomar() is None and not abiertos, "Vivo() abrió algo al crearse: eso lo hace revisar()")
        exige(llamar(v.revisar) == "cambio" and v.tomar().buscador.nombre == "ix-1", "la primera revisión no dejó sirviendo el índice del alias")
        exige(abrir.ultimo.preguntas, "sirvió con un índice sin estrenar: hay que calentarlo con config vivo.calentar antes del cambio")
        exige(llamar(v.revisar) == "igual" and abiertos == ["ix-1"], "volvió a abrir un índice que ya estaba sirviendo")
        en_curso = v.tomar()
        poner("ix-2")
        puerta.clear()
        r = []
        h = threading.Thread(target=lambda: r.append(v.revisar()))
        h.start()
        time.sleep(0.2)
        t = time.perf_counter()
        sirve = v.tomar()
        exige(sirve is en_curso and time.perf_counter() - t < 0.05, "mientras abre el nuevo, tomar() tiene que seguir dando el viejo y sin esperar")
        puerta.set()
        h.join(5)
        exige(r == ["cambio"] and v.tomar().buscador.nombre == "ix-2", "abrió el nuevo y no cambió")
        exige(en_curso.buscador.nombre == "ix-1", "tocó el recuperador que una petición estaba usando")
        poner("ix-1")
        exige(llamar(v.revisar) == "cambio" and v.tomar() is en_curso and abiertos == ["ix-1", "ix-2"], "al regresar al anterior lo volvió a abrir: tiene que seguir abierto")
        poner("ix-malo")
        exige(llamar(v.revisar) == "error" and v.tomar() is en_curso, "el índice nuevo no se dejó abrir y soltó el que servía")
        e = llamar(v.estado)
        exige(e["error"] and "no se deja abrir" in e["error"] and e["alias_dice"] == "ix-malo" and e["sirviendo"] == "ix-1", lambda: f"estado() no cuenta el problema: {e}")
        n = len(abiertos)
        exige(llamar(v.revisar) == "error" and len(abiertos) == n, "reintenta en cada vuelta abrir un índice que ya falló y no ha cambiado")
        poner("ix-1")
        exige(llamar(v.revisar) == "igual" and v.estado()["error"] is None, "el alias volvió al que sirve y el error sigue ahí")
        escribir_json(c.indices / "ix-2" / "manifiesto.json", {"nombre": "ix-2", "otra": "vez"})
        poner("ix-2")
        exige(llamar(v.revisar) == "cambio" and abiertos[-1] == "ix-2", "alguien rehízo el índice anterior con el mismo nombre y usó el que tenía en memoria: hay que abrirlo otra vez si cambió su manifiesto")
    # la API de verdad
    st, d = pedir(url("azul") + "/listo")
    exige(st, f"la API azul no contesta: python mundo/procesos.py arrancar azul ({d.get('error')})")
    i = d["indice"]
    exige(i["sirviendo"] == vigente(), lambda: f"el alias c11 dice {vigente()} y la API azul contesta con {i['sirviendo']}: {i['error'] or 'todavía no lo ve'}")
    api = importlib.import_module("api")
    ch = api.Cache()
    exige(ch.llave("¿a?", ELENA, "ix-1") != ch.llave("¿a?", ELENA, "ix-2"), "la llave de la cache no distingue el índice (config api.cache.clave): después del cambio se servirían los resultados del índice de antes")
    exige(ch.llave("¿a?", ELENA, "ix-1") != ch.llave("¿a?", HUGO, "ix-1"), "la llave de la cache no distingue a la persona")
    return f"cambia sin soltar el que sirve · la azul sirve {i['sirviendo']} · la cache separa por índice"


def c_sombra() -> str:
    sombra = modulo("sombra")
    x = llamar(sombra.comparar, ["a", "b", "c", "d"], ["a", "c", "e", "f"])
    exige(x == {"solape": 0.5, "primero": True, "entran": ["e", "f"], "salen": ["b", "d"]}, lambda: f"comparar() da {x}")
    exige(llamar(sombra.comparar, [], [])["solape"] == 1.0 and llamar(sombra.comparar, ["a"], [])["solape"] == 0.0, "comparar() con listas vacías")
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)
    f = TMP / "comparaciones.jsonl"
    puerta = threading.Event()

    def verde(pregunta, llave):
        puerta.wait(20)
        if pregunta == "truena":
            raise OSError("verde caída")
        return {"indice": "ix-verde", "top": ["wiki:1001#000", "drive:d04#000"], "ms": 5.0}

    s = llamar(sombra.Sombra, verde, f, 3)
    t = time.perf_counter()
    r = [llamar(s.ofrecer, q, "llave-secreta", ELENA, "ix-azul", ["wiki:1001#000"]) for q in ("uno", "dos", "truena", "cuatro", "cinco", "seis")]
    exige(time.perf_counter() - t < 0.5, "ofrecer() esperó a la API verde: la persona no puede pagar por la sombra")
    exige(not all(r) and sum(r) in (3, 4), f"con la verde trabada y lugar para 3, ofrecer() aceptó {sum(r)} de 6: cuando la cola se llena, la copia se tira")
    puerta.set()
    fin = time.time() + 10
    while time.time() < fin and sum(s.contadores()[k] for k in ("comparadas", "errores", "tiradas")) < 6:
        time.sleep(0.05)
    k = s.contadores()
    exige(k["ofrecidas"] == 6 and k["errores"] == 1 and k["comparadas"] == sum(r) - 1, lambda: f"los contadores no cuadran: {k}")
    time.sleep(0.2)
    filas = leer_jsonl(f)
    exige("llave-secreta" not in f.read_text(), "la llave de la persona quedó escrita en comparaciones.jsonl")
    exige(all(y["fugas"] == ["drive:d04#000"] for y in filas if not y["error"]), "Elena no puede ver «Sueldos 2026» y la sombra no lo marcó como fuga (_comun.acl_de_hoy)")
    m = llamar(sombra.resumen, "ix-azul", "ix-verde", f)
    exige(not m["pasa"] and m["fugas"] == k["comparadas"] and m["errores"] == 1, lambda: f"resumen() con fugas y errores dice {m}")
    buenas = [{"pregunta": str(i), "persona": ELENA, "azul": {"indice": "ix-azul", "top": ["a"]}, "verde": {"indice": "ix-verde", "top": ["a"], "ms": 1.0}, "error": None, "fugas": [], "solape": 1.0, "primero": True} for i in range(cfg()["sombra"]["minimo"])]
    f.write_text("".join(json.dumps(y) + "\n" for y in buenas))
    exige(llamar(sombra.resumen, "ix-azul", "ix-verde", f)["pasa"], "resumen() no deja pasar una sombra limpia")
    exige(not llamar(sombra.resumen, "ix-azul", "otro", f)["pasa"], "resumen() mezcló comparaciones de otro índice")
    f.write_text("".join(json.dumps(y | {"solape": 0.2}) + "\n" for y in buenas))
    exige(not llamar(sombra.resumen, "ix-azul", "ix-verde", f)["pasa"], "resumen() dejó pasar un índice que casi no coincide (sombra.solape_min)")
    n = candidato()
    exige(n, "todavía no hay candidato")
    de = VIGENTE if vigente() == n else vigente()
    m = llamar(sombra.resumen, de, n)
    exige(m["pasa"], lambda: f"la sombra de {de} → {n} no pasa: {' · '.join(m['motivos'])}")
    return f"no espera, no falla, no guarda llaves · {m['n']} comparadas, coinciden en {m['solape']:.0%}, 0 fugas"


def c_gate() -> str:
    n = candidato()
    exige(n, "todavía no hay candidato")
    st, d = pedir(url("verde") + "/listo", timeout=5)
    exige(st == 200, f"la API verde no está lista ({(d.get('indice') or {}).get('error') or d.get('error') or st}): python mundo/procesos.py arrancar verde")
    cual = cfg()["evals"]["api"]
    r = post(cual if cual in ("azul", "verde") else "verde", "¿En qué horario atiende soporte por teléfono?", ELENA)
    exige(cual == "verde", f"el examen le pregunta a la API {cual} (config evals.api), que contesta con {r['indice']}: la candidata es la verde")
    exige(r["indice"] == n, f"la API verde contesta con {r['indice']}, no con {n}")
    base = (CORRIDAS / "VIGENTE").read_text().strip() if (CORRIDAS / "VIGENTE").exists() else None
    exige(base, "no hay base promovida: python pipeline/correr.py base --api azul, juez.py base y gate.py promover base")
    de = [(m["fecha"], p.parent.name) for p in CORRIDAS.glob("*/manifiesto.json") if (m := leer_json(p)).get("indice") == [n] and (p.parent / "gate.json").exists()]
    exige(de, f"ninguna corrida del examen contestada por {n} ha pasado por el gate")
    g = leer_json(CORRIDAS / max(de)[1] / "gate.json")
    exige(g["pasa"], lambda: f"corridas/{g['candidata']} no pasa el gate: " + "; ".join(x["detalle"] for x in g["reglas"] if not x["pasa"]))
    return f"corridas/{g['candidata']} la contestó {n} y pasa contra {g['base']}"


def c_publicar() -> str:
    pub = modulo("publicar")
    import construir

    with Copia() as c:
        c.indice("ix-azul", 0)
        c.indice("ix-verde", 0)
        c.eventos([])
        al = {"c11": {"actual": "ix-azul", "anterior": None, "historial": []}, "c11-candidato": {"actual": "ix-verde", "anterior": None, "historial": []}}
        escribir_json(c.indices / "alias.json", al)
        actual = lambda: leer_json(c.indices / "alias.json")["c11"]["actual"]  # noqa: E731
        corr = TMP / "corridas"
        for nombre, ix, base in (("buena", ["ix-verde"], "base"), ("de-la-azul", ["ix-azul"], "base"), ("mezclada", ["ix-azul", "ix-verde"], "base"), ("vieja", ["ix-verde"], "otra")):
            escribir_json(corr / nombre / "manifiesto.json", {"fecha": "2026-11-24T18:00:00-06:00", "indice": ix})
            escribir_json(corr / nombre / "gate.json", {"pasa": True, "base": base, "reglas": []})
        (corr / "VIGENTE").write_text("base\n")
        sombra_ok = {"pasa": True, "n": 60, "solape": 0.8, "motivos": []}
        import sombra

        guardado = (pub.CORRIDAS, sombra.resumen, pub.servir, pub.humo)
        pub.CORRIDAS, pub.servir, pub.humo = corr, (lambda n, s: 12.0), (lambda n: (5, 5))
        sombra.resumen = lambda a, v, archivo=None: sombra_ok
        try:
            r = llamar(pub.requisitos, "ix-verde", "buena")
            exige([x["requisito"] for x in r] == ["indice", "carril", "sombra", "gate"] and all(x["pasa"] for x in r), lambda: f"con todo en orden, requisitos() dice {r}")
            for corrida, que in (("de-la-azul", "un examen que contestó el índice vigente"), ("mezclada", "un examen que contestaron dos índices"), ("vieja", "un examen comparado contra otra base")):
                espera_error(pub.publicar, ValueError, f"publicar con {que}", "ix-verde", corrida)
            c.eventos([ev(1, "wiki:1001", A, 0)])
            espera_error(pub.publicar, ValueError, "publicar un índice al que le falta un aviso de permisos", "ix-verde", "buena")
            c.eventos([])
            sombra.resumen = lambda a, v, archivo=None: sombra_ok | {"pasa": False, "motivos": ["x"]}
            espera_error(pub.publicar, ValueError, "publicar sin que pase la sombra", "ix-verde", "buena")
            sombra.resumen = lambda a, v, archivo=None: sombra_ok
            exige(actual() == "ix-azul", "un requisito no pasó y el alias se movió")
            pub.humo = lambda n: (1, 5)
            espera_error(pub.publicar, RuntimeError, "la prueba de humo salió mal", "ix-verde", "buena")
            exige(actual() == "ix-azul", "la prueba de humo salió mal y no regresó al índice de antes")

            def no_llega(n, s):
                if n == "ix-verde":
                    raise TimeoutError("no llegó")
                return 1.0

            pub.servir, pub.humo = no_llega, (lambda n: (5, 5))
            espera_error(pub.publicar, RuntimeError, "la API nunca sirvió el índice nuevo", "ix-verde", "buena")
            exige(actual() == "ix-azul", "la API nunca sirvió el nuevo y el alias se quedó ahí")
            def truena(n):
                raise ValueError("la API contestó algo que no es JSON")

            pub.servir, pub.humo = (lambda n, s: 12.0), truena
            espera_error(pub.publicar, RuntimeError, "la prueba de humo tronó", "ix-verde", "buena")
            exige(actual() == "ix-azul", "la prueba de humo tronó y el alias se quedó en el índice nuevo: pase lo que pase después de moverlo, se regresa")
            exige(leer_json(c.indices / "alias.json")["c11"]["anterior"] is None, "después de un regreso automático, el índice que falló quedó como «anterior»: el próximo volver() llevaría a las personas a él (alias.deshacer)")
            pub.humo = lambda n: (5, 5)
            llamar(pub.publicar, "ix-verde", "buena")
            exige(actual() == "ix-verde", "con todo en orden, el alias no se movió")
            c.eventos([ev(1, "wiki:1001", A, 0)])
            llamar(pub.volver)
            exige(actual() == "ix-azul" and c.viva("ix-azul")["cursor"] == 1, "volver() regresó a un índice sin aplicarle los avisos pendientes")
            acc = [x["accion"] for x in leer_jsonl(c.indices / "publicaciones.jsonl")]
            exige(acc == ["regreso_automatico"] * 3 + ["publicar", "volver"], lambda: f"publicaciones.jsonl anotó {acc}")
            for n, que in (("ix-azul", "el que sirve"), ("ix-verde", "el anterior")):
                espera_error(pub.retirar, ValueError, f"retirar {que}", n)
            c.indice("ix-viejo", 0)
            llamar(pub.retirar, "ix-viejo")
            exige(not (c.indices / "ix-viejo").exists(), "retirar() no borró el índice que nadie usa")
        finally:
            pub.CORRIDAS, sombra.resumen, pub.servir, pub.humo = guardado
    n = candidato()
    exige(n and vigente() == n, f"c11 todavía apunta a {vigente()}: python pipeline/publicar.py publicar")
    hechas = [x for x in leer_jsonl(INDICES / "publicaciones.jsonl") if x["accion"] == "publicar" and x["a"] == n]
    exige(hechas, f"c11 apunta a {n}, pero nadie lo publicó (indices/publicaciones.jsonl): alguien movió el alias a mano")
    r = post("azul", "¿En qué horario atiende soporte por teléfono?", ELENA)
    exige(r["indice"] == n, f"la API azul contesta con {r['indice']}, no con {n}")
    return f"sin un requisito no publica, con mal humo regresa sola · las personas usan {n}"


def c_regreso() -> str:
    import construir

    x = alias_json().get("c11", {})
    ant = x.get("anterior")
    exige(ant, "c11 no tiene índice anterior: todavía no se publica nada")
    p = construir.revisar(ant)
    exige(not p, lambda: f"no hay a dónde regresar: {p[0]}")
    carril = modulo("carril")
    n = llamar(carril.atraso, ant)
    if n:
        time.sleep(2 * cfg()["carril"]["cada_s"] + 1)
        n = carril.atraso(ant)
    exige(n == 0, f"al índice anterior ({ant}) le falta(n) {n} aviso(s) de permisos: quien mueva el alias a él regresa accesos ya revocados")
    from _comun import acl_de_hoy, directorio, principals, puede_ver
    from buscar import Buscador, modelo_de_consulta

    b = Buscador(ant, modelo_de_consulta(ant))
    verdad, d = acl_de_hoy(), directorio()
    for persona in d["personas"]:
        ps = principals(persona, d)
        de_mas = [c for c, ok in zip(b.ids, b.visibles(persona)) if ok and not puede_ver(verdad[c], ps)]
        exige(not de_mas, lambda: f"con {ant}, {persona} vería {de_mas[0]}, que ya no puede ver")
    vueltas = [y for y in leer_jsonl(INDICES / "publicaciones.jsonl") if y["accion"] == "volver"]
    exige(vueltas, "nunca has probado el regreso: python pipeline/publicar.py volver (y publicar otra vez)")
    return f"{ant} sano, al día y con los permisos de hoy para {len(d['personas'])} personas · el último regreso tardó {vueltas[-1]['ms'] / 1000:.2f} s"


CHECKS = {"mundo": c_mundo, "carril": c_carril, "candidato": c_candidato, "vivo": c_vivo, "sombra": c_sombra, "gate": c_gate,
          "publicar": c_publicar, "regreso": c_regreso}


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
