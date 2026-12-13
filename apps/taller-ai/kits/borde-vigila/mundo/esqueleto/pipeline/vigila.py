#!/usr/bin/env python3
"""Paso 8 · Lo que la vigilancia sabe de tu banda, en un archivo: decision.json (borde/vigila v1) y vigila.md. Dado: no se toca.

    python3 pipeline/vigila.py          # junta hora, registro, referencia, drift, huecos, tus reglas y las capturas

Lee lo que dejaron los pasos 2–7 (hora.json, registro.json, referencia.json, drift.json, huecos.json), la prueba de tus reglas
(entrada/mac-reglas.txt: bash mac/vigilancia.sh probar-reglas), la prueba grande (entrada/mac-vigila.txt: bash
mac/probar-vigila.sh) y las capturas de la Jetson (entrada/*.txt). Dice de dónde sale cada cosa: MUESTRA del kit o lo tuyo.
Lo que escribe lo usan la página (el «después de la estación») y quien siga: qué métricas hay, con qué hora, qué alertas
y por qué callan, cuánto aguanta sin red, y qué pasó en tu corrida.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAPTURAS, DECISION, DRIFT, ENTRADA, ESTACION7, HORA, HUECOS, REFERENCIA, REGISTRO, REGLAS, caso,  # noqa: E402
                         es_muestra, escribir_json, escribir_texto, kv, leer_json, leer_texto, secciones, sha256_de)

ESQUEMA = "borde/vigila v1"
METRICAS = ["dojo_temp_celsius{zona}", "dojo_memoria_disponible_bytes", "dojo_gpu_carga_ratio", "dojo_gpu_tope_hertz",
            "dojo_cpu_tope_hertz", "dojo_cpu_nucleos_en_linea", "dojo_nvmap_bytes", "dojo_swap_usado_bytes", "dojo_fps", "dojo_productos_total", "dojo_dudosos_total",
            "dojo_productos_por_ventana", "dojo_buffer_atraso{tipo}", "dojo_disco_libre_bytes", "dojo_enviador_fallas_seguidas",
            "dojo_metricas_perdidas_total", "dojo_imagen_medidas_por_ventana", "dojo_ranura_info{ranura,version}",
            "dojo_fase_info{fase}", "dojo_modo_energia_info{modo}", "dojo_reloj_desfase_seconds",
            "dojo_ultimo_contacto_timestamp_seconds", "dojo_drift_psi{medida}", "dojo_drift_productos", "dojo_dudosos_z"]


def capturas() -> tuple[dict, list[str], list[str]]:
    cap, muestras, faltan = {}, [], []
    for n, cabeza in CAPTURAS.items():
        p = ENTRADA / f"{n}.txt"
        if not p.exists():
            faltan.append(n)
            continue
        t = leer_texto(p)
        if not t.startswith(cabeza):
            faltan.append(n + " (otra cabecera)")
            continue
        cap[n] = secciones(t)
        if es_muestra(t):
            muestras.append(n)
    return cap, muestras, faltan


def main() -> int:
    c = caso()
    h, rg, ref, dr, hu = (leer_json(p, None) for p in (HORA, REGISTRO, REFERENCIA, DRIFT, HUECOS))
    faltan = [p.name for p, d in ((HORA, h), (REGISTRO, rg), (REFERENCIA, ref), (DRIFT, dr), (HUECOS, hu)) if d is None]
    if faltan:
        sys.exit(f"✗ faltan {', '.join(faltan)}: corre los pasos 2–6 antes (python3 pipeline/<paso>.py)")
    cap, muestras, sin = capturas()
    reglas = kv(cap.get("mac-reglas", {}).get("test", []))
    prueba = kv(cap.get("mac-vigila", {}).get("resultado", []))
    d7 = leer_json(ESTACION7 / "decision.json", {}) or {}
    alertas_drift = [v for v in dr["ventanas"] if v["estado"] == "alerta"]
    dec = {
        "esquema": ESQUEMA, "muestra": bool(muestras), "capturas_muestra": muestras, "capturas_faltan": sin,
        "imagen_b7": d7.get("imagen"),
        "imagen": kv(cap.get("jalar", {}).get("imagen", [])).get("etiqueta") or kv(cap.get("construir", {}).get("imagen", [])).get("etiqueta"),
        "metricas": METRICAS,
        "hora": {"regla": "hora_real = hora_mono + min(recibido − hora_mono) por boot_id (métricas) o arranque (eventos)",
                 "relojes_malos": h.get("relojes_malos"), "reloj_max_s": h.get("reloj_max_s")},
        "registro": {k: rg.get(k) for k in ("bytes_registro", "escritos_registro", "fuente_escritos", "registros_dia", "metricas_mb_dia",
                                            "escritos_mb_dia", "escritos_mb_dia_por_muestra", "dias_buffer", "dias_metricas")},
        "referencia": {"sha256": ref.get("sha256"), "campo": {k: (ref.get("campo") or {}).get(k) for k in ("desde", "hasta", "n_productos", "tasa_dudosos", "version")},
                       "entrenamiento_n": (ref.get("entrenamiento") or {}).get("n_fotos")},
        "drift": {"ventana_min": dr.get("ventana_min"), "min_n": dr.get("min_n"), "ventanas": len(dr["ventanas"]),
                  "alertas": [{k: v.get(k) for k in ("desde", "hasta", "causa", "productos")} for v in alertas_drift]},
        "huecos": [{k: x.get(k) for k in ("flujo", "desde", "segundos", "causa")} for x in hu["huecos"]],
        "reglas": {"archivo": "pipeline/reglas.yml", "sha256": sha256_de(REGLAS) if REGLAS.exists() else None,
                   "promtool": "pasó" if reglas.get("codigo") == "0" or "SUCCESS" in " ".join(cap.get("mac-reglas", {}).get("test", [])) else "sin probar o falló"},
        "prueba_grande": {"fallas": prueba.get("fallas"), "segundos": prueba.get("segundos")} if prueba else None,
        "vigilancia": {"prometheus": f"127.0.0.1:{c['PUERTO_PROMETHEUS']}", "alertmanager": f"127.0.0.1:{c['PUERTO_ALERTMANAGER']}",
                       "grafana": f"127.0.0.1:{c['PUERTO_GRAFANA']}", "puente": f"127.0.0.1:{c['PUERTO_PUENTE']}",
                       "ooo": c["OOO_VENTANA"], "retencion": c["RETENCION"], "silencio_s": c["SILENCIO_S"]},
        "para_la_siguiente": {"recibido": "~/dojo-b6/recibido/recibido.db (tablas eventos y metricas)",
                              "puente": "~/dojo-b8/puente.json (cursores y desfases)", "buzon": "~/dojo-b8/buzon.jsonl"},
    }
    escribir_json(DECISION, dec)
    md = ["# La vigilancia de la banda: lo que se sabe", "",
          (f"**MUESTRA del kit** ({', '.join(muestras)}). " if muestras else "") +
          f"{len(METRICAS)} series, todas con la hora de ORIGEN (reconstruida: {len(h.get('relojes_malos') or [])} reloj(es) malo(s)).", "",
          "## Cuánto cuesta", "",
          f"Un registro por minuto: {rg['bytes_registro']:.0f} B, {rg['escritos_mb_dia']:.1f} MB/día escritos en la microSD "
          f"({rg['fuente_escritos']}); guardando cada muestra serían {rg['escritos_mb_dia_por_muestra']:.0f} MB/día. "
          f"El buffer aguanta {rg['dias_buffer']:.1f} días sin red.", "",
          "## Drift", "",
          f"{len(dr['ventanas'])} ventanas de {dr['ventana_min']} min contra la referencia de campo; {len(alertas_drift)} con alerta: "
          + (", ".join(f"{v['desde'][11:16]} {v['causa']}" for v in alertas_drift) or "ninguna") + ".", "",
          "## Silencios", ""]
    md += [f"- {x['flujo']} {x['desde'][11:16]} · {x['segundos']:.0f} s · **{x['causa']}**" for x in hu["huecos"]] or ["Ninguno."]
    md += ["", "## Reglas", "", f"promtool: {dec['reglas']['promtool']}." +
           (f" Prueba grande: {prueba.get('fallas')} fallas en {prueba.get('segundos')} s." if prueba else " Prueba grande: sin correr."), ""]
    escribir_texto(DECISION.with_name("vigila.md"), "\n".join(md) + "\n")
    print(f"→ decision.json y vigila.md · {len(dr['ventanas'])} ventanas de drift ({len(alertas_drift)} con alerta) · {len(hu['huecos'])} silencio(s)"
          f" · promtool {dec['reglas']['promtool']}{' · MUESTRA' if muestras else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
