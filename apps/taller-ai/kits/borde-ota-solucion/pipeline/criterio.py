#!/usr/bin/env python3
"""El criterio de la OTA: ¿se promueve el candidato después de la sombra? ¿se regresa solo después de promover?

Corre en DOS lados: en tu Mac (verificar.py lo prueba con filas de ejemplo) y en la Jetson, dentro de la imagen
(mac/contexto.sh lo copia a /opt/dojo/ota/criterio.py; lo importan ranuras.py evaluar y servicio_ota.py). Por eso es Python 3.6
y solo la biblioteca estándar: sin dataclasses, sin :=, sin f"{x=}", sin anotaciones de list[str].

Los números NO viven aquí: vienen de criterio.json (entrada/criterio.json, escrito ANTES de la sombra; viaja en el paquete).

  evaluar_sombra(filas, ms, criterio) → {"decision": "promover" | "rechazar" | "esperar", "razones": [...], "metricas": {...}}
    filas: una por producto de sombra-<version>.csv (n, orden, top1_campeon, p_campeon, veredicto_campeon, top1_candidato,
           p_candidato, veredicto_candidato, cuadros_sombra, caidas, fps)
    ms:    una por cuadro con sombra de sombra-<version>-ms.csv (t, ms_campeon, ms_candidato)
  evaluar_vigilancia(cuentas, base, criterio) → {"decision": "seguir" | "confirmar" | "regresar", "razones": [...], "metricas": {...}}
    cuentas: lo que lleva la banda ya con el modelo nuevo ({"productos", "dudoso", "fps"})
    base:    lo que midió la sombra del candidato ({"tasa_dudosos", "fps"}; tasa None si se promovió forzado, sin sombra)

Python 3.6 (Jetson Nano, JetPack 4.6). Solo la biblioteca estándar.
"""
import math

DECISIONES_SOMBRA = ("promover", "rechazar", "esperar")
DECISIONES_VIGILANCIA = ("seguir", "confirmar", "regresar")


# ---------------------------------------------------------------- plomería (dada)
def percentil(valores, q):
    """El percentil q (0–100) por el rango más cercano: el valor que deja q % de la muestra por debajo. Con [] → None."""
    v = sorted(float(x) for x in valores)
    if not v:
        return None
    k = max(0, min(len(v) - 1, int(math.ceil(q / 100.0 * len(v))) - 1))
    return v[k]


def es_dudoso(veredicto):
    return str(veredicto) == "dudoso"


def con_sombra(filas):
    """Las filas donde el candidato sí decidió algo (corrió en ≥ 1 cuadro de ese producto)."""
    return [f for f in filas if str(f.get("veredicto_candidato", "")) not in ("", "-") and int(f.get("cuadros_sombra") or 0) > 0]


def mediana(valores):
    return percentil(valores, 50)


