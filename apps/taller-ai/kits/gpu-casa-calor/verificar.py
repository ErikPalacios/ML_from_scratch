"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos (≈ 3 s)
    python3 verificar.py curva grafica       # algunos

Corre en tu Mac con el Python del sistema (3.11 o más nuevo, solo la biblioteca estándar). Prueba tu código con registros
armados a mano y con las MUESTRAS del kit (curva, grafica, estable), y revisa lo que dejaron tus corridas (entrada, criterio,
mac y listo).
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAB_PL, CAB_REGISTRO, CORRIDAS, CRITERIO_MD, CURVA, ESTABLE, GRAFICA, INFORME_A6, MUESTRAS, PL, PREGUNTAS,  # noqa: E402
                         SCRIPTS_PS1, SCRIPTS_SH, SHA_PREGUNTAS, carpeta, caso, config_de, criterio, huella_criterio, leer_json, leer_texto,
                         secciones, sha256_de)

CASO = {"MUESTREO_S": 1, "DURACION_MIN": 20, "VENTANA_S": 30, "MAX_TOKENS": 256, "TEMPERATURA": 0, "SEMILLA": 11,
        "CORRIDAS": ["base", "ventilada", "ajustada"], "CONTADOR_LLAMA": "llamacpp:tokens_predicted_total",
        "CONTADOR_VLLM": "vllm:generation_tokens_total", "PASOS_LLAMA": "llamacpp:n_decode_total"}
POR_QUE = {
    "MUESTREO_S": "cada segundo: un freno de potencia dura menos que eso, y a 5 s la curva esconde los picos",
    "DURACION_MIN": "20 minutos: el calor de una laptop se ve después de minutos; con 3, la curva se ve perfecta y no dice nada",
    "VENTANA_S": "ventanas de 30 s: el contador de llama.cpp sube a saltos (al terminar cada respuesta)",
    "MAX_TOKENS": "256 tokens, los de la estación 6", "TEMPERATURA": "temperatura 0, la de la estación 6", "SEMILLA": "la semilla de la estación 6",
    "CORRIDAS": "las tres corridas del caso: base, ventilada y ajustada",
    "CONTADOR_LLAMA": "el Counter de tokens escritos de llama-server (llamacpp:predicted_tokens_seconds es un promedio, no un contador)",
    "CONTADOR_VLLM": "el Counter de tokens escritos de vLLM (en /metrics lleva _total)",
    "PASOS_LLAMA": "el contador de pasos de llama.cpp: sube en cada paso, no al terminar cada respuesta",
}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        return importlib.reload(importlib.import_module(f"pipeline.{nombre}"))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y la estación usa {CASO[k]}: {POR_QUE[k]}")
    return c


CAB = "t,tokens,pasos,timestamp, temperature.gpu, clocks.sm [MHz], power.draw [W], power.limit [W], utilization.gpu [%], clocks_event_reasons.active"


def fila(t, tok, pasos, temp=60, reloj=1500, mask="0x0000000000000004", ts="2026/12/12 10:00:00.000"):
    return f"{t},{tok},{pasos},{ts}, {temp}, {reloj} MHz, 70.00 W, 80.00 W, 99 %, {mask}"


