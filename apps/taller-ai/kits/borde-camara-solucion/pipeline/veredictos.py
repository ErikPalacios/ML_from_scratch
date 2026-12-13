"""Con el video de la banda y su guion: el veredicto con el que sale cada producto (contra lo que se esperaba), cuánto tarda en
salir, los falsos ok (el error caro), y cuánto se parecen los cuadros con el preprocesado en la CPU y en el VIC. Lee
entrada/correr-video-*.txt y entrada/video/guion.csv; deja veredictos.json y veredictos.md. En tu Mac, sin paquetes.

    python3 pipeline/veredictos.py

Contrato (lo que escribes: votar, por_producto y acuerdo; lo demás viene hecho):
- votar(vc, productos, ventana) → [veredicto del voto, uno por cuadro]: vc son los veredictos de cada cuadro («ok», «no»,
  «dudoso») y productos el número de producto de cada cuadro. La ventana guarda los últimos `ventana` cuadros DEL MISMO
  producto (con producto nuevo empieza vacía); mientras no se llena, «dudoso»; ya llena, gana el veredicto más repetido, y si
  hay empate en el primer lugar, «dudoso». Es la misma regla que usa camara.py en la Jetson (jetson/captura.py, Voto).
- por_producto(filas, guion, ventana) → {productos[{n, clase, orden, esperado, salida, t_firme, cuadros, top1_bien}], bien,
  falsos_ok[n…], falsos_no[n…], sin_veredicto[n…], exactitud_productos, exactitud_cuadros}: filas son los cuadros de la
  captura (los de tiempos.cuadros()); se vuelve a votar con `ventana` (la de caso.env, no la de la Jetson). salida = el primer
  voto firme del producto («ok» o «no»), o «sin veredicto» si nunca llega uno; t_firme = segundos desde que el producto entra
  (t del cuadro − t_ini del guion) hasta ese primer voto firme, redondeado a 3. Falso ok: esperado «no» y salió «ok» (un
  producto equivocado que pasa). Falso no: esperado «ok» y salió «no». bien = salida == esperado. top1_bien = cuántos cuadros
  del producto dicen su clase. exactitud_productos = bien / productos; exactitud_cuadros = top1 == clase sobre todos los cuadros
  con producto (redondeadas a 4).
- acuerdo(a, b) → {cuadros, iguales, acuerdo, distintos[i…]}: dos corridas --cada-cuadro del mismo video, cuadro por cuadro
  (por i): cuántos tienen el mismo top-1; acuerdo = iguales / cuadros redondeado a 4; distintos = los i (los primeros 20).
"""
from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import CAPTURAS, ENTRADA, VEREDICTOS, VIDEO, caso, captura, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402
from tiempos import cuadros, secciones  # noqa: E402

FIRMES = ("ok", "no")


def votar(vc: list[str], productos: list[int], ventana: int) -> list[str]:
    out, ultimos, actual = [], collections.deque(maxlen=max(1, ventana)), None
    for v, p in zip(vc, productos):
        if p != actual:
            ultimos.clear()
            actual = p
        ultimos.append(v)
        if len(ultimos) < ultimos.maxlen:
            out.append("dudoso")
            continue
        cuenta = collections.Counter(ultimos).most_common()
        out.append("dudoso" if len(cuenta) > 1 and cuenta[0][1] == cuenta[1][1] else cuenta[0][0])
    return out


def por_producto(filas: list[dict], guion: list[dict], ventana: int) -> dict:
    votos = votar([f["veredicto_cuadro"] for f in filas], [f["producto"] for f in filas], ventana)
    por_n = collections.defaultdict(list)
    for f, v in zip(filas, votos):
        if f["producto"]:
            por_n[f["producto"]].append((f, v))
    productos, cuadros_bien, cuadros_total = [], 0, 0
    for g in guion:
        n = int(g["n"])
        suyos = por_n.get(n, [])
        firme = next(((f, v) for f, v in suyos if v in FIRMES), None)
        bien_top1 = sum(1 for f, _ in suyos if f["top1"] == g["clase"])
        cuadros_bien += bien_top1
        cuadros_total += len(suyos)
        productos.append({"n": n, "clase": g["clase"], "orden": g["orden"], "esperado": g["esperado"],
                          "salida": firme[1] if firme else "sin veredicto",
                          "t_firme": round(firme[0]["t"] - float(g["t_ini"]), 3) if firme else None, "cuadros": len(suyos), "top1_bien": bien_top1})
    bien = [p["n"] for p in productos if p["salida"] == p["esperado"]]
    return {"productos": productos, "bien": len(bien),
            "falsos_ok": [p["n"] for p in productos if p["esperado"] == "no" and p["salida"] == "ok"],
            "falsos_no": [p["n"] for p in productos if p["esperado"] == "ok" and p["salida"] == "no"],
            "sin_veredicto": [p["n"] for p in productos if p["salida"] == "sin veredicto"],
            "exactitud_productos": round(len(bien) / len(productos), 4) if productos else None,
            "exactitud_cuadros": round(cuadros_bien / cuadros_total, 4) if cuadros_total else None}


def acuerdo(a: list[dict], b: list[dict]) -> dict:
    top_b = {f["i"]: f["top1"] for f in b}
    comunes = [f for f in a if f["i"] in top_b]
    distintos = [f["i"] for f in comunes if f["top1"] != top_b[f["i"]]]
    n = len(comunes)
    return {"cuadros": n, "iguales": n - len(distintos), "acuerdo": round((n - len(distintos)) / n, 4) if n else None, "distintos": distintos[:20]}


