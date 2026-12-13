"""¿Qué hace el buffer cuando el disco se llena? Lee disco-lleno.txt (la Jetson: un disco de prueba de 64 MB) y mac-disco.txt
(tu Mac: un volumen tmpfs de 16 MB) y escribe disco.json y disco.md.

    python3 pipeline/disco.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DISCO, ENTRADA, captura, es_muestra, escribir_json, escribir_texto, json_de, kv, leer_texto, secciones, csv_lineas  # noqa: E402


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def disco(texto: str) -> dict:
    """Una captura de disco-lleno.sh → {orden: [lo que pasó, en orden], fotos_pausadas, hizo_lugar, perdidos_al_llenarse,
    perdidos_con_enviador, guardados_lleno, guardados_final, pendientes_lleno, pendientes_final, estado_banda, tracebacks,
    integrity, huecos, problemas: […], muestra}.

    Secciones: «### linea» (el CSV con fase llenando y vaciando), «### tiempos» (perdidos_al_llenarse, perdidos_con_enviador,
    estado_banda, tracebacks), «### despues» (el JSON de revisar) y lo que sigue a «### logs_banda» hasta «### logs_enviador» (las líneas «! …»: «! fotos pausadas…»,
    «! disco lleno … hice lugar …», «! evento perdido …»).

    Criterios:
    - la banda no se cayó: estado_banda «running» al final y 0 tracebacks
    - el orden: primero se pausan las fotos, después (si hace falta) se pierden eventos; nunca al revés
    - cuando llegó el enviador, el buffer volvió a aceptar: guardados creció en la fase vaciando, y pendientes bajó
    - integrity_check ok al final
    - los eventos perdidos quedan como huecos de seq (contar.ultimos_arranques[-1].huecos ≥ perdidos): la Mac los ve. Solo si
      no se purgó nada (contar.purgados = 0): la purga borra lo enviado alrededor de los huecos y el buffer ya no los ve
      (el receptor sí)"""
    raise NotImplementedError("paso 6: disco")


# ---------------------------------------------------------------- plomería (dada)
def markdown(rs: dict) -> str:
    out = ["# El disco lleno", ""]
    for nombre, r in rs.items():
        if r is None:
            out += [f"## {nombre}: falta la captura", ""]
            continue
        de = "MUESTRA del kit" if r["muestra"] else "REAL"
        n = lambda x: f"{x:g}" if isinstance(x, float) else x   # noqa: E731  (7600.0 → 7600)
        nota = (" (la purga ya borró lo enviado alrededor de los huecos: los cuenta el receptor, `bash mac/resumen.sh`)"
                if not r["huecos"] and r["perdidos_al_llenarse"] else "")
        out += [f"## {nombre} ({de})", "", f"- Lo que pasó, en orden: {' → '.join(r['orden']) or '(nada)'}.",
                f"- Al llenarse: {r['guardados_lleno']} guardados, {r['pendientes_lleno']} pendientes, {n(r['perdidos_al_llenarse'])} perdidos.",
                f"- Con el enviador: {r['guardados_final']} guardados, {r['pendientes_final']} pendientes, {n(r['perdidos_con_enviador'])} perdidos más.",
                f"- La banda: {r['estado_banda']} ({n(r['tracebacks'])} tracebacks) · integrity_check {r['integrity']} · huecos de seq {r['huecos']}{nota}.", ""]
        out += [f"- ✗ {x}" for x in r["problemas"]] or ["- ✓ se llenó, no se cayó, y volvió a aceptar"]
        out.append("")
    return "\n".join(out)


def main() -> None:
    rs = {}
    for nombre in ("disco-lleno", "mac-disco"):
        p = captura(nombre, ENTRADA)
        rs[nombre] = disco(leer_texto(p)) if p.exists() else None
    if rs["disco-lleno"] is None:
        raise SystemExit("✗ falta entrada/disco-lleno.txt (la Jetson: disco-lleno.sh; o la MUESTRA del kit)")
    escribir_json(DISCO, rs)
    escribir_texto(DISCO.with_suffix(".md"), markdown(rs))
    for nombre, r in rs.items():
        if r:
            print(f"{nombre}: {' → '.join(r['orden'])} · {'✓' if not r['problemas'] else '✗ ' + r['problemas'][0]}")
    print(f"→ {DISCO.name} y {DISCO.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
