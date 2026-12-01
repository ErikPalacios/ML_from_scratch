"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee (y manda avisos de prueba al buzón).

    python verificar.py                  # todos
    python verificar.py scrape reglas    # algunos

Habla con lo que corre: Prometheus, Alertmanager y blackbox (la máquina de gestión), el gateway, los motores, el
servicio de preguntas y el buzón. Las réplicas de chat-grande son el vLLM del dojo (simulado); chat-chico es
llama-server de verdad. Corre con el Python del entorno (source .venv/bin/activate).
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (AM, BLACKBOX, BUZON, CHICO, GATEWAY, GATEWAY_YAML, GPU_ENV, IMAGENES, LATIDO_MAX_S, LITELLM_VERSION,  # noqa: E402
                         MODELO, MOTORES_ENV, MUNDO, OBS, PROM, REPLICAS, RESULTADOS, SERVICIO, buzon, claves, compose, docker,
                         docker_vivo, http, http_json, info_cache, leer_env, leer_json, objetivos, prom, promtool, reglas_cargadas, vivo)

ALERTAS = {"ReplicaCaida": "ahora", "FilaDelMotor": "ahora", "MemoriaDelMotor": "manana", "TTFTAlto": "manana",
           "SondaPreguntaCaida": "ahora", "SondaSinDatos": "ahora", "SigoVivo": "latido"}
JOBS = ["vllm-chat", "llama-chico", "litellm", "servicio", "sonda-despacho", "prometheus", "alertmanager"]
DISENO, LARGO_TIPICO = 8, 6500     # 8 conversaciones de ≈ 6,500 tokens: lo que pide cada réplica del despacho


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def yaml_de(nombre: str) -> dict:
    import yaml

    p = OBS / nombre
    exige(p.exists(), f"falta observabilidad/{nombre}")
    try:
        return yaml.safe_load(p.read_text()) or {}
    except yaml.YAMLError as e:
        raise Falla(f"observabilidad/{nombre} no es YAML válido: {str(e).splitlines()[0]}")


def a_segundos(d: str | None) -> float | None:
    if not d:
        return None
    m = re.fullmatch(r"(\d+)(ms|s|m|h)", str(d))
    return None if not m else int(m.group(1)) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[m.group(2)]


def gestion(que: str = "Prometheus") -> None:
    exige(vivo(PROM, "/-/ready"), f"{que}: Prometheus no contesta en 127.0.0.1:{PROM} (python mundo/despacho.py estado; si está parado, ¿quién lo paró?)")


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo")
    from importlib.metadata import PackageNotFoundError, version

    try:
        v = version("litellm")
        version("prometheus_client")
    except PackageNotFoundError as e:
        raise Falla(f"falta {e} en este Python: source .venv/bin/activate && pip install -r requirements.txt")
    exige(v == LITELLM_VERSION, f"LiteLLM {v}: el kit pide {LITELLM_VERSION} (pip install -r requirements.txt)")
    exige(docker_vivo(), "Docker no contesta: abre Docker Desktop")
    exige((MODELO / "chico" / "Qwen3-0.6B-Q8_0.gguf").exists(), "falta modelo/chico/Qwen3-0.6B-Q8_0.gguf: python mundo/modelos.py")
    piezas = {**{n: vivo(p) for n, p in REPLICAS.items()}, "chico": vivo(CHICO), "gateway": vivo(GATEWAY, "/health/liveliness"),
              "buzón": vivo(BUZON), "servicio": vivo(SERVICIO), "prometheus": vivo(PROM, "/-/ready"), "alertmanager": vivo(AM, "/-/ready"),
              "blackbox": vivo(BLACKBOX, "/-/healthy")}
    caidas = [n for n, ok in piezas.items() if not ok]
    exige(not caidas, f"no contestan: {', '.join(caidas)} (python mundo/despacho.py arrancar; o estado)")
    exige(claves().get("prometheus"), "faltan las claves del gateway: python mundo/claves.py")
    return f"Python {sys.version.split()[0]} · LiteLLM {v} · {len(piezas)} piezas arriba · {IMAGENES['prometheus'].split('/')[-1]}, {IMAGENES['alertmanager'].split('/')[-1]}, {IMAGENES['blackbox'].split('/')[-1]}"


