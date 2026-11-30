"""Las claves virtuales de cada app y la cuota de cada abogada, en el gateway (pasos 3 y 4).

    python pipeline/claves.py            # crea o actualiza todo; se puede correr las veces que quieras
    python pipeline/claves.py --listar   # qué claves hay en el gateway y sus límites (sin mostrar las claves)

Contrato (lo revisa verificar.py claves cuota):
- Habla con el gateway de gateway.env (GATEWAY_URL) con la clave maestra. Ninguna app usa la maestra.
- APPS: una clave virtual por app, con alias, solo los modelos que necesita y sus límites. Si el alias ya existe en
  claves.local.json y el gateway lo reconoce, la actualiza (/key/update); si no, la crea (/key/generate).
- Guarda las claves en claves.local.json ({alias: clave}) y la de Open WebUI en webui.env (OPENAI_API_BASE_URL y
  OPENAI_API_KEY), que es como Open WebUI se conecta a un servidor compatible con OpenAI.
- La cuota de cada persona (paso 4) es el presupuesto «abogada» (/budget/new o /budget/update) con los números de
  cuota.env: tpm_limit, rpm_limit, max_parallel_requests y max_budget = TOKENS_HORA × PRECIO_TOKEN con
  budget_duration de 1h. config.yaml lo aplica a cada persona que llega con su Id en el campo «user».
Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CLAVES, CUOTA_ENV, WEBUI_ENV, escribir_json, gateway_url, gw, leer_env, leer_json, maestra, mensaje  # noqa: E402

PRESUPUESTO = "abogada"
APPS = {
    # Open WebUI: la interfaz de los abogados. Solo inferencia, los dos modelos de chat. Sin límites por clave: los
    # límites son por persona (el presupuesto «abogada»), porque todas las personas llegan con esta misma clave.
    "open-webui": {"models": ["chat-grande", "chat-chico"]},
    # La sonda del SLA: una pregunta por minuto (≈ 1,500 tokens). Cuota mínima: si se enloquece, no le quita a nadie.
    "sonda": {"models": ["chat-grande"], "rpm_limit": 2, "tpm_limit": 3000, "max_parallel_requests": 1},
    # Las pruebas de carga (paso 5): su propia clave y su propia cuota, para que no se cuenten como abogadas.
    "pruebas": {"models": ["chat-grande"], "rpm_limit": 60, "tpm_limit": 600000},
}


def maestra_o_sal() -> str:
    m = maestra()
    if not m:
        sys.exit("✗ gateway.env: falta LITELLM_MASTER_KEY (paso 1)")
    return m


def presupuesto() -> dict:
    """El presupuesto «abogada» con los números de cuota.env: lo crea, o lo actualiza si ya existe."""
    c = leer_env(CUOTA_ENV)
    faltan = [k for k in ("TPM_PERSONA", "RPM_PERSONA", "A_LA_VEZ_PERSONA", "TOKENS_HORA", "PRECIO_TOKEN") if not c.get(k)]
    if faltan:
        sys.exit(f"✗ cuota.env: faltan {', '.join(faltan)} (paso 4)")
    cuerpo = {"budget_id": PRESUPUESTO, "tpm_limit": int(c["TPM_PERSONA"]), "rpm_limit": int(c["RPM_PERSONA"]),
              "max_parallel_requests": int(c["A_LA_VEZ_PERSONA"]),
              "max_budget": round(int(c["TOKENS_HORA"]) * float(c["PRECIO_TOKEN"]), 6), "budget_duration": "1h"}
    st, d, _ = gw("/budget/info", {"budgets": [PRESUPUESTO]}, maestra_o_sal())
    ruta = "/budget/update" if st == 200 and d else "/budget/new"   # si no existe, /budget/info contesta 200 con []
    st, d, _ = gw(ruta, cuerpo, maestra_o_sal())
    if st != 200:
        sys.exit(f"✗ {ruta} contestó {st}: {mensaje(d)}")
    return cuerpo


def clave(alias: str, reglas: dict, guardadas: dict) -> str:
    """La clave virtual de una app: la actualiza si ya existe, o la crea."""
    m = maestra_o_sal()
    vieja = guardadas.get(alias)
    if vieja:
        st, _, _ = gw(f"/key/info?key={vieja}", clave=m)
        if st == 200:
            st, d, _ = gw("/key/update", {"key": vieja, "key_alias": alias, **reglas}, m)
            if st != 200:
                sys.exit(f"✗ /key/update de {alias} contestó {st}: {mensaje(d)}")
            return vieja
    st, d, _ = gw("/key/generate", {"key_alias": alias, **reglas}, m)
    if st != 200:
        sys.exit(f"✗ /key/generate de {alias} contestó {st}: {mensaje(d)}")
    return d["key"]


def listar() -> None:
    st, d, _ = gw("/key/list?return_full_object=true&size=50", clave=maestra_o_sal())
    if st != 200:
        sys.exit(f"✗ /key/list contestó {st}: {mensaje(d)}")
    for k in d.get("keys", []):
        if isinstance(k, dict) and k.get("key_alias"):
            print(f"  {k['key_alias']:<11} modelos {k.get('models')} · tpm {k.get('tpm_limit')} · rpm {k.get('rpm_limit')} · a la vez {k.get('max_parallel_requests')}")


def main() -> None:
    if "--listar" in sys.argv:
        return listar()
    if leer_env(CUOTA_ENV).get("TPM_PERSONA"):
        p = presupuesto()
        print(f"✓ presupuesto «{PRESUPUESTO}»: tpm {p['tpm_limit']:,} · rpm {p['rpm_limit']} · {p['max_parallel_requests']} a la vez · "
              f"US${p['max_budget']} cada {p['budget_duration']} (= {p['max_budget'] / float(leer_env(CUOTA_ENV)['PRECIO_TOKEN']):,.0f} tokens)")
    else:
        print("  cuota.env vacío: la cuota de cada persona es el paso 4")
    guardadas = leer_json(CLAVES, {}) or {}
    for alias, reglas in APPS.items():
        guardadas[alias] = clave(alias, reglas, guardadas)
        print(f"✓ clave «{alias}»: {guardadas[alias][:6]}… · modelos {reglas['models']}"
              + "".join(f" · {k.replace('_limit', '').replace('max_parallel_requests', 'a la vez')} {v:,}" for k, v in reglas.items() if k != "models"))
    escribir_json(CLAVES, guardadas)
    WEBUI_ENV.write_text("# Cómo se conecta Open WebUI al gateway (lo escribe pipeline/claves.py). Nunca la clave maestra.\n"
                         f"OPENAI_API_BASE_URL={gateway_url()}/v1\nOPENAI_API_KEY={guardadas['open-webui']}\n")
    print("✓ claves.local.json y webui.env escritos (las claves completas solo viven ahí)")


if __name__ == "__main__":
    main()