# ---------------------------------------------------------------- lo tuyo
def evaluar_sombra(filas, ms, criterio):
    """¿Se promueve? En este orden (la primera regla que decide, decide):
    1. caídas (el máximo de la columna caidas) > caidas_max → "rechazar" (no se esperan pares: una caída ya es la falla).
    2. pares (con_sombra(filas)) < pares_min → "esperar".
    3. dudosos, PAREADO: por producto, d = (candidato dudoso) − (campeón dudoso), 1/0; dif = promedio de d; su error estándar
       = √(var(d) / n) con var de n − 1. Si 100·dif > margen_no_peor → razón (no inferioridad: el candidato puede quedar
       igual o mejor, no peor por más del margen). metricas: tasa_dudosos_campeon, tasa_dudosos_candidato, dif_dudosos_pt, ee_dif_pt.
    4. acuerdo SOLO donde el campeón acierta firme (veredicto_campeon "ok" y p_campeon ≥ umbral_duda): fracción con el
       mismo top-1. Sin ok firmes → razón; acuerdo < acuerdo_ok_min → razón. Donde el campeón dijo "no", un desacuerdo puede
       ser una mejora: solo se cuenta (desacuerdos_donde_campeon_no), no decide.
    5. latencia con los ms CRUDOS (ms, solo los cuadros con ms_candidato): p99 de cada uno con percentil(). Con menos de
       p99_min_cuadros → razón, y "rechazar" si ya había otra razón, "esperar" si no. p99_razon = p99 candidato / p99
       campeón > p99_max_vs_campeon → razón. metricas también: cuadros_ms, p99_*_ms, p99_razon, fps_banda (mediana de fps).
    Con alguna razón → "rechazar"; sin ninguna → "promover"."""
    pares = con_sombra(filas)
    n = len(pares)
    caidas = max([int(f.get("caidas") or 0) for f in filas] + [0])
    m = {"pares": n, "caidas": caidas, "filas": len(filas)}
    razones = []
    # 1. Una caída del candidato es una falla (como c01-rollout): rechazar enseguida, sin esperar pares.
    if caidas > criterio["caidas_max"]:
        razones.append("el candidato se cayó {} veces (caidas_max {})".format(caidas, criterio["caidas_max"]))
        return {"decision": "rechazar", "razones": razones, "metricas": m}
    if n < criterio["pares_min"]:
        razones.append("{} pares de {} (pares_min): todavía no hay muestra".format(n, criterio["pares_min"]))
        return {"decision": "esperar", "razones": razones, "metricas": m}
    # 2. No inferioridad en dudosos, con la diferencia PAREADA (el mismo producto visto por los dos) y su error estándar.
    d = [(1 if es_dudoso(f["veredicto_candidato"]) else 0) - (1 if es_dudoso(f["veredicto_campeon"]) else 0) for f in pares]
    dif = sum(d) / float(n)
    var = sum((x - dif) ** 2 for x in d) / float(max(1, n - 1))
    m["tasa_dudosos_campeon"] = round(sum(1 for f in pares if es_dudoso(f["veredicto_campeon"])) / float(n), 4)
    m["tasa_dudosos_candidato"] = round(sum(1 for f in pares if es_dudoso(f["veredicto_candidato"])) / float(n), 4)
    m["dif_dudosos_pt"] = round(100 * dif, 2)
    m["ee_dif_pt"] = round(100 * math.sqrt(var / n), 2)
    if 100 * dif > criterio["margen_no_peor"]:
        razones.append("dudosos: el candidato deja {:.1f} pt más que el campeón (± {:.1f} pt de error estándar; margen_no_peor {} pt)".format(
            m["dif_dudosos_pt"], m["ee_dif_pt"], criterio["margen_no_peor"]))
    # 3. Acuerdo SOLO donde el campeón ya acierta firme: «ok» (top-1 = la orden) con p ≥ umbral_duda.
    ok_firmes = [f for f in pares if str(f["veredicto_campeon"]) == "ok" and float(f["p_campeon"]) >= criterio["umbral_duda"]]
    iguales = sum(1 for f in ok_firmes if str(f["top1_candidato"]) == str(f["top1_campeon"]))
    m["ok_firmes"] = len(ok_firmes)
    m["acuerdo_ok"] = round(iguales / float(len(ok_firmes)), 4) if ok_firmes else None
    m["desacuerdos_donde_campeon_no"] = sum(1 for f in pares if str(f["veredicto_campeon"]) == "no"
                                           and str(f["top1_candidato"]) != str(f["top1_campeon"]))
    if not ok_firmes:
        razones.append("ningún producto «ok» firme del campeón: el acuerdo no se puede medir")
    elif m["acuerdo_ok"] < criterio["acuerdo_ok_min"]:
        razones.append("acuerdo donde el campeón acierta: {:.3f} < {} (rompe lo que ya estaba bien)".format(m["acuerdo_ok"], criterio["acuerdo_ok_min"]))
    # 4. La latencia: el p99 de los ms CRUDOS de cada cuadro (nunca un promedio de p99 por producto).
    mc = [float(r["ms_campeon"]) for r in ms if str(r.get("ms_candidato", "")) not in ("", "-")]
    mk = [float(r["ms_candidato"]) for r in ms if str(r.get("ms_candidato", "")) not in ("", "-")]
    m["cuadros_ms"] = len(mk)
    m["p99_campeon_ms"], m["p99_candidato_ms"] = percentil(mc, 99), percentil(mk, 99)
    m["fps_banda"] = mediana([float(f["fps"]) for f in filas if str(f.get("fps", "")) not in ("", "-")])
    if len(mk) < criterio["p99_min_cuadros"]:
        razones.append("{} cuadros con ms de {} (p99_min_cuadros): el p99 todavía es ruido".format(len(mk), criterio["p99_min_cuadros"]))
        return {"decision": "rechazar" if razones[:-1] else "esperar", "razones": razones, "metricas": m}
    m["p99_razon"] = round(m["p99_candidato_ms"] / max(m["p99_campeon_ms"], 1e-9), 3)
    if m["p99_razon"] > criterio["p99_max_vs_campeon"]:
        razones.append("p99 del candidato {:.1f} ms = {:.2f}× el del campeón (máximo {}×)".format(m["p99_candidato_ms"], m["p99_razon"], criterio["p99_max_vs_campeon"]))
    if razones:
        return {"decision": "rechazar", "razones": razones, "metricas": m}
    return {"decision": "promover", "razones": ["{} pares sin caídas; dudosos {:+.1f} pt (± {:.1f}); acuerdo {:.3f} en {} ok firmes; p99 {:.2f}×".format(
        n, m["dif_dudosos_pt"], m["ee_dif_pt"], m["acuerdo_ok"], len(ok_firmes), m["p99_razon"])], "metricas": m}


