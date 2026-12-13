"""Lee las capturas de la Jetson (probar-camara y correr-*) y deja tiempos.json y tiempos.md: si la cámara funciona, cuánto
se lleva cada parte de cada cuadro, los FPS de punta a punta, el cuello de botella, la latencia y si hay cola. Corre en tu
Mac, solo con la biblioteca estándar.

    python3 pipeline/tiempos.py

Contrato (lo que escribes: secciones, cuadros, percentiles, camara y tiempos; lo demás viene hecho):
- secciones(texto) → {"cabecera": [la línea #], "nombre": [líneas], …}: cada «### nombre» abre una sección hasta la siguiente;
  las líneas vacías no cuentan; lo que viene después de «### fin» no cuenta.
- cuadros(lineas) → [{i, t, producto, orden, espera_ms, pre_ms, inf_ms, pos_ms, total_ms, top1, p, veredicto_cuadro,
  veredicto_voto}, …] de la sección «cuadros» (la primera línea es la de las columnas): i y producto int; t, p y los *_ms float.
- percentiles(valores) → {"p50", "p95", "p99", "media"} redondeados a 2 decimales; el percentil con interpolación lineal entre
  los dos vecinos (lo que hace numpy.percentile por omisión): posición (n − 1) × q / 100 en la lista ordenada.
- camara(sec) → {l4t, video, argus_activo, modos[{ancho, alto, fps}], foto, fps_media, cv2, cv2_gstreamer, errores[]}
  de probar-camara.txt: video = las rutas /dev/video*; modos de las líneas «GST_ARGUS: W x H FR = F fps» (cada modo una vez,
  aunque Argus los liste en cada gst-launch-1.0); fps_media = el último
  «average:» de fpsdisplaysink; errores = las líneas con «Failed», «Error» o «No cameras».
- tiempos(sec, c) → {corrida, fuente, pre, cada_cuadro, estado, cuadros, segundos, fps_punta, fps_fuente, partes{espera, pre,
  inf, pos, total: percentiles + pct}, cuello, latencia_ms, cola{hay, por_que, retraso_final_s}, gst, tegra{ram_pico_mb,
  gr3d_media, temp_gpu_max, vic_media}, modo, modo_id, engine_sha256, labels_sha256, preprocess_sha256, motor_sha256, muestra}:
  pct = la media de esa parte / la media de total × 100 (espera aparte: no es parte de total); cuello = la parte (pre, inf o pos)
  con la media más grande; latencia_ms = p99 de total + un periodo de la fuente (1000 / CAP_FPS: lo que puede esperar un cuadro
  en el appsink antes de que Python lo tome); fps_fuente = CAP_FPS de la config. La cola: una corrida en tiempo real
  (cámara, o video sin --cada-cuadro) cuya cadena no tira lo viejo (sin «drop=true» ni «leaky=downstream») y que va más lento
  que la fuente apila cuadros: hay = True y retraso_final_s = segundos × (1 − fps_punta / fps_fuente). estado «alto» si la
  captura trae «### alto» (con la razón en cola.por_que y lo demás en None).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAPTURAS, CORRIDAS, ENTRADA, TIEMPOS, caso, captura, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402

ARGUS = re.compile(r"GST_ARGUS: (\d+) x (\d+) FR = ([\d.]+) fps")
PARTES = ("pre", "inf", "pos")


def secciones(texto: str) -> dict[str, list[str]]:
    raise NotImplementedError("paso 2: secciones")


def cuadros(lineas: list[str]) -> list[dict]:
    raise NotImplementedError("paso 3: cuadros")


def percentiles(valores: list[float]) -> dict:
    raise NotImplementedError("paso 3: percentiles")


def camara(sec: dict) -> dict:
    raise NotImplementedError("paso 2: camara")


def _kv(lineas: list[str]) -> dict[str, str]:
    return dict(l.split(" ", 1) for l in lineas if " " in l)


def _tegra(lineas: list[str]) -> dict:
    ram = [int(m.group(1)) for l in lineas if (m := re.match(r"RAM (\d+)/\d+MB", l))]
    gr3d = [int(m.group(1)) for l in lineas if (m := re.search(r"GR3D_FREQ (\d+)%", l))]
    vic = [int(m.group(1)) for l in lineas if (m := re.search(r"VIC_FREQ (\d+)%", l))]
    temp = [float(m.group(1)) for l in lineas if (m := re.search(r" GPU@([\d.]+)C", l))]
    media = lambda xs: round(sum(xs) / len(xs), 1) if xs else None  # noqa: E731
    return {"ram_pico_mb": max(ram) if ram else None, "gr3d_media": media(gr3d), "vic_media": media(vic), "temp_gpu_max": max(temp) if temp else None}


def tiempos(sec: dict, c: dict) -> dict:
    raise NotImplementedError("paso 4: tiempos")


# ---------------------------------------------------------------- lo que viene hecho
def todo(c: dict, archivos: dict | None = None) -> dict:
    """archivos: {nombre: ruta} para leer otras capturas (verificar.py lo usa con las muestras); por omisión, entrada/."""
    arch = archivos or {n: captura(n) for n in CAPTURAS}
    textos = {n: leer_texto(p) for n, p in arch.items() if p.exists()}
    corridas = {n[len("correr-"):]: tiempos(secciones(t), c) for n, t in textos.items() if n.startswith("correr-")}
    cam = camara(secciones(textos["probar-camara"])) if "probar-camara" in textos else None
    return {"esquema": "borde/tiempos v1", "muestra": any("MUESTRA" in t.splitlines()[0] for t in textos.values()),
            "huellas": {n: sha256_de(p) for n, p in sorted(arch.items()) if p.exists()}, "camara": cam,
            "corridas": {k: corridas[k] for k in CORRIDAS if k in corridas}}


def markdown(t: dict) -> str:
    out = [f"# Tiempos de la cámara en la Jetson{' (con MUESTRAS)' if t['muestra'] else ''}", ""]
    cam = t["camara"]
    if cam:
        modos = ", ".join(f"{m['ancho']}×{m['alto']}@{m['fps']:.0f}" for m in cam["modos"]) or "ninguno"
        out += [f"**La cámara:** {', '.join(cam['video']) or 'sin /dev/video*'} · nvargus {'activo' if cam['argus_activo'] else 'NO activo'} · "
                f"modos {modos} · foto {'sí' if cam['foto'] else 'NO'} · sola a {cam['fps_media']} FPS · cv2 {cam['cv2']} "
                f"{'con' if cam['cv2_gstreamer'] else 'SIN'} GStreamer" + (f" · errores: {'; '.join(cam['errores'][:3])}" if cam["errores"] else ""), ""]
    out += ["| Corrida | Cuadros | FPS de punta a punta | espera (p50) | pre (p50 / %) | inf (p50 / %) | pos (p50 / %) | total (p50 / p99) | "
            "Latencia estimada | Cuello | RAM pico (MB) | GR3D | Cola |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in t["corridas"].items():
        if r["estado"] != "ok":
            out.append(f"| {k} | — | — | — | — | — | — | — | — | — | — | — | se detuvo: {r['cola']['por_que']} |")
            continue
        p = r["partes"]
        cola = f"SÍ: {r['cola']['retraso_final_s']} s tarde al final" if r["cola"]["hay"] else "no"
        out.append(f"| {k}{' (cada cuadro)' if r['cada_cuadro'] else ''} | {r['cuadros']} | {r['fps_punta']} | {p['espera']['p50']} | "
                   f"{p['pre']['p50']} / {p['pre']['pct']} % | {p['inf']['p50']} / {p['inf']['pct']} % | {p['pos']['p50']} / {p['pos']['pct']} % | "
                   f"{p['total']['p50']} / {p['total']['p99']} | {r['latencia_ms']} ms | {r['cuello']} | {r['tegra']['ram_pico_mb'] or '—'} | "
                   f"{'—' if r['tegra']['gr3d_media'] is None else str(r['tegra']['gr3d_media']) + ' %'} | {cola} |")
    out += ["", "Latencia estimada = p99 de total + un periodo de la fuente (lo que puede esperar un cuadro antes de que Python lo tome). "
            "No incluye lo que tarda el cuadro del sensor al appsink (Argus, ISP y nvvidconv): no se mide aquí."]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    faltan = [n for n in CAPTURAS if not captura(n).exists()]
    if faltan:
        sys.exit(f"✗ faltan en entrada/: {', '.join(faltan)} (bash mac/traer.sh, o las MUESTRAS del kit)")
    t = todo(c)
    escribir_json(TIEMPOS, t)
    escribir_texto(TIEMPOS.with_suffix(".md"), markdown(t))
    for k, r in t["corridas"].items():
        if r["estado"] != "ok":
            print(f"[{k}] se detuvo: {r['cola']['por_que']}")
            continue
        print(f"[{k}] {r['cuadros']} cuadros · {r['fps_punta']} FPS · total p50 {r['partes']['total']['p50']} ms (p99 {r['partes']['total']['p99']}) · "
              f"cuello: {r['cuello']} · latencia ≈ {r['latencia_ms']} ms" + (f" · COLA: {r['cola']['retraso_final_s']} s tarde" if r["cola"]["hay"] else ""))
    print(f"✓ tiempos.json y tiempos.md{' (con MUESTRAS)' if t['muestra'] else ''}")


if __name__ == "__main__":
    main()