def registro(lineas, fases, a_la_vez=4, extra="") -> str:
    return "\n".join([f"{CAB_REGISTRO} | prueba | 2026-12-12T10:00:00-06:00 | x", "", "### corrida",
                      f"corrida=prueba config=llama-{a_la_vez} a_la_vez={a_la_vez} contador=c pasos=p muestreo_s=1 sensores=si", "nota=de verificar.py",
                      "### fases", *fases, "### registro", CAB, *lineas, extra, "### fin", ""])


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: el kit pide 3.11 o más nuevo")
    exige(sha256_de(PREGUNTAS) == SHA_PREGUNTAS, "mundo/preguntas.json cambió: son las 48 de la estación 6; con otras, tus corridas no se comparan")
    cuenta = {"laptop": len(list((MUESTRAS / "laptop").glob("*/registro.txt"))), "rotos": len(list((MUESTRAS / "rotos").glob("*.txt"))),
              "pl": len(list((MUESTRAS / "pl").glob("*.txt")))}
    exige(cuenta == {"laptop": 3, "rotos": 2, "pl": 2} and (MUESTRAS / "informe-a6.json").exists(),
          f"mundo/muestras/ cambió: {cuenta} (el kit trae 3 corridas, 2 registros que salen mal, 2 intentos de -pl y un informe-a6.json)")
    exige(CRITERIO_MD.exists(), "falta CRITERIO.md: el criterio escrito antes de medir")
    caso_sano(*CASO)
    return f"Python {sys.version.split()[0]} · las 48 preguntas intactas · 10 muestras · cada segundo, 20 min, ventanas de 30 s · los contadores de cada motor"


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b, r = p.read_bytes(), p.relative_to(RAIZ)
        exige(b"\r" not in b, f"{r} tiene saltos de línea de Windows (CR LF): bash los lee como parte del comando. sed -i '' 's/\\r$//' {r}")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{r} no empieza con «#!/usr/bin/env bash»")
    for p in SCRIPTS_PS1:
        malos = sum(1 for ch in p.read_bytes() if ch > 127)
        exige(malos == 0, f"{p.relative_to(RAIZ)} tiene {malos} bytes fuera de ASCII: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM")
    reg = SCRIPTS_SH[0].read_text()
    exige('SMI_WIN="$(command -v nvidia-smi.exe' in reg and 'gpu="$(win --query-gpu=' in reg,
          "laptop/registrador.sh ya no lee la GPU con nvidia-smi.exe de Windows (la función win). Dentro de WSL, nvidia-smi no da la utilización "
          "(«GPU utilization … not yet supported», la guía de CUDA en WSL) y en laptops a veces tampoco la potencia: la curva queda sin la mitad de los datos")
    exige("clocks_event_reasons.active" in reg and "--help-query-gpu" in reg,
          "laptop/registrador.sh ya no pide clocks_event_reasons.active (o ya no pregunta con --help-query-gpu qué nombre conoce el driver): sin la máscara, "
          "no se sabe POR QUÉ bajó el reloj")
    mot = SCRIPTS_SH[1].read_text()
    exige("-p 127.0.0.1:8000:8000" in mot and "--metrics" in mot,
          "laptop/motor.sh: el motor va solo en 127.0.0.1:8000 y llama-server con --metrics (sin /metrics no hay contador de tokens)")
    cal = SCRIPTS_SH[3].read_text()
    exige('marcar() { ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh marcar $1"; }' in cal,
          "mac/calor.sh ya no le pide a la LAPTOP que marque las fases (marcar() por ssh). Si las marca tu Mac, «carga» y «fin-carga» quedan con el "
          "reloj de la Mac y las lecturas con el de WSL: dos relojes que no son el mismo, y el minuto 1 deja de ser el minuto 1")
    ps = SCRIPTS_PS1[0].read_text()
    exige("& $b 2>&1" in ps and "-pl $pide" in ps and '"limites-despues"' in ps,
          "windows/pl.ps1 ya no guarda lo que dice nvidia-smi -pl con su error (2>&1), o ya no vuelve a leer el límite después. El error ES el resultado "
          "(«not supported», «Insufficient Permissions»): sin él, pl.txt dice que no pasó nada, y «All done.» no prueba nada: la prueba es el número")
    return "5 scripts con saltos de Linux · pl.ps1 en ASCII y con su error · nvidia-smi.exe y la máscara de frenos · las fases las marca la laptop · motor en 127.0.0.1 con /metrics"