def check_gateway() -> str:
    import yaml

    g = yaml.safe_load(GATEWAY_YAML.read_text()) or {}
    ls = g.get("litellm_settings") or {}
    exige("prometheus" in (ls.get("callbacks") or []), "gateway.yaml: falta callbacks: [\"prometheus\"] en litellm_settings (paso 1)")
    fuera = set(ls.get("prometheus_exclude_labels") or [])
    exige({"end_user", "user"} <= fuera, f"gateway.yaml: prometheus_exclude_labels tiene {sorted(fuera) or 'nada'}: quita de antemano por lo menos end_user y user (quién pidió)")
    exige(not ls.get("enable_end_user_cost_tracking_prometheus_only"), "gateway.yaml: enable_end_user_cost_tracking_prometheus_only está prendido: pone a cada persona como etiqueta")
    url = f"http://127.0.0.1:{GATEWAY}/metrics/"
    st, _, _ = http(url)
    exige(st == 401, f"/metrics/ sin llave contesta {st}: cualquiera en la red ve el uso del gateway (o falta callbacks y no existe: ¿reiniciaste el gateway?)")
    k = claves()
    st, txt, _ = http(url, clave=k["prometheus"])
    exige(st == 200, f"/metrics/ con la llave de Prometheus contesta {st}: ¿python mundo/gateway.py arrancar después de editar gateway.yaml?")
    st, _, _ = http(f"http://127.0.0.1:{GATEWAY}/v1/chat/completions", {"model": "chat-chico", "messages": [{"role": "user", "content": "hola"}], "max_tokens": 4},
                    k["prometheus"], timeout=30)
    exige(st in (401, 403), f"la llave de Prometheus puede preguntarle a un modelo ({st}): tiene que ser solo para /metrics")
    marca = f"verif-{uuid.uuid4().hex[:6]}"
    for i in range(3):
        st, _, _ = http(f"http://127.0.0.1:{GATEWAY}/v1/chat/completions", {"model": "chat-chico", "user": f"{marca}-{i}", "max_tokens": 4,
                        "messages": [{"role": "user", "content": "hola"}]}, k["open-webui"], timeout=60)
        exige(st == 200, f"una pregunta a chat-chico por el gateway contesta {st}")
    time.sleep(1)
    _, txt, _ = http(url, clave=k["prometheus"])
    con = [l for l in txt.splitlines() if marca in l]
    exige(not con, lambda: f"3 personas distintas dejaron {len(con)} series con su nombre en /metrics (p. ej. {con[0][:140]}…): la cardinalidad crece con cada persona")
    series = sum(1 for l in txt.splitlines() if l.startswith("litellm_"))
    return f"/metrics/: sin llave 401 · llave de Prometheus 200 (y 403 para preguntar) · 3 personas nuevas, 0 series con su nombre · {series} series litellm_"


