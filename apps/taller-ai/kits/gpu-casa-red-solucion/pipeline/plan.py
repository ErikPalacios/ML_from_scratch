"""Paso 2: el plan de la casa. Junta lo que decidieron las estaciones 6 (qué motor y a cuántas personas atiende) y 7 (qué
configuración aguanta una clase sin frenarse), decide dónde se publica cada puerto según el mapa de PUERTAS, y escribe
casa/casa.env: las variables que lee casa/compose.yaml en la laptop.

    python3 pipeline/plan.py        # entrada/informe-a6.json + entrada/estable-a7.json + caso.env → casa/casa.env, plan.json y plan.md

Contrato:
- motor(a6, a7, c) -> {"config", "motor", "a_la_vez", "por_que"}. La configuración se llama <motor>-<lugares> (llama-8,
  vllm-2…), como en las estaciones 6 y 7. El motor es el de la estación 6 (a6["decision"]["config"]; sin decisión: ValueError).
  Los lugares, los de la configuración estable de la estación 7 (a7["decision"]["config"]); si la 7 eligió otro motor que la 6,
  ValueError (se midió otra cosa). Si la 7 no encontró ninguna estable (config None): el motor de la 6 con AJUSTADA_A_LA_VEZ
  lugares (o la mitad de los de la 6 si ya eran AJUSTADA_A_LA_VEZ o menos), y «por_que» lo dice: es lo más prudente, no algo
  medido. a_la_vez = los lugares (int).
- publicar(mapa, c) -> {"gateway": "0.0.0.0:4000", "metricas": "0.0.0.0:9400", "motor": "127.0.0.1:8000", "postgres": None}:
  dónde publica Docker cada servicio en la laptop. «red» → 0.0.0.0 (todas las direcciones de la laptop: la red de la casa
  incluida; el firewall decide después), «laptop» → 127.0.0.1 (solo la laptop misma), «cerrado» → None (sin publicar: solo
  lo alcanzan los otros contenedores). Los puertos, de caso.env (GATEWAY_PUERTO, METRICAS_PUERTO, MOTOR_PUERTO; Postgres es el
  5432). Un servicio sin línea en el mapa: ValueError (nada se publica «por si acaso»).
- env(p, pub, c) -> str: el texto de casa/casa.env. Una variable por línea, NOMBRE=valor, sin espacios ni comillas: las que lee
  casa/compose.yaml (las lista ENV_COMPOSE, abajo). COMPOSE_PROFILES es el motor (llama o vllm: así compose levanta solo ese);
  LUGARES y CTX_TOTAL (LUGARES × ctx_slot(LUGARES), de mundo/comun.py: el contexto por lugar de la estación 6) salen de la configuración; *_PUBLICA de publicar() (motor, gateway y métricas: los
  tres publicados; si alguno sale None, ValueError, porque compose no sabe publicar «nada» en esa línea); lo demás, de caso.env tal
  cual. Va primero un comentario que diga que lo escribió plan.py y que no se edita a mano.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CASA_ENV, ESTABLE_A7, INFORME_A6, PLAN, caso, ctx_slot, escribir_json, escribir_texto, es_muestra, leer_json, mapa_puertas  # noqa: E402

ESQUEMA = "gpu-casa/plan v1"
# Lo que lee casa/compose.yaml, en este orden. Si falta una, compose la toma vacía y arranca mal: verificar.py lo revisa.
ENV_COMPOSE = ["COMPOSE_PROJECT_NAME", "COMPOSE_PROFILES", "MOTOR_CONFIG", "LUGARES", "CTX_TOTAL", "MOTOR_PUBLICA", "GATEWAY_PUBLICA",
               "METRICAS_PUBLICA", "LLAMA_IMAGEN", "VLLM_IMAGEN", "LITELLM_IMAGEN", "POSTGRES_IMAGEN", "PYTHON_IMAGEN", "GGUF_Q4",
               "REV_4B_AWQ", "CONTEXTO", "UTIL", "VLLM_DTYPE", "MODELO_AULA"]
SERVICIOS = {"gateway": "GATEWAY_PUERTO", "metricas": "METRICAS_PUERTO", "motor": "MOTOR_PUERTO", "postgres": None}
DIRECCION = {"red": "0.0.0.0", "laptop": "127.0.0.1"}


def motor(a6: dict, a7: dict, c: dict) -> dict:
    d6 = (a6 or {}).get("decision") or {}
    if not d6.get("config"):
        raise ValueError("entrada/informe-a6.json no trae una decisión: la estación 6 no eligió motor")
    m6, n6 = d6["config"].split("-")[0], int(d6["atiende"])
    d7 = (a7 or {}).get("decision") or {}
    if d7.get("config"):
        m7, n7 = d7["config"].split("-")[0], int(d7["config"].split("-")[1])
        if m7 != m6:
            raise ValueError(f"la estación 7 midió {d7['config']} y la 6 eligió {d6['config']}: son motores distintos; "
                             "vuelve a correr la 7 con el informe de la 6")
        return {"config": f"{m6}-{n7}", "motor": m6, "a_la_vez": n7,
                "por_que": f"la estación 6 eligió {d6['config']} (atiende a {n6}) y la 7 dijo que «{d7['corrida']}» aguanta la clase: {d7['config']}"}
    aj = int(c["AJUSTADA_A_LA_VEZ"])
    n = aj if n6 > aj else max(1, n6 // 2)
    return {"config": f"{m6}-{n}", "motor": m6, "a_la_vez": n,
            "por_que": f"la estación 7 no encontró ninguna configuración estable: {m6} con {n} lugares, lo más prudente (no está medido)"}


def publicar(mapa: dict[int, str], c: dict) -> dict:
    out = {}
    for servicio, llave in SERVICIOS.items():
        puerto = int(c[llave]) if llave else 5432
        if puerto not in mapa:
            raise ValueError(f"PUERTAS no dice nada del {puerto} ({servicio}): nada se publica «por si acaso»")
        alcance = mapa[puerto]
        out[servicio] = f"{DIRECCION[alcance]}:{puerto}" if alcance in DIRECCION else None
    return out


def env(p: dict, pub: dict, c: dict) -> str:
    for s in ("motor", "gateway", "metricas"):
        if not pub.get(s):
            raise ValueError(f"{s} quedó sin publicar: compose.yaml lo publica, y «nada» no es una dirección")
    v = {"COMPOSE_PROJECT_NAME": "dojo-casa", "COMPOSE_PROFILES": p["motor"], "MOTOR_CONFIG": p["config"], "LUGARES": p["a_la_vez"],
         "CTX_TOTAL": p["a_la_vez"] * ctx_slot(p["a_la_vez"], c), "MOTOR_PUBLICA": pub["motor"], "GATEWAY_PUBLICA": pub["gateway"],
         "METRICAS_PUBLICA": pub["metricas"]}
    for k in ENV_COMPOSE:
        if k not in v:
            v[k] = c[k]
    return "# casa.env: lo escribió pipeline/plan.py; no se edita a mano (cambia caso.env o las entradas y vuelve a correrlo).\n" + \
        "".join(f"{k}={v[k]}\n" for k in ENV_COMPOSE)


# ---------------------------------------------------------------- plomería (viene dada)
def markdown(t: dict) -> str:
    p, pub = t["plan"], t["publica"]
    out = ["# El plan de la casa (pipeline/plan.py)\n"]
    if t["muestra"]:
        out.append("MUESTRA del kit: las decisiones de las estaciones 6 y 7 son de muestra; no son de ninguna laptop.\n")
    out += [f"**Motor: {p['config']}** ({p['a_la_vez']} a la vez). {p['por_que'][:1].upper() + p['por_que'][1:]}.\n", "## Dónde publica Docker cada servicio\n",
            "| Servicio | Publica en | Quién llega |", "|---|---|---|"]
    quien = {"0.0.0.0": "la red de tu casa (si el firewall deja)", "127.0.0.1": "solo la laptop"}
    for s, b in pub.items():
        out.append(f"| {s} | {b or '(sin publicar)'} | {quien.get((b or '').split(':')[0], 'solo los otros contenedores')} |")
    out += ["", "## casa/casa.env\n", "```", t["env"].rstrip(), "```", ""]
    return "\n".join(out)


def main() -> None:
    c = caso()
    a6, a7 = leer_json(INFORME_A6), leer_json(ESTABLE_A7)
    if a6 is None or a7 is None:
        sys.exit("✗ faltan entrada/informe-a6.json o entrada/estable-a7.json (el kit trae MUESTRAS)")
    p = motor(a6, a7, c)
    pub = publicar(mapa_puertas(c), c)
    texto = env(p, pub, c)
    t = {"esquema": ESQUEMA, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
         "muestra": es_muestra(INFORME_A6) or es_muestra(ESTABLE_A7), "plan": p, "publica": pub, "env": texto}
    escribir_texto(CASA_ENV, texto)
    escribir_json(PLAN, t)
    escribir_texto(PLAN.with_suffix(".md"), markdown(t))
    print(f"✓ {p['config']} ({p['a_la_vez']} a la vez) · gateway {pub['gateway']} · métricas {pub['metricas']} · motor {pub['motor']} · postgres sin publicar")
    print("→ casa/casa.env, plan.json, plan.md" + (" (MUESTRA)" if t["muestra"] else ""))


if __name__ == "__main__":
    main()