def check_entrada() -> str:
    a6 = leer_json(INFORME_A6)
    exige(a6 and (a6.get("decision") or {}).get("config"), "falta entrada/informe-a6.json con su decisión: es el informe.json de la estación 6 (el kit trae la MUESTRA)")
    exige(PL.exists(), "falta entrada/pl.txt: windows/pl.ps1, en PowerShell como administrador (el kit trae una MUESTRA)")
    t = leer_texto(PL)
    exige(t.startswith(CAB_PL) and "\n### fin" in t and "### pl-windows" in t, f"entrada/pl.txt no es la salida completa de windows/pl.ps1 (empieza con «{CAB_PL}» y cierra con «### fin»)")
    c, muestras = caso(), 0
    for x in c["CORRIDAS"]:
        p = carpeta(x) / "registro.txt"
        exige(p.exists(), f"falta entrada/{x}/registro.txt (el kit trae una MUESTRA; el tuyo lo trae mac/calor.sh {x})")
        t = leer_texto(p)
        exige(t.startswith(CAB_REGISTRO), f"entrada/{x}/registro.txt no empieza con «{CAB_REGISTRO}»: ¿es la salida del registrador de ESTA estación?")
        cab = t.splitlines()[0].split(" | ")
        exige(cab[2] == x, f"entrada/{x}/registro.txt dice «{cab[2]}» en su cabecera: es el registro de OTRA corrida. Sus cifras no son las de {x}: "
                           f"busca el bueno en entrada/anteriores/ o vuelve a correr mac/calor.sh {x}")
        exige("\n### fin" in t, f"entrada/{x}/registro.txt no tiene «### fin»: la copia se cortó")
        muestras += "MUESTRA" in cab[-1]
        meta = " ".join(secciones(t).get("corrida", []))
        quiere = config_de(x, a6, c)[0]
        exige(f"config={quiere} " in meta, f"entrada/{x}/registro.txt se midió con otra configuración (quiere {quiere}): {meta[:120]}")
        d = leer_json(carpeta(x) / "carga.json")
        exige(d and d.get("corrida") == x, f"entrada/{x}/carga.json falta o es de otra corrida ({(d or {}).get('corrida')})")
        exige(d.get("preguntas_sha256") == SHA_PREGUNTAS, f"entrada/{x}/carga.json se midió con otras preguntas")
    de = "MUESTRAS" if muestras else "tuyas"
    return f"la decisión de la estación 6 ({a6['decision']['config']}, atiende a {a6['decision']['atiende']}) · el intento de -pl · 3 corridas ({de}), cada una en su carpeta"


def check_curva() -> str:
    cv = modulo("curva")
    fs = sin_hacer(cv.filas, [CAB, fila(100.5, 10, 2, mask="0x0000000000000024"), "101.5,20,4,cortada", fila(102.5, "", "", temp="[N/A]")])
    exige(len(fs) == 2 and fs[0]["t"] == 100.5 and fs[0]["tokens"] == 10.0 and fs[0]["clocks.sm"] == 1500.0 and fs[0]["power.limit"] == 80.0
          and fs[0]["clocks_event_reasons.active"] == 0x24 and fs[1]["tokens"] is None and fs[1]["temperature.gpu"] is None,
          lambda: f"filas(): {fs}. Llaves sin unidad («clocks.sm», no «clocks.sm [MHz]»), valores con mundo.comun.valor, t float, tokens None si vacío, "
                  "y la línea con menos columnas, fuera")
    viejo = sin_hacer(cv.filas, ["t,tokens,pasos,clocks_throttle_reasons.active", "1,0,0,0x0000000000000001"])
    exige(viejo and viejo[0].get("clocks_event_reasons.active") == 1, "filas(): un registro con el nombre viejo (clocks_throttle_reasons.active) se lee igual: mundo.comun.llave")
    exige(sin_hacer(cv.frenos, 0x24) == ["sw_power_cap", "sw_thermal_slowdown"] and cv.frenos(None) == [] and cv.frenos(0) == []
          and cv.frenos(0x1000 | 0x40) == ["hw_thermal_slowdown", "otro 0x1000"],
          lambda: f"frenos(0x24) = {cv.frenos(0x24)}: 0x24 = 0x4 (sw_power_cap) + 0x20 (sw_thermal_slowdown). Un bit que no está en FRENOS_BITS sale como «otro 0x…»")
    serie = [{"t": float(t), "tokens": float(t * 10), "pasos": float(t * 2)} for t in range(0, 61)]
    exige(sin_hacer(cv.tasa, serie, 0, 60, "tokens") == 10 and cv.tasa(serie, 10, 20, "pasos", 4) == 8 and cv.tasa(serie[:1], 0, 60, "tokens") is None,
          "tasa(): (último ≤ b − último ≤ a) ÷ sus t, × por. 600 tokens en 60 s = 10/s; 20 pasos en 10 s × 4 lugares = 8; con una sola lectura, None")
    reinicio = serie[:30] + [{"t": float(t), "tokens": float((t - 30) * 10), "pasos": 0.0} for t in range(30, 61)]
    try:
        cv.tasa(reinicio, 0, 60, "tokens")
        exige(False, "tasa(): el contador bajó de 290 a 0 a la mitad y no dijiste nada. Así sale una velocidad falsa: ValueError que diga «se reinició»")
    except ValueError as e:
        exige("reinici" in str(e), f"tasa(): el ValueError debe decir que el contador «se reinició» (dijo: {e})")
    v = sin_hacer(cv.ventanas, [{**f, "temperature.gpu": 50.0 + f["t"] / 6, "clocks.sm": 1500.0, "power.draw": 70.0, "clocks_event_reasons.active": 4} for f in serie], 0, 60, 30)
    exige(len(v) == 2 and v[0]["min"] == 0.25 and v[0]["tokens_s"] == 10.0 and v[1]["frenos"] == ["sw_power_cap"] and v[0]["temp"] is not None,
          lambda: f"ventanas(…, 0, 60, 30): {v}. Dos ventanas de 30 s; «min» es el centro (0.25 y 0.75); tokens_s 10; frenos con nombre")
    c = caso()
    try:
        cv.resumen(leer_texto(MUESTRAS / "rotos" / "reinicio.txt"), None, c)
        exige(False, "resumen() de mundo/muestras/rotos/reinicio.txt (el motor se cayó al minuto 3) no se quejó: la curva saldría con una caída falsa")
    except ValueError as e:
        exige("reinici" in str(e), f"resumen(reinicio): {e}")
    ap = sin_hacer(cv.resumen, leer_texto(MUESTRAS / "rotos" / "apagon.txt"), None, c)
    exige(ap["cortada"] and ap["minutos"] < 5, lambda: f"resumen(apagon): cortada={ap['cortada']}, minutos={ap['minutos']}. Sin «fin-carga», la corrida se cortó (se fue la luz)")
    b = cv.resumen(leer_texto(MUESTRAS / "laptop" / "base" / "registro.txt"), leer_json(MUESTRAS / "laptop" / "base" / "carga.json"), c)
    p = b["puntos"]
    exige(p["s10"] and p["min1"] and p["ultimo"] and b["ultimo_min"] == 20 and b["retencion_pct"] == round(p["ultimo"] / p["min1"] * 100, 1)
          and b["temp"]["p95_ultimos5"] and "sw_thermal_slowdown" in b["frenos"] and b["errores"] == 0 and len(b["curva"]) == 40,
          lambda: f"resumen(muestra base): puntos {p}, último minuto {b['ultimo_min']}, retención {b['retencion_pct']}, temp {b['temp']}, frenos {b['frenos']}, "
                  f"{len(b['curva'])} ventanas (20 min ÷ 30 s = 40)")
    return f"filas, frenos (0x24 = potencia + calor), tasa con reinicio, ventanas · la muestra base: {p['s10']} → {p['min1']} → {p['ultimo']} tokens/s, retiene {b['retencion_pct']} %"


