"""La medición de la estación: 40 peticiones fijas contra el modelo que esté corriendo, con TU código.

    python3 medir.py --modo api                        # con el campo tools: tu bucle.llamar + leer + validar
    python3 medir.py --modo a-mano                     # sin él: tu a_mano.prompt_tools + extraer, sin gramática
    python3 medir.py --modo api --tool-choice required # lo mismo, obligando a llamar una tool
    python3 medir.py --rapido --modo api               # 8 peticiones (una de cada 5): ¿todo conecta?
    python3 medir.py --tabla                           # la tabla de lo que hay en resultados/, con intervalos
    python3 medir.py --tabla --referencia              # y la medida en la Mac del dojo (mundo/referencia/)

Mide el modelo que sirve llama-server en ese momento (python3 mundo/servidor.py arrancar 1.7b, etc.) y guarda
resultados/<tamaño>-<modo>[-<tool_choice>].json, con la fecha, el modelo, su cuantización, la versión de
llama-server y la Mac. De cada petición (mundo/peticiones.json) mira solo la PRIMERA respuesta del modelo:

  legible            lo que escribió se puede leer: cada tool call con nombre y argumentos JSON, o texto sin una
                     etiqueta <tool_call> rota (en la API, sin «crudo» ni «cortada»)
  tool correcta      llamó la tool esperada, o ninguna cuando no hacía falta (de las 40)
  args correctos     llamó la tool esperada con los argumentos esperados (de las 30 que deben llamar)
  contestó sin llamar  debía llamar y contestó texto: de memoria o preguntando lo que ya le dijeron (de las 30)
  llamó de más       no hacía falta ninguna tool y llamó una (de las 10)

Temperatura 0.7 (la que recomienda Qwen3 sin razonamiento) y semilla 0, como la medición del mundo común: se puede
repetir. Con 40 peticiones, cada porcentaje lleva su intervalo de Wilson al 95 %: el rango donde probablemente
está la tasa de verdad. Dos filas cuyos intervalos se enciman mucho no son distintas con esta muestra.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import PETICIONES, REFERENCIA, RESULTADOS, TALLER, catalogo, escribir_json, version_llama  # noqa: E402
from mundo.oraculo import coincide  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402
from mundo.tools import Sesion  # noqa: E402

ORDEN = ["4b", "1.7b", "0.6b"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """El intervalo de Wilson al 95 % de una proporción k/n, en porcentaje."""
    if not n:
        return None
    p = k / n
    c = z * z / n
    centro = (p + c / 2) / (1 + c)
    mitad = z * math.sqrt(p * (1 - p) / n + c / (4 * n)) / (1 + c)
    return round(100 * max(0.0, centro - mitad), 1), round(100 * min(1.0, centro + mitad), 1)


def tasa(k: int, n: int) -> dict:
    return {"k": k, "n": n, "pct": round(100 * k / n, 1) if n else None, "ic95": wilson(k, n)}


def tamano_arrancado() -> str:
    p = TALLER / "servidor.modelo"
    return p.read_text().strip() if p.exists() else "?"


def contexto(cfg, modo: str) -> dict:
    t = tamano_arrancado()
    m = catalogo().get(t, {})
    cmd = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()  # noqa: E731
    mem = cmd("sysctl", "-n", "hw.memsize")
    return {"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "tamano": t, "modo": modo,
            "modelo": {"repo": m.get("repo"), "revision": m.get("revision"), "cuantizado": m.get("cuantizado")},
            "llama_server": version_llama()[1] or None,
            "mac": {"chip": cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
                    "memoria_gb": round(int(mem) / 2**30) if mem.isdigit() else None, "macos": platform.mac_ver()[0] or None},
            "parametros": {"temperatura": cfg.temperatura, "semilla": cfg.semilla, "max_tokens": cfg.max_tokens,
                           "tool_choice": cfg.tool_choice if modo == "api" else None},
            "peticiones_sha256": hashlib.sha256(PETICIONES.read_bytes()).hexdigest()[:16]}


def una(pet: dict, modo: str, cfg, bucle, a_mano) -> dict:
    sesion = Sesion(Tienda(), pet["cliente"], conversacion=f"medir-{pet['id']}")
    mensajes = bucle.mensajes_iniciales(sesion)
    if modo == "a-mano":
        mensajes[0] = {"role": "system", "content": bucle.SISTEMA + "\n\n" + a_mano.prompt_tools(bucle.TOOLS)}
    mensajes.append({"role": "user", "content": pet["mensaje"]})
    esp = pet["esperado"]
    fila = {"id": pet["id"], "esperada": esp["tool"]}
    try:
        r = bucle.llamar(mensajes, cfg, tools=bucle.TOOLS if modo == "api" else None)
    except bucle.ErrorModelo as e:
        return {**fila, "error": str(e), "legible": False, "correcta": False, "args_ok": False, "sin_llamar": False, "llamo": None}
    p = bucle.leer(r)
    if modo == "api":
        llamadas = p["llamadas"]
        leidas = [bucle.validar(x) for x in llamadas]
        legible = p["tipo"] in {"tools", "texto", "vacia"} and all(err is None or err["error"] != "argumentos_no_json" for _, err in leidas)
        primera = (llamadas[0]["name"], leidas[0][0]) if llamadas else (None, None)
        errores_validar = [err["error"] for _, err in leidas if err]
    else:
        llamadas, errores = a_mano.extraer(p["texto"])
        legible = not errores and p["tipo"] != "cortada"
        primera = (llamadas[0]["name"], llamadas[0]["arguments"]) if llamadas else (None, None)
        errores_validar = [err["error"] for _, err in (bucle.validar({"name": x["name"], "arguments": json.dumps(x["arguments"])}) for x in llamadas) if err]
        if errores:
            errores_validar += ["no_se_leyo"] * len(errores)
    nombre, args = primera
    if esp["tool"] == "ninguna":
        correcta, args_ok = nombre is None and not errores_validar, None
    else:
        correcta = nombre == esp["tool"]
        args_ok = bool(correcta and args is not None and coincide(esp.get("argumentos", {}), args))
    u = r.get("usage") or {}
    return {**fila, "llamo": nombre, "argumentos": args, "n_llamadas": len(llamadas), "tipo": p["tipo"],
            "texto": (p["texto"] or "")[:300] or None, "errores": errores_validar or None, "legible": legible,
            "correcta": correcta, "args_ok": args_ok, "sin_llamar": esp["tool"] != "ninguna" and nombre is None,
            "segundos": r["_segundos"], "entrada": u.get("prompt_tokens"), "salida": u.get("completion_tokens")}


def resumir(filas: list[dict]) -> dict:
    con = [f for f in filas if f["esperada"] != "ninguna"]
    sin = [f for f in filas if f["esperada"] == "ninguna"]
    segs = [f["segundos"] for f in filas if f.get("segundos") is not None]
    med = lambda xs: statistics.median(xs) if xs else None  # noqa: E731
    return {"n": len(filas),
            "legibles": tasa(sum(f["legible"] for f in filas), len(filas)),
            "tool_correcta": tasa(sum(f["correcta"] for f in filas), len(filas)),
            "args_correctos": tasa(sum(bool(f["args_ok"]) for f in con), len(con)),
            "sin_llamar": tasa(sum(f["sin_llamar"] for f in con), len(con)),
            "llamo_de_mas": tasa(sum(f.get("llamo") is not None for f in sin), len(sin)),
            "varias_llamadas": sum((f.get("n_llamadas") or 0) > 1 for f in filas),
            "errores_servidor": sum("error" in f for f in filas),
            "segundos_mediana": round(med(segs), 2) if segs else None,
            "entrada_mediana": med([f["entrada"] for f in filas if f.get("entrada")]),
            "salida_mediana": med([f["salida"] for f in filas if f.get("salida")])}


def fmt(t: dict) -> str:
    if not t or t["pct"] is None:
        return "—"
    lo, hi = t["ic95"]
    return f"{t['pct']:g} % [{lo:g}–{hi:g}]"


def tabla(carpeta: Path, titulo: str) -> None:
    datos = {}
    for p in sorted(carpeta.glob("*.json")):
        d = json.loads(p.read_text())
        if "resumen" in d:
            datos[p.stem] = d
    if not datos:
        print(f"(nada en {carpeta.relative_to(RAIZ)}/ todavía)")
        return
    clave = lambda k: (ORDEN.index(k.split("-")[0]) if k.split("-")[0] in ORDEN else 9, k)  # noqa: E731
    c0 = next(iter(datos.values()))["contexto"]
    print(f"{titulo} · llama-server {c0['llama_server']} · {c0['mac']['chip']}, {c0['mac']['memoria_gb']} GB · "
          f"temperatura {c0['parametros']['temperatura']}, semilla {c0['parametros']['semilla']} · intervalos de Wilson al 95 %")
    print(f"{'':<20} {'legibles':<20} {'tool correcta':<20} {'args correctos':<20} {'contestó sin llamar':<20} {'llamó de más':<20} {'s (med.)':>8} {'tokens':>7}")
    for k in sorted(datos, key=clave):
        s = datos[k]["resumen"]
        print(f"{k:<20} {fmt(s['legibles']):<20} {fmt(s['tool_correcta']):<20} {fmt(s['args_correctos']):<20} "
              f"{fmt(s['sin_llamar']):<20} {fmt(s['llamo_de_mas']):<20} {s['segundos_mediana']:>8} {s['entrada_mediana']:>7}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="40 peticiones fijas contra el modelo que esté corriendo, con tu código.")
    ap.add_argument("--modo", choices=["api", "a-mano"])
    ap.add_argument("--tool-choice", dest="tool_choice", default=None, help="auto (lo de agente.env), required o none; solo en --modo api")
    ap.add_argument("--rapido", action="store_true", help="8 peticiones, una de cada 5")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true", help="con --tabla: también la tabla medida en la Mac del dojo")
    a = ap.parse_args()
    if a.tabla:
        tabla(RESULTADOS, "Tu medición")
        if a.referencia:
            print()
            tabla(REFERENCIA, "La Mac del dojo")
        sys.exit(0)
    if not a.modo:
        sys.exit("✗ uso: python3 medir.py --modo api|a-mano  (o --tabla)")
    import a_mano
    import bucle

    cfg = replace(bucle.Config.cargar(), temperatura=0.7, semilla=0)
    if a.tool_choice:
        cfg = replace(cfg, tool_choice=a.tool_choice)
    pets = json.loads(PETICIONES.read_text())["peticiones"]
    if a.rapido:
        pets = pets[::5]
    t = tamano_arrancado()
    etiqueta = f"{t}-{a.modo}" + (f"-{cfg.tool_choice}" if a.modo == "api" and cfg.tool_choice != "auto" else "") + ("-rapido" if a.rapido else "")
    print(f"Midiendo «{etiqueta}»: {len(pets)} peticiones contra {cfg.url} (temperatura {cfg.temperatura}, semilla {cfg.semilla})")
    filas = []
    for pet in pets:
        f = una(pet, a.modo, cfg, bucle, a_mano)
        filas.append(f)
        ok = f["correcta"] and f["args_ok"] is not False
        hizo = f.get("llamo") or ("(error)" if "error" in f else "(texto)")
        print(f"  {f['id']} {'✓' if ok else '✗'} esperaba {f['esperada']:<19} → {hizo:<19}" + (f" {f.get('segundos', 0):.2f} s" if f.get("segundos") else "")
              + (f" · {', '.join(f['errores'])}" if f.get("errores") else "") + (f" · {f['error'][:80]}" if "error" in f else ""))
    res = {"contexto": contexto(cfg, a.modo), "resumen": resumir(filas), "filas": filas}
    destino = RESULTADOS / f"{etiqueta}.json"
    escribir_json(destino, res)
    s = res["resumen"]
    print(f"\n{etiqueta}: legibles {fmt(s['legibles'])} · tool correcta {fmt(s['tool_correcta'])} · args correctos "
          f"{fmt(s['args_correctos'])} · contestó sin llamar {fmt(s['sin_llamar'])} · llamó de más {fmt(s['llamo_de_mas'])}")
    print(f"  {s['errores_servidor']} errores del servidor · {s['varias_llamadas']} con más de una tool call · por llamada: mediana "
          f"{s['segundos_mediana']} s · tokens de entrada (mediana) {s['entrada_mediana']}, de salida {s['salida_mediana']}")
    print(f"→ {destino.relative_to(RAIZ)}")