def check_scrape() -> str:
    gestion("scrape")
    c = yaml_de("prometheus.yml")
    gl = c.get("global") or {}
    exige(a_segundos(gl.get("scrape_interval")) == 15 and a_segundos(gl.get("evaluation_interval")) == 15,
          f"global: scrape_interval {gl.get('scrape_interval')} y evaluation_interval {gl.get('evaluation_interval')}: el despacho usa 15 s")
    exige("reglas.yml" in (c.get("rule_files") or []), "prometheus.yml: rule_files no incluye reglas.yml")
    ams = json.dumps(c.get("alerting") or {})
    exige("alertmanager:9093" in ams, "prometheus.yml: alerting no apunta a alertmanager:9093")
    import yaml

    try:
        sonda_lista = "pregunta_prueba" in ((yaml.safe_load((OBS / "blackbox.yml").read_text()) or {}).get("modules") or {})
    except (yaml.YAMLError, FileNotFoundError):
        sonda_lista = False
    t = objetivos()
    por_job: dict[str, list] = {}
    for x in t:
        por_job.setdefault(x["labels"].get("job"), []).append(x)
    faltan = [j for j in JOBS if j not in por_job]
    exige(not faltan, f"Prometheus no tiene los jobs {', '.join(faltan)} (¿python mundo/recargar.py prometheus?)")
    rep = sorted(x["labels"].get("replica", "?") for x in por_job["vllm-chat"])
    exige(rep == ["r1", "r2", "r3"], f"vllm-chat tiene las réplicas {rep}: tienen que ser r1, r2 y r3 (etiqueta replica)")
    for x in t:
        if x["labels"].get("job") == "sonda-despacho" and not sonda_lista:
            continue   # blackbox todavía no tiene el módulo (paso 5): contesta 400 y el target sale down
        if x["health"] != "up" and x["labels"].get("job") in JOBS:
            j, inst = x["labels"]["job"], x["labels"].get("instance", "")
            m = re.search(r":(\d+)$", inst)
            sana = j == "vllm-chat" and m and int(m.group(1)) in REPLICAS.values() and vivo(int(m.group(1)))
            pista = ""
            if j == "vllm-chat" and m and int(m.group(1)) not in REPLICAS.values():
                pista = f" · y en {m.group(1)} no hay ninguna réplica: ¿el puerto del target? (las réplicas están en 8201–8203)"
            elif sana:
                pista = " · la réplica sí contesta en tu Mac: el que no llega es Prometheus"
            raise Falla(f"{j} {x['labels'].get('replica', '')} {inst} está {x['health']} para Prometheus: {x.get('lastError') or 'sin error todavía'}{pista}")
    exige(a_segundos(next(x for x in t if x["labels"]["job"] == "sonda-despacho").get("scrapeInterval")) == 60, "sonda-despacho: la pregunta de prueba va cada 60 s")
    arriba = sum(1 for x in t if x["health"] == "up")
    return f"{arriba} de {len(t)} targets up en {len(por_job)} jobs · vllm-chat r1, r2, r3 · cada 15 s (la sonda cada 60 s" + ("" if sonda_lista else "; su módulo de blackbox va en el paso 5") + ")"


def check_reglas() -> str:
    r = promtool("check", "rules", "reglas.yml")
    exige(r.returncode == 0, lambda: "promtool check rules: " + (r.stdout + r.stderr).strip().splitlines()[-1])
    d = yaml_de("reglas.yml")
    reglas = {x.get("alert"): x for g in d.get("groups") or [] for x in g.get("rules") or [] if x.get("alert")}
    faltan = [a for a in ALERTAS if a not in reglas]
    exige(not faltan, f"reglas.yml: faltan las alertas {', '.join(faltan)}")
    for a, nivel in ALERTAS.items():
        x = reglas[a]
        exige((x.get("labels") or {}).get("nivel") == nivel, f"{a}: su nivel es {(x.get('labels') or {}).get('nivel')} y tiene que ser {nivel}")
        exige({"resumen", "runbook"} <= set(x.get("annotations") or {}), f"{a}: le falta annotations.resumen o .runbook (lo que lee quien recibe el correo)")
    exige(a_segundos(reglas["ReplicaCaida"].get("for")) == 120, f"ReplicaCaida: for {reglas['ReplicaCaida'].get('for')}; el despacho espera 2m")
    exige(a_segundos(reglas["TTFTAlto"].get("keep_firing_for")) == 600, "TTFTAlto: keep_firing_for 10m (que no parpadee en el borde de la hora pico)")
    gestion("reglas")
    cargadas = {x["name"] for x in reglas_cargadas()}
    exige(set(ALERTAS) <= cargadas, lambda: f"Prometheus todavía no tiene {sorted(set(ALERTAS) - cargadas)}: python mundo/recargar.py prometheus")
    return f"promtool: {len(reglas)} alertas · niveles bien · cargadas en Prometheus ({', '.join(ALERTAS)})"


