#!/usr/bin/env python3
"""Paso 3 · El registro y el buffer: ¿cuánto cuesta guardar las métricas en la microSD y cuánto aguanta un corte?

    python3 pipeline/registro.py             # → registro.json (los bytes salen de los datos y de entrada/mac-py36.txt)

Las cuentas, con las cifras de caso.env y lo medido:
  bytes de un registro   la mediana de los registros que llegaron (el JSON tal cual se guarda)
  escritos por registro  lo que de verdad escribe un commit (WAL + synchronous=FULL), de /proc/self/io en mac/probar-py36.sh
                         (### escritura de entrada/mac-py36.txt; REAL en la VM de tu Mac, no en la microSD); sin la captura,
                         BYTES_COMMIT_B6 (lo de un evento de la estación 6)
  al día                 86,400 / VENTANA_S registros; los MB escritos al día contra los de los eventos de la estación 6; y lo
                         que sería guardar cada muestra (× VENTANA_S / MUESTRA_S): por eso UN registro por ventana
  un corte               cuántos días aguanta buffer.db sin red (BUFFER_MAX_MB contra lo que crecen eventos + métricas al día)
                         y la tabla metricas sola (METRICAS_MAX_MB); contra OOO_VENTANA: lo que llegue más atrasado que eso
                         Prometheus ya no lo acepta (vive en el receptor y lo ve drift.py)
  el regreso             cuántos lotes son un día de atraso de métricas (LOTE_METRICAS por lote) y de eventos (LOTE de la estación 6)
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ENTRADA, REGISTRO, caso, cargar, datos_por_omision, duracion_s, escribir_json, huella_datos, kv, leer_texto, secciones  # noqa: E402

VERSION = "registro v1"


# ---------------------------------------------------------------- lo tuyo
def presupuesto(bytes_registro: float, escritos_registro: float, c: dict) -> dict:
    """→ {"registros_dia", "metricas_mb_dia", "escritos_mb_dia", "escritos_mb_dia_por_muestra", "fraccion_de_eventos",
          "eventos_mb_dia", "dias_buffer", "dias_metricas", "ooo_dias", "dias_solo_sqlite", "lotes_dia_metricas", "lotes_dia_eventos"}
    MB = 10⁶ bytes. eventos_mb_dia = BYTES_EVENTO_BASE_B6 × (86,400 / SEG_PRODUCTO) / 10⁶ (lo que crece buffer.db por eventos).
    fraccion_de_eventos = escritos_mb_dia / EVENTOS_MB_DIA_B6 (lo que escriben los eventos a la microSD, estación 6).
    dias_buffer = BUFFER_MAX_MB / (eventos_mb_dia + metricas_mb_dia); dias_metricas = METRICAS_MAX_MB / metricas_mb_dia, con
    los dos topes pasados a MB: en caso.env son MiB (× 1,048,576 bytes; el de la estación 6 es max_page_count × 4,096).
    ooo_dias = OOO_VENTANA en días; dias_solo_sqlite = max(0, dias_buffer − ooo_dias).
    lotes_dia_* = registros (o eventos) al día / el lote, redondeado hacia arriba."""
    registros_dia = 86400.0 / float(c["VENTANA_S"])
    metricas_mb_dia = bytes_registro * registros_dia / 1e6
    escritos_mb_dia = escritos_registro * registros_dia / 1e6
    eventos_dia = 86400.0 / float(c["SEG_PRODUCTO"])
    eventos_mb_dia = float(c["BYTES_EVENTO_BASE_B6"]) * eventos_dia / 1e6
    mib = 1048576 / 1e6
    dias_buffer = float(c["BUFFER_MAX_MB"]) * mib / (eventos_mb_dia + metricas_mb_dia)
    ooo_dias = duracion_s(c["OOO_VENTANA"]) / 86400.0
    return {"registros_dia": registros_dia, "metricas_mb_dia": metricas_mb_dia, "escritos_mb_dia": escritos_mb_dia,
            "escritos_mb_dia_por_muestra": escritos_mb_dia * float(c["VENTANA_S"]) / float(c["MUESTRA_S"]),
            "fraccion_de_eventos": escritos_mb_dia / float(c["EVENTOS_MB_DIA_B6"]), "eventos_mb_dia": eventos_mb_dia,
            "dias_buffer": dias_buffer, "dias_metricas": float(c["METRICAS_MAX_MB"]) * mib / metricas_mb_dia, "ooo_dias": ooo_dias,
            "dias_solo_sqlite": max(0.0, dias_buffer - ooo_dias),
            "lotes_dia_metricas": -(-int(registros_dia) // int(c["LOTE_METRICAS"])),
            "lotes_dia_eventos": -(-int(eventos_dia) // int(c["LOTE_B6"]))}


# ---------------------------------------------------------------- plomería (dada)
def escritos_medidos() -> tuple[float | None, str]:
    """Lo que midió mac/probar-py36.sh: «escritos N B/registro» de ### escritura en entrada/mac-py36.txt."""
    p = ENTRADA / "mac-py36.txt"
    if not p.exists():
        return None, "sin entrada/mac-py36.txt"
    for linea in secciones(leer_texto(p)).get("escritura", []):
        if "escritos" in linea and "B/registro" in linea:
            partes = linea.split("escritos", 1)[1].split("B/registro")[0]
            return float(partes.strip().replace(",", "")), "entrada/mac-py36.txt (REAL en la VM de Docker de tu Mac)"
    return None, "entrada/mac-py36.txt sin ### escritura"


