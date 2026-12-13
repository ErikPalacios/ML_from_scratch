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
    raise NotImplementedError("paso 6: evaluar_sombra")


def evaluar_vigilancia(cuentas, base, criterio):
    """Después de promover, con lo que lleva la banda en este arranque:
    - productos < vigilancia_min_productos → "seguir".
    - tasa = dudoso / productos. Si base trae tasa_dudosos b: ee = √(max(b(1−b), 1/n) / n) y límite = b + z_vigilancia·ee;
      tasa > límite → razón (con z = 3, una banda sana lo cruza por azar ≈ 1 de cada 740 veces).
    - fps < fps_meta → razón.
    Con alguna razón → "regresar"; sin ninguna → "confirmar". metricas: productos, tasa_dudosos, base_tasa, ee, limite, fps."""
    raise NotImplementedError("paso 6: evaluar_vigilancia")
