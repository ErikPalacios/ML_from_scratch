"""Paso 7: ¿la casa está lista? Resume la carga del aula que corrió tu Mac (directo por el túnel, por la red con el gateway, y
la fila con el doble de personas), la juzga con el criterio y junta las tres partes: las puertas (puertas.json), la carga y
el arranque después del corte de luz (arranque.json).

    python3 pipeline/informe.py     # entrada/carga.json + puertas.json + arranque.json → informe.json e informe.md

Contrato:
- resumir(tanda) -> {"nombre", "personas", "peticiones", "errores", "ttft_p50_ms", "ttft_p95_ms", "e2e_p95_ms", "tokens",
  "status"}. tanda es una de carga["tandas"]: {"nombre", "url", "personas", "medidas": [una por pregunta]}. errores = medidas
  con ok False; los percentiles (mundo.comun.percentil) solo de las que salieron bien; tokens = suma de tokens_salida de las
  buenas; status = {"200": n, "429": m, …} con el status de cada medida como texto (0 = no hubo respuesta: «0»).
- comparar(res, crit, huella, carga) -> {"sobrecosto_ms", "no_cumple": [str]}. res = {nombre: resumir(…)} con «directo»,
  «red» y «fila». sobrecosto_ms = TTFT p95 de «red» − el de «directo» (1 decimal; None si falta alguno). no_cumple, cada
  razón con su número: falta una tanda; «red» con errores > ERRORES_MAX; «red» con TTFT p95 > TTFT_P95_MS; sobrecosto >
  SOBRECOSTO_MS; «fila» con errores > ERRORES_MAX (y si hubo 429, decirlo: el gateway rechazó en vez de dejar esperar);
  carga["criterio_sha256"] distinto de huella.
- veredicto(puertas, cmp, arranque) -> {"lista", "partes": [{"parte", "ok", "razones"}]}, en este orden: «puertas»,
  «carga», «arranque». puertas es puertas.json (o None si falta), cmp lo de comparar() (o None), arranque es arranque.json (o
  None). Una parte que falta: ok False y la razón dice qué correr (python3 pipeline/puertas.py, bash mac/carga.sh, python3
  pipeline/arranque.py). Razones de puertas: los «por_que» de sus filas que no están bien, las pruebas con llave que no
  dieron lo esperado («<que>: <status>, se espera <esperado>») y «la llave maestra está en tu Mac» si maestra_en_mac. Las de
  carga: cmp["no_cumple"]. Las de arranque: arranque["no_cumple"]. lista = las tres ok.
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (ARRANQUE, CARGA, INFORME, PLAN, PUERTAS, caso, criterio, escribir_json, escribir_texto, huella_criterio,  # noqa: E402
                         leer_json, percentil)

ESQUEMA = "gpu-casa/informe v1"
TANDAS = ["directo", "red", "fila"]


def resumir(tanda: dict) -> dict:
    raise NotImplementedError("paso 5: resumir")


def comparar(res: dict, crit: dict, huella: str, carga: dict) -> dict:
    raise NotImplementedError("paso 5: comparar")


def veredicto(puertas: dict | None, cmp: dict | None, arranque: dict | None) -> dict:
    raise NotImplementedError("paso 7: veredicto")


# ---------------------------------------------------------------- plomería (viene dada)
def markdown(t: dict) -> str:
    v = t["veredicto"]
    out = ["# ¿La casa está lista? (pipeline/informe.py)\n"]
    if t["muestra"]:
        out.append("MUESTRA del kit: hay datos de muestra en las entradas; no son de ninguna laptop.\n")
    out.append(f"**{'Sí: la laptop está lista para servir a toda la casa.' if v['lista'] else 'Todavía no.'}** Motor: {t['config']} ({t['a_la_vez']} a la vez).\n")
    if t["tandas"]:
        out += ["| Tanda | A la vez | Preguntas | Errores | TTFT p50 | TTFT p95 | Status |", "|---|---|---|---|---|---|---|"]
        for r in t["tandas"]:
            out.append(f"| {r['nombre']} | {r['personas']} | {r['peticiones']} | {r['errores']} | {r['ttft_p50_ms']} ms | {r['ttft_p95_ms']} ms | {', '.join(f'{k} ×{v}' for k, v in r['status'].items())} |")
        out.append(f"\nLo que suman la red y el gateway al TTFT p95: **{t['sobrecosto_ms']} ms**.\n")
    for p in v["partes"]:
        out.append(f"- {'✓' if p['ok'] else '✗'} **{p['parte']}**" + ("" if p["ok"] else ": " + "; ".join(p["razones"])))
    out += ["", "Lo que no se mide aquí: internet (la página del router y el celular en datos), otras redes y muchas horas (la estación 7).", ""]
    return "\n".join(out)


def main() -> None:
    c = caso()
    carga, plan = leer_json(CARGA), leer_json(PLAN) or {}
    res, cmp = {}, None
    if carga:
        res = {t["nombre"]: resumir(t) for t in carga["tandas"]}
        cmp = comparar(res, criterio(c), huella_criterio(c), carga)
    pu, ar = leer_json(PUERTAS), leer_json(ARRANQUE)
    v = veredicto(pu, cmp, ar)
    p = plan.get("plan") or {}
    t = {"esquema": ESQUEMA, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
         "muestra": any(bool((x or {}).get("muestra")) for x in (carga, pu, ar, plan)),
         "config": (carga or {}).get("config") or p.get("config"), "a_la_vez": (carga or {}).get("a_la_vez") or p.get("a_la_vez"),
         "tandas": [res[n] for n in TANDAS if n in res], "sobrecosto_ms": (cmp or {}).get("sobrecosto_ms"), "veredicto": v}
    escribir_json(INFORME, t)
    escribir_texto(INFORME.with_suffix(".md"), markdown(t))
    for r in t["tandas"]:
        print(f"  {r['nombre']:<8} {r['personas']:>2} a la vez · {r['peticiones']} preguntas, {r['errores']} con error · TTFT p95 {r['ttft_p95_ms']} ms")
    for x in v["partes"]:
        print(f"{'✓' if x['ok'] else '✗'} {x['parte']:<9} " + ("bien" if x["ok"] else "; ".join(x["razones"])))
    print(f"{'LISTA' if v['lista'] else 'todavía no'} → informe.json, informe.md" + (" (MUESTRA)" if t["muestra"] else ""))


if __name__ == "__main__":
    main()