def main() -> int:
    c = caso()
    datos = datos_por_omision()
    met, _ = cargar(datos)
    if not met:
        print("✗ no hay registros de métricas en los datos")
        return 1
    import json
    tam = [len(json.dumps({k: v for k, v in m.items() if k != "recibido"}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
           for m in met]
    b = statistics.median(tam)
    esc, fuente = escritos_medidos()
    if esc is None:
        esc, fuente = float(c["BYTES_COMMIT_B6"]), "BYTES_COMMIT_B6 de caso.env (lo de un evento de la estación 6)"
    p = presupuesto(b, esc, c)
    salida = {"version": VERSION, "huella": huella_datos(datos), "bytes_registro": b, "escritos_registro": esc,
              "fuente_escritos": fuente, "registros": len(met), **{k: round(v, 3) for k, v in p.items()}}
    escribir_json(REGISTRO, salida)
    print("### registro")
    print(f"bytes_por_registro {b:.0f} (mediana de {len(met)})")
    print(f"escritos_por_registro {esc:.0f} B ({fuente})")
    print(f"registros_dia {p['registros_dia']:.0f} · métricas {p['metricas_mb_dia']:.2f} MB/día en buffer.db")
    print(f"a_la_microSD {p['escritos_mb_dia']:.1f} MB/día ({100 * p['fraccion_de_eventos']:.1f} % de lo que escriben los eventos, "
          f"{c['EVENTOS_MB_DIA_B6']} MB/día) · guardando cada muestra serían {p['escritos_mb_dia_por_muestra']:.0f} MB/día")
    print(f"buffer {c['BUFFER_MAX_MB']} MB: eventos {p['eventos_mb_dia']:.1f} + métricas {p['metricas_mb_dia']:.2f} MB/día → aguanta "
          f"{p['dias_buffer']:.1f} días sin red · la tabla metricas sola ({c['METRICAS_MAX_MB']} MB): {p['dias_metricas']:.0f} días")
    print(f"ventana_ooo {p['ooo_dias']:.0f} días: lo de un corte más largo ({p['dias_solo_sqlite']:.1f} días más) solo vive en el receptor")
    print(f"el_regreso un día de atraso = {p['lotes_dia_metricas']} lotes de métricas + {p['lotes_dia_eventos']} de eventos")
    print(f"→ {REGISTRO.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
