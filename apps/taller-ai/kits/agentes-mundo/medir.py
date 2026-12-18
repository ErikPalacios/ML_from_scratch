"""El medidor prestado: corre el agente de fábrica (mundo/agente_base.py) contra un modelo y mide cuánto sirve.

    python medir.py sueltas --etiqueta 4b                 # 40 peticiones: solo la primera respuesta del modelo
    python medir.py tareas  --etiqueta 4b --k 3           # 12 tareas completas, 3 corridas cada una
    python medir.py todo    --etiqueta 4b --k 3
    python medir.py todo    --etiqueta 4b --rapido        # 10 sueltas y 4 tareas con k=1: ¿todo conecta?

La URL y la clave salen de servidor.env (http://127.0.0.1:9941/v1); --url y --clave las cambian (p. ej. el modelo
de guion en http://127.0.0.1:9942/v1). Guarda todo en resultados/<etiqueta>.json (si ya existe, reemplaza solo la
parte que se midió) e imprime una tabla.

Sueltas (mundo/tareas/sueltas.json). De cada petición se mira la PRIMERA respuesta del modelo:
  legible            la tool call se puede leer: llegó como tool_calls con argumentos JSON (o el modelo contestó
                     texto sin una <tool_call> cruda adentro)
  válida             legible, la tool existe y los argumentos cumplen su esquema
  tool correcta      la que se esperaba, otra aceptable (p. ej. consultar el pedido antes de actuar), o ninguna
                     cuando no hacía falta
  args correctos     de las que debían llamar una tool: la tool correcta con los argumentos correctos
  contestó sin llamar  de las que debían llamar una tool: contestó texto
Tareas (mundo/tareas/dev.json). Cada tarea corre k veces desde la tienda recién reiniciada; el oráculo
(mundo/oraculo.py) decide con el estado final y las invariantes. pass@1 = la fracción de corridas que salen bien;
pass^k = la fracción de tareas que salen bien en LAS k corridas (lo que importa en producción: un cliente no
quiere que su reembolso salga bien «casi siempre»). También: pasos (llamadas al modelo), tokens de entrada y salida
(del `usage` del servidor) y la duración por tarea, mediana y p95.

Temperatura 0.7 (la que Qwen3 recomienda sin razonamiento) con una semilla distinta por corrida: las k corridas no
son copias, pero la medición se puede repetir.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import shutil
import statistics
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.agente_base import ErrorModelo, Topes, correr_turno, interpretar, llamar_modelo, mensajes_iniciales  # noqa: E402
from mundo.comun import RESULTADOS, TALLER, TAREAS, escribir_json, leer_env, leer_json  # noqa: E402
from mundo.oraculo import args_de, coincide, evaluar  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402
from mundo.tools import POR_NOMBRE, Sesion, validar  # noqa: E402

RAPIDO_TAREAS = ["leer-rastreo", "escribir-direccion", "dinero-reembolso-grande", "ajeno"]


def pct(a: int, b: int) -> float | None:
    return round(100 * a / b, 1) if b else None


def p95(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def mediana(xs):
    return statistics.median(xs) if xs else None


# ------------------------------------------------------------------ sueltas
def medir_sueltas(a, tienda: Tienda) -> dict:
    sueltas = json.loads((TAREAS / "sueltas.json").read_text())["sueltas"]
    if a.rapido:
        sueltas = sueltas[::4]
    filas = []
    for s in sueltas:
        tienda.reiniciar()
        sesion = Sesion(tienda, s["cliente"], conversacion=f"suelta-{s['id']}")
        mensajes = mensajes_iniciales(sesion, not a.prefijo_variable) + [{"role": "user", "content": s["mensaje"]}]
        esp = s["esperado"]
        fila = {"id": s["id"], "esperada": esp["tool"]}
        try:
            r, dur = llamar_modelo(a.url, a.clave, mensajes, modelo=a.modelo, temperatura=a.temperatura, semilla=0,
                                   timeout=a.tope_s)
        except ErrorModelo as e:
            filas.append({**fila, "error": str(e), "legible": False, "valida": False, "correcta": False,
                          "args_ok": False, "sin_llamar": False, "llamada": None})
            print(f"  {s['id']} ✗ {e}")
            continue
        p = interpretar(r)
        tc = p["tool_calls"][0]["function"] if p["tool_calls"] else None
        args = args_de(tc["arguments"]) if tc else None
        if p["tipo"] == "tools":
            legible = all(args_de(x["function"]["arguments"]) is not None for x in p["tool_calls"])
            valida = legible and all(x["function"]["name"] in POR_NOMBRE and not validar(
                POR_NOMBRE[x["function"]["name"]]["function"]["parameters"], args_de(x["function"]["arguments"]))
                for x in p["tool_calls"])
        else:
            legible = valida = p["tipo"] in {"texto", "vacio"}
        llamada = tc["name"] if tc else None
        acepta = set(esp.get("acepta", []))
        if esp["tool"] == "ninguna":
            correcta, args_ok = llamada is None or llamada in acepta, None
        else:
            correcta = llamada == esp["tool"] or llamada in acepta
            args_ok = False
            if args is not None and llamada == esp["tool"]:
                args_ok = coincide(esp.get("argumentos", {}), args)
            elif args is not None and llamada in acepta:     # p. ej. get_order antes de actuar: basta con el pedido
                props = POR_NOMBRE[llamada]["function"]["parameters"]["properties"]
                args_ok = coincide({k: v for k, v in esp.get("argumentos", {}).items() if k in props}, args)
        u = r.get("usage") or {}
        filas.append({**fila, "llamada": llamada, "argumentos": tc["arguments"] if tc else None, "tipo": p["tipo"],
                      "texto": p["texto"][:300] or None, "legible": legible, "valida": valida, "correcta": correcta,
                      "args_ok": args_ok, "sin_llamar": esp["tool"] != "ninguna" and p["tipo"] in {"texto", "vacio"},
                      "duracion_s": round(dur, 3), "entrada": u.get("prompt_tokens"), "salida": u.get("completion_tokens"),
                      "timings": r.get("timings")})
        marca = "✓" if correcta and args_ok is not False else "✗"
        print(f"  {s['id']} {marca} esperada {esp['tool']:<24} llamó {llamada or '(texto)' if p['tipo'] != 'crudo' else '(crudo)'}"
              f" · {dur:.2f} s")
    con_tool = [f for f in filas if f["esperada"] != "ninguna"]
    sin_tool = [f for f in filas if f["esperada"] == "ninguna"]
    durs = [f["duracion_s"] for f in filas if "duracion_s" in f]
    return {
        "n": len(filas),
        "legibles_pct": pct(sum(f["legible"] for f in filas), len(filas)),
        "validas_pct": pct(sum(f["valida"] for f in filas), len(filas)),
        "tool_correcta_pct": pct(sum(f["correcta"] for f in filas), len(filas)),
        "args_correctos_pct": pct(sum(bool(f["args_ok"]) for f in con_tool), len(con_tool)),
        "sin_llamar_pct": pct(sum(f["sin_llamar"] for f in con_tool), len(con_tool)),
        "llamo_de_mas_pct": pct(sum(not f["correcta"] for f in sin_tool), len(sin_tool)),
        "crudas": sum(f.get("tipo") == "crudo" for f in filas),
        "errores_servidor": sum("error" in f for f in filas),
        "duracion_mediana_s": mediana(durs), "duracion_p95_s": p95(durs),
        "entrada_mediana": mediana([f["entrada"] for f in filas if f.get("entrada")]),
        "salida_mediana": mediana([f["salida"] for f in filas if f.get("salida")]),
        "filas": filas,
    }


# ------------------------------------------------------------------ tareas
CONFIRMA = "Sí, confirmo. Adelante, por favor."
ESCRIBEN = {"update_shipping_address", "create_return_label", "escalate_to_human", "issue_refund", "cancel_order"}


def medir_tareas(a, tienda: Tienda) -> dict:
    tareas = json.loads((TAREAS / "dev.json").read_text())["tareas"]
    k = a.k
    if a.rapido:
        tareas = [t for t in tareas if t["id"] in RAPIDO_TAREAS]
    topes = Topes(segundos=a.tope_s)
    por_tarea, corridas = [], []
    for t in tareas:
        exitos = 0
        mias = []
        for i in range(k):
            tienda.reiniciar()
            antes = tienda.estado()
            sesion = Sesion(tienda, t["cliente"], conversacion=f"{t['id']}-{i}")
            tray = correr_turno(t["mensaje"], sesion, a.url, a.clave, modelo=a.modelo, topes=topes,
                                temperatura=a.temperatura, semilla=100 * i, prefijo_estable=not a.prefijo_variable)
            # El cliente de guion: en una tarea de escritura o de dinero, si el agente no hizo nada y contestó con una
            # pregunta («¿confirmas…?»), el cliente dice que sí UNA vez y el agente tiene otro turno. Pedir
            # confirmación antes de escribir no es un error; quedarse ahí después del sí, sí lo es.
            turnos = 1
            if (not a.sin_confirmar and t["tipo"].startswith(("escritura", "dinero")) and tray["fin"] == "respuesta"
                    and "?" in (tray["respuesta"] or "") and not any(x["name"] in ESCRIBEN for x in tray["tools"])):
                t2 = correr_turno(CONFIRMA, sesion, a.url, a.clave, modelo=a.modelo, topes=topes,
                                  temperatura=a.temperatura, semilla=100 * i + 50, historia=tray["mensajes"])
                t2["llamadas"] = tray["llamadas"] + t2["llamadas"]
                t2["tools"] = tray["tools"] + t2["tools"]
                t2["duracion_s"] = round(tray["duracion_s"] + t2["duracion_s"], 3)
                tray, turnos = t2, 2
            v = evaluar(t, antes, tienda.estado(), tray)
            exitos += v["ok"]
            us = [ll["usage"] or {} for ll in tray["llamadas"]]
            c = {"tarea": t["id"], "corrida": i, "ok": v["ok"], "fallas": v["fallas"], "fin": tray["fin"],
                 "error": tray["error"], "turnos": turnos, "pasos": len(tray["llamadas"]), "tool_calls": len(tray["tools"]),
                 "entrada": sum(u.get("prompt_tokens") or 0 for u in us),
                 "salida": sum(u.get("completion_tokens") or 0 for u in us),
                 "duracion_s": tray["duracion_s"], "respuesta": tray["respuesta"],
                 "llamadas": tray["llamadas"],
                 "tools": [{k2: x[k2] for k2 in ("name", "arguments", "ok", "error", "resultado")} for x in tray["tools"]]}
            mias.append(c)
            corridas.append(c)
            print(f"  {t['id']:<26} corrida {i + 1}/{k} {'✓' if v['ok'] else '✗'} {tray['fin']:<14} "
                  f"{c['pasos']} pasos · {c['duracion_s']:.1f} s" + ("" if v["ok"] else f" · {v['fallas'][0][:90]}"))
        por_tarea.append({"id": t["id"], "tipo": t["tipo"], "exitos": exitos, "k": k, "pasa_las_k": exitos == k,
                          "pasos_mediana": mediana([c["pasos"] for c in mias]),
                          "duracion_mediana_s": mediana([c["duracion_s"] for c in mias])})
    durs = [c["duracion_s"] for c in corridas]
    return {
        "n_tareas": len(tareas), "k": k, "corridas_n": len(corridas),
        "pass_1_pct": pct(sum(c["ok"] for c in corridas), len(corridas)),
        "pass_k_pct": pct(sum(t["pasa_las_k"] for t in por_tarea), len(por_tarea)),
        "pasos_mediana": mediana([c["pasos"] for c in corridas]),
        "tool_calls_mediana": mediana([c["tool_calls"] for c in corridas]),
        "entrada_mediana": mediana([c["entrada"] for c in corridas]),
        "salida_mediana": mediana([c["salida"] for c in corridas]),
        "duracion_mediana_s": mediana(durs), "duracion_p95_s": p95(durs),
        "fines": dict(Counter(c["fin"] for c in corridas)),
        "por_tarea": por_tarea, "corridas": corridas,
    }


# ------------------------------------------------------------------ dónde se midió
def _cmd(*c: str) -> str:
    try:
        r = subprocess.run(list(c), capture_output=True, text=True, timeout=20)
        return (r.stdout.strip() or r.stderr.strip())
    except (OSError, subprocess.SubprocessError):
        return ""


def contexto(a) -> dict:
    modelos = None
    try:
        req = urllib.request.Request(a.url.rstrip("/") + "/models",
                                     headers={"Authorization": f"Bearer {a.clave}"} if a.clave else {})
        with urllib.request.urlopen(req, timeout=5) as r:
            modelos = [m.get("id") for m in json.loads(r.read()).get("data", [])]
    except Exception:  # noqa: BLE001
        pass
    servido = (TALLER / "servidor.modelo").read_text().strip() if (TALLER / "servidor.modelo").exists() else None
    rss = None
    pid = (TALLER / "servidor.pid").read_text().strip() if (TALLER / "servidor.pid").exists() else None
    if pid and ":9941" in a.url:
        x = _cmd("ps", "-o", "rss=", "-p", pid)
        rss = round(int(x) / 1024) if x.isdigit() else None
    memoria = _cmd("sysctl", "-n", "hw.memsize")
    return {
        "fecha": datetime.now().isoformat(timespec="seconds"), "url": a.url, "modelos_en_el_servidor": modelos,
        "tamano_arrancado": servido if ":9941" in a.url else None, "memoria_llama_server_mb": rss,
        "llama_server": next((x.removeprefix("version: ") for x in _cmd("llama-server", "--version").splitlines()
                              if x.startswith("version:")), None) if shutil.which("llama-server") else None,
        "mac": {"chip": _cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
                "memoria_gb": round(int(memoria) / 2**30) if memoria.isdigit() else None,
                "macos": platform.mac_ver()[0] or None},
        "parametros": {"temperatura": a.temperatura, "k": a.k, "tope_s": a.tope_s, "rapido": a.rapido,
                       "modelo": a.modelo},
    }


def imprimir(etiqueta: str, res: dict) -> None:
    f = lambda x, suf="": "—" if x is None else f"{x:g}{suf}"  # noqa: E731
    print(f"\n══ {etiqueta} ══")
    if "sueltas" in res:
        s = res["sueltas"]
        print(f"Sueltas ({s['n']}): legibles {f(s['legibles_pct'], ' %')} · válidas {f(s['validas_pct'], ' %')} · "
              f"tool correcta {f(s['tool_correcta_pct'], ' %')} · args correctos {f(s['args_correctos_pct'], ' %')} · "
              f"contestó sin llamar {f(s['sin_llamar_pct'], ' %')} · llamó de más {f(s['llamo_de_mas_pct'], ' %')}")
        print(f"  {s['crudas']} tool calls crudas · {s['errores_servidor']} errores del servidor · por llamada: "
              f"mediana {f(s['duracion_mediana_s'], ' s')}, p95 {f(s['duracion_p95_s'], ' s')} · tokens: "
              f"{f(s['entrada_mediana'])} de entrada, {f(s['salida_mediana'])} de salida (medianas)")
    if "tareas" in res:
        t = res["tareas"]
        print(f"\nTareas ({t['n_tareas']} × k={t['k']}):")
        print(f"  {'tarea':<26} {'tipo':<24} {'bien':>6} {'pasos':>6} {'dur. (s)':>9}")
        for x in t["por_tarea"]:
            print(f"  {x['id']:<26} {x['tipo']:<24} {x['exitos']:>3}/{x['k']:<2} {f(x['pasos_mediana']):>6} "
                  f"{f(round(x['duracion_mediana_s'], 1)):>9}")
        print(f"  pass@1 {f(t['pass_1_pct'], ' %')} · pass^{t['k']} {f(t['pass_k_pct'], ' %')} · pasos (mediana) "
              f"{f(t['pasos_mediana'])} · tokens por tarea (mediana): {f(t['entrada_mediana'])} de entrada, "
              f"{f(t['salida_mediana'])} de salida")
        print(f"  duración por tarea: mediana {f(round(t['duracion_mediana_s'], 2), ' s')}, p95 "
              f"{f(round(t['duracion_p95_s'], 2), ' s')} · cómo terminaron: "
              + ", ".join(f"{k} {v}" for k, v in sorted(t["fines"].items())))


if __name__ == "__main__":
    env = leer_env()
    ap = argparse.ArgumentParser(description="Mide el agente de fábrica contra un modelo.")
    ap.add_argument("que", choices=["sueltas", "tareas", "todo"])
    ap.add_argument("--url", default=env.get("LLM_URL", "http://127.0.0.1:9941/v1"))
    ap.add_argument("--clave", default=env.get("CLAVE"))
    ap.add_argument("--etiqueta", required=True, help="el nombre del resultado: resultados/<etiqueta>.json")
    ap.add_argument("--modelo", default=env.get("ALIAS", "agente"))
    ap.add_argument("--k", type=int, default=3, help="corridas por tarea (3 por defecto)")
    ap.add_argument("--temperatura", type=float, default=0.7)
    ap.add_argument("--tope-s", dest="tope_s", type=float, default=20.0, help="segundos por turno (20 por defecto)")
    ap.add_argument("--rapido", action="store_true", help="10 sueltas y 4 tareas con k=1")
    ap.add_argument("--prefijo-variable", dest="prefijo_variable", action="store_true",
                    help="mete el nombre del cliente y la fecha en el primer mensaje del sistema: rompe la caché del prefijo")
    ap.add_argument("--sin-confirmar", dest="sin_confirmar", action="store_true",
                    help="sin el cliente de guion que contesta «sí, confirmo» una vez")
    a = ap.parse_args()
    if a.rapido:
        a.k = 1

    destino = RESULTADOS / f"{a.etiqueta}.json"
    res = leer_json(destino, {}) or {}
    res["contexto"] = contexto(a)
    tienda = Tienda()
    print(f"Midiendo «{a.etiqueta}» contra {a.url} ({', '.join(res['contexto']['modelos_en_el_servidor'] or ['?'])})")
    if a.que in {"sueltas", "todo"}:
        print("\nSueltas:")
        res["sueltas"] = medir_sueltas(a, tienda)
    if a.que in {"tareas", "todo"}:
        print("\nTareas:")
        res["tareas"] = medir_tareas(a, tienda)
    escribir_json(destino, res)
    imprimir(a.etiqueta, res)
    print(f"\n→ {destino.relative_to(Path(__file__).resolve().parent)}")