def check_grafica() -> str:
    gr = modulo("grafica")
    exige(sin_hacer(gr.escala, 5, 0, 10, 0, 100) == 50 and gr.escala(0, 0, 10, 300, 40) == 300 and gr.escala(3, 3, 3, 0, 10) == 5,
          "escala(): 5 en [0, 10] → 50 en [0, 100]; al revés (300 → 40) el 0 va a 300; con d0 == d1, el centro")
    r = sin_hacer(gr.ruta, [0, 1, None, 3], [0, 10, 5, 10], (0, 0, 100, 100), (0, 3), (0, 10))
    exige(r == "M 0.0,100.0 L 33.3,0.0 M 100.0,0.0", lambda: f"ruta(): «{r}». Lo alto va arriba (y = 0 del SVG), un None corta la línea, 1 decimal")
    d = sin_hacer(gr.dispersion, [{"corrida": "a", "curva": [{"temp": 60, "tokens_s": 100}, {"temp": None, "tokens_s": 90}]}])
    exige(d == [(60, 100, "a")], f"dispersion(): {d}. Un (temp, tokens_s, corrida) por ventana con los dos datos")
    exige(sin_hacer(gr.dominio, [None, 10, 20]) == (9.5, 20.5) and gr.dominio([]) == (0.0, 1.0) and gr.dominio([5, 5]) == (4, 6),
          f"dominio([10, 20]) = {gr.dominio([None, 10, 20])}: el rango con 5 % de margen (9.5, 20.5); vacío (0, 1); iguales ±1")
    cur = {"muestra": True, "corridas": [{"corrida": "a", "config": "llama-8", "a_la_vez": 8, "sensores": True,
                                          "curva": [{"min": m / 2, "tokens_s": 180 - m, "temp": 50 + m} for m in range(10)]}]}
    s = gr.svg(cur)
    try:
        raiz = ET.fromstring(s)
    except ET.ParseError as e:
        raise Falla(f"el SVG no es XML válido: {e}")
    caminos = [x for x in raiz.iter() if x.tag.endswith("path")]
    exige(len(caminos) == 2 and all(x.get("d", "").startswith("M ") for x in caminos), "svg(): una línea de tokens/s y una de temperatura por corrida con sensores")
    return "escala (y al revés), ruta con huecos, dispersión, dominio · un SVG válido con sus dos líneas"