# ---------------------------------------------------------------- lo que viene hecho
def leer_guion(p: Path) -> tuple[dict, list[dict]]:
    """guion.csv de mac/hacer-video.py: dos líneas # (los parámetros y la huella de los cuadros) y luego el CSV."""
    cab, filas = {}, []
    lineas = p.read_text().splitlines()
    for l in lineas:
        if l.startswith("# cuadros_sha256 "):
            cab["cuadros_sha256"] = l.split()[-1]
        elif l.startswith("# guion"):
            cab["parametros"] = l[2:]
    filas = list(csv.DictReader([l for l in lineas if not l.startswith("#")]))
    return cab, filas


def todo(c: dict, archivos: dict | None = None, guion: Path | None = None) -> dict:
    arch = archivos or {n: captura(n) for n in CAPTURAS}
    guion = guion or VIDEO / "guion.csv"
    gcab, gfilas = leer_guion(guion)
    gsha = sha256_de(guion)
    corridas, problemas = {}, []
    for pre in ("cpu", "vic"):
        p = arch.get(f"correr-video-{pre}")
        if not p or not p.exists():
            continue
        sec = secciones(leer_texto(p))
        if "alto" in sec:
            problemas.append(f"video-{pre}: se detuvo ({sec['alto'][0]})")
            continue
        cfg = dict(l.split(" ", 1) for l in sec["config"] if " " in l)
        if "cada-cuadro" not in sec["cabecera"][0]:
            problemas.append(f"video-{pre}: no es --cada-cuadro (en tiempo real se saltan cuadros: no sirve para comparar)")
            continue
        if cfg.get("guion_sha256") != gsha:
            problemas.append(f"video-{pre}: se corrió con otro guion (guion_sha256 {str(cfg.get('guion_sha256'))[:16]}…, el de entrada/video es {gsha[:16]}…)")
            continue
        filas = cuadros(sec["cuadros"])
        corridas[f"video-{pre}"] = {"filas": filas, **por_producto(filas, gfilas, c["VOTO_VENTANA"])}
    ac = acuerdo(corridas["video-cpu"]["filas"], corridas["video-vic"]["filas"]) if len(corridas) == 2 else None
    if ac:
        sal = {pre: {p["n"]: p["salida"] for p in corridas[f"video-{pre}"]["productos"]} for pre in ("cpu", "vic")}
        ac["productos_distintos"] = [n for n in sal["cpu"] if sal["cpu"][n] != sal["vic"].get(n)]
    for r in corridas.values():
        r.pop("filas")
    return {"esquema": "borde/veredictos v1", "muestra": any("MUESTRA" in leer_texto(p).splitlines()[0] for p in arch.values() if p.exists()),
            "ventana": c["VOTO_VENTANA"], "umbral": c["UMBRAL_P"],
            "huellas": {"guion.csv": gsha, **{n: sha256_de(p) for n, p in sorted(arch.items()) if n.startswith("correr-video") and p.exists()}},
            "guion": {"productos": len(gfilas), "esperado_no": sum(1 for g in gfilas if g["esperado"] == "no"), **gcab},
            "corridas": corridas, "acuerdo_cpu_vic": ac, "problemas": problemas}


def markdown(v: dict) -> str:
    out = [f"# Veredictos con el video de la banda{' (con MUESTRAS)' if v['muestra'] else ''}", "",
           f"Guion: {v['guion']['productos']} productos ({v['guion']['esperado_no']} con la orden de otra clase). Voto de {v['ventana']} cuadros, "
           f"umbral {v['umbral']}.", "",
           "| Corrida | Productos bien | Falsos ok | Falsos no | Sin veredicto | Exactitud por cuadro | Tiempo a un veredicto firme (mediana) |",
           "|---|---|---|---|---|---|---|"]
    for k, r in v["corridas"].items():
        ts = sorted(p["t_firme"] for p in r["productos"] if p["t_firme"] is not None)
        med = f"{ts[len(ts) // 2]:.2f} s" if ts else "—"
        out.append(f"| {k} | {r['bien']}/{len(r['productos'])} ({r['exactitud_productos']:.1%}) | {len(r['falsos_ok'])} {r['falsos_ok'] or ''} | "
                   f"{len(r['falsos_no'])} {r['falsos_no'] or ''} | {len(r['sin_veredicto'])} | {r['exactitud_cuadros']:.1%} | {med} |")
    ac = v["acuerdo_cpu_vic"]
    if ac:
        out += ["", f"**cpu contra vic, cuadro por cuadro:** el mismo top-1 en {ac['iguales']} de {ac['cuadros']} ({ac['acuerdo']:.2%}); "
                f"productos con otra salida: {ac['productos_distintos'] or 'ninguno'}."]
    if v["problemas"]:
        out += ["", "## Problemas", ""] + [f"- {p}" for p in v["problemas"]]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    if not (VIDEO / "guion.csv").exists():
        sys.exit("✗ falta entrada/video/guion.csv: lo hace mac/hacer-video.py (o la MUESTRA del kit)")
    v = todo(c)
    escribir_json(VEREDICTOS, v)
    escribir_texto(VEREDICTOS.with_suffix(".md"), markdown(v))
    for k, r in v["corridas"].items():
        print(f"[{k}] {r['bien']}/{len(r['productos'])} productos bien · falsos ok {r['falsos_ok'] or 0} · falsos no {r['falsos_no'] or 0} · "
              f"sin veredicto {len(r['sin_veredicto'])} · {r['exactitud_cuadros']:.1%} de los cuadros con su clase")
    if v["acuerdo_cpu_vic"]:
        print(f"cpu contra vic: {v['acuerdo_cpu_vic']['acuerdo']:.2%} de los cuadros con el mismo top-1")
    for p in v["problemas"]:
        print(f"⚠ {p}")
    print(f"✓ veredictos.json y veredictos.md{' (con MUESTRAS)' if v['muestra'] else ''}")


if __name__ == "__main__":
    main()
