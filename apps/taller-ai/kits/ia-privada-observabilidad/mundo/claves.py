"""Crea las tres claves virtuales del gateway (una sola vez) y deja las llaves que leen Prometheus y la sonda.

    python mundo/claves.py           # crea las que falten; si ya están y sirven, no hace nada
    python mundo/claves.py --listar  # qué claves hay, a qué modelos llegan y su cuota (sin mostrar la llave)

- open-webui: la de la interfaz (en el dojo la usa mundo/trafico.py): chat-grande y chat-chico.
- prometheus: solo para leer /metrics del gateway. En la 1.111.0, /metrics solo acepta claves de administración: una
  clave virtual común recibe 401 («Only proxy admin…»). Por eso es la clave de un usuario «prometheus-lector» con el
  rol proxy_admin_viewer (administrador de solo lectura): lee /metrics, pero no pregunta a ningún modelo (403,
  models = ["no-default-models"]) ni crea claves (403). Sí puede leer otras páginas de administración (las claves, el
  gasto): por eso vive en un archivo que solo lee Prometheus.
- sonda: la de la pregunta de prueba, con cuota mínima (5 por minuto: la sonda pregunta 1; el resto es para verificar.py).
  Es solo de la sonda: si la usas para probar a mano, la sonda se topa con la cuota (429) y falla. En el despacho pregunta a chat-grande; en el
  dojo a chat-chico, el único modelo que escribe de verdad (las réplicas son el simulador y escriben relleno).
Las llaves quedan en .taller/claves.json y, para los contenedores, en observabilidad/secretos/: prometheus.llave,
sonda.llave y motores.llave (la de los motores: llama-server la pide también en /metrics). Prometheus y blackbox las
leen de un archivo, nunca escritas en su YAML. Lo hace el despacho, no tú.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import GATEWAY, MOTORES_ENV, SECRETOS, TALLER, claves, escribir_json, http_json, leer_env, maestra  # noqa: E402

URL = f"http://127.0.0.1:{GATEWAY}"
PEDIDO = {
    "open-webui": {"models": ["chat-grande", "chat-chico"]},
    "prometheus": {"models": ["no-default-models"]},
    "sonda": {"models": ["chat-chico"], "rpm_limit": 5, "tpm_limit": 6000},
}


def sirve(llave: str) -> bool:
    st, d = http_json(f"{URL}/key/info?key={llave}", clave=maestra())
    return st == 200 and bool(d.get("info"))


def main() -> None:
    if not maestra():
        sys.exit("✗ gateway.env no trae LITELLM_MASTER_KEY")
    st, _ = http_json(f"{URL}/health/liveliness")
    if st != 200:
        sys.exit("✗ el gateway no contesta: python mundo/gateway.py arrancar")
    hay = claves()
    if "--listar" in sys.argv:
        for alias in PEDIDO:
            if alias in hay:
                st, d = http_json(f"{URL}/key/info?key={hay[alias]}", clave=maestra())
                i = d.get("info", {})
                print(f"{alias:<11} modelos {i.get('models')} · rpm {i.get('rpm_limit')} · tpm {i.get('tpm_limit')} · sk-…{hay[alias][-4:]}")
        return
    for alias, extra in PEDIDO.items():
        if alias in hay and sirve(hay[alias]):
            print(f"✓ {alias}: ya existe (sk-…{hay[alias][-4:]})")
            continue
        http_json(f"{URL}/key/delete", {"key_aliases": [alias]}, clave=maestra(), timeout=30)   # una vieja con el mismo nombre (otra corrida), fuera
        if alias == "prometheus":   # la clave de un usuario de solo lectura (rol proxy_admin_viewer)
            st, d = http_json(f"{URL}/user/new", {"user_id": "prometheus-lector", "user_role": "proxy_admin_viewer", "key_alias": alias,
                                                  **extra}, clave=maestra(), timeout=30)
            if st != 200:       # el usuario ya existía (otra corrida): solo una clave nueva para él
                st, d = http_json(f"{URL}/key/generate", {"user_id": "prometheus-lector", "key_alias": alias, **extra}, clave=maestra(), timeout=30)
        else:
            st, d = http_json(f"{URL}/key/generate", {"key_alias": alias, **extra}, clave=maestra(), timeout=30)
        if st != 200 or "key" not in d:
            sys.exit(f"✗ no pude crear la clave {alias} ({st}): {d}")
        hay[alias] = d["key"]
        print(f"✓ {alias}: creada (sk-…{d['key'][-4:]}) · modelos {extra['models']}" + (" · rol proxy_admin_viewer" if alias == "prometheus" else ""))
    escribir_json(TALLER / "claves.json", hay)
    SECRETOS.mkdir(parents=True, exist_ok=True)
    llaves = {"prometheus": hay["prometheus"], "sonda": hay["sonda"], "motores": leer_env(MOTORES_ENV)["VLLM_CLAVE"]}
    for nombre, valor in llaves.items():
        p = SECRETOS / f"{nombre}.llave"
        p.write_text(valor)
        p.chmod(0o644)   # el contenedor lee como otro usuario; en el despacho, el archivo es del usuario de Prometheus (0600)
    print("  llaves para los contenedores: observabilidad/secretos/prometheus.llave, sonda.llave y motores.llave")


if __name__ == "__main__":
    main()
