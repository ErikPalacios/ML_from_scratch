"""La clave de servicio del juez en el gateway, y juez.env: cómo se conecta el examen al juez (paso 1).

    python pipeline/clave_juez.py            # crea o actualiza la clave «juez» y escribe juez.env; se puede correr las veces que quieras
    python pipeline/clave_juez.py --ver      # lo que el gateway dice de la clave «juez» (sin mostrar la clave)

En el despacho el examen corre de noche contra el mismo gateway que usan los abogados de día. Su juez tiene su propia
clave: así el registro dice qué fue del examen, su cuota no se come la de nadie (ni la de nadie se come la suya) y,
sobre todo, esa clave solo puede llamar al juez: si alguien le pone un respaldo al juez, el gateway no lo puede usar
con esta clave y el veredicto falla en vez de salir de otro modelo.

Contrato (lo revisa verificar.py clave):
- Habla con el gateway de gateway.env (GATEWAY_URL) con la clave maestra: es una tarea de administración. La maestra
  nunca sale de aquí.
- REGLAS: lo que puede la clave «juez» (key_alias «juez»): models = solo ["juez"] (ni chat-grande ni chat-chico) y su
  propia cuota (rpm_limit y tpm_limit) que alcance para calibrar sin esperar: 68 veredictos seguidos en ≈ 40 s.
- clave(reglas, vieja) → la clave: si vieja (la CLAVE de juez.env) existe en el gateway, la actualiza (/key/update);
  si no, la crea (/key/generate). Si vieja es la maestra, no la toca: crea una nueva. Si ya hay una «juez» que
  juez.env no tiene, la borra (/key/delete por key_aliases) y crea otra (LiteLLM no deja dos claves con el mismo alias,
  y del gateway no se recupera una clave).
- escribir_juez_env(clave) escribe juez.env: URL (el gateway con /v1), CLAVE (la de servicio del juez) y MODELO (juez:
  el nombre en el gateway, no el motor). Ni la maestra ni la clave de los motores.
Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import JUEZ_ENV, gateway_url, gw, leer_env, maestra, mensaje  # noqa: E402

ALIAS_CLAVE = "juez"
MODELO = "juez"
REGLAS = {
    # solo el juez: con esta clave, un respaldo a otro modelo se salta («the caller is not authorized»)
    "models": [MODELO],
    # su propia cuota: calibrar son 68 veredictos de ≈ 300 tokens en ≈ 40 s; el examen, ≈ 40 en ≈ 30 s
    "rpm_limit": 300,
    "tpm_limit": 150_000,
}


def clave(reglas: dict, vieja: str | None) -> str:
    m = maestra()
    if not m:
        sys.exit("✗ gateway.env: falta LITELLM_MASTER_KEY")
    if vieja and vieja != m:
        st, _, _ = gw(f"/key/info?key={vieja}", clave=m)
        if st == 200:
            st, d, _ = gw("/key/update", {"key": vieja, "key_alias": ALIAS_CLAVE, **reglas}, m)
            if st == 200:
                return vieja
            if st != 404:
                sys.exit(f"✗ /key/update contestó {st}: {mensaje(d)}")
    st, d, _ = gw("/key/generate", {"key_alias": ALIAS_CLAVE, **reglas}, m)
    if st == 400 and "already exists" in mensaje(d):
        print(f"  ya había una clave «{ALIAS_CLAVE}» en el gateway que juez.env no tiene: la borro y creo otra", flush=True)
        gw("/key/delete", {"key_aliases": [ALIAS_CLAVE]}, m)
        st, d, _ = gw("/key/generate", {"key_alias": ALIAS_CLAVE, **reglas}, m)
    if st != 200:
        sys.exit(f"✗ /key/generate contestó {st}: {mensaje(d)}")
    return d["key"]


def escribir_juez_env(k: str) -> None:
    JUEZ_ENV.write_text("# Cómo se conecta el examen al juez (lo escribe pipeline/clave_juez.py). Nunca la maestra ni la de los motores.\n"
                        f"URL={gateway_url()}/v1\nCLAVE={k}\nMODELO={MODELO}\n")


def ver() -> None:
    e = leer_env(JUEZ_ENV)
    if not e.get("CLAVE"):
        sys.exit("✗ todavía no hay juez.env: python pipeline/clave_juez.py")
    st, d, _ = gw(f"/key/info?key={e['CLAVE']}", clave=maestra())
    if st != 200:
        sys.exit(f"✗ la CLAVE de juez.env no existe en el gateway ({st}): python pipeline/clave_juez.py")
    i = d.get("info", {})
    print(f"  «{i.get('key_alias')}» {e['CLAVE'][:6]}… · modelos {i.get('models')} · rpm {i.get('rpm_limit')} · tpm {i.get('tpm_limit')} · URL {e.get('URL')}")


def main() -> None:
    if "--ver" in sys.argv:
        return ver()
    k = clave(REGLAS, leer_env(JUEZ_ENV).get("CLAVE"))
    escribir_juez_env(k)
    print(f"✓ clave «{ALIAS_CLAVE}»: {k[:6]}… · modelos {REGLAS['models']} · rpm {REGLAS['rpm_limit']:,} · tpm {REGLAS['tpm_limit']:,}")
    print(f"✓ juez.env escrito: URL={gateway_url()}/v1 · MODELO={MODELO} (la clave completa solo vive ahí)")


if __name__ == "__main__":
    main()
