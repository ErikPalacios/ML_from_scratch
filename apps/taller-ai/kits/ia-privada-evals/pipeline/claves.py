"""La clave virtual de tu RAG en el gateway, y rag.env: cómo se conecta tu API (paso 2).

    python pipeline/claves.py            # crea o actualiza la clave «rag» y escribe rag.env; se puede correr las veces que quieras
    python pipeline/claves.py --ver      # lo que el gateway dice de la clave «rag» (sin mostrar la clave)

Contrato (lo revisa verificar.py claves):
- Habla con el gateway de gateway.env (GATEWAY_URL) con la clave maestra: es una tarea de administración. La maestra
  nunca sale de aquí: ni a rag.env ni a ningún otro lado.
- REGLAS: lo que puede la clave «rag» (key_alias «rag»): solo los modelos que tu RAG necesita, el que pide y su
  respaldo (si la clave no puede usar el respaldo, el gateway se lo salta y la pregunta falla cuando el grande se
  cae), y su propia cuota (rpm_limit y tpm_limit), para que un RAG descompuesto no deje sin modelo a nadie más.
- clave(reglas, vieja) → la clave: si vieja (la CLAVE de rag.env) existe en el gateway, la actualiza (/key/update);
  si no, la crea (/key/generate). Si vieja es la maestra (alguien la pegó en rag.env), no la toca: crea una nueva.
  LiteLLM no deja dos claves con el mismo alias, y del gateway no se puede recuperar una clave (guarda su hash): si
  ya hay una «rag» que rag.env no tiene, la borra (/key/delete por key_aliases) y crea otra. Eso es rotarla.
- escribir_rag_env(clave, antes) escribe rag.env: LLM_URL (el gateway con /v1), CLAVE (la virtual), ALIAS (chat-grande: el nombre, no el motor) y
  SAL (la sal del seudónimo de cada persona: se crea una vez con secrets y se conserva; si cambia, el registro ya no
  junta a la misma persona). Ni la maestra ni la clave de los motores.
Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import RAG_ENV, gateway_url, gw, leer_env, maestra, mensaje  # noqa: E402

ALIAS_CLAVE = "rag"
REGLAS = {
    # el modelo que pide tu RAG y su respaldo: los dos, o el respaldo no sirve
    "models": ["chat-grande", "chat-chico"],
    # su propia cuota: una pregunta del RAG son ≈ 2,000 tokens; 60 por minuto sobra para el dojo y para el examen
    "rpm_limit": 60,
    "tpm_limit": 200_000,
}


def maestra_o_sal() -> str:
    m = maestra()
    if not m:
        sys.exit("✗ gateway.env: falta LITELLM_MASTER_KEY (paso 1)")
    return m


def clave(reglas: dict, vieja: str | None) -> str:
    """La clave «rag»: la actualiza si ya existe en el gateway, o la crea."""
    m = maestra_o_sal()
    if vieja and vieja != m:                 # a la maestra nunca se le cambian modelos ni cuota: es la de administrar
        st, _, _ = gw(f"/key/info?key={vieja}", clave=m)
        if st == 200:
            st, d, _ = gw("/key/update", {"key": vieja, "key_alias": ALIAS_CLAVE, **reglas}, m)
            if st == 200:
                return vieja
            if st != 404:                    # 404: la borraron hace poco (/key/info todavía la recordaba): se crea otra
                sys.exit(f"✗ /key/update contestó {st}: {mensaje(d)}")
    st, d, _ = gw("/key/generate", {"key_alias": ALIAS_CLAVE, **reglas}, m)
    if st == 400 and "already exists" in mensaje(d):    # una «rag» huérfana (rag.env ya no la tiene): se rota
        print(f"  ya había una clave «{ALIAS_CLAVE}» en el gateway que rag.env no tiene: la borro y creo otra", flush=True)
        gw("/key/delete", {"key_aliases": [ALIAS_CLAVE]}, m)
        st, d, _ = gw("/key/generate", {"key_alias": ALIAS_CLAVE, **reglas}, m)
    if st != 200:
        sys.exit(f"✗ /key/generate contestó {st}: {mensaje(d)}")
    return d["key"]


def ver() -> None:
    e = leer_env(RAG_ENV)
    if not e.get("CLAVE"):
        sys.exit("✗ todavía no hay rag.env: python pipeline/claves.py")
    st, d, _ = gw(f"/key/info?key={e['CLAVE']}", clave=maestra_o_sal())
    if st != 200:
        sys.exit(f"✗ la CLAVE de rag.env no existe en el gateway ({st}): python pipeline/claves.py")
    i = d.get("info", {})
    print(f"  «{i.get('key_alias')}» {e['CLAVE'][:6]}… · modelos {i.get('models')} · rpm {i.get('rpm_limit')} · tpm {i.get('tpm_limit')}")


def escribir_rag_env(k: str, antes: dict) -> None:
    """rag.env con LLM_URL, CLAVE, ALIAS y SAL (la de antes si ya había una; si no, una nueva)."""
    sal = antes.get("SAL") or secrets.token_hex(16)
    RAG_ENV.write_text("# Cómo se conecta tu RAG al gateway (lo escribe pipeline/claves.py). Nunca la maestra ni la de los motores.\n"
                       f"LLM_URL={gateway_url()}/v1\nCLAVE={k}\nALIAS=chat-grande\n"
                       "# La sal del seudónimo de cada persona (el «user» que ve el gateway): secreta y fija\n"
                       f"SAL={sal}\n")


def main() -> None:
    if "--ver" in sys.argv:
        return ver()
    if not REGLAS.get("models"):
        sys.exit("✗ REGLAS está vacío: qué modelos y qué cuota tiene la clave «rag» (paso 2)")
    e = leer_env(RAG_ENV)
    k = clave(REGLAS, e.get("CLAVE"))
    escribir_rag_env(k, e)
    print(f"✓ clave «{ALIAS_CLAVE}»: {k[:6]}… · modelos {REGLAS['models']}"
          + "".join(f" · {x.replace('_limit', '')} {REGLAS[x]:,}" for x in ("rpm_limit", "tpm_limit") if REGLAS.get(x)))
    print(f"✓ rag.env escrito: LLM_URL={gateway_url()}/v1 · ALIAS=chat-grande · SAL {'conservada' if e.get('SAL') else 'nueva'} (la clave completa solo vive ahí)")


if __name__ == "__main__":
    main()
