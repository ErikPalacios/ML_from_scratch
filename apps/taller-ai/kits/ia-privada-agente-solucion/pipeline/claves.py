"""Paso 4: las claves del agente en el gateway. Una por persona, solo para el nombre «agente», con su cuota.

¿Por qué no usar la clave del chat? Porque el chat de Ana tiene una cuota pensada para una persona que escribe: 4
peticiones por minuto y 2 a la vez. Un agente hace 6 llamadas en ≈ 45 s: con la clave del chat, la quinta llamada
choca con el límite y, peor, mientras el agente trabaja, Ana se queda sin chat. ¿Y por qué una por persona? Porque en
LiteLLM 1.111.0 el límite de peticiones a la vez (max_parallel_requests) es por clave, no por persona: para que cada
persona tenga a lo más UN agente corriendo, cada persona necesita su clave de agente.

Contrato (lo usan pipeline/agente.py vía agente.env, verificar.py, romper.py; usa estos nombres):
- POR_PERSONA = {"max_parallel_requests": 1, "rpm_limit": 20, "tpm_limit": 60_000}: una llamada a la vez por persona
  (un agente es una cadena de llamadas: con 1, dos agentes de la misma persona no corren juntos); 20 llamadas por
  minuto (un agente de 6 pasos hace ≈ 8; el map-reduce de 12 contratos, 13 en ≈ 30 s); 60,000 tokens por minuto
  (cuatro tareas de ≈ 15,000).
- crear() -> dict[oid, clave]: borra las claves de agente que hubiera (por su alias «agente-<oid>») y crea una por
  persona del directorio con POST /key/generate y la clave maestra: models = ["agente"] (solo ese nombre: con esta
  clave no se llega a chat-grande), user_id = el oid (el id de Entra ID, no el nombre), key_alias, metadata
  {"uso": "agente"} y POR_PERSONA. Escribe agente.env: AGENTE_URL, AGENTE_MODELO=agente y una línea
  CLAVE_<oid con _ en vez de -> = sk-… por persona.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import AGENTE_ENV, directorio, gateway_url, gw, maestra, mensaje  # noqa: E402

# --- las claves del agente
POR_PERSONA = {"max_parallel_requests": 1, "rpm_limit": 20, "tpm_limit": 60_000}


def crear() -> dict[str, str]:
    personas = directorio()["personas"]
    alias = [f"agente-{p['oid']}" for p in personas]
    gw("/key/delete", {"key_aliases": alias}, maestra())          # si no había, contesta error y no pasa nada
    claves = {}
    for p in personas:
        cod, r, _ = gw("/key/generate", {"models": ["agente"], "user_id": p["oid"], "key_alias": f"agente-{p['oid']}",
                                         "metadata": {"uso": "agente"}, **POR_PERSONA}, maestra())
        if cod != 200:
            raise RuntimeError(f"/key/generate contestó {cod}: {mensaje(r)}")
        claves[p["oid"]] = r["key"]
    lineas = ["# Las claves del agente: una por persona, solo para el nombre «agente». Las escribe pipeline/claves.py.",
              f"AGENTE_URL={gateway_url()}", "AGENTE_MODELO=agente"]
    lineas += [f"CLAVE_{oid.replace('-', '_')}={k}" for oid, k in claves.items()]
    AGENTE_ENV.write_text("\n".join(lineas) + "\n")
    AGENTE_ENV.chmod(0o600)
    return claves
# --- fin de las claves del agente


if __name__ == "__main__":
    c = crear()
    print(f"✓ {len(c)} claves de agente (una por persona), solo para «agente», "
          f"{POR_PERSONA['max_parallel_requests']} a la vez, {POR_PERSONA['rpm_limit']} por minuto · agente.env escrito")
