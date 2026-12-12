"""Paso 7: FP32 contra FP16 mixto, la acumulación de gradientes, y la Mac contra la laptop → comparacion.json y comparacion.md.

    python pipeline/comparar.py                                  # entrada/ (la escalera y las 3 corridas de la laptop) y corridas/mac/
    python pipeline/comparar.py --muestra pavilion-gtx1660ti     # otra escalera de muestra en vez de entrada/escalera-cruda.txt

Contrato (lo que escribes: tabla, kv, escalera, entrenamiento y comparar; lo demás viene hecho):
- tabla(lineas) → [dict]: la primera línea es la cabecera (CSV); en cada fila, los enteros como int, los decimales como float,
  «nd» como None, «sí»/«no» como True/False y lo demás como texto. Las líneas que empiezan con «[» (un aviso) se saltan.
- kv(lineas) → dict: las parejas «clave=valor» de esas líneas (separadas por espacios), con los números convertidos.
- escalera(sec) → {gpu, total_mib, dispositivo, fp32: {filas, oom, maximo}, fp16: {…}}: sec son las secciones de una captura
  de «entrenar.py escalera». maximo = el batch más grande que no dio OOM; oom = el batch del OOM o None. gpu sale de la sección
  windows (en la laptop) o de versiones (gpu=). ValueError si falta «### fin».
- entrenamiento(sec) → {dispositivo, gpu, precision, batch, acumular, batch_efectivo, epocas: [filas], fotos_s, exactitud,
  por_clase: {clase: [aciertos, total]}, confusiones: [[real, predicha, n]], saltados, no_finitas, max_allocated_mib, minutos,
  pesos_sha256}: fotos_s = la mediana de las épocas 2 en adelante (la 1 calienta: cuDNN elige algoritmos, los workers arrancan);
  saltados y no_finitas, sumados; max_allocated_mib, el mayor de las épocas (None si no hay). ValueError si falta «### fin».
- comparar(esc, ent, mac_esc, mac_ent, c) → el dict de abajo (ver markdown()): el batch máximo de cada precisión y su razón;
  las fotos/s de las dos en el batch más grande que tienen las dos; si FP16 está sano (ninguna pérdida no finita en la escalera
  ni en la corrida); la exactitud de prueba de las tres corridas y FP16 − FP32 en puntos; la acumulación (su memoria contra el
  batch efectivo en FP32: ¿cabría?); la Mac contra la laptop en batch 32; y la recomendación para entrenar de noche: FP16 si
  está sano, no pierde más de 2 puntos y no es más lento; si no, FP32. El batch: el más grande de esa precisión en la escalera
  que deja libres al menos LIBRE_MIN_MIB (total − usado).
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAPTURAS, COMPARACION, ESCALERA, MAC, MUESTRAS, caso, escribir_json, escribir_texto, leer_texto, secciones, sha256_de  # noqa: E402


# ---------------------------------------------------------------- lo que escribes
def _valor(v: str):
    """Un valor de una captura: «16» → 16, «40.5» → 40.5, «nd» → None, «sí»/«no» → True/False; lo demás, texto."""
    v = v.strip()
    if v == "nd":
        return None
    if v in ("sí", "no"):
        return v == "sí"
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def tabla(lineas: list[str]) -> list[dict]:
    lineas = [l for l in lineas if not l.startswith("[")]
    if not lineas:
        return []
    cab = lineas[0].split(",")
    return [dict(zip(cab, (_valor(x) for x in l.split(",")))) for l in lineas[1:]]


def kv(lineas: list[str]) -> dict:
    out = {}
    for l in lineas:
        if l.startswith("mensaje="):
            out["mensaje"] = l[len("mensaje="):]
            continue
        for k, v in re.findall(r"(\w+)=(.*?)(?= \w+=|$)", l):   # un valor puede llevar espacios: «gpu=Apple M4 (MPS)»
            out[k] = _valor(v)
    return out


def _gpu(sec: dict) -> tuple[str, float | None, str]:
    v = kv(sec.get("versiones", []))
    w = (sec.get("windows") or [""])[0].split(", ")
    if len(w) == 4:
        return w[0], float(w[1].split()[0]), v.get("dispositivo", "cuda")
    return str(v.get("gpu", "?")), v.get("total_mib"), v.get("dispositivo", "?")


def escalera(sec: dict) -> dict:
    if "fin" not in sec:
        raise ValueError("la captura de la escalera no tiene «### fin»: se cortó")
    gpu, total, disp = _gpu(sec)
    out = {"gpu": gpu, "total_mib": total, "dispositivo": disp}
    for p in ("fp32", "fp16"):
        filas = tabla(sec.get(p, []))
        oom = kv(sec.get(f"{p}-oom", ["batch=ninguno"])).get("batch")
        out[p] = {"filas": filas, "oom": None if oom == "ninguno" else oom, "maximo": max((f["batch"] for f in filas), default=None)}
    return out


def entrenamiento(sec: dict) -> dict:
    if "fin" not in sec:
        raise ValueError("la captura del entrenamiento no tiene «### fin»: se cortó")
    gpu, _, disp = _gpu(sec)
    cfg, pr = kv(sec["config"]), kv(sec["prueba"][:1])
    ep = tabla(sec["epocas"])
    rapidez = [e["fotos_s"] for e in ep[1:]] or [e["fotos_s"] for e in ep]
    mem = [e["max_allocated_mib"] for e in ep if e["max_allocated_mib"] is not None]
    return {"dispositivo": disp, "gpu": gpu, "precision": cfg["precision"], "batch": cfg["batch"], "acumular": cfg["acumular"],
            "batch_efectivo": cfg["batch_efectivo"], "epocas": ep, "fotos_s": statistics.median(rapidez), "exactitud": pr["exactitud"],
            "por_clase": {f["clase"]: [f["aciertos"], f["total"]] for f in tabla(sec["prueba"][1:])},
            "confusiones": [[f["real"], f["predicha"], f["n"]] for f in tabla(sec["confusiones"])],
            "saltados": sum(e["saltados"] for e in ep), "no_finitas": sum(e["no_finitas"] for e in ep),
            "max_allocated_mib": max(mem) if mem else None, "minutos": pr["minutos_total"], "pesos_sha256": kv(sec["pesos"]).get("sha256")}


def _en(filas: list[dict], b: int) -> dict | None:
    return next((f for f in filas if f["batch"] == b), None)


def comparar(esc: dict, ent: dict, mac_esc: dict | None, mac_ent: dict | None, c: dict) -> dict:
    m32, m16 = esc["fp32"]["maximo"], esc["fp16"]["maximo"]
    comunes = sorted({f["batch"] for f in esc["fp32"]["filas"]} & {f["batch"] for f in esc["fp16"]["filas"]})
    b = comunes[-1]
    v32, v16 = _en(esc["fp32"]["filas"], b)["fotos_s"], _en(esc["fp16"]["filas"], b)["fotos_s"]
    sano = all(f["perdida_finita"] for f in esc["fp16"]["filas"]) and ent["fp16"]["no_finitas"] == 0
    e32, e16, ea = ent["fp32"]["exactitud"], ent["fp16"]["exactitud"], ent["acum"]["exactitud"]
    dif = round((e16 - e32) * 100, 2)
    efectivo = ent["acum"]["batch_efectivo"]
    cabria = esc["fp32"]["oom"] is None or efectivo < esc["fp32"]["oom"]
    mac = None
    if mac_esc:
        mac = {"batch": 32}
        for p in ("fp32", "fp16"):
            fm, fl = _en(mac_esc[p]["filas"], 32), _en(esc[p]["filas"], 32)
            mac[p] = {"mac": fm["fotos_s"] if fm else None, "laptop": fl["fotos_s"] if fl else None,
                      "veces": round(fl["fotos_s"] / fm["fotos_s"], 2) if fm and fl else None}
        mac["gpu_mac"] = mac_esc["gpu"]
        mac["entrenamiento_mac"] = {"fotos_s": mac_ent["fotos_s"], "exactitud": mac_ent["exactitud"]} if mac_ent else None
    prec = "fp16" if sano and dif >= -2 and v16 >= v32 else "fp32"
    libres = [f["batch"] for f in esc[prec]["filas"] if f["usado_mib"] is not None and esc["total_mib"] - f["usado_mib"] >= c["LIBRE_MIN_MIB"]]
    return {"gpu": esc["gpu"], "total_mib": esc["total_mib"],
            "batch_maximo": {"fp32": m32, "fp16": m16, "razon": round(m16 / m32, 2) if m32 and m16 else None,
                             "oom": {"fp32": esc["fp32"]["oom"], "fp16": esc["fp16"]["oom"]}},
            "velocidad": {"batch": b, "fp32": v32, "fp16": v16, "aceleracion": round(v16 / v32, 2)},
            "fp16_sano": sano,
            "exactitud": {"fp32": e32, "fp16": e16, "acum": ea, "fp16_menos_fp32_pts": dif},
            "corridas": {k: {"batch": ent[k]["batch"], "acumular": ent[k]["acumular"], "fotos_s": ent[k]["fotos_s"], "minutos": ent[k]["minutos"],
                             "max_allocated_mib": ent[k]["max_allocated_mib"], "saltados": ent[k]["saltados"]} for k in ("fp32", "fp16", "acum")},
            "acumulacion": {"batch": ent["acum"]["batch"], "acumular": ent["acum"]["acumular"], "efectivo": efectivo,
                            "memoria_mib": ent["acum"]["max_allocated_mib"], "cabria_en_fp32": cabria},
            "mac": mac,
            "recomendado": {"precision": prec, "batch": max(libres) if libres else None}}


# ---------------------------------------------------------------- lo que viene hecho
def markdown(r: dict, muestra: bool) -> str:
    bm, v, e, a = r["batch_maximo"], r["velocidad"], r["exactitud"], r["acumulacion"]
    out = [f"# FP32 contra FP16 mixto en {r['gpu']} ({r['total_mib']:.0f} MiB)" + (" · MUESTRA del kit" if muestra else ""), "",
           f"- **Batch máximo**: FP32 **{bm['fp32']}**, FP16 mixto **{bm['fp16']}** (× {bm['razon']}); el OOM llegó en {bm['oom']['fp32']} y en {bm['oom']['fp16']}.",
           f"- **Velocidad** en batch {v['batch']}: FP32 {v['fp32']:.1f} fotos/s, FP16 {v['fp16']:.1f} fotos/s (**× {v['aceleracion']}**).",
           f"- **FP16 {'sano' if r['fp16_sano'] else 'NO sano: hubo pérdidas NaN o inf'}**.",
           f"- **Exactitud de prueba**: FP32 {e['fp32']:.4f}, FP16 {e['fp16']:.4f} ({e['fp16_menos_fp32_pts']:+.2f} puntos), acumulando {e['acum']:.4f}.",
           f"- **Acumulación**: {a['batch']} × {a['acumular']} = batch efectivo **{a['efectivo']}** con {a['memoria_mib']} MiB; en FP32 directo, "
           f"{'cabría' if a['cabria_en_fp32'] else 'no cabe (OOM)'}."]
    if r["mac"]:
        m = r["mac"]
        out.append(f"- **La Mac ({m['gpu_mac']}) contra la laptop**, batch 32: FP32 {m['fp32']['mac']} contra {m['fp32']['laptop']} fotos/s "
                   f"(× {m['fp32']['veces']}); FP16 {m['fp16']['mac']} contra {m['fp16']['laptop']} (× {m['fp16']['veces']}).")
    else:
        out.append("- **La Mac**: pendiente (paso 6: corridas/mac/escalera.txt).")
    out += ["", "| corrida | batch | acumular | fotos/s | minutos | memoria (MiB) | pasos saltados |", "|---|---|---|---|---|---|---|"]
    for k, x in r["corridas"].items():
        out.append(f"| {k} | {x['batch']} | {x['acumular']} | {x['fotos_s']:.1f} | {x['minutos']} | {x['max_allocated_mib']} | {x['saltados']} |")
    rec = r["recomendado"]
    out += ["", f"Para entrenar de noche: **{rec['precision'].upper()} con batch {rec['batch']}** (deja libres al menos los MiB de LIBRE_MIN_MIB)."]
    return "\n".join(out) + "\n"


def leer(p: Path) -> dict:
    return secciones(leer_texto(p))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una escalera de mundo/muestras/capturas/ (sin «escalera-»): solo imprime")
    a = ap.parse_args()
    c = caso()
    p_esc = MUESTRAS / "capturas" / f"escalera-{a.muestra}.txt" if a.muestra else ESCALERA
    esc = escalera(leer(p_esc))
    ent = {k: entrenamiento(leer(p)) for k, p in CAPTURAS.items()}
    mac_esc = escalera(leer(MAC / "escalera.txt")) if (MAC / "escalera.txt").exists() else None
    mac_ent = entrenamiento(leer(MAC / "captura.txt")) if (MAC / "captura.txt").exists() else None
    r = comparar(esc, ent, mac_esc, mac_ent, c)
    muestra = any("MUESTRA" in leer_texto(p).splitlines()[0] for p in [p_esc, *CAPTURAS.values()])
    md = markdown(r, muestra)
    print(md, end="")
    if a.muestra:
        return
    huellas = {"escalera": sha256_de(ESCALERA), **{k: sha256_de(p) for k, p in CAPTURAS.items()}}
    for n in ("escalera.txt", "captura.txt"):
        if (MAC / n).exists():
            huellas[f"mac-{n}"] = sha256_de(MAC / n)
    escribir_json(COMPARACION, {**r, "muestra": muestra, "huellas": huellas})
    escribir_texto(COMPARACION.with_suffix(".md"), md)
    print(f"✓ {COMPARACION.name} y {COMPARACION.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