def check_ocultas() -> str:
    import yaml

    r = promtool("test", "rules", "/m/ocultas.yml", timeout=180)
    if r.returncode == 0:
        n = len((yaml.safe_load((MUNDO / "ocultas.yml").read_text()) or {}).get("tests") or [])
        return f"{n} escenarios de promtool que no ves: tus reglas avisan cuando deben y callan cuando deben"
    nombres = {}
    for g in (yaml.safe_load((MUNDO / "ocultas.yml").read_text()) or {}).get("tests") or []:
        for e in g.get("promql_expr_test") or []:
            nombres[(e["expr"], str(e["eval_time"]))] = (g["name"], bool(e["exp_samples"]))
    malos = []
    for m in re.finditer(r'expr: "(.+?)", time: (\S+?),', r.stdout + r.stderr):
        expr = m.group(1).replace('\\"', '"')
        n = nombres.get((expr, m.group(2)))
        if n and n[0] not in [x[0] for x in malos]:
            malos.append(n)
    if not malos:
        raise Falla("promtool test rules de las ocultas: " + (r.stdout + r.stderr).strip()[-300:])
    raise Falla("no pasan: " + "; ".join(f"«{n}» ({'no avisó' if debia else 'avisó de más'})" for n, debia in malos))


def check_pruebas() -> str:
    r = promtool("test", "rules", "pruebas.yml", timeout=180)
    exige(r.returncode == 0, lambda: "promtool test rules pruebas.yml: " + " ".join((r.stdout + r.stderr).split())[-400:])
    d = yaml_de("pruebas.yml")
    grupos = d.get("tests") or []
    def pruebas_de(g, alerta):
        return [x for x in g.get("alert_rule_test") or [] if x.get("alertname") == alerta]
    def ceros(g, prefijo):
        return [s for s in g.get("input_series") or [] if s["series"].startswith(prefijo) and re.search(r"(^|\s)0(\+|\s|$)", s["values"])]
    tres = any(pruebas_de(g, "ReplicaCaida") and len(ceros(g, 'up{job="vllm-chat"')) >= 3 for g in grupos)
    una = any(pruebas_de(g, "ReplicaCaida") and len(ceros(g, 'up{job="vllm-chat"')) == 1 for g in grupos)
    exige(una, "pruebas.yml: falta una prueba de ReplicaCaida con una sola réplica caída")
    exige(tres, "pruebas.yml: falta una prueba de ReplicaCaida con las tres réplicas caídas (el peor caso)")
    fuera = any(pruebas_de(g, "SondaPreguntaCaida") and any(s["series"].startswith("despacho_horario_habil") and s["values"].strip().startswith("0")
                                                           for s in g.get("input_series") or []) for g in grupos)
    dentro = any(any(x.get("exp_alerts") for x in pruebas_de(g, "SondaPreguntaCaida")) for g in grupos)
    exige(dentro and fuera, "pruebas.yml: falta probar SondaPreguntaCaida dentro del horario (avisa) y fuera (calla)")
    exige(any(pruebas_de(g, "SigoVivo") for g in grupos), "pruebas.yml: falta probar que SigoVivo está siempre prendida")
    n = sum(len(g.get("alert_rule_test") or []) + len(g.get("promql_expr_test") or []) for g in grupos)
    return f"promtool test rules: SUCCESS · {len(grupos)} escenarios, {n} comprobaciones · una y tres réplicas caídas, sonda en y fuera de horario, SigoVivo"


def esperar_buzon(nombre: str, canal: str, desde: float, segundos: float = 40) -> float | None:
    t0 = time.time()
    while time.time() - t0 < segundos:
        for a in buzon()["avisos"]:
            if nombre in a["alertas"] and a["canal"] == canal and datetime.fromisoformat(a["hora"]).timestamp() >= desde - 1:
                return time.time() - desde
        time.sleep(1)
    return None