def check_estable() -> str:
    es = modulo("estable")
    p = sin_hacer(es.leer_pl, leer_texto(MUESTRAS / "pl" / "laptop.txt"))
    exige(p["admin"] and p["antes_w"] == 80 and p["pedido_w"] == 75 and p["despues_w"] == 80 and not p["cambio"] and not p["se_pudo"]
          and "not supported" in p["windows"] and p["termico"]["slowdown"] == 93 and p["termico"]["target"] is None,
          lambda: f"leer_pl(muestra laptop): {p}. Se pidió 75 y quedó en 80: no cambió, aunque diga «All done.». Las temperaturas, de la sección temperatura")
    sin = es.leer_pl(leer_texto(MUESTRAS / "pl" / "sin-admin.txt"))
    exige(not sin["admin"] and "Insufficient Permissions" in sin["windows"], f"leer_pl(sin-admin): {sin}")
    si = es.leer_pl(leer_texto(MUESTRAS / "pl" / "laptop.txt").replace("NVIDIA GeForce RTX 2060, 80.00 W, 80.00 W, 80.00 W, 1.00 W, 80.00 W\n### energia",
                                                                          "NVIDIA GeForce RTX 2060, 75.00 W, 75.00 W, 80.00 W, 1.00 W, 80.00 W\n### energia"))
    exige(si["cambio"] and si["se_pudo"] and si["despues_w"] == 75, f"leer_pl(): si después dice 75 W, sí cambió: {si}")
    c, crit = caso(), {"RETENCION_MIN_PCT": 85, "TEMP_MAX_C": 85, "ERRORES_MAX": 0, "EMPATE_PCT": 5}

    def r(n, ret, sost, t95, err=0, minutos=20.0, cortada=False, h="h"):
        return {"corrida": n, "config": "llama-8", "a_la_vez": 8, "cortada": cortada, "minutos": minutos, "retencion_pct": ret, "sostenido": sost,
                "temp": {"p95_ultimos5": t95}, "errores": err, "criterio_sha256": h}
    exige(sin_hacer(es.cumple, r("a", 90, 150, 80), crit, c) == [] and len(es.cumple(r("a", 84.9, 150, 80), crit, c)) == 1
          and len(es.cumple(r("a", 90, 150, 86, err=2), crit, c)) == 2 and es.cumple(r("a", 90, 150, 80, minutos=4.0, cortada=True), crit, c)
          and es.cumple(r("a", 90, 150, None), crit, c),
          "cumple(): 90 %, 80 °C, 0 errores, 20 min → []; 84.9 % → una razón; 86 °C y 2 errores → dos; cortada o sin temperatura → no cumple")
    casos = [([r("base", 80, 130, 87), r("ventilada", 92, 167, 83), r("ajustada", 97, 133, 75)], "ventilada", "la que sostiene más"),
             ([r("ventilada", 92, 160, 84), r("ajustada", 97, 155, 75)], "ajustada", "a menos de 5 %: la más fría"),
             ([r("ventilada", 92, 167, 83, h="otra"), r("ajustada", 97, 133, 75)], "ajustada", "la medida con otro criterio no cuenta"),
             ([r("base", 80, 130, 87), r("ventilada", 84, 150, 84)], None, "ninguna")]
    for filas, gana, que in casos:
        d = sin_hacer(es.elegir, filas, crit, "h")
        exige(d["corrida"] == gana, lambda d=d, gana=gana, que=que: f"elegir() ({que}): ganó {d['corrida']}, y con el criterio gana {gana}. {d['por_que']}")
    exige(es.elegir(casos[3][0], crit, "h")["cerca"] == "ventilada", "elegir() sin ninguna: «cerca» es la que más retuvo (ventilada, 84 %)")
    return "leer_pl (no cambió aunque diga «All done.»; sin admin) · cumple · elegir en 4 casos (sostiene más, empate → más fría, otra huella, ninguna)"


