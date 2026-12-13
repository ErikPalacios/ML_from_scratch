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
    out: dict[str, list[str]] = {}
    actual = None
    for l in texto.splitlines():
        if l.startswith("### "):
            actual = l[4:].strip()
            if actual == "fin":
                break
            out[actual] = []
        elif actual is None:
            if l.startswith("# "):
                out["cabecera"] = [l]
        elif l.strip():
            out[actual].append(l)
    return out


def cuadros(lineas: list[str]) -> list[dict]:
    cols = lineas[0].split(",")
    out = []
    for l in lineas[1:]:
        f = dict(zip(cols, l.split(",")))
        for k in ("i", "producto"):
            f[k] = int(f[k])
        for k in ("t", "p", "espera_ms", "pre_ms", "inf_ms", "pos_ms", "total_ms"):
            f[k] = float(f[k])
        out.append(f)
    return out


def percentiles(valores: list[float]) -> dict:
    v = sorted(valores)
    if not v:
        return {"p50": None, "p95": None, "p99": None, "media": None}

    def q(p):
        x = (len(v) - 1) * p / 100
        a = int(x)
        b = min(a + 1, len(v) - 1)
        return v[a] + (v[b] - v[a]) * (x - a)

    return {"p50": round(q(50), 2), "p95": round(q(95), 2), "p99": round(q(99), 2), "media": round(sum(v) / len(v), 2)}


def camara(sec: dict) -> dict:
    todo = [l for k, ls in sec.items() for l in ls]
    nv = sec.get("nvargus", [])
    medias = [float(m.group(1)) for l in sec.get("fps", []) if (m := re.search(r"average: ([\d.]+)", l))]
    foto = next((l for l in sec.get("foto", []) if l.startswith("foto ")), "foto ninguna")
    cv = " ".join(sec.get("opencv", []))
    return {"l4t": (sec.get("l4t") or [None])[0], "video": [m.group(0) for l in sec.get("video", []) if (m := re.search(r"/dev/video\d+", l))],
            "argus_activo": any(l.strip() == "activo active" for l in nv),
            "modos": list({(m.group(1), m.group(2)): {"ancho": int(m.group(1)), "alto": int(m.group(2)), "fps": float(m.group(3))}
                           for l in todo if (m := ARGUS.search(l))}.values()),
            "foto": not foto.startswith("foto ninguna"), "fps_media": medias[-1] if medias else None,
            "cv2": (re.search(r"cv2 ([\d.]+)", cv) or [None, None])[1], "cv2_gstreamer": "GStreamer: YES" in cv,
            "errores": [l.strip() for l in todo if re.search(r"Failed|Error|No cameras", l)]}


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
    cab = sec["cabecera"][0].split(" | ")
    fuente, pre = cab[2], cab[3]
    out = {"corrida": f"{fuente}-{pre}", "fuente": fuente, "pre": pre, "cada_cuadro": "cada-cuadro" in cab, "estado": "ok",
           "muestra": "MUESTRA" in sec["cabecera"][0]}
    if "alto" in sec:
        out.update({"estado": "alto", "cuadros": 0, "segundos": None, "fps_punta": None, "fps_fuente": None, "partes": None, "cuello": None,
                    "latencia_ms": None, "cola": {"hay": None, "por_que": sec["alto"][0], "retraso_final_s": None}, "gst": None, "tegra": None,
                    "modo": None, "modo_id": None, "engine_sha256": None, "labels_sha256": None, "preprocess_sha256": None, "motor_sha256": None})
        return out
    filas = cuadros(sec["cuadros"])
    cfg, res, eng, ver = _kv(sec["config"]), _kv(sec["resumen"]), _kv(sec["engine"]), _kv(sec["versiones"])
    fps_fuente = float(re.search(r"@([\d.]+)", cfg["captura"]).group(1))
    segundos = float(res["segundos"])
    partes = {k: percentiles([f[f"{k}_ms"] for f in filas]) for k in ("espera", *PARTES, "total")}
    for k in PARTES:
        partes[k]["pct"] = round(100 * partes[k]["media"] / partes["total"]["media"], 1)
    fps = round(len(filas) / segundos, 2)
    gst = sec["gst"][0]
    en_vivo = not out["cada_cuadro"]
    tira = "drop=true" in gst or "leaky=downstream" in gst
    cola = {"hay": False, "por_que": None, "retraso_final_s": 0.0}
    if en_vivo and not tira and fps < fps_fuente:
        cola = {"hay": True, "retraso_final_s": round(segundos * (1 - fps / fps_fuente), 1),
                "por_que": f"la cadena no tira cuadros viejos (sin drop=true) y Python va a {fps} FPS contra {fps_fuente:g} de la fuente: "
                           "cada segundo se apilan cuadros y el veredicto llega cada vez más tarde"}
    m = re.match(r"(.*) \((\w+|\?)\)$", cfg.get("nvpmodel", ""))
    out.update({"cuadros": len(filas), "segundos": segundos, "fps_punta": fps, "fps_fuente": fps_fuente, "partes": partes,
                "cuello": max(PARTES, key=lambda k: partes[k]["media"]),
                "latencia_ms": round(partes["total"]["p99"] + 1000 / fps_fuente, 1), "cola": cola, "gst": gst,
                "tegra": _tegra(sec.get("tegrastats", [])), "modo": m.group(1) if m else None,
                "modo_id": int(m.group(2)) if m and m.group(2).isdigit() else None, "engine_sha256": eng.get("sha256"),
                "labels_sha256": eng.get("labels_sha256"), "preprocess_sha256": ver.get("preprocess_sha256"), "motor_sha256": ver.get("motor_sha256")})
    return out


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