def check_avisos() -> str:
    exige(vivo(AM, "/-/ready"), f"Alertmanager no contesta en 127.0.0.1:{AM}")
    d = yaml_de("alertmanager.yml")
    txt = json.dumps(d)
    for canal in ("ahora", "manana", "latido"):
        exige(f"9975/{canal}" in txt, f"alertmanager.yml: ningún receptor manda a http://host.docker.internal:9975/{canal}")
    st, s = http_json(f"http://127.0.0.1:{AM}/api/v2/status")   # las URL de los webhooks salen como <secret>: se comparan los receptores
    cargado = s.get("config", {}).get("original", "") if st == 200 else ""
    nombres = [r.get("name") for r in d.get("receivers") or []]
    exige(nombres and all(f"name: {n}" in cargado for n in nombres), "Alertmanager no cargó tu alertmanager.yml: python mundo/recargar.py alertmanager")
    marca = f"PruebaVerificar{uuid.uuid4().hex[:4]}"
    ahora = datetime.now(timezone.utc)
    alertas = [{"labels": {"alertname": marca, "nivel": n, "origen": "verificar"}, "annotations": {"resumen": "aviso de prueba de verificar.py"},
                "startsAt": ahora.isoformat(), "endsAt": (ahora + timedelta(minutes=2)).isoformat()} for n in ("ahora", "manana")]
    desde = time.time()
    st, _ = http_json(f"http://127.0.0.1:{AM}/api/v2/alerts", alertas, metodo="POST")
    exige(st == 200, f"Alertmanager no aceptó la alerta de prueba ({st})")
    t_ahora = esperar_buzon(marca, "ahora", desde)
    t_manana = esperar_buzon(marca, "manana", desde, 90)
    fin = [{**a, "endsAt": datetime.now(timezone.utc).isoformat()} for a in alertas]
    http_json(f"http://127.0.0.1:{AM}/api/v2/alerts", fin, metodo="POST")
    exige(t_ahora is not None, "una alerta con nivel=ahora no llegó a /ahora en 40 s: revisa la ruta y su group_wait")
    exige(t_manana is not None, "una alerta con nivel=manana no llegó a /manana en 90 s: revisa la ruta por omisión")
    exige(t_ahora <= 30, f"el aviso «ahora» tardó {t_ahora:.0f} s en llegar: baja el group_wait de esa ruta")
    return f"aviso de prueba: nivel=ahora → /ahora en {t_ahora:.0f} s · nivel=manana → /manana en {t_manana:.0f} s"


def check_latido() -> str:
    b = buzon()
    lat = [a for a in b["avisos"] if a["canal"] == "latido"]
    exige(lat, "el buzón nunca ha recibido el latido (SigoVivo → /latido): ¿la regla, la ruta nivel=latido y el recargar?")
    l = b["latido"]
    exige(l["vivo"], f"el último latido llegó hace {l['hace_s']} s (más de {l['max_s']}): ¿está arriba Prometheus? ¿y Alertmanager? (python mundo/despacho.py estado)")
    sin = [a for a in b["avisos"] if a["estado"] == "SIN LATIDO"]
    return f"el último «sigo vivo» llegó hace {l['hace_s']} s (máximo {LATIDO_MAX_S}) · {len(lat)} latidos en el buzón" + (f" · {len(sin)} «SIN LATIDO» registrados" if sin else "")


def sondear(target: str) -> tuple[float, str]:
    q = f"http://127.0.0.1:{BLACKBOX}/probe?module=pregunta_prueba&target={target}&debug=true"
    st, txt, _ = http(q, timeout=30)
    exige(st == 200, f"blackbox contesta {st} a /probe: ¿existe el módulo pregunta_prueba? (python mundo/recargar.py blackbox)")
    m = re.search(r"^probe_success (\S+)$", txt, re.M)
    return (float(m.group(1)) if m else 0.0), txt


def check_sonda() -> str:
    d = yaml_de("blackbox.yml")
    mod = (d.get("modules") or {}).get("pregunta_prueba")
    exige(mod, "blackbox.yml: falta el módulo pregunta_prueba")
    h = mod.get("http") or {}
    exige(mod.get("prober") == "http" and h.get("method") == "POST", "pregunta_prueba: prober http con method POST")
    exige(a_segundos(mod.get("timeout")) and a_segundos(mod["timeout"]) < 15, f"pregunta_prueba: timeout {mod.get('timeout')}: menor que el scrape_timeout de 15 s")
    exige("credentials_file" in json.dumps(h.get("authorization") or {}), "pregunta_prueba: la clave de la sonda va en authorization.credentials_file, no escrita")
    ok, txt = sondear("http://host.docker.internal:9976/preguntar")
    exige(ok == 1, lambda: "la pregunta de prueba falla ahora mismo: " + " ".join(l for l in txt.splitlines() if "level=" in l and ("rror" in l or "match" in l or "status" in l))[-300:])
    falso, _ = sondear("http://host.docker.internal:9976/eco")
    exige(falso == 0, "tu sonda dio por buena una respuesta 200 que no trae GIRASOL-7 (POST /eco): falta revisar el texto de la respuesta")
    gestion("sonda")
    v = prom('probe_success{job="sonda-despacho"}')
    exige(v and float(v[0]["value"][1]) == 1, lambda: f"Prometheus ve probe_success {v[0]['value'][1] if v else '(nada)'} en el job sonda-despacho")
    dur = prom('probe_duration_seconds{job="sonda-despacho"}')
    return f"pregunta de prueba: probe_success 1 en blackbox y en Prometheus ({float(dur[0]['value'][1]):.2f} s) · un 200 sin GIRASOL-7 → 0"


