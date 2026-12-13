"""Energía y calor sostenidos: las 5 corridas de 10 minutos (entrada/sostenido-<etiqueta>.txt y su .csv del registrador), el
throttling de cada una y la decisión de la estación: qué modo, con o sin ventilador. Escribe también decision.json, con lo de
presupuesto.json y swap.json, para las estaciones 5 y 7.

    python3 pipeline/energia.py        → energia.json, energia.md y decision.json

Corre en tu Mac, solo con la biblioteca estándar. El contrato (lo revisa python3 verificar.py energia):
  corrida(texto, csv_texto, c) -> dict   una corrida: FPS por minuto (y el peor), temperatura por minuto (y la pendiente del final),
                                         potencia media, energía por cuadro (mJ = mW / FPS), alarmas y su throttling()
  throttling(filas, c) -> dict           ¿se frenó? el tope de frecuencia de CPU o GPU bajó del que tenía al empezar, o CPU/GPU
                                         llegaron a su freno (97 / 97.5 °C). PLL ≥ 70 °C es aviso (la DRAM refresca más), no freno
  decidir(corridas, c) -> dict           la más barata (menos mW) que sostiene FPS_META en su peor minuto, sin throttling, con margen
                                         de temperatura y estable; si ninguna sin ventilador lo logra, «ventilador obligatorio»
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CORRIDAS, DECISION, ENERGIA, ESTACION3, PRESUPUESTO, SWAP, captura, caso, csv, escribir_json,  # noqa: E402
                         escribir_texto, leer_texto, sha256_de)
from registro import leer_csv, por_minuto, resumen  # noqa: E402

MODOS = {0: "MAXN (10 W)", 1: "5W"}


def secciones(texto: str) -> dict:
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    return {n: [l for l in c.splitlines() if l.strip()] for n, c in zip(partes[1::2], partes[2::2])}


def kv(lineas: list) -> dict:
    return dict(l.split(" ", 1) if " " in l else (l, "") for l in lineas)


def throttling(filas: list, c: dict) -> dict:
    """filas: las del registro mientras corría la cámara. El throttling se ve en el TOPE (cpu_max_mhz, gpu_max_mhz, de /sys):
    el DVFS normal mueve la frecuencia actual y deja el tope; el freno por calor baja el tope. Referencia: el tope de la primera
    fila (el del modo, recién puesto)."""
    cpu = [f["cpu_max_mhz"] for f in filas if f.get("cpu_max_mhz") is not None]
    gpu = [f["gpu_max_mhz"] for f in filas if f.get("gpu_max_mhz") is not None]
    bajos = sum(1 for f in filas if (cpu and f.get("cpu_max_mhz") is not None and f["cpu_max_mhz"] < cpu[0])
                or (gpu and f.get("gpu_max_mhz") is not None and f["gpu_max_mhz"] < gpu[0]))
    tc = max((f["temp_cpu"] for f in filas if f.get("temp_cpu") is not None), default=None)
    tg = max((f["temp_gpu"] for f in filas if f.get("temp_gpu") is not None), default=None)
    tp = max((f["temp_pll"] for f in filas if f.get("temp_pll") is not None), default=None)
    freno = (tc is not None and tc >= c["TEMP_FRENO_CPU"]) or (tg is not None and tg >= c["TEMP_FRENO_GPU"])
    por_que = []
    if bajos:
        por_que.append(f"el tope de frecuencia bajó en {bajos} de {len(filas)} segundos (CPU {cpu[0] if cpu else '?'} → {min(cpu) if cpu else '?'} MHz, "
                       f"GPU {gpu[0] if gpu else '?'} → {min(gpu) if gpu else '?'} MHz)")
    if freno:
        por_que.append(f"llegó al freno: CPU {tc} °C (freno {c['TEMP_FRENO_CPU']}), GPU {tg} °C (freno {c['TEMP_FRENO_GPU']})")
    hay = None if not cpu and not gpu and not freno else bool(bajos or freno)
    if hay is None:
        por_que.append("el registro no trae los topes de frecuencia: no se puede saber (¿registrar.py viejo o no es una Jetson?)")
    return {"hay": hay, "por_que": por_que, "segundos_con_tope_bajo": bajos, "frac": round(bajos / len(filas), 3) if filas else None,
            "dram": tp is not None and tp >= c["TEMP_PLL_DRAM"], "temp_pll_max": tp}


def corrida(texto: str, csv_texto: str, c: dict) -> dict:
    """Una corrida sostenida. La cámara empezó a la hora inicio_epoch (### camara del .txt) y el registro a la de su
    «# inicio_epoch»: la resta dice dónde empieza la cámara en el t_s del registro. Minutos completos solamente para el peor."""
    s = secciones(texto)
    cfg, cam, enf = kv(s.get("config", [])), kv(s.get("camara", [])), kv(s.get("enfriar", []))
    vig, rep = kv(s.get("vigilancia", [])), kv(s.get("reposo", []))
    reg = leer_csv(csv_texto)
    ps = [l.split(",") for l in s.get("por-segundo", [])[1:]]
    cuadros = [int(x[1]) for x in ps]
    seg = len(cuadros)
    fps_min = [round(sum(cuadros[i:i + 60]) / 60, 2) for i in range(0, seg - 59, 60)]
    ventanas = [sum(cuadros[i:i + 30]) / 30 for i in range(0, seg - 29)]
    desde = float(cam["inicio_epoch"]) - float(reg["meta"]["inicio_epoch"])
    filas = [dict(f, temp_cg=max([x for x in (f.get("temp_cpu"), f.get("temp_gpu")) if x is not None], default=None))
             for f in reg["filas"] if desde <= f["t_s"] < desde + seg]
    tmin = [m["max"] for m in por_minuto(filas, "temp_cg", desde)]
    r = resumen(filas)
    fps_media = round(sum(cuadros) / seg, 2) if seg else None
    return {"etiqueta": cfg.get("etiqueta"), "modo": int(cfg.get("modo", -1)), "ventilador": cfg.get("ventilador"),
            "clocks": cfg.get("clocks") == "si", "abortada": None if vig.get("abortada", "no") == "no" else vig.get("abortada"),
            "temp_inicio": float(rep["temp_inicio"]) if "temp_inicio" in rep else None,
            "temp_al_empezar": float(enf["temp_al_empezar"]) if "temp_al_empezar" in enf else None,
            "esperar": enf.get("esperar", "").startswith("si"), "engine_sha256": cfg.get("engine_sha256"), "minutos": int(cfg.get("minutos", 0)),
            "segundos": seg, "fps_media": fps_media, "fps_por_minuto": fps_min, "fps_peor_minuto": min(fps_min) if fps_min else None,
            "fps_min_30s": round(min(ventanas), 2) if ventanas else None, "temp_por_minuto": tmin,
            "temp_max": r["temp_cpu_gpu_max"], "temp_max_zonas": r["temp_max"],
            "pendiente_c_min": round(tmin[-1] - tmin[-2], 2) if len(tmin) >= 2 else None,
            "pin_media_mw": r["pin_media_mw"], "mj_por_cuadro": round(r["pin_media_mw"] / fps_media, 1) if r["pin_media_mw"] and fps_media else None,
            "gr3d_media_pct": r["gr3d_media_pct"], "topes": {"cpu": r["cpu_max_mhz"], "gpu": r["gpu_max_mhz"]},
            "alarmas": [l for l in s.get("alarmas", []) if not l.startswith("(")], "throttling": throttling(filas, c),
            "registro_fin": reg["fin"], "muestra": "MUESTRA" in texto.splitlines()[0]}


def decidir(corridas: list, c: dict) -> dict:
    """Descarta por: abortada, problemas de medición, peor minuto < FPS_META, throttling (o no se sabe), temperatura máxima
    > TEMP_OK_MAX (sin margen para una bodega más caliente), o todavía subiendo más de PENDIENTE_MAX °C/min al final. Elige la de
    menos mW: los de entrada (POM_5V_IN) más FAN_MW si lleva ventilador (el ventilador se alimenta de la tarjeta base, fuera del
    medidor del módulo: tegrastats no lo ve). «ventilador_obligatorio»: ninguna sin ventilador quedó."""
    descartadas, validas = {}, []
    for k in corridas:
        m = list(k.get("problemas", []))
        if k["abortada"]:
            m.append(f"se detuvo: {k['abortada']}")
        if k["fps_peor_minuto"] is None or k["fps_peor_minuto"] < c["FPS_META"]:
            m.append(f"su peor minuto dio {k['fps_peor_minuto']} FPS (meta {c['FPS_META']})")
        if k["throttling"]["hay"] is not False:
            m.append("throttling: " + "; ".join(k["throttling"]["por_que"]))
        if k["temp_max"] is not None and k["temp_max"] > c["TEMP_OK_MAX"]:
            m.append(f"llegó a {k['temp_max']} °C: sin margen para una bodega más caliente (máximo {c['TEMP_OK_MAX']})")
        if k["pendiente_c_min"] is not None and k["pendiente_c_min"] > c["PENDIENTE_MAX"]:
            m.append(f"todavía subía {k['pendiente_c_min']} °C/min al final: 10 minutos no prueban que aguante el turno")
        if m:
            descartadas[k["etiqueta"]] = m
        else:
            validas.append(k)
    elegida = min(validas, key=lambda k: k["pin_media_mw"] + (c["FAN_MW"] if k["ventilador"] == "si" else 0), default=None)
    return {"elegida": elegida["etiqueta"] if elegida else None, "validas": [k["etiqueta"] for k in validas], "descartadas": descartadas,
            "ventilador_obligatorio": not any(k["ventilador"] == "no" for k in validas)}


# ---------------------------------------------------------------- plomería (dada)
def problemas(k: dict, c: dict, d3: dict) -> list:
    """Lo que hace que una corrida no se pueda comparar con las otras (no son errores de tu código)."""
    out = []
    if not k["esperar"] or (k["temp_al_empezar"] is not None and k["temp_al_empezar"] > c["TEMP_INICIO_MAX"]):
        out.append(f"empezó caliente ({k['temp_al_empezar']} °C, TEMP_INICIO_MAX {c['TEMP_INICIO_MAX']}{', con --sin-esperar' if not k['esperar'] else ''}): "
                   "no se compara con las que empezaron frías; repítela dejando que enfríe")
    if k["engine_sha256"] != d3.get("engine_sha256"):
        out.append("se corrió con otro engine que el de entrada/estacion3/decision.json")
    if k["abortada"] and not k["abortada"].startswith("temperatura"):
        out.append(f"se cortó a mano ({k['abortada']}): repítela")
    elif not k["abortada"] and k["segundos"] < k["minutos"] * 60 - 30:
        out.append(f"la cámara corrió {k['segundos']} s de {k['minutos'] * 60}: repítela")
    return out


def todo(c: dict, carpeta: dict | None = None, d3: dict | None = None) -> dict:
    """carpeta: {etiqueta: (ruta .txt, ruta .csv)}; por omisión las de entrada/."""
    carpeta = carpeta or {k: (captura(f"sostenido-{k}"), csv(f"sostenido-{k}")) for k in CORRIDAS}
    d3 = d3 if d3 is not None else json.loads((ESTACION3 / "decision.json").read_text())
    cor = []
    for k, (t, s) in carpeta.items():
        x = corrida(leer_texto(t), leer_texto(s), c)
        x["problemas"] = problemas(x, c, d3)
        cor.append(x)
    return {"esquema": "borde/memoria-energia v1", "muestra": any(x["muestra"] for x in cor),
            "huellas": {p.name: sha256_de(p) for t, s in carpeta.values() for p in (t, s)},
            "corridas": cor, "decision": decidir(cor, c)}


def decision(e: dict, pres: dict, sw: dict, d3: dict) -> dict:
    k = next(x for x in e["corridas"] if x["etiqueta"] == e["decision"]["elegida"])
    g = pres["segundo_engine"]
    return {"esquema": "borde/memoria v1", "muestra": bool(e["muestra"] or pres["muestra"] or sw["muestra"] or d3.get("muestra")),
            "libre_mb": g["libre_mb"], "segundo_engine_cabe": g["cabe"], "segundo_engine_mb": g["otro_proceso_mb"], "margen_mb": g["margen_mb"],
            "swap": sw["recomendacion"]["swap"], "modo": k["modo"], "modo_nombre": MODOS.get(k["modo"]), "ventilador": k["ventilador"] == "si",
            "ventilador_obligatorio": e["decision"]["ventilador_obligatorio"], "jetson_clocks": k["clocks"], "corrida": k["etiqueta"],
            "fps_sostenidos": k["fps_peor_minuto"], "fps_media": k["fps_media"], "mw_media": k["pin_media_mw"], "mj_por_cuadro": k["mj_por_cuadro"],
            "temp_max": k["temp_max"], "pre": d3.get("pre"), "engine_sha256": d3.get("engine_sha256"),
            "huellas": {"presupuesto.json": sha256_de(PRESUPUESTO), "swap.json": sha256_de(SWAP), "energia.json": sha256_de(ENERGIA)}}


def markdown(e: dict) -> str:
    s = ["# Energía y calor, 10 minutos por corrida" + (" (MUESTRAS)" if e["muestra"] else ""), "",
         "| corrida | FPS media | peor minuto | °C máx (CPU/GPU) | °C/min al final | mW | mJ/cuadro | throttling |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    s += [f"| {k['etiqueta']} | {k['fps_media']} | {k['fps_peor_minuto']} | {k['temp_max']} | {k['pendiente_c_min']} | {k['pin_media_mw']} | "
          f"{k['mj_por_cuadro']} | {'sí' if k['throttling']['hay'] else ('no se sabe' if k['throttling']['hay'] is None else 'no')} |" for k in e["corridas"]]
    d = e["decision"]
    s += ["", f"Elegida: **{d['elegida'] or 'ninguna'}**" + (" · ventilador obligatorio" if d["ventilador_obligatorio"] else " · sin ventilador alcanza")]
    s += [f"- {k} fuera: {'; '.join(m)}" for k, m in d["descartadas"].items()]
    avisos = [f"- {k['etiqueta']}: PLL llegó a {k['throttling']['temp_pll_max']} °C (≥ 70: la DRAM refresca más; dmesg lo dice)" for k in e["corridas"] if k["throttling"]["dram"]]
    return "\n".join(s + (["", "Avisos:"] + avisos if avisos else [])) + "\n"


def main() -> None:
    c = caso()
    e = todo(c)
    escribir_json(ENERGIA, e)
    escribir_texto(ENERGIA.with_suffix(".md"), markdown(e))
    d = e["decision"]
    print(f"✓ energia.json: elegida {d['elegida']}" + (" · ventilador obligatorio" if d["ventilador_obligatorio"] else "")
          + (" (MUESTRAS)" if e["muestra"] else ""))
    for k in e["corridas"]:
        for p in k["problemas"]:
            print(f"  ✗ {k['etiqueta']}: {p}")
    if not d["elegida"]:
        DECISION.unlink(missing_ok=True)
        sys.exit("✗ ninguna corrida cumple: no hay decision.json (lee energia.md)")
    if not (PRESUPUESTO.exists() and SWAP.exists()):
        sys.exit("✗ falta presupuesto.json o swap.json: python3 pipeline/presupuesto.py y python3 pipeline/swap.py antes")
    escribir_json(DECISION, decision(e, json.loads(PRESUPUESTO.read_text()), json.loads(SWAP.read_text()),
                                     json.loads((ESTACION3 / "decision.json").read_text())))
    print("✓ decision.json (borde/memoria v1) para las estaciones 5 y 7")


if __name__ == "__main__":
    main()
