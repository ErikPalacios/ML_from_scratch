"""Paso 9: lo que pasó en la Jetson, en limpio, y la decisión que se lleva la estación 8. En tu Mac.
    python3 pipeline/ota.py                 # entrada/*.txt (las capturas que trajo mac/traer.sh) → ota.md y decision.json
    python3 pipeline/ota.py --muestras      # con las capturas de muestra del kit (mundo/muestras/laboratorio/)

Contrato (lo que escribes: ventana e historial; lo demás viene hecho):
- ventana(v, seg_producto) → {"resultado", "s_parada", "s_construir", "s_extra", "productos_sin_revisar"}. v es la sección
  «### ventana» de construir-b.txt ya como diccionario de textos (resultado, s_parada, s_construir, …). s_extra = s_parada −
  s_construir (lo que cuesta parar y volver a arrancar, aparte de construir); productos_sin_revisar = math.ceil(s_parada /
  seg_producto): lo que pasa por la banda sin que nadie lo mire mientras la banda está parada. Ese es el precio de la ventana.
- historial(eventos) → {"activa", "anterior", "promociones", "regresiones", "rechazadas", "confirmadas", "cadena_ok"}.
  eventos: la lista del historial (dicts con "tipo"). activa empieza en la versión de «adoptar» y cambia con cada «promover» y
  cada «regresar» (a su "a"); anterior = la que era activa antes del último cambio. regresiones: [{"de", "a", "motivo"}];
  rechazadas: las versiones con un «evaluar» cuya decision es "rechazar"; confirmadas: las de cada «confirmar».
  cadena_ok: en cada promover y regresar, "de" es la que era activa justo antes (nadie cambió el puntero por fuera).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAPTURAS, CRITERIO, DECISION, ENTRADA, ESTACION6, LABORATORIO, PAQUETE, captura, caso,  # noqa: E402
                         es_muestra, escribir_json, escribir_texto, json_de, kv, leer_json, leer_texto, secciones, sha256_de)

ESQUEMA = "borde/ota v1"


# ---------------------------------------------------------------- lo que escribes
def ventana(v: dict, seg_producto: float) -> dict:
    s_parada, s_construir = float(v["s_parada"]), float(v["s_construir"])
    return {"resultado": v["resultado"], "s_parada": s_parada, "s_construir": s_construir, "s_extra": round(s_parada - s_construir, 2),
            "productos_sin_revisar": math.ceil(s_parada / seg_producto)}


def historial(eventos: list[dict]) -> dict:
    activa = anterior = None
    regresiones, rechazadas, confirmadas, promociones, cadena_ok = [], [], [], 0, True
    for ev in eventos:
        t = ev.get("tipo")
        if t == "adoptar":
            activa = ev["version"]
        elif t in ("promover", "regresar"):
            cadena_ok = cadena_ok and ev.get("de") == activa
            anterior, activa = activa, ev["a"]
            if t == "promover":
                promociones += 1
            else:
                regresiones.append({"de": ev.get("de"), "a": ev["a"], "motivo": ev.get("motivo")})
        elif t == "evaluar" and ev.get("decision") == "rechazar":
            rechazadas.append(ev.get("version"))
        elif t == "confirmar":
            confirmadas.append(ev.get("version"))
    return {"activa": activa, "anterior": anterior, "promociones": promociones, "regresiones": regresiones, "rechazadas": rechazadas,
            "confirmadas": confirmadas, "cadena_ok": cadena_ok}


# ---------------------------------------------------------------- plomería (dada)
def leer_capturas(carpeta: Path) -> tuple[dict, list[str]]:
    out, muestras = {}, []
    for n in CAPTURAS:
        p = captura(n, carpeta)
        if p.exists():
            t = leer_texto(p)
            out[n] = secciones(t)
            if es_muestra(t):
                muestras.append(n)
    return out, muestras


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestras", action="store_true", help="usa mundo/muestras/laboratorio/ en vez de entrada/")
    a = ap.parse_args()
    c = caso()
    carpeta = LABORATORIO if a.muestras else ENTRADA
    cap, muestras = leer_capturas(carpeta)
    faltan = [n for n in ("construir-b", "historial", "evaluar", "promover") if n not in cap]
    if faltan:
        sys.exit(f"✗ faltan en {carpeta.name}/: {', '.join(n + '.txt' for n in faltan)} (en tu Mac: bash mac/traer.sh)")
    v = ventana(kv(cap["construir-b"].get("ventana", [])), float(c["SEG_PRODUCTO"]))
    eventos = [json.loads(l) for l in cap["historial"].get("historial", []) if l.strip().startswith("{")]
    h = historial(eventos)
    ev = kv(cap["evaluar"].get("evaluar", []))
    met = json_de([l.split(" ", 1)[1] for l in cap["evaluar"].get("evaluar", []) if l.startswith("metricas ")])
    vig = cap.get("vigilancia", {}).get("espera", [])
    ultima_vig = vig[-1].split(",") if len(vig) > 1 else []
    d6 = leer_json(ESTACION6 / "decision.json", {}) or {}
    pq = leer_json(PAQUETE, {}) or {}
    img = kv(cap.get("jalar", {}).get("imagen", [])).get("etiqueta")
    dec = {"esquema": ESQUEMA, "muestra": bool(muestras), "capturas_muestra": muestras, "imagen": img, "base_b6": d6.get("imagen"),
           "activa": h["activa"], "anterior": h["anterior"], "regresar_disponible": bool(h["anterior"]),
           "ventana": v, "historial": h, "evaluacion": {"decision": ev.get("decision"), "metricas": met},
           "vigilancia": {"ultima": ultima_vig}, "criterio_sha256": sha256_de(CRITERIO), "paquete": pq.get("version"),
           "reentreno": {"gate": pq.get("gate"), "subconjunto": pq.get("subconjunto"), "dispositivo": pq.get("dispositivo")},
           "para_la_estacion_8": {"ota_log": "/datos/ota/ota.log (volumen de datos: JSON por línea)",
                                  "sombra": "/datos/ota/sombra-<version>.csv y -ms.csv", "evaluacion": "/datos/ota/evaluacion.json",
                                  "vivo": "/dev/shm/dojo-ota.json (fps, pares) y /dev/shm/dojo-banda.json"}}
    escribir_json(DECISION, dec)
    md = ["# La OTA de la banda: lo que pasó", "",
          f"{'**MUESTRA del kit** (' + ', '.join(muestras) + '): ' if muestras else ''}modelo activo **{h['activa']}**"
          f" (anterior {h['anterior'] or '—'}: {'se puede regresar' if h['anterior'] else 'no hay a dónde regresar'}).", "",
          "## La ventana", "",
          f"Construir el engine nuevo pidió parar la banda **{v['s_parada']:.0f} s** ({v['s_construir']:.0f} s de TensorRT y {v['s_extra']:.0f} s de "
          f"parar y arrancar): **{v['productos_sin_revisar']} productos** pasaron sin que nadie los mirara (uno cada {c['SEG_PRODUCTO']} s). "
          f"Resultado: {v['resultado']}.", "",
          "## La sombra", "", f"Decisión: **{ev.get('decision')}** · " + " · ".join(f"{k} {met[k]}" for k in sorted(met) if not isinstance(met[k], dict)), "",
          "## El historial", "",
          f"{h['promociones']} promoción(es), {len(h['regresiones'])} regreso(s), rechazadas {h['rechazadas'] or '—'}, confirmadas {h['confirmadas'] or '—'}. "
          f"Cadena {'en orden' if h['cadena_ok'] else 'ROTA: alguien cambió el puntero por fuera'}.", ""]
    md += [f"- regresó de {r['de']} a {r['a']}: {r['motivo']}" for r in h["regresiones"]]
    escribir_texto(DECISION.with_name("ota.md"), "\n".join(md) + "\n")
    print(f"→ decision.json y ota.md · activa {h['activa']} · ventana {v['s_parada']:.0f} s ({v['productos_sin_revisar']} productos) · "
          f"{h['promociones']} promoción(es), {len(h['regresiones'])} regreso(s){' · MUESTRA' if muestras else ''}")


if __name__ == "__main__":
    main()
