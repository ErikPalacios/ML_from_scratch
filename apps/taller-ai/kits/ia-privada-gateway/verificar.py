"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tus archivos, tus claves ni
tus motores (cuota y registro mandan unas preguntas al gateway, como lo haría una abogada).

    python verificar.py                  # todos
    python verificar.py config gateway   # algunos

Corre con el Python del entorno (source .venv/bin/activate): lee config.yaml con PyYAML, que viene con LiteLLM.
Los motores son el vLLM del dojo (simulado); el gateway es LiteLLM 1.111.0 de verdad.
"""
from __future__ import annotations

import json
import math
import secrets
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CLAVES, CONFIG, CUOTA_ENV, ENCABEZADO_PERSONA, GATEWAY_ENV, LITELLM_VERSION, MOTORES, PG, RESULTADOS, VLLM_CLAVE,  # noqa: E402
                         WEBUI_ENV, gateway_url, gw, leer_env, leer_json, maestra, mensaje, motor_vivo, peticion)

COPIAS = {f"http://127.0.0.1:{MOTORES[c]['puerto']}/v1": c for c in ("copia-1", "copia-2", "copia-3")}
CHICO = f"http://127.0.0.1:{MOTORES['chico']['puerto']}/v1"
TOKENS_DESPACHO = 6500      # una pregunta típica del despacho: ≈ 6,000 de entrada + 500 de salida (la ficha)
CUOTA_FICHA = 936           # tokens por minuto por persona (la ficha): 72 de salida × 6,500 ÷ 500
TASA_PICO = 0.21            # la hora pico del despacho: 750 preguntas por hora


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def yaml_config() -> dict:
    try:
        import yaml
    except ModuleNotFoundError:
        raise Falla("no encuentro PyYAML: corre verificar.py con el Python del entorno (source .venv/bin/activate)")
    exige(CONFIG.exists(), "falta config.yaml (paso 2)")
    try:
        c = yaml.safe_load(CONFIG.read_text()) or {}
    except yaml.YAMLError as e:
        raise Falla(f"config.yaml no es YAML válido: {str(e).splitlines()[0]}")
    exige(c.get("model_list"), "config.yaml todavía es el esqueleto: falta model_list (paso 2)")
    return c


def despliegues(c: dict, nombre: str) -> list[dict]:
    return [d for d in c["model_list"] if d.get("model_name") == nombre]


def local(url: str) -> bool:
    return (urlparse(url or "").hostname or "") in ("127.0.0.1", "localhost")


def env_gateway() -> dict:
    e = leer_env(GATEWAY_ENV)
    vacias = [k for k in ("LITELLM_MASTER_KEY", "DATABASE_URL", "VLLM_CLAVE", "GATEWAY_URL") if not e.get(k)]
    exige(not vacias, f"gateway.env: faltan {', '.join(vacias)} (paso 1)")
    return e


def directo_gw(ruta: str, cuerpo=None, clave=None, timeout: float = 120, persona: str | None = None):
    try:
        return gw(ruta, cuerpo, clave, timeout, persona=persona)
    except OSError as err:
        raise Falla(f"el gateway no contesta en {gateway_url()} ({getattr(err, 'reason', err)}): python mundo/gateway.py arrancar (y mira su log)")


def claves() -> dict:
    k = leer_json(CLAVES, {}) or {}
    faltan = [a for a in ("open-webui", "sonda", "pruebas") if not k.get(a)]
    exige(not faltan, f"claves.local.json: faltan {', '.join(faltan)}: python pipeline/claves.py (paso 3)")
    return k


def p_rango(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige((3, 10) <= sys.version_info[:2] < (3, 16), f"Python {sys.version.split()[0]}: LiteLLM 1.111.0 pide de 3.10 a 3.15")
    try:
        v = version("litellm")
    except PackageNotFoundError:
        raise Falla("LiteLLM no está en este Python: source .venv/bin/activate && pip install -r requirements.txt")
    exige(v == LITELLM_VERSION, f"LiteLLM {v}: el kit fija {LITELLM_VERSION} (pip install -r requirements.txt)")
    exige((RAIZ / ".taller" / "prisma").exists(), "falta generar el cliente de la base: python mundo/preparar.py")
    from mundo.motores import pg_vivo

    exige(pg_vivo(), f"Postgres no contesta (contenedor {PG['contenedor']}): python mundo/motores.py arrancar (con Docker Desktop abierto)")
    caidos = [n for n in MOTORES if not motor_vivo(n)]
    exige(not caidos, f"motores sin contestar: {', '.join(caidos)}: python mundo/motores.py arrancar")
    from mundo.dataset import preguntas

    exige(preguntas(2, 11) == preguntas(2, 11), "las preguntas del dataset no salen iguales con la misma semilla")
    return f"Python {sys.version.split()[0]} · LiteLLM {v} · Postgres en :{PG['puerto']} · 4 motores (vLLM del dojo, SIMULADO) en :8101–8104"


def check_entorno() -> str:
    e = env_gateway()
    m = e["LITELLM_MASTER_KEY"]
    exige(m.startswith("sk-") and len(m) >= 20, "LITELLM_MASTER_KEY: tiene que empezar con sk- y tener 20 caracteres o más (es la llave de todo)")
    u = urlparse(e["DATABASE_URL"])
    exige(u.scheme.startswith("postgres") and u.hostname in ("127.0.0.1", "localhost") and u.port == PG["puerto"] and u.path == f"/{PG['base']}",
          f"DATABASE_URL: tiene que ser el Postgres del dojo, postgresql://{PG['usuario']}:…@127.0.0.1:{PG['puerto']}/{PG['base']}")
    exige(e["VLLM_CLAVE"] == VLLM_CLAVE, "VLLM_CLAVE no es la clave de los motores del dojo (mundo/comun.py)")
    exige(e["GATEWAY_URL"] == "http://127.0.0.1:4000", f"GATEWAY_URL={e['GATEWAY_URL']}: en tu Mac, http://127.0.0.1:4000 (solo esta máquina, el puerto de LiteLLM)")
    exige(e.get("LITELLM_OFFLINE_MODE", "").lower() == "true", "LITELLM_OFFLINE_MODE: tiene que ser true (nada de lo que LiteLLM busca solo en internet)")
    exige(e.get("LITELLM_LOCAL_MODEL_COST_MAP", "").lower() == "true", "LITELLM_LOCAL_MODEL_COST_MAP: tiene que ser True (la tabla de precios del paquete, no la de GitHub)")
    return f"clave maestra sk-… de {len(m)} caracteres · Postgres del dojo · gateway en {e['GATEWAY_URL']} · sin internet (OFFLINE_MODE y COST_MAP local)"


def check_config() -> str:
    c = yaml_config()
    grandes, chicos = despliegues(c, "chat-grande"), despliegues(c, "chat-chico")
    exige(len(grandes) == 3, f"chat-grande tiene {len(grandes)} despliegues: el despacho tiene 3 copias (el mismo model_name tres veces)")
    bases = sorted(d.get("litellm_params", {}).get("api_base", "") for d in grandes)
    exige(bases == sorted(COPIAS), f"las copias de chat-grande apuntan a {bases}: tienen que ser {sorted(COPIAS)}, una vez cada una")
    for d in grandes:
        lp = d["litellm_params"]
        exige(lp.get("model") == "hosted_vllm/qwen3-32b", f"{lp['api_base']}: model={lp.get('model')}; tiene que ser hosted_vllm/ + el nombre que sirve cada copia (qwen3-32b)")
    exige(len(chicos) == 1 and chicos[0]["litellm_params"].get("api_base") == CHICO and chicos[0]["litellm_params"].get("model") == "hosted_vllm/qwen3-8b",
          f"chat-chico: un despliegue, hosted_vllm/qwen3-8b en {CHICO}")
    for d in c["model_list"]:
        lp, nombre = d.get("litellm_params", {}), d.get("model_name")
        exige(str(lp.get("model", "")).startswith("hosted_vllm/") and local(lp.get("api_base")),
              f"«{nombre}» va a {lp.get('model')} en {lp.get('api_base') or 'el servidor de su proveedor (sin api_base)'}: todo modelo del gateway corre dentro del despacho (hosted_vllm/ en 127.0.0.1)")
        exige(lp.get("api_key") == "os.environ/VLLM_CLAVE", f"«{nombre}»: api_key tiene que ser os.environ/VLLM_CLAVE (ningún secreto escrito en el YAML)")
    ids = [(d.get("model_info") or {}).get("id") for d in grandes]
    exige(sorted(i or "" for i in ids) == ["copia-1", "copia-2", "copia-3"], f"model_info.id de las copias: {ids}; pon copia-1, copia-2 y copia-3 (así se ven en el registro)")
    r = c.get("router_settings") or {}
    exige(int(r.get("num_retries") or 0) >= 1, "router_settings.num_retries: escríbelo (≥ 1); la documentación no es consistente sobre su valor por omisión")
    exige(r.get("allowed_fails") and r.get("cooldown_time"), "router_settings: faltan allowed_fails y cooldown_time (cuándo una copia sale de la rotación y por cuánto)")
    nombres = {d.get("model_name") for d in c["model_list"]}
    fb = r.get("fallbacks") or []
    exige({"chat-grande": ["chat-chico"]} in fb, "router_settings.fallbacks: falta [{\"chat-grande\": [\"chat-chico\"]}]")
    for regla in fb:
        for desde, hacia in regla.items():
            fuera = [h for h in hacia if h not in nombres]
            exige(not fuera, f"el respaldo de {desde} va a {fuera}, que no es un modelo de este gateway: un respaldo fuera del despacho manda expedientes a internet")
    ls, gs = c.get("litellm_settings") or {}, c.get("general_settings") or {}
    exige(float(ls.get("request_timeout") or 0) >= 120, f"litellm_settings.request_timeout={ls.get('request_timeout')}: una respuesta normal dura ≈ 27 s y un resumen ≈ 75 s; pon ≥ 120 (el despacho usa 300)")
    exige(ls.get("turn_off_message_logging") is True, "litellm_settings.turn_off_message_logging: true (ni preguntas ni respuestas en ningún registro)")
    exige(not gs.get("store_prompts_in_spend_logs"), "general_settings.store_prompts_in_spend_logs está prendido: el registro guardaría el texto de los expedientes")
    exige(gs.get("master_key") == "os.environ/LITELLM_MASTER_KEY" and gs.get("database_url") == "os.environ/DATABASE_URL",
          "general_settings: master_key y database_url con os.environ/… (de gateway.env), no escritos")
    return (f"chat-grande ×3 ({', '.join(COPIAS.values())}) y chat-chico, todos hosted_vllm en 127.0.0.1 · reintentos {r['num_retries']}, "
            f"pausa {r['allowed_fails']} fallas → {r['cooldown_time']} s · respaldo chat-grande → chat-chico · timeout {ls['request_timeout']} s · sin texto en el registro")


def check_gateway() -> str:
    env_gateway()
    st, _, _ = directo_gw("/health/liveliness")
    exige(st == 200, f"/health/liveliness contesta {st}")
    st, d, _ = directo_gw("/v1/models")
    exige(st == 401, f"sin clave, /v1/models contesta {st}: el gateway tiene que pedir clave")
    st, _, _ = directo_gw("/v1/models", clave="sk-no-existe-123456")
    exige(st in (401, 403), f"con una clave inventada, /v1/models contesta {st}")
    st, d, _ = directo_gw("/v1/models", clave=maestra())
    exige(st == 200, f"con la clave maestra, /v1/models contesta {st}: {mensaje(d)}")
    ids = sorted({x["id"] for x in d.get("data", [])})
    exige(ids == ["chat-chico", "chat-grande"], f"el gateway anuncia {ids}: tienen que ser chat-chico y chat-grande (los nombres, no los motores)")
    st, d, h = directo_gw("/v1/chat/completions", {"model": "chat-grande", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 8}, maestra())
    exige(st == 200, f"una pregunta a chat-grande contesta {st}: {mensaje(d)}")
    exige(h.get("x-litellm-version") == LITELLM_VERSION, f"el gateway dice LiteLLM {h.get('x-litellm-version')}")
    return f"/health/liveliness 200 · sin clave 401 · clave inventada rechazada · anuncia {', '.join(ids)} · chat-grande → {h.get('x-litellm-model-id')} · LiteLLM {h.get('x-litellm-version')}"


def check_copias() -> str:
    c = yaml_config()
    for d in c["model_list"]:
        base = d["litellm_params"].get("api_base") or ""
        exige(local(base), f"«{d.get('model_name')}» no tiene un motor en el despacho ({d['litellm_params'].get('model')} en {base or 'internet'}): no hay /health que revisar ahí")
        esperado = "qwen3-8b" if d.get("model_name") == "chat-chico" else "qwen3-32b"
        try:
            st, m, _ = peticion(base.rstrip("/") + "/models", clave=VLLM_CLAVE, timeout=5)
        except OSError:
            raise Falla(f"{(d.get('model_info') or {}).get('id') or base} ({base}) no contesta: python mundo/motores.py estado")
        sirve = [x["id"] for x in m.get("data", [])] if st == 200 else []
        exige(esperado in sirve, f"{base} sirve {sirve or st}: {d.get('model_name')} espera {esperado}")
    st, h, _ = directo_gw("/health", clave=maestra(), timeout=90)
    exige(st == 200, f"/health del gateway contesta {st}: {mensaje(h)}")
    sanas = sorted((x.get("model_id") or "?") for x in h.get("healthy_endpoints", []))
    enfermas = sorted((x.get("model_id") or x.get("api_base") or "?") for x in h.get("unhealthy_endpoints", []))
    exige(not enfermas and len(sanas) == 4, f"/health del gateway: sanas {sanas}, enfermas {enfermas}. Las preguntas siguen contestando (reintentos), pero el despacho tiene una copia menos")
    return f"/health del gateway: 4 sanas ({', '.join(sanas)}), 0 enfermas · cada api_base sirve el modelo que dice su nombre"


def check_claves() -> str:
    env_gateway()
    k, m = claves(), maestra()
    w = leer_env(WEBUI_ENV)
    exige(w.get("OPENAI_API_BASE_URL") == gateway_url() + "/v1", f"webui.env: OPENAI_API_BASE_URL tiene que ser {gateway_url()}/v1")
    exige(w.get("OPENAI_API_KEY") and w["OPENAI_API_KEY"] != m, "webui.env: Open WebUI se conecta con la clave maestra. Cualquiera que lea su configuración administra el gateway")
    exige(w["OPENAI_API_KEY"] == k["open-webui"], "webui.env no tiene la clave «open-webui» de claves.local.json")
    esperados = {"open-webui": ["chat-chico", "chat-grande"], "sonda": ["chat-grande"], "pruebas": ["chat-grande"]}
    info = {}
    for alias, modelos in esperados.items():
        st, d, _ = directo_gw(f"/key/info?key={k[alias]}", clave=m)
        exige(st == 200, f"la clave «{alias}» de claves.local.json no existe en el gateway ({st}): python pipeline/claves.py")
        i = info[alias] = d.get("info", {})
        exige(sorted(i.get("models") or []) == modelos, f"la clave «{alias}» puede usar {i.get('models') or 'todos los modelos'}: tienen que ser {modelos}")
    exige(info["sonda"].get("rpm_limit") and info["sonda"]["rpm_limit"] <= 5 and info["sonda"].get("tpm_limit"), "la clave «sonda» necesita rpm_limit (≤ 5) y tpm_limit: una sonda descompuesta no le quita a nadie")
    exige(info["pruebas"].get("rpm_limit") and info["pruebas"].get("tpm_limit"), "la clave «pruebas» necesita su propia cuota (rpm_limit y tpm_limit)")
    st, _, _ = directo_gw("/key/generate", {"key_alias": "no-deberia"}, k["open-webui"])
    exige(st in (401, 403), f"con la clave de Open WebUI, /key/generate contesta {st}: una app no crea claves")
    st, _, _ = directo_gw("/v1/chat/completions", {"model": "chat-chico", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 4}, k["sonda"])
    exige(st in (401, 403), f"la clave «sonda» pidió chat-chico y el gateway contestó {st}: solo debe poder chat-grande")
    return (f"open-webui (chat-grande y chat-chico, no es la maestra, no crea claves) · sonda (chat-grande, rpm {info['sonda']['rpm_limit']}, "
            f"tpm {info['sonda']['tpm_limit']:,}) · pruebas (chat-grande, cuota propia) · webui.env apunta al gateway")


def check_cuota() -> str:
    c = leer_env(CUOTA_ENV)
    faltan = [x for x in ("TOKENS_PREGUNTA", "CUBETA_PREGUNTAS", "TPM_PERSONA", "RPM_PERSONA", "A_LA_VEZ_PERSONA", "TOKENS_HORA", "PRECIO_TOKEN") if not c.get(x)]
    exige(not faltan, f"cuota.env: faltan {', '.join(faltan)} (paso 4)")
    tp, cub, tpm = int(c["TOKENS_PREGUNTA"]), int(c["CUBETA_PREGUNTAS"]), int(c["TPM_PERSONA"])
    exige(tp == TOKENS_DESPACHO, f"TOKENS_PREGUNTA={tp}: una pregunta típica del despacho son ≈ 6,000 + 500 = {TOKENS_DESPACHO}")
    exige(tpm >= tp, f"TPM_PERSONA={tpm:,}: la ventana de LiteLLM es de 1 minuto y revisa la pregunta antes de mandarla; con menos de {tp:,} no pasa ni una pregunta")
    exige(3 <= cub <= 5 and tpm == cub * tp, f"TPM_PERSONA={tpm:,}: tiene que ser la cubeta, CUBETA_PREGUNTAS ({cub}, de 3 a 5) × {tp:,}")
    exige(c["RPM_PERSONA"] == "4" and c["A_LA_VEZ_PERSONA"] == "2", "RPM_PERSONA y A_LA_VEZ_PERSONA: los de la ficha son 4 por minuto y 2 a la vez")
    exige(int(c["TOKENS_HORA"]) == CUOTA_FICHA * 60, f"TOKENS_HORA={c['TOKENS_HORA']}: la cuota sostenida de la ficha es {CUOTA_FICHA} tokens/min × 60 = {CUOTA_FICHA * 60:,}")
    precio = float(c["PRECIO_TOKEN"])
    cfg = yaml_config()
    for d in cfg["model_list"]:
        mi = d.get("model_info") or {}
        exige(mi.get("input_cost_per_token") == precio and mi.get("output_cost_per_token") == precio,
              f"config.yaml: {mi.get('id') or d.get('model_name')} necesita input_cost_per_token y output_cost_per_token = {precio} (si no, el presupuesto no cuenta sus tokens)")
    exige((cfg.get("litellm_settings") or {}).get("max_end_user_budget_id") == "abogada", "config.yaml: litellm_settings.max_end_user_budget_id: abogada (si no, nadie tiene cuota)")
    mapas = (cfg.get("general_settings") or {}).get("user_header_mappings") or []
    exige(any(str(m.get("header_name", "")).lower() == ENCABEZADO_PERSONA.lower() and m.get("litellm_user_role") == "customer" for m in mapas),
          f"config.yaml: general_settings.user_header_mappings tiene que leer {ENCABEZADO_PERSONA} como customer (así sabe el gateway quién es cada persona)")
    st, d, _ = directo_gw("/budget/info", {"budgets": ["abogada"]}, maestra())
    exige(st == 200 and d, f"el presupuesto «abogada» no existe en el gateway ({st}): python pipeline/claves.py")
    b = d[0] if isinstance(d, list) else d
    tope = round(int(c["TOKENS_HORA"]) * precio, 6)
    exige(b.get("tpm_limit") == tpm and b.get("rpm_limit") == 4 and b.get("max_parallel_requests") == 2,
          f"el presupuesto «abogada» dice tpm {b.get('tpm_limit')}, rpm {b.get('rpm_limit')}, a la vez {b.get('max_parallel_requests')}; cuota.env dice {tpm}, 4 y 2: python pipeline/claves.py")
    exige(abs((b.get("max_budget") or 0) - tope) < 1e-9 and b.get("budget_duration") == "1h", f"el presupuesto «abogada»: max_budget {b.get('max_budget')} cada {b.get('budget_duration')}; tiene que ser {tope} cada 1h")
    # una abogada de prueba: preguntas del despacho seguidas hasta el 429
    from mundo.dataset import preguntas

    w, persona = leer_env(WEBUI_ENV).get("OPENAI_API_KEY") or claves()["open-webui"], f"verificar-{secrets.token_hex(3)}"
    estados, tokens = [], 0
    for q in preguntas(cub + 2, 5):
        st, r, _ = directo_gw("/v1/chat/completions", {"model": "chat-grande", "messages": q["messages"], "max_tokens": 5}, w, persona=persona)
        estados.append(st)
        if st != 200:
            exige(st == 429 and "tokens" in mensaje(r), f"la pregunta {len(estados)} de {persona} recibió {st}: {mensaje(r)}")
            break
        tokens += r["usage"]["total_tokens"]
    exige(estados[0] == 200, f"la primera pregunta de una abogada recibió {estados[0]}: con esa cuota nadie pregunta nada")
    exige(429 in estados, f"{persona} hizo {len(estados)} preguntas seguidas ({tokens:,} tokens) sin un 429: la cuota no se aplica (¿max_end_user_budget_id?)")
    exige(len(estados) - 1 >= cub - 1, f"{persona}: el 429 llegó en la pregunta {len(estados)}; con una cubeta de {cub} tienen que pasar por lo menos {cub - 1}")
    otra = f"{persona}-b"
    st, r, _ = directo_gw("/v1/chat/completions", {"model": "chat-grande", "messages": preguntas(1, 6)[0]["messages"], "max_tokens": 5}, w, persona=otra)
    exige(st == 200, f"otra abogada, con la misma clave de Open WebUI, recibió {st}: la cuota tiene que ser por persona ({mensaje(r)})")
    return (f"presupuesto «abogada»: tpm {tpm:,} (cubeta de {cub}) · rpm 4 · 2 a la vez · {int(c['TOKENS_HORA']):,} tokens por hora · "
            f"{persona}: {estados.count(200)} pasaron ({tokens:,} tokens) y la {len(estados)}.ª recibió 429 · otra persona, 200")


def check_reparto() -> str:
    filas = {}
    for est in ("simple-shuffle", "least-busy"):
        d = leer_json(RESULTADOS / f"reparto-{est}.json")
        exige(d, f"falta resultados/reparto-{est}.json: pon routing_strategy: {est} en config.yaml, python mundo/gateway.py arrancar y python pipeline/reparto.py")
        m = d["meta"]
        exige(m.get("tasa") == TASA_PICO and m.get("n", 0) >= 60 and m.get("max_tokens") == 500,
              f"reparto-{est}.json: {m.get('n')} a {m.get('tasa')}/s con salida {m.get('max_tokens')}; tiene que ser la hora pico: ≥ 60 a {TASA_PICO}/s con 500")
        ms = d["medidas"]
        exige(len(ms) == m["n"] and all(x["status"] == 200 and x["ttft_s"] for x in ms), f"reparto-{est}.json: no todas contestaron bien")
        copias = {x["copia"] for x in ms}
        exige(copias == {"copia-1", "copia-2", "copia-3"}, f"con {est} contestaron {sorted(c or '?' for c in copias)}: tienen que trabajar las 3 copias")
        p95 = p_rango([x["ttft_s"] for x in ms], 95)
        exige(abs(d["resumen"]["ttft_p95"] - p95) < 1e-9, f"reparto-{est}.json: resumen() dice p95 {d['resumen']['ttft_p95']:.3f} y el de rango más cercano es {p95:.3f}")
        filas[est] = (p95, max(x["ttft_s"] for x in ms), max(d["resumen"]["pico_por_copia"].values()))
    actual = (yaml_config().get("router_settings") or {}).get("routing_strategy") or "simple-shuffle"
    exige(actual == "least-busy", f"config.yaml usa {actual}: el despacho manda cada pregunta a la copia con menos en curso (least-busy); al azar, dos prefills de 6,000 tokens caen en la misma copia mientras otra espera")
    return " · ".join(f"{e}: TTFT p95 {p:.2f} s, máx {mx:.2f} s, hasta {pico} a la vez en una copia" for e, (p, mx, pico) in filas.items()) + " · config.yaml usa least-busy (motores SIMULADOS)"


def check_respaldo() -> str:
    d = leer_json(RESULTADOS / "respaldo.json")
    exige(d, "falta resultados/respaldo.json: python pipeline/respaldo.py (paso 6)")
    f = d["fases"]
    una = f.get("una_caida") or []
    exige(len(una) >= 6 and all(x["status"] == 200 for x in una), f"con copia-2 caída: {[x['status'] for x in una]}; todas tenían que contestar (reintentos y pausa)")
    exige(not any(x["copia"] == "copia-2" for x in una), "con copia-2 caída, alguna respuesta dice que contestó copia-2")
    todas = f.get("todas_caidas") or []
    exige(todas and all(x["status"] == 200 and x["grupo"] == "chat-chico" and x["respaldos"] >= 1 for x in todas),
          lambda: f"sin ninguna copia de chat-grande: {[(x['status'], x['grupo'], x['respaldos']) for x in todas]}; tenían que contestar por chat-chico (el respaldo)")
    sonda = f.get("sonda") or {}
    exige(sonda and sonda.get("status") != 200, f"sin copias de chat-grande, la sonda recibió {sonda.get('status')}: la sonda del SLA tiene que fallar cuando chat-grande está caído (su clave no puede chat-chico)")
    v = f.get("de_vuelta") or {}
    exige(v.get("sanas") == 4, f"después del simulacro el gateway ve {v.get('sanas')} sanas: el simulacro tiene que dejar todo arriba")
    reintentos = sum(x["reintentos"] for x in una)
    return f"copia-2 caída: {len(una)}/{len(una)} contestaron (reintentos: {reintentos}, al respaldo: {sum(x['respaldos'] for x in una)}) · sin copias: chat-chico contestó {len(todas)}/{len(todas)} y la sonda recibió {sonda['status']} · de vuelta: 4 sanas"


def check_registro() -> str:
    env_gateway()
    w = leer_env(WEBUI_ENV).get("OPENAI_API_KEY") or claves()["open-webui"]
    marca, persona = f"GIRASOL-{secrets.token_hex(3).upper()}", f"verificar-registro-{secrets.token_hex(2)}"
    st, r, h = directo_gw("/v1/chat/completions", {"model": "chat-grande", "max_tokens": 8,
                                                    "messages": [{"role": "user", "content": f"¿Qué dice el expediente {marca} sobre la renta?"}]}, w, persona=persona)
    exige(st == 200, f"la pregunta de prueba contestó {st}: {mensaje(r)}")
    fila = None
    for _ in range(40):   # LiteLLM escribe el registro en tandas: tarda unos segundos
        st, filas, _ = directo_gw(f"/spend/logs?request_id={r['id']}", clave=maestra())
        if st == 200 and filas:
            fila = filas[0]
            break
        time.sleep(1.5)
    exige(fila, f"la pregunta {r['id']} no apareció en el registro (/spend/logs) en 60 s")
    texto = json.dumps(fila, ensure_ascii=False)
    exige(marca not in texto, f"el registro guardó el texto de la pregunta ({marca} aparece en /spend/logs): un expediente en la base del gateway")
    exige(fila.get("end_user") == persona or fila.get("user") == persona or persona in texto, f"el registro no dice quién preguntó ({persona})")
    exige(fila.get("total_tokens") and fila.get("model_id"), "el registro no trae tokens ni la copia que contestó")
    return f"una fila por pregunta: quién ({persona}), {fila['total_tokens']} tokens, {fila['model_id']}, {fila.get('request_duration_ms')} ms · el texto ({marca}) no aparece"


CHECKS = {"mundo": check_mundo, "entorno": check_entorno, "config": check_config, "gateway": check_gateway, "copias": check_copias,
          "claves": check_claves, "cuota": check_cuota, "reparto": check_reparto, "respaldo": check_respaldo, "registro": check_registro}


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