def check_criterio() -> str:
    c = caso()
    md = CRITERIO_MD.read_text()
    exige(f"{c['RETENCION_MIN_PCT']} %" in md and f"{c['TEMP_MAX_C']} °C" in md and f"{c['EMPATE_PCT']} %" in md,
          lambda: f"caso.env dice RETENCION_MIN_PCT={c['RETENCION_MIN_PCT']}, TEMP_MAX_C={c['TEMP_MAX_C']} y EMPATE_PCT={c['EMPATE_PCT']}, y CRITERIO.md dice "
                  "otras cifras: el criterio cambió después de escribirse. Después de 20 minutos viendo bajar la curva, bajar la raya es lo más tentador "
                  "y lo que más engaña: regrésalo a lo que dice CRITERIO.md, o cambia los dos ANTES de medir y vuelve a medir todo")
    h = huella_criterio(c)
    for x in c["CORRIDAS"]:
        d = leer_json(carpeta(x) / "carga.json") or {}
        exige(d.get("criterio_sha256") == h, lambda x=x, d=d: f"entrada/{x}/carga.json se midió con el criterio {d.get('criterio')}, y hoy caso.env dice "
                                                               f"{criterio(c)}: el criterio cambió DESPUÉS de medir. Esa corrida no cuenta")
    return f"CRITERIO.md y caso.env dicen lo mismo (retiene ≥ {c['RETENCION_MIN_PCT']} %, p95 ≤ {c['TEMP_MAX_C']} °C, 0 errores) · las 3 corridas se midieron con él"


def check_mac() -> str:
    base = CORRIDAS / "mac-ensayo"
    exige((base / "registro.txt").exists(), "falta corridas/mac-ensayo/registro.txt: bash mac/ensayo.sh (≈ 2 min; antes brew install llama.cpp y el GGUF en modelos/)")
    t = leer_texto(base / "registro.txt")
    exige(t.startswith(CAB_REGISTRO) and "sensores=no" in t, "corridas/mac-ensayo/registro.txt no es del ensayo (registrador sin sensores)")
    d = leer_json(base / "carga.json") or {}
    exige(d.get("peticiones") and d.get("errores") == 0, f"el ensayo de tu Mac tuvo {d.get('errores')} errores en {d.get('peticiones')} preguntas: lee corridas/mac-ensayo/llama-server.log")
    cv = modulo("curva")
    r = cv.resumen(t, d, caso())
    exige(r["puntos"]["min1"] and r["puntos"]["s10"], f"el contador del ensayo no subió (minuto 1: {r['puntos']['min1']}; 10 s: {r['puntos']['s10']}): ¿llama-server con --metrics?")
    return f"tu Mac, sin sensores: {d['peticiones']} preguntas sin errores · a los 10 s {r['puntos']['s10']} tokens/s (pasos × 4), el minuto 1 {r['puntos']['min1']} (el contador)"


def check_listo() -> str:
    cv, es = modulo("curva"), modulo("estable")
    cur, est = leer_json(CURVA), leer_json(ESTABLE)
    exige(cur, "falta curva.json: python3 pipeline/curva.py")
    c = caso()
    hoy = [cv.leer_corrida(carpeta(x), c) for x in c["CORRIDAS"]]
    exige([(r["corrida"], r["retencion_pct"], r["sostenido"]) for r in hoy] == [(r["corrida"], r["retencion_pct"], r["sostenido"]) for r in cur["corridas"]],
          "curva.json no es de lo que hay hoy en entrada/ (¿trajiste otra corrida?): python3 pipeline/curva.py")
    exige(GRAFICA.exists() and GRAFICA.stat().st_mtime >= CURVA.stat().st_mtime - 1, "falta curva.svg, o es más vieja que curva.json: python3 pipeline/grafica.py")
    exige(est, "falta estable.json: python3 pipeline/estable.py")
    d = est["decision"]
    exige(d == es.elegir(cur["corridas"], criterio(c), huella_criterio(c)), "la decisión de estable.json no es la que da elegir() hoy: python3 pipeline/estable.py")
    de = "con MUESTRAS de la laptop" if est["muestra"] else "tu laptop"
    if not d["corrida"]:
        return f"{de}: NINGUNA configuración es estable con el criterio; la que más se acercó, {d['cerca']}"
    return f"{de}: la configuración estable es «{d['corrida']}» ({d['config']}, {d['a_la_vez']} a la vez, {d['sostenido']} tokens/s sostenidos)"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "curva": check_curva, "grafica": check_grafica,
          "estable": check_estable, "criterio": check_criterio, "mac": check_mac, "listo": check_listo}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<10} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
