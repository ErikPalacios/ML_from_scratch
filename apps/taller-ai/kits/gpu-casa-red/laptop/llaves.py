"""Crea las llaves del gateway de la casa (una sola vez) con la llave maestra, que nunca sale de la laptop. Dado: no se toca.
Corre en Ubuntu (WSL2) de la laptop, con el python3 del sistema (solo la biblioteca estándar); lo llama laptop/casa.sh llaves:

    python3 ~/dojo/casa/laptop/llaves.py            # crea las que falten; si ya están y sirven, no hace nada
    python3 ~/dojo/casa/laptop/llaves.py --listar   # qué llaves hay, a qué modelos llegan y su tope (sin mostrar la llave)

Las tres llaves (llaves «virtuales» de LiteLLM: viven en el Postgres del gateway, cada una con sus permisos y topes):
- aula: la que usan los equipos de la casa para preguntar. Solo el modelo «aula», con tope de AULA_RPM preguntas por minuto
  entre todos (caso.env). Si alguien se pasa, LiteLLM contesta 429 al momento: el tope es para un script en un ciclo, no
  para la clase.
- profe: la tuya, para probar a mano sin gastarle el tope al aula. Solo el modelo «aula», sin tope.
- prometheus: solo para leer /metrics/ del gateway. En la 1.111.0, /metrics solo acepta llaves de administración: es la de
  un usuario «prometheus-lector» con el rol proxy_admin_viewer (administrador de SOLO lectura, como en IA Privada 7). No
  pregunta a ningún modelo (models = ["no-default-models"]) ni crea llaves.
Las deja en ~/dojo/casa/secretos/<nombre>.llave (permisos 600). mac/traer.sh copia a tu Mac SOLO aula, prometheus y el token
de métricas. La maestra (secretos/maestra) no se copia nunca: con ella se crean y se borran llaves.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
SECRETOS = Path(os.environ.get("DOJO_SECRETOS") or KIT / "secretos")   # DOJO_SECRETOS: solo para el ensayo en tu Mac


def leer(clave: str) -> str:
    for linea in (KIT / "caso.env").read_text().splitlines():
        if linea.startswith(clave + "="):
            return linea.split("=", 1)[1].split("#", 1)[0].strip()
    sys.exit(f"✗ caso.env no trae {clave}")


URL = os.environ.get("DOJO_GATEWAY") or f"http://127.0.0.1:{leer('GATEWAY_PUERTO')}"   # DOJO_GATEWAY: solo para el ensayo
MODELO = leer("MODELO_AULA")
PEDIDO = {
    "aula": {"models": [MODELO], "rpm_limit": int(leer("AULA_RPM"))},
    "profe": {"models": [MODELO]},
    "prometheus": {"models": ["no-default-models"]},
}


def maestra() -> str:
    p = SECRETOS / "maestra"
    if not p.exists():
        sys.exit("✗ falta secretos/maestra: bash ~/dojo/casa/laptop/casa.sh secretos")
    return p.read_text().strip()


def http_json(url: str, datos: dict | None = None, timeout: float = 30) -> tuple[int, dict]:
    pedido = urllib.request.Request(url, data=json.dumps(datos).encode() if datos is not None else None,
                                    headers={"Authorization": f"Bearer {maestra()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            return e.code, {}
    except (urllib.error.URLError, OSError) as e:
        return 0, {"error": str(e)}


def guardadas() -> dict[str, str]:
    return {a: (SECRETOS / f"{a}.llave").read_text().strip() for a in PEDIDO if (SECRETOS / f"{a}.llave").exists()}


def sirve(llave: str) -> bool:
    st, d = http_json(f"{URL}/key/info?key={llave}")
    return st == 200 and bool(d.get("info"))


def guardar(alias: str, llave: str) -> None:
    p = SECRETOS / f"{alias}.llave"
    p.write_text(llave + "\n")
    os.chmod(p, 0o600)


def main() -> None:
    st, _ = http_json(f"{URL}/health/liveliness")
    if st != 200:
        sys.exit(f"✗ el gateway no contesta en {URL}: bash ~/dojo/casa/laptop/casa.sh subir (y espera a que diga «gateway listo»)")
    hay = guardadas()
    if "--listar" in sys.argv:
        for alias in PEDIDO:
            if alias in hay:
                st, d = http_json(f"{URL}/key/info?key={hay[alias]}")
                i = d.get("info", {})
                print(f"{alias:<11} modelos {i.get('models')} · rpm {i.get('rpm_limit')} · usuario {i.get('user_id') or '-'} · sk-…{hay[alias][-4:]}")
            else:
                print(f"{alias:<11} (no existe todavía)")
        return
    for alias, extra in PEDIDO.items():
        if alias in hay and sirve(hay[alias]):
            print(f"✓ {alias}: ya existe (sk-…{hay[alias][-4:]})")
            continue
        http_json(f"{URL}/key/delete", {"key_aliases": [alias]})   # una vieja con el mismo nombre (otra instalación), fuera
        if alias == "prometheus":   # la llave de un usuario de solo lectura (rol proxy_admin_viewer)
            st, d = http_json(f"{URL}/user/new", {"user_id": "prometheus-lector", "user_role": "proxy_admin_viewer", "key_alias": alias, **extra})
            if st != 200:       # el usuario ya existía: solo una llave nueva para él
                st, d = http_json(f"{URL}/key/generate", {"user_id": "prometheus-lector", "key_alias": alias, **extra})
        else:
            st, d = http_json(f"{URL}/key/generate", {"key_alias": alias, **extra})
        if st != 200 or "key" not in d:
            sys.exit(f"✗ no pude crear la llave {alias} ({st}): {d}")
        guardar(alias, d["key"])
        print(f"✓ {alias}: creada (sk-…{d['key'][-4:]}) · modelos {extra['models']}"
              + (f" · {extra['rpm_limit']} por minuto" if "rpm_limit" in extra else "")
              + (" · rol proxy_admin_viewer" if alias == "prometheus" else ""))
    print(f"  quedaron en {SECRETOS}/ (aula.llave, profe.llave, prometheus.llave). Para tu Mac: bash mac/traer.sh llaves")


if __name__ == "__main__":
    main()
