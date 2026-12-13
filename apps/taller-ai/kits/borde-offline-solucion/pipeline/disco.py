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
    s = secciones(texto)
    t = kv(s.get("tiempos", []))
    filas = csv_lineas(s.get("linea", []))
    llen = [f for f in filas if f.get("fase") == "llenando"]
    vac = [f for f in filas if f.get("fase") == "vaciando"]
    # Los logs de la banda traen sus propios «### banda» y «### corre»: se toma el texto entero entre «### logs_banda» y
    # «### logs_enviador», no la sección.
    tramo = texto.split("\n### logs_banda\n", 1)[-1].split("\n### logs_enviador\n", 1)[0] if "\n### logs_banda\n" in texto else ""
    logs = [l for l in tramo.splitlines() if l.startswith("! ")]
    orden = []
    for l in logs:
        tipo = ("fotos_pausadas" if l.startswith("! fotos pausadas") else "hizo_lugar" if l.startswith("! disco lleno")
                else "perdido" if l.startswith("! evento perdido") else "fotos_activas" if "otra vez activas" in l else "otro")
        if not orden or orden[-1] != tipo:
            orden.append(tipo)
    d = json_de(s.get("despues", []))
    contar, revisar = d.get("contar", {}), d.get("revisar", {})
    entero = lambda f, k: int(f[k]) if f and f.get(k, "").isdigit() else None   # noqa: E731
    r = {"orden": orden, "fotos_pausadas": "fotos_pausadas" in orden, "hizo_lugar": "hizo_lugar" in orden,
         "perdidos_al_llenarse": num(t.get("perdidos_al_llenarse")), "perdidos_con_enviador": num(t.get("perdidos_con_enviador")),
         "guardados_lleno": entero(llen[-1] if llen else None, "guardados"), "guardados_final": entero(vac[-1] if vac else None, "guardados"),
         "pendientes_lleno": entero(llen[-1] if llen else None, "pendientes"), "pendientes_final": entero(vac[-1] if vac else None, "pendientes"),
         "estado_banda": (t.get("estado_banda") or "").split(" ")[0] or None, "tracebacks": num(t.get("tracebacks")),
         "integrity": revisar.get("integrity_check"), "huecos": ((contar.get("ultimos_arranques") or [{}])[-1]).get("huecos"),
         "libre_mb": contar.get("libre_mb"), "muestra": es_muestra(texto)}
    p = []
    if r["estado_banda"] != "running" or r["tracebacks"]:
        p.append(f"la banda se cayó con el disco lleno (estado {r['estado_banda']}, {int(r['tracebacks'] or 0)} tracebacks): guardar() no debe tronar")
    if "perdido" in orden and (not r["fotos_pausadas"] or orden.index("fotos_pausadas") > orden.index("perdido")):
        p.append(f"se perdieron eventos antes de pausar las fotos (orden {orden}): las fotos van primero")
    if not r["perdidos_al_llenarse"]:
        p.append("el disco nunca se llenó del todo (0 eventos perdidos): la prueba no llegó al final; ¿DOJO_LLENAR_MAX_S?")
    if None in (r["guardados_lleno"], r["guardados_final"]) or r["guardados_final"] <= r["guardados_lleno"]:
        p.append(f"con el enviador, el buffer no volvió a aceptar (guardados {r['guardados_lleno']} → {r['guardados_final']})")
    if None in (r["pendientes_lleno"], r["pendientes_final"]) or r["pendientes_final"] >= r["pendientes_lleno"]:
        p.append(f"el atraso no bajó con el enviador ({r['pendientes_lleno']} → {r['pendientes_final']})")
    if r["integrity"] != "ok":
        p.append(f"integrity_check dice «{r['integrity']}»")
    if r["huecos"] is not None and r["perdidos_al_llenarse"] and not contar.get("purgados") and r["huecos"] < r["perdidos_al_llenarse"]:
        p.append(f"hay {r['huecos']} huecos de seq y {int(r['perdidos_al_llenarse'])} perdidos: un perdido sin hueco es invisible para la Mac")
    r["problemas"] = p
    return r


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