def check_motores() -> str:
    e = leer_env(MOTORES_ENV)
    infos = {}
    for n, p in REPLICAS.items():
        i = info_cache(p)
        exige(i.get("num_gpu_blocks"), f"{n} (:{p}) no publica vllm:cache_config_info en /metrics: ¿está arriba? (python mundo/motores.py estado)")
        infos[n] = int(i["num_gpu_blocks"]) * int(i["block_size"])
    necesita = DISENO * LARGO_TIPICO
    chicas = [f"{n} {t:,}" for n, t in infos.items() if t < necesita]
    exige(not chicas, lambda: f"KV cache de {', '.join(chicas)} tokens, y las {DISENO} conversaciones típicas piden {necesita:,}: habrá preemptions "
                              f"(¿--gpu-memory-utilization en motores.env? MEMORIA_R1..R3 = {e.get('MEMORIA_R1') or '∅'}, {e.get('MEMORIA_R2') or '∅'}, {e.get('MEMORIA_R3') or '∅'})")
    exige(len(set(infos.values())) == 1, f"las 3 réplicas no reservaron lo mismo ({infos}): una copia distinta de las otras es una falla esperando")
    exige(vivo(CHICO), f"chat-chico no contesta en :{CHICO}")
    t = next(iter(infos.values()))
    return f"3 réplicas iguales: KV cache de {t:,} tokens cada una ({t / necesita:.1f}× las {DISENO} típicas) · chat-chico arriba"


def check_simulacro() -> str:
    d = leer_json(RESULTADOS / "simulacro.json")
    exige(d, "falta resultados/simulacro.json: python pipeline/simulacro.py")
    s = {x["simulacro"]: x for x in d.get("simulacros", [])}
    faltan = [n for n in ("replica", "sonda", "latido") if n not in s]
    exige(not faltan, f"resultados/simulacro.json no trae {', '.join(faltan)}")
    for n, x in s.items():
        exige(x.get("llego") and x.get("segundos") is not None, f"simulacro {n}: el aviso {x.get('alerta')} no llegó en {x.get('tope')} s")
        exige(x["segundos"] <= x["tope"], f"simulacro {n}: {x['segundos']} s pasa su tope de {x['tope']} s")
    exige(s["replica"]["alerta"] == "ReplicaCaida" and s["sonda"]["alerta"] == "SondaPreguntaCaida", "simulacro: replica espera ReplicaCaida y sonda espera SondaPreguntaCaida")
    return " · ".join(f"{n} → {x['alerta']} en {x['segundos']:.0f} s (presupuesto {x['presupuesto']})" for n, x in s.items()) + \
        f" · durante la réplica caída: {s['replica'].get('preguntas', 0)} preguntas, {s['replica'].get('errores', 0)} con error"


