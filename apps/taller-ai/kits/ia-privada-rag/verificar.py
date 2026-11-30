"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tus archivos, tus claves ni tus
motores (api, respaldo y registro le mandan unas preguntas al gateway y a tu API, como lo haría la app de chat).

    python verificar.py                    # todos (≈ 1 min: registro espera a que el gateway escriba su registro)
    python verificar.py gateway claves     # algunos

Corre con el Python del entorno (source .venv/bin/activate). Los motores son llama-server de verdad (Qwen3 1.7B y
0.6B) y el gateway es LiteLLM 1.111.0 de verdad, todos dentro de la zona (sandbox-exec, sin salida a internet).
"""
from __future__ import annotations

import importlib
import json
import math
import secrets
import signal
import sys
import time
import urllib.error
from datetime import datetime, timedelta, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (GATEWAY_ENV, GATEWAY_LOG, GATEWAY_YAML, LITELLM_VERSION, MODELO_DE, MOTORES, PG, PIEZAS, RAG_ENV, RESULTADOS,  # noqa: E402
                         SALIDAS, TOKENS, VIGENTE, ZONA, escucha, gateway_url, gw, leer_env, leer_json, maestra, mensaje, modelos_faltantes,
                         motor_vivo, motores_env, peticion, version_llama, vigente)

PRESUPUESTO_MS = 20                    # la ficha: ≈ 20 ms de red y gateway
PREGUNTA = ("G-001", "ana.ruiz@marketplace.test", "¿En qué horario atiende soporte por teléfono?")   # del golden set (test)
PREGUNTAS_API = [PREGUNTA, ("G-010", "ana.ruiz@marketplace.test", "¿Qué productos no se pueden devolver?")]


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    try:
        return importlib.reload(importlib.import_module(nombre))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar {nombre}: {e}")


def llamar(fn, *a, segundos: int = 120, **k):
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    except SystemExit as e:
        raise Falla(str(e.code))
    finally:
        signal.alarm(0)


def p_rango(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


def yaml_gateway() -> dict:
    import yaml

    exige(GATEWAY_YAML.exists(), "falta gateway.yaml (paso 1)")
    try:
        c = yaml.safe_load(GATEWAY_YAML.read_text()) or {}
    except yaml.YAMLError as e:
        raise Falla(f"gateway.yaml no es YAML válido: {str(e).splitlines()[0]}")
    exige(c.get("model_list"), "gateway.yaml todavía es el esqueleto: falta model_list (paso 1)")
    return c


def env_gateway() -> dict:
    e = leer_env(GATEWAY_ENV)
    vacias = [k for k in ("LITELLM_MASTER_KEY", "DATABASE_URL", "VLLM_CLAVE", "GATEWAY_URL") if not e.get(k)]
    exige(not vacias, f"gateway.env: faltan {', '.join(vacias)} (paso 1)")
    return e


def rag_env() -> dict:
    r = leer_env(RAG_ENV)
    exige(r.get("CLAVE"), "falta rag.env (o su CLAVE): python pipeline/claves.py (paso 2)")
    return r


def directo_gw(ruta: str, cuerpo=None, clave=None, timeout: float = 120):
    try:
        return gw(ruta, cuerpo, clave, timeout)
    except OSError as err:
        raise Falla(f"el gateway no contesta en {gateway_url()} ({getattr(err, 'reason', err)}): python mundo/gateway.py arrancar (y mira su log)")


def motor(n: str, ruta: str, cuerpo=None):
    e = motores_env()
    try:
        return peticion(f"http://127.0.0.1:{e[f'{n.upper()}_PUERTO']}{ruta}", cuerpo, e["VLLM_CLAVE"], timeout=30)
    except OSError:
        raise Falla(f"el motor {n} no contesta: python mundo/motores.py estado")


def preguntar_api(persona: str, pregunta: str) -> dict:
    """Una pregunta a la API como la app de chat: {"fuentes": …, "fin": … o "error": …}."""
    from mundo.api import url
    from sse import preguntar

    llave = {p: t for t, p in (leer_json(TOKENS, {}) or {}).items()}[persona]
    ev = {}
    try:
        for _, nombre, d in preguntar(f"{url()}/v1/ask", llave, pregunta, timeout=180):
            ev[nombre] = d
    except urllib.error.HTTPError as e:
        raise Falla(f"la API contestó HTTP {e.code}: {e.read().decode()[:200]}")
    except urllib.error.URLError as e:
        raise Falla(f"la API no contesta ({e.reason}): python mundo/api.py arrancar")
    return ev


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige((3, 10) <= sys.version_info[:2] < (3, 16), f"Python {sys.version.split()[0]}: LiteLLM 1.111.0 pide de 3.10 a 3.15")
    try:
        v = version("litellm")
    except PackageNotFoundError:
        raise Falla("LiteLLM no está en este Python: source .venv/bin/activate && pip install -r requirements.txt")
    exige(v == LITELLM_VERSION, f"LiteLLM {v}: el kit fija {LITELLM_VERSION} (pip install -r requirements.txt)")
    exige((RAIZ / ".taller" / "prisma").exists(), "falta generar el cliente de la base: python mundo/preparar.py")
    vl, linea = version_llama()
    exige(vl and vl >= (1, 1, 0), f"llama-server {linea or 'no está'}: hace falta 1.1.0 o más nuevo (brew install llama.cpp)")
    malos = modelos_faltantes()
    exige(not malos, f"modelos que faltan o no son los del catálogo: {', '.join(malos)}: python mundo/modelos.py")
    exige(vigente() == VIGENTE and TOKENS.exists(), "falta el mundo del RAG (almacén e índice): python mundo/crear.py")
    exige(ZONA.exists(), "falta mundo/red/zona.sb (la zona)")
    exige(escucha(PG["puerto"]), f"Postgres no contesta en 127.0.0.1:{PG['puerto']} (contenedor {PG['contenedor']}): python mundo/motores.py arrancar (con Docker Desktop abierto)")
    e, sirven = motores_env(), []
    for n in MOTORES:
        exige(motor_vivo(n), f"el motor {n} no contesta: python mundo/motores.py arrancar")
        st, d, _ = motor(n, "/v1/models")
        ids = [m["id"] for m in d.get("data", [])] if st == 200 else []
        exige(e[f"{n.upper()}_ALIAS"] in ids, f"el motor {n} sirve {ids or st}; motores.env dice {e[f'{n.upper()}_ALIAS']}")
        sirven.append(f"{n} ({e[f'{n.upper()}_ALIAS']}) en :{e[f'{n.upper()}_PUERTO']}")
    return f"Python {sys.version.split()[0]} · LiteLLM {v} · llama-server {'.'.join(map(str, vl))} · 5 modelos con su sha256 · índice {VIGENTE} · Postgres en :{PG['puerto']} · motores: {', '.join(sirven)}"


def check_entorno() -> str:
    e = env_gateway()
    m = e["LITELLM_MASTER_KEY"]
    exige(m.startswith("sk-") and len(m) >= 20, "LITELLM_MASTER_KEY: tiene que empezar con sk- y tener 20 caracteres o más (es la llave de todo)")
    u = urlparse(e["DATABASE_URL"])
    exige(u.scheme.startswith("postgres") and u.hostname in ("127.0.0.1", "localhost") and u.port == PG["puerto"] and u.path == f"/{PG['base']}",
          f"DATABASE_URL: tiene que ser el Postgres del despacho, postgresql://{PG['usuario']}:…@127.0.0.1:{PG['puerto']}/{PG['base']}")
    exige(e["VLLM_CLAVE"] == motores_env().get("VLLM_CLAVE"), "VLLM_CLAVE no es la clave de los motores (la de motores.env)")
    exige(e["GATEWAY_URL"] == "http://127.0.0.1:4000", f"GATEWAY_URL={e['GATEWAY_URL']}: en tu Mac, http://127.0.0.1:4000 (solo esta máquina, el puerto de LiteLLM)")
    exige(e.get("LITELLM_LOCAL_MODEL_COST_MAP", "").lower() == "true",
          "LITELLM_LOCAL_MODEL_COST_MAP: tiene que ser True. Sin ella LiteLLM intenta bajar de GitHub su tabla de precios cada vez que arranca")
    exige(e.get("LITELLM_OFFLINE_MODE", "").lower() == "true", "LITELLM_OFFLINE_MODE: tiene que ser true (nada de lo que LiteLLM busca solo en internet)")
    extra = " · telemetría vetada" if e.get("LITELLM_TELEMETRY_DISABLED", "").lower() == "true" else ""
    return f"clave maestra sk-… de {len(m)} caracteres · Postgres del despacho · gateway en {e['GATEWAY_URL']} · sin internet (OFFLINE_MODE y COST_MAP local){extra}"


def check_gateway() -> str:
    c, e = yaml_gateway(), motores_env()
    nombres = [d.get("model_name") for d in c["model_list"]]
    for n in MOTORES:
        ds = [d for d in c["model_list"] if d.get("model_name") == MODELO_DE[n]]
        exige(len(ds) == 1, f"{MODELO_DE[n]} aparece {len(ds)} veces en model_list: en el despacho en miniatura es un despliegue")
        lp, mi = ds[0].get("litellm_params", {}), ds[0].get("model_info") or {}
        base = f"http://127.0.0.1:{e[f'{n.upper()}_PUERTO']}/v1"
        exige(lp.get("model") == f"openai/{e[f'{n.upper()}_ALIAS']}" and lp.get("api_base") == base,
              f"{MODELO_DE[n]}: model={lp.get('model')}, api_base={lp.get('api_base')}; tiene que ser openai/{e[f'{n.upper()}_ALIAS']} en {base} (el motor {n})")
        exige(mi.get("id") == n, f"{MODELO_DE[n]}: model_info.id={mi.get('id')}; pon {n} (así se ve en el registro y en x-litellm-model-id)")
        exige(isinstance(mi.get("max_input_tokens"), int), f"{MODELO_DE[n]}: falta model_info.max_input_tokens (la ventana que lee tu cliente)")
    for d in c["model_list"]:
        lp = d.get("litellm_params", {})
        exige((urlparse(lp.get("api_base") or "").hostname or "") in ("127.0.0.1", "localhost"),
              f"«{d.get('model_name')}» va a {lp.get('model')} en {lp.get('api_base') or 'el servidor de su proveedor'}: todo modelo del gateway corre dentro de la zona")
        exige(lp.get("api_key") == "os.environ/VLLM_CLAVE", f"«{d.get('model_name')}»: api_key tiene que ser os.environ/VLLM_CLAVE (ningún secreto escrito en el YAML)")
    r = c.get("router_settings") or {}
    exige(int(r.get("num_retries") or 0) >= 1, "router_settings.num_retries: escríbelo (≥ 1)")
    fb = r.get("fallbacks") or []
    exige({"chat-grande": ["chat-chico"]} in fb, "router_settings.fallbacks: falta [{\"chat-grande\": [\"chat-chico\"]}]")
    for regla in fb:
        for desde, hacia in regla.items():
            fuera = [h for h in hacia if h not in nombres]
            exige(not fuera, f"el respaldo de {desde} va a {fuera}, que no es un modelo de este gateway: un respaldo fuera de la zona manda preguntas a internet")
    ls, gs = c.get("litellm_settings") or {}, c.get("general_settings") or {}
    exige(float(ls.get("request_timeout") or 0) >= 60, f"litellm_settings.request_timeout={ls.get('request_timeout')}: la respuesta completa, varias veces la más larga; pon ≥ 60")
    exige(ls.get("turn_off_message_logging") is True, "litellm_settings.turn_off_message_logging: true (ni preguntas ni respuestas en ningún registro)")
    exige(not gs.get("store_prompts_in_spend_logs"), "general_settings.store_prompts_in_spend_logs está prendido: el registro guardaría el texto de las preguntas")
    exige(gs.get("master_key") == "os.environ/LITELLM_MASTER_KEY" and gs.get("database_url") == "os.environ/DATABASE_URL",
          "general_settings: master_key y database_url con os.environ/… (de gateway.env), no escritos")
    env_gateway()
    st, _, _ = directo_gw("/health/liveliness")
    exige(st == 200, f"/health/liveliness contesta {st}")
    st, _, _ = directo_gw("/v1/models")
    exige(st == 401, f"sin clave, /v1/models contesta {st}: el gateway tiene que pedir clave")
    st, d, _ = directo_gw("/v1/models", clave=maestra())
    exige(st == 200, f"con la clave maestra, /v1/models contesta {st}: {mensaje(d)}")
    ids = sorted({x["id"] for x in d.get("data", [])})
    exige(ids == ["chat-chico", "chat-grande"], f"el gateway anuncia {ids}: tienen que ser chat-chico y chat-grande (los nombres, no los motores)")
    st, d, h = directo_gw("/v1/chat/completions", {"model": "chat-grande", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 4}, maestra())
    exige(st == 200, f"una pregunta a chat-grande contesta {st}: {mensaje(d)}")
    exige(h.get("x-litellm-model-id") == "grande", f"chat-grande lo contestó {h.get('x-litellm-model-id')}: tenía que ser grande (si el grande se cayó hace poco, el gateway lo deja fuera de la rotación cooldown_time segundos)")
    exige(h.get("x-litellm-version") == LITELLM_VERSION, f"el gateway dice LiteLLM {h.get('x-litellm-version')}")
    return (f"chat-grande → grande ({e['GRANDE_ALIAS']}) y chat-chico → chico ({e['CHICO_ALIAS']}), los dos en 127.0.0.1 · reintentos {r['num_retries']} · "
            f"respaldo chat-grande → chat-chico · timeout {ls['request_timeout']} s · sin texto en el registro · /health 200, sin clave 401 · LiteLLM {h.get('x-litellm-version')}")


def check_claves() -> str:
    env_gateway()
    r, m, e = rag_env(), maestra(), motores_env()
    k = r["CLAVE"]
    exige(k != m, "rag.env tiene la clave maestra: cualquiera que lea la configuración de la API administra el gateway (crea claves, lee el registro)")
    exige(k != e.get("VLLM_CLAVE"), "rag.env tiene la clave de los motores: tu RAG se saltaría el gateway (sin cuota, sin respaldo, sin registro)")
    exige(r.get("LLM_URL") == gateway_url() + "/v1", f"rag.env: LLM_URL={r.get('LLM_URL')}; tiene que ser el gateway, {gateway_url()}/v1")
    exige(r.get("ALIAS") == "chat-grande", f"rag.env: ALIAS={r.get('ALIAS')}; tu RAG pide el nombre del gateway, chat-grande")
    exige(len(r.get("SAL", "")) >= 16, "rag.env: falta SAL (≥ 16 caracteres), la sal del seudónimo de cada persona")
    st, d, _ = directo_gw(f"/key/info?key={k}", clave=m)
    exige(st == 200, f"la CLAVE de rag.env no existe en el gateway ({st}): python pipeline/claves.py")
    i = d.get("info", {})
    exige(i.get("key_alias") == "rag", f"la clave de rag.env se llama «{i.get('key_alias')}» en el gateway: tiene que ser «rag» (así se ve en el registro)")
    modelos = sorted(i.get("models") or [])
    exige(modelos == ["chat-chico", "chat-grande"],
          f"la clave «rag» puede usar {modelos or 'todos los modelos'}: tienen que ser chat-grande y chat-chico. Sin chat-chico, el gateway se salta el respaldo y la pregunta falla cuando el grande se cae")
    exige(i.get("rpm_limit") and i.get("tpm_limit"), "la clave «rag» necesita su propia cuota (rpm_limit y tpm_limit)")
    st, _, _ = directo_gw("/key/generate", {"key_alias": "no-deberia"}, k)
    exige(st in (401, 403), f"con la clave de tu RAG, /key/generate contesta {st}: una app no crea claves")
    try:
        st, _, _ = peticion(f"http://127.0.0.1:{e['GRANDE_PUERTO']}/tokenize", {"content": "hola"}, clave=k, timeout=10)
    except OSError:
        raise Falla("el motor grande no contesta: python mundo/motores.py estado")
    exige(st == 401, f"con la clave de tu RAG, el motor grande contesta {st}: el motor solo acepta la clave de los motores")
    return f"«rag» {k[:6]}… · modelos chat-grande y chat-chico · rpm {i['rpm_limit']} · tpm {i['tpm_limit']:,} · no es la maestra ni la de los motores · no crea claves · el motor la rechaza (401)"


def check_cliente() -> str:
    rag_env()
    d = modulo("despacho")
    a, b = llamar(d.seudonimo, "ana.ruiz@marketplace.test"), llamar(d.seudonimo, "tomas.rey@marketplace.test")
    exige(a == llamar(d.seudonimo, "ana.ruiz@marketplace.test"), "seudonimo() no da lo mismo para la misma persona: el registro no la podría juntar")
    exige(a != b, "seudonimo() da lo mismo para dos personas")
    exige("ana" not in a and "@" not in a and "marketplace" not in a, f"seudonimo() deja ver a la persona: {a}")
    exige(a.startswith("u-") and len(a) == 18, f"seudonimo() = {a}: tiene que ser u- y 16 caracteres hexadecimales")
    ok = lambda mi: [{"model_name": "chat-grande", "model_info": {"max_input_tokens": 8192}}, {"model_name": "chat-chico", "model_info": mi}]  # noqa: E731
    v = llamar(d.ventana_de, ok({"max_input_tokens": 4096}))
    exige(v == 4096, f"ventana_de() con chat-grande de 8,192 y chat-chico de 4,096 da {v}: tiene que ser la menor, 4,096 (si no, el prompt no cabe en el respaldo)")
    for malo, que in ((ok({}), "un modelo sin max_input_tokens"), ([], "una lista vacía")):
        try:
            llamar(d.ventana_de, malo)
        except ValueError:
            continue
        except Falla:
            raise
        raise Falla(f"ventana_de() con {que} no da ValueError: no se adivina una ventana")
    c = llamar(d.cliente_para, "ana.ruiz@marketplace.test", 60)
    exige(getattr(c, "usuario", None) == a, "cliente_para(persona).usuario no es seudonimo(persona)")
    textos = [PREGUNTA[2], "La devolución sin costo de envío requiere dos fotos del producto y una de la caja.", "Póliza 2026-11: ¿qué cubre el seguro de envío?"]
    cuentas = []
    for t in textos:
        st, r, _ = motor("grande", "/tokenize", {"content": t})
        exige(st == 200, f"/tokenize del motor grande contestó {st}")
        n = llamar(c.contar_tokens, t)
        exige(n == len(r["tokens"]), f"contar_tokens(«{t[:40]}…») = {n} y el motor cuenta {len(r['tokens'])}: tiene que contar con el tokenizer de Qwen3, igual que el motor")
        cuentas.append(n)
    st, tk, _ = directo_gw("/utils/token_counter", {"model": "chat-grande", "prompt": textos[0]}, maestra())
    st, info, _ = directo_gw("/v1/model/info", clave=rag_env()["CLAVE"])
    esperada = min(int(x["model_info"]["max_input_tokens"]) for x in info.get("data", []) if (x.get("model_info") or {}).get("max_input_tokens"))
    v = llamar(c.ventana)
    exige(v == esperada, f"ventana() = {v} y el gateway dice que la menor ventana de los modelos de tu clave es {esperada}")
    llamar(c.chat, [{"role": "user", "content": "Hola"}], 4)
    exige(c.modelo_real == "grande" and c.respaldos == 0, f"después de una pregunta, modelo_real={c.modelo_real} y respaldos={c.respaldos}: tenían que ser grande y 0")
    return (f"seudónimo {a} (sin el correo, fijo, distinto por persona) · tokens de Qwen3 = los del motor ({', '.join(map(str, cuentas))}); "
            f"tiktoken del gateway: {tk.get('total_tokens')} para la primera · ventana {v:,} (la menor de chat-grande y su respaldo) · contestó {c.modelo_real}")


def check_api() -> str:
    desp = modulo("despacho")
    contar = desp.ClienteDespacho().contar_tokens
    filas = []
    for qid, persona, pregunta in PREGUNTAS_API:
        ev = preguntar_api(persona, pregunta)
        exige("error" not in ev, lambda: f"{qid}: la API cerró con error: {ev['error'].get('motivo')}: {ev['error'].get('mensaje', '')[:200]}")
        f = ev.get("fin")
        exige(f, f"{qid}: la API no mandó el evento fin")
        exige("modelo" in f, "el evento fin no trae «modelo»: la API no es la versión del despacho (pipeline/api.py)")
        exige(f["modelo"] == "grande" and f["respaldos"] == 0, f"{qid}: contestó {f['modelo']} con {f['respaldos']} respaldo(s): con todo arriba tenía que contestar grande, sin respaldo")
        visibles = llamar(contar, f["respuesta"])
        ocultos = f["tokens"]["salida"] - visibles
        exige(f["respuesta"].strip() and f["fin"] == "stop" and ocultos <= 20,
              f"{qid}: el modelo generó {f['tokens']['salida']} tokens (fin={f['fin']}) y la respuesta que llegó tiene {visibles}: "
              f"{ocultos} tokens se fueron en algo que nadie ve. «{f['respuesta'][:60]}»")
        exige(f["citas"] and not f["invalidas"], f"{qid}: citas {f['citas']}, inválidas {f['invalidas']}: una respuesta del RAG cita sus fuentes")
        filas.append((qid, f))
    return " · ".join(f"{q}: «{f['respuesta'][:45]}…» cita {', '.join(c['chunk_id'] for c in f['citas'])}, {f['tokens']['prompt']} tokens de prompt, "
                      f"{f['tokens']['salida']} de respuesta, primer token {f['ms']['ttft']:.0f} ms" for q, f in filas) + " · contestó grande"


def check_medir() -> str:
    d = leer_json(RESULTADOS / "medir.json")
    exige(d, "falta resultados/medir.json: python mundo/red.py correr -- python pipeline/medir.py (paso 4)")
    n = d["meta"]["n"]
    exige(n >= 10 and len(d["directo"]) == n and len(d["gateway"]) == n, f"medir.json: {n} preguntas ({len(d['directo'])} directo, {len(d['gateway'])} por el gateway); tienen que ser ≥ 10 en los dos")
    exige(all(f["ttft_ms"] for f in d["directo"] + d["gateway"]), "medir.json: hay filas sin ttft_ms")
    exige(all(f["modelo"] == "grande" for f in d["gateway"]), f"medir.json: por el gateway contestaron {sorted({str(f['modelo']) for f in d['gateway']})}: tenía que ser grande (si contestó el chico, no mediste el mismo motor)")
    r = d["resumen"]
    for k in ("directo", "gateway"):
        p = p_rango([f["ttft_ms"] for f in d[k]], 50)
        exige(abs(r[k]["ttft_p50"] - p) < 1e-6, f"medir.json: {k} dice p50 {r[k]['ttft_p50']} y el de rango más cercano es {p}")
    exige(r.get("overhead_p50_ms") is not None, "medir.json: falta overhead_p50_ms (x-litellm-overhead-duration-ms)")
    exige(all(f["overhead_ms"] is None for f in d["directo"]), "medir.json: hay filas «directo» con overhead_ms: esas no pasaron por el gateway")
    return (f"{n} preguntas de dev · TTFT p50 directo {r['directo']['ttft_p50']:.0f} ms, por el gateway {r['gateway']['ttft_p50']:.0f} ms "
            f"(sobrecosto pregunta por pregunta {r.get('sobrecosto_pareado_ms', r['sobrecosto_p50_ms']):+.0f} ms; LiteLLM dice {r['overhead_p50_ms']} ms; "
            f"presupuesto ≈ {PRESUPUESTO_MS} ms) · mismo texto: {r['iguales']} de {r['n']}")


def check_salidas() -> str:
    inv = modulo("inventario")
    escuchan = llamar(inv.escuchan)
    puertos = {x["puerto"] for x in escuchan}
    faltan = [f"{PIEZAS[p]} (:{p})" for p in PIEZAS if p not in puertos]
    exige(not faltan, f"no escucha: {', '.join(faltan)}. El inventario es de todo el despacho arriba (motores, Postgres, gateway y API)")
    abiertos = [f"{x['pieza']} ({x['proceso']}) en {x['direccion']}:{x['puerto']}" for x in escuchan if x["direccion"] not in ("127.0.0.1", "[::1]")]
    exige(not abiertos, f"escucha fuera de 127.0.0.1: {', '.join(abiertos)}. Cualquiera en la red del despacho llega directo, sin gateway, sin clave de app y sin registro")
    p = llamar(inv.pared, segundos=60)
    exige(p.get("pared"), f"desde la zona se sale: huggingface.co {p.get('dns')}, 1.1.1.1 {p.get('ip')}")
    avisos = [l for l in (GATEWAY_LOG.read_text(errors="replace").splitlines() if GATEWAY_LOG.exists() else [])
              if "Failed to fetch" in l or "fetch attempt" in l or "could not reach" in l]
    exige(not avisos, lambda: f"el gateway intentó bajar algo de internet al arrancar ({len(avisos)} línea(s) en .taller/gateway.log): «{avisos[0][:170]}…». La pared lo cortó; la configuración no debió intentarlo")
    s = [l for l in (SALIDAS.read_text().splitlines() if SALIDAS.exists() else []) if l.strip()]
    exige(not s, lambda: f"el registro de Python de la zona anotó {len(s)} intento(s) de salir: {s[-1]}")
    d = leer_json(RESULTADOS / "inventario.json")
    exige(d, "falta resultados/inventario.json: python pipeline/inventario.py (paso 5)")
    exige(d.get("ok") is True and {x["puerto"] for x in d.get("escuchan", [])} >= set(PIEZAS),
          "resultados/inventario.json no dice ok, o no inventarió las cinco piezas: vuelve a correr python pipeline/inventario.py con todo arriba")
    cortes = sum(v["intentos"] for v in (d.get("cortes") or {}).values())
    return (f"{len(escuchan)} sockets del despacho, todos en 127.0.0.1 · la pared está (huggingface.co y 1.1.1.1 no pasan; 127.0.0.1 sí) · "
            f"el gateway no intentó bajar nada · el registro de Python está vacío · inventario.json ok (la pared cortó {cortes} intento(s) según el sistema)")


def check_respaldo() -> str:
    d = leer_json(RESULTADOS / "respaldo.json")
    exige(d, "falta resultados/respaldo.json: python mundo/red.py correr -- python pipeline/respaldo.py (paso 6)")
    c = d.get("caido") or []
    exige(len(c) >= 5, f"respaldo.json: {len(c)} preguntas con el grande caído; tienen que ser ≥ 5")
    malas = [f["id"] for f in c if not (f["status"] == 200 and f["modelo"] == "chico" and f["respaldos"] >= 1 and f["fin"] == "stop")]
    exige(not malas, lambda: f"con el grande caído, {malas} no contestaron por el respaldo: {[(f['id'], f['status'], f['modelo'], f['respaldos'], f['fin']) for f in c if f['id'] in malas]}")
    sin = [f["id"] for f in c if not f["citas"] or f["invalidas"]]
    exige(not sin, f"con el chico, {sin} salieron sin citas o con citas inválidas")
    v = d.get("de_vuelta") or {}
    exige((v.get("fila") or {}).get("modelo") == "grande", f"después del simulacro contestó {(v.get('fila') or {}).get('modelo')}: el simulacro deja al grande arriba y contestando")
    # en vivo, sin tumbar nada: cada motor aguanta la ventana que el gateway anuncia, y la clave de tu RAG llega al respaldo
    st, info, _ = directo_gw("/v1/model/info", clave=maestra())
    anuncia = {x["model_name"]: int((x.get("model_info") or {}).get("max_input_tokens") or 0) for x in info.get("data", [])}
    for n in MOTORES:
        st, p, _ = motor(n, "/props")
        n_ctx = int(p["default_generation_settings"]["n_ctx"]) if st == 200 else 0
        exige(n_ctx >= anuncia.get(MODELO_DE[n], 0),
              f"el gateway anuncia {MODELO_DE[n]} con {anuncia.get(MODELO_DE[n]):,} tokens y su motor ({n}) tiene {n_ctx:,} de contexto: un prompt que cabe según tu cliente no cabe en el motor")
    import prompt as prompt_
    from _comun import corpus

    desp = modulo("despacho")
    cli = desp.ClienteDespacho()
    chunks = [{"chunk_id": k, "titulo": x["titulo"], "texto": x["texto"]} for k, x in list(corpus()["chunks"].items())[:12]]
    pr = prompt_.armar("¿Qué dicen estos documentos?", chunks, cli.contar_tokens, cli.ventana(), 8, 64)
    st, r, _ = directo_gw("/v1/chat/completions", {"model": "chat-chico", "messages": pr["mensajes"], "max_tokens": 8}, rag_env()["CLAVE"], timeout=120)
    exige(st == 200, f"un prompt del RAG de {pr['tokens']:,} tokens directo al respaldo (chat-chico, con la clave «rag») contestó {st}: {mensaje(r)[:220]}")
    cc = [f for f in c if f["ttft_ms"]]
    return (f"grande caído: {len(c)}/{len(c)} contestó chico, con respaldo y citas válidas (primer token: la primera {cc[0]['ttft_ms']:.0f} ms, "
            f"luego ≈ {p_rango([f['ttft_ms'] for f in cc[1:]] or [0], 50):.0f} ms) · de vuelta a grande en {v['segundos']} s · "
            f"en vivo: los motores aguantan su ventana y un prompt de {pr['tokens']:,} tokens entra al respaldo con la clave «rag»")


def check_registro() -> str:
    env_gateway()
    desp = modulo("despacho")
    persona = "tomas.rey@marketplace.test"
    marca = f"GIRASOL-{secrets.token_hex(3).upper()}"
    t0 = datetime.now(timezone.utc) - timedelta(seconds=2)
    ev = preguntar_api(persona, f"¿Qué fotos pido cuando un producto llegó dañado? Folio {marca}")
    exige("fin" in ev, f"la pregunta de prueba no terminó bien: {ev.get('error')}")
    exige(ev["fin"].get("modelo"), f"la pregunta de prueba no llegó al modelo (fin={ev['fin'].get('fin')}): sin llamada al gateway no hay fila que revisar")
    quien = llamar(desp.seudonimo, persona)
    fila = None
    for _ in range(50):   # LiteLLM escribe el registro en tandas: tarda hasta un minuto
        st, d, _ = directo_gw(f"/spend/logs/v2?page_size=50&start_date={t0:%Y-%m-%d}%2000:00:00&end_date={t0 + timedelta(days=1):%Y-%m-%d}%2023:59:59", clave=maestra())
        filas = d.get("data", []) if st == 200 and isinstance(d, dict) else []
        fila = next((f for f in filas if f.get("end_user") == quien and datetime.fromisoformat(f["startTime"].replace("Z", "+00:00")) >= t0), None)
        if fila:
            break
        time.sleep(1.5)
    exige(fila, f"no apareció en el registro (/spend/logs) una fila de {quien} (el seudónimo de {persona}) en 75 s: ¿tu cliente manda «user»?")
    texto = json.dumps(fila, ensure_ascii=False)
    exige(marca not in texto, f"el registro guardó el texto de la pregunta ({marca} aparece en /spend/logs)")
    exige(persona not in texto and persona.split("@")[0] not in texto, "el registro trae el correo de la persona: el gateway tiene que ver solo el seudónimo")
    alias = ((fila.get("metadata") or {}).get("user_api_key_alias"))
    exige(fila.get("total_tokens") and fila.get("model_id"), "el registro no trae tokens ni el modelo que contestó")
    return f"una fila por pregunta: {quien} (no el correo), clave «{alias}», {fila['total_tokens']} tokens, {fila['model_id']} · el texto ({marca}) no aparece"


CHECKS = {"mundo": check_mundo, "entorno": check_entorno, "gateway": check_gateway, "claves": check_claves, "cliente": check_cliente, "api": check_api,
          "medir": check_medir, "salidas": check_salidas, "respaldo": check_respaldo, "registro": check_registro}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<9} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