def evaluar_vigilancia(cuentas, base, criterio):
    """Después de promover, con lo que lleva la banda en este arranque:
    - productos < vigilancia_min_productos → "seguir".
    - tasa = dudoso / productos. Si base trae tasa_dudosos b: ee = √(max(b(1−b), 1/n) / n) y límite = b + z_vigilancia·ee;
      tasa > límite → razón (con z = 3, una banda sana lo cruza por azar ≈ 1 de cada 740 veces).
    - fps < fps_meta → razón.
    Con alguna razón → "regresar"; sin ninguna → "confirmar". metricas: productos, tasa_dudosos, base_tasa, ee, limite, fps."""
    n = int(cuentas.get("productos") or 0)
    m = {"productos": n}
    if n < criterio["vigilancia_min_productos"]:
        return {"decision": "seguir", "razones": ["{} productos de {}".format(n, criterio["vigilancia_min_productos"])], "metricas": m}
    tasa = int(cuentas.get("dudoso") or 0) / float(n)
    m["tasa_dudosos"] = round(tasa, 4)
    razones = []
    b = (base or {}).get("tasa_dudosos")
    if b is not None:
        b = float(b)
        ee = math.sqrt(max(b * (1 - b), 1.0 / n) / n)       # el error estándar con la tasa de la sombra (piso: 1 en n)
        limite = b + criterio["z_vigilancia"] * ee
        m.update({"base_tasa": round(b, 4), "ee": round(ee, 4), "limite": round(limite, 4)})
        if tasa > limite:
            razones.append("dudosos {:.1%} > {:.1%} (la sombra midió {:.1%}; + {} errores estándar)".format(tasa, limite, b, criterio["z_vigilancia"]))
    fps = cuentas.get("fps")
    m["fps"] = fps
    if fps is not None and float(fps) < criterio["fps_meta"]:
        razones.append("{:.1f} FPS < fps_meta {}".format(float(fps), criterio["fps_meta"]))
    if razones:
        return {"decision": "regresar", "razones": razones, "metricas": m}
    return {"decision": "confirmar", "razones": ["{} productos: dudosos {:.1%}{}".format(
        n, tasa, "" if b is None else " (límite {:.1%})".format(m["limite"]))], "metricas": m}