def check_elegir() -> str:
    try:
        import elegir
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/elegir.py: {e}")
    modelos = json.loads((MUNDO / "catalogo_gpu.json").read_text())["modelos"]
    try:
        g = elegir.leer_nvidia_smi("NVIDIA GeForce RTX 2060, 6144, 7.5\nNVIDIA L40S, 46068, 8.9\n")
    except NotImplementedError as e:
        raise Falla(f"leer_nvidia_smi todavía es el esqueleto ({e})")
    exige(g == [{"nombre": "NVIDIA GeForce RTX 2060", "vram_mib": 6144, "cc": 7.5}, {"nombre": "NVIDIA L40S", "vram_mib": 46068, "cc": 8.9}],
          f"leer_nvidia_smi: {g}")
    m4 = next(m for m in modelos if m["repo"] == "Qwen/Qwen3-4B-AWQ")
    exige(elegir.kv_por_token(m4) == 147456, f"kv_por_token(Qwen3 4B) = {elegir.kv_por_token(m4)}: 2 × 36 × 8 × 128 × 2 = 147,456 bytes")
    esperado = {"rtx-2060": ("Qwen/Qwen3-4B-AWQ", "half"), "rtx-3060": ("Qwen/Qwen3-8B-AWQ", "auto"), "t4": ("Qwen/Qwen3-14B-AWQ", "half"),
                "rtx-4090": ("Qwen/Qwen3-32B-AWQ", "auto"), "l40s": ("Qwen/Qwen3-32B-AWQ", "auto"), "gtx-1080": (None, None)}
    out = []
    for muestra, (modelo, dtype) in esperado.items():
        gpu = elegir.leer_nvidia_smi((MUNDO / "nvidia" / f"{muestra}.csv").read_text())[0]
        e = elegir.elegir(gpu, modelos)
        exige(e.get("modelo") == modelo, f"{muestra}: elegiste {e.get('modelo')} y el más grande que cabe es {modelo}")
        if modelo:
            exige(e["dtype"] == dtype, f"{muestra} (compute capability {gpu['cc']}): dtype {e['dtype']}; tiene que ser {dtype}")
            a = elegir.comando(e)
            exige(a[:2] == ["serve", modelo] and ("--dtype" in a) == (dtype == "half"), f"{muestra}: comando() da {' '.join(a)}")
            exige(not any("sk-" in x or "api-key" in x for x in a), f"{muestra}: la llave no va en el comando (va en VLLM_API_KEY)")
            exige(2 <= e["max_num_seqs"] <= 8 and e["max_model_len"] == 4096, f"{muestra}: max_num_seqs {e['max_num_seqs']}, max_model_len {e['max_model_len']}")
            out.append(f"{muestra} → {modelo.split('/')[1]}{' FP16' if dtype == 'half' else ''}")
        else:
            out.append(f"{muestra} → no (cc {gpu['cc']})")
    return " · ".join(out)


def check_gpu() -> str:
    g = leer_env(GPU_ENV)
    ruta = g.get("RUTA", "")
    exige(ruta in ("mac", "propia", "rentada"), f"gpu.env: RUTA={ruta or '(vacía)'}: mac, propia o rentada (paso 7)")
    if ruta == "mac":
        return "RUTA=mac: llama-server (métricas reales) y el vLLM del dojo; lo que solo pasa en una GPU (KV lleno, preemption, OOM) queda pendiente"
    gestion("gpu")
    t = [x for x in objetivos() if x["labels"].get("job") == "vllm-gpu"]
    exige(t, "Prometheus no tiene el job vllm-gpu: agrégalo en prometheus.yml con GPU_URL y recarga")
    exige(t[0]["health"] == "up", f"vllm-gpu está {t[0]['health']}: {t[0].get('lastError')}")
    v = prom('vllm:cache_config_info{job="vllm-gpu"}')
    exige(v, "vllm-gpu no publica vllm:cache_config_info: ¿es vLLM?")
    blq = int(v[0]["metric"]["num_gpu_blocks"]) * int(v[0]["metric"]["block_size"])
    if ruta == "rentada":
        for k in ("PROVEEDOR", "GPU", "USD_HORA", "MINUTOS"):
            exige(g.get(k), f"gpu.env: falta {k} (ruta rentada)")
    return f"RUTA={ruta}: vllm-gpu up en {t[0]['labels']['instance']} · KV cache de {blq:,} tokens (vLLM de verdad)"


CHECKS = {"mundo": check_mundo, "gateway": check_gateway, "scrape": check_scrape, "reglas": check_reglas, "ocultas": check_ocultas,
          "pruebas": check_pruebas, "avisos": check_avisos, "latido": check_latido, "sonda": check_sonda, "motores": check_motores,
          "simulacro": check_simulacro, "elegir": check_elegir, "gpu": check_gpu}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except OSError as e:
            ok, msg = False, f"no contesta: {e}"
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
