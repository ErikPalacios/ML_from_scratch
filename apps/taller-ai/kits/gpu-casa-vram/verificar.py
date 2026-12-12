"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python verificar.py                        # todos
    python verificar.py prediccion comparar    # algunos

Corre en tu Mac, con el venv del kit (Python 3.11 o más nuevo, PyTorch 2.15 para CPU). Prueba tu código con las muestras de
mundo/muestras/ (3 fichas, 3 mediciones y 4 mensajes de OOM) y revisa que modelo.json, prediccion.json y comparacion.json
salgan de lo que tienes ahora en entrada/.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CABECERA, COMPARACION, FICHA, MEDICION_CRUDA, MEDIR_PY, MIB, MODELO, MUESTRAS, PREDICCION, SCRIPTS_SH,  # noqa: E402
                         caso, leer_texto, secciones, sha256_de)

CASO = {"MODELO": "resnet50", "LADO": 224, "CLASES": 13, "BYTES_FP32": 4, "WINDOWS_MIB": 300, "CONTEXTO_MIB": 400, "MARGEN_PCT": 15,
        "LIBRE_MIN_MIB": 512, "TOLERANCIA_PCT": 20}
POR_QUE = {
    "MODELO": "el caso es una ResNet-50", "LADO": "fotos de 224 × 224, como el caso de referencia",
    "CLASES": "las 13 clases gruesas del Grocery Store Dataset (fase 0)",
    "BYTES_FP32": "un número en FP32 ocupa 32 bits = 4 bytes; FP16 (2 bytes) es de la estación 4",
    "WINDOWS_MIB": "el supuesto del kit para lo que ya ocupa Windows; lo tuyo sale de la medición, no de cambiar este número",
    "CONTEXTO_MIB": "el contexto de CUDA no es cero: el driver, el runtime de CUDA, cuBLAS y cuDNN apartan memoria para tu proceso "
                    "antes de tu primer tensor. 400 es el supuesto del kit hasta que la medición diga el tuyo (paso 5)",
    "MARGEN_PCT": "el margen del kit para los tensores de paso del backward y el redondeo del allocator",
    "LIBRE_MIN_MIB": "lo que se deja libre al recomendar un batch", "TOLERANCIA_PCT": "cuánto puede fallar la cuenta antes de decir «está mal»",
}
IMAGEN = "pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime"
# Lo que dice la cuenta de la Mac con PyTorch 2.15.0 (CPU): ResNet-50 con 13 clases a 224 × 224.
PARAMS, BUF_BYTES = 23_534_669, 212_904
ACT, PICO = 85_909_564, 9_633_792
# Lo que da comparar() con cada medición de muestra: contexto, Windows, batch máximo (predicho, recalculado, medido, oom), recomendado.
COMPARA = {
    "laboratorio-rtx2060": (286.0, 312.0, (53, 54, 48, 56), 48),
    "laboratorio-con-video": (286.0, 1186.0, (53, 45, 40, 48), 40),
    "victus15-rtx2050": (274.0, 208.0, (31, 33, 32, 40), 24),
}
# Lo que da oom.leer() con cada mensaje de muestra: pedido, total, libre, pytorch, sin usar, proceso; y la causa.
OOMS = {
    "laboratorio": ((171.5, 6144.0, 45.0, 5304.32, 81.43, None), "no-cabe"),
    "fragmentado": ((256.0, 6144.0, 190.0, 4730.88, 612.0, None), "fragmentacion"),
    "con-proceso": ((171.5, 6144.0, 51.0, 5242.88, 74.1, 5765.12), "no-cabe"),
}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        return importlib.reload(importlib.import_module(nombre))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a):
    try:
        return f(*a)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


def ficha(n: str) -> dict:
    return json.loads((MUESTRAS / "fichas" / f"{n}.json").read_text())


def cerca(a: float, b: float, pct: float = 1.0) -> bool:
    return abs(a - b) <= abs(b) * pct / 100


def modelo_cuenta() -> dict:
    """modelo.json como lo dejaría la cuenta de la Mac (sin correr tu contar.py): para probar lo que va después."""
    return {"parametros": PARAMS, "entrenables": PARAMS, "buffers_bytes": BUF_BYTES, "activaciones_por_imagen": ACT,
            "pico_inferencia_por_imagen": PICO}


def maximo(modo: str, vram: float, c: dict) -> int:
    """El batch máximo, con la fórmula escrita aparte de la tuya."""
    estados = {"sgd": 0, "sgd-momentum": 1, "adamw": 2}[c["OPTIMIZADOR"]]
    est = PARAMS * 4 + BUF_BYTES + (PARAMS * 4 * (1 + estados) if modo == "entrenamiento" else 0)
    por = ACT if modo == "entrenamiento" else PICO
    k = 1 + c["MARGEN_PCT"] / 100
    b = 0
    while c["WINDOWS_MIB"] + c["CONTEXTO_MIB"] + (est + por * (b + 1)) / MIB * k <= vram:
        b += 1
    return b


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: PyTorch 2.15 en la Mac pide 3.11 o más nuevo")
    try:
        import torch
        import torchvision
    except ModuleNotFoundError as e:
        raise Falla(f"{e}: ¿activaste el venv? source .venv/bin/activate (y pip install -r requirements.txt)")
    exige(torch.__version__.startswith("2.15."), f"PyTorch {torch.__version__}: el kit fija 2.15.0 (requirements.txt), la misma versión del contenedor de la laptop")
    cuenta = {d: len(list((MUESTRAS / d).glob(e))) for d, e in (("fichas", "*.json"), ("medicion", "*.txt"), ("oom", "*.txt"))}
    exige(cuenta == {"fichas": 3, "medicion": 3, "oom": 4}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 3, 3 y 4)")
    caso_sano("MODELO", "LADO", "CLASES", "BYTES_FP32", "WINDOWS_MIB", "MARGEN_PCT", "LIBRE_MIN_MIB", "TOLERANCIA_PCT")
    return f"Python {sys.version.split()[0]} · PyTorch {torch.__version__} y torchvision {torchvision.__version__} en CPU · 10 muestras · caso.env del laboratorio"


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)} tiene saltos de línea de Windows (CR LF): bash los lee como parte del comando. sed -i '' 's/\\r$//' {p.relative_to(RAIZ)}")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)} no empieza con «#!/usr/bin/env bash»")
        exige(f'IMAGEN="{IMAGEN}"'.encode() in b, f"{p.relative_to(RAIZ)}: la imagen tiene que ser {IMAGEN} (PyTorch 2.15.0, la del kit de la Mac)")
    src = MEDIR_PY.read_text()
    try:
        arbol = ast.parse(src)
    except SyntaxError as e:
        raise Falla(f"laptop/medir.py no es Python válido: {e}")
    sin_grad = 0
    for n in ast.walk(arbol):
        if isinstance(n, ast.With) and any(ast.unparse(i.context_expr) in ("torch.inference_mode()", "torch.no_grad()") for i in n.items):
            sin_grad += sum(1 for m in ast.walk(n) if isinstance(m, ast.Call) and ast.unparse(m.func) == "modelo")
    forwards = sum(1 for m in ast.walk(arbol) if isinstance(m, ast.Call) and ast.unparse(m.func) == "modelo")
    exige(forwards == 2 and sin_grad == 1,
          "laptop/medir.py: el forward de la inferencia tiene que ir dentro de «with torch.inference_mode():». Sin eso, autograd guarda las "
          "activaciones de cada capa como si fuera a entrenar, y la inferencia «mide» casi lo mismo que el entrenamiento")
    return f"medir.sh con saltos de Linux y la imagen {IMAGEN.split(':')[1]} · medir.py: la inferencia sin autograd"


def check_entrada() -> str:
    exige(FICHA.exists(), "falta entrada/equipo.json: copia ahí el equipo.json de la estación 1 (el kit trae la MUESTRA del laboratorio)")
    f = json.loads(FICHA.read_text())
    exige(f.get("esquema") == "gpu-casa/equipo v1", "entrada/equipo.json no es una ficha de la estación 1 (esquema gpu-casa/equipo v1)")
    exige(MEDICION_CRUDA.exists(), "falta entrada/medicion-cruda.txt (el kit trae la MUESTRA del laboratorio)")
    try:
        t = leer_texto(MEDICION_CRUDA)
    except ValueError as e:
        raise Falla(str(e))
    exige(t.startswith(CABECERA), f"entrada/medicion-cruda.txt no empieza con «{CABECERA}»: ¿es la salida de medir.sh?")
    exige("\n### fin" in t, "entrada/medicion-cruda.txt no tiene «### fin»: medir.sh no terminó o la copia se cortó. Vuelve a traerla con scp (o a medir)")
    s = secciones(t)
    w = s.get("windows", [""])[0].split(", ")
    exige(len(w) == 4, f"entrada/medicion-cruda.txt: la sección windows no es una línea de nvidia-smi: «{', '.join(w)}»")
    exige(w[0] == f["gpu"]["nombre"] and w[1] == f"{f['gpu']['vram_mib']} MiB",
          f"la medición es de una {w[0]} con {w[1]} y la ficha de una {f['gpu']['nombre']} con {f['gpu']['vram_mib']} MiB: no son la misma tarjeta. "
          "La predicción saldría con la VRAM de otra. ¿Cuál es la de tu laptop? (las viejas están en entrada/anteriores/)")
    de = "MUESTRA" if "MUESTRA" in t.splitlines()[0] else "tuya"
    return f"ficha: {'MUESTRA' if f['muestra'] else 'tuya'} ({f['gpu']['nombre']}, {f['gpu']['vram_mib']} MiB) · medición: {de}, la misma tarjeta"


def check_estaticos() -> str:
    ps = modulo("presupuesto")
    e = sin_hacer(ps.estaticos, PARAMS, BUF_BYTES, "entrenamiento", "adamw", 4)
    exige(e == {"pesos": PARAMS * 4 + BUF_BYTES, "gradientes": PARAMS * 4, "optimizador": PARAMS * 8},
          lambda: f"estaticos(entrenamiento, adamw): {e}; pesos = parámetros × 4 + buffers, gradientes = parámetros × 4, AdamW = 2 números × 4 bytes por parámetro")
    i = sin_hacer(ps.estaticos, PARAMS, BUF_BYTES, "inferencia", "adamw", 4)
    exige(i == {"pesos": PARAMS * 4 + BUF_BYTES, "gradientes": 0, "optimizador": 0}, lambda: f"estaticos(inferencia): {i}; al inferir no hay gradientes ni optimizador")
    m = sin_hacer(ps.estaticos, PARAMS, BUF_BYTES, "entrenamiento", "sgd-momentum", 2)
    exige(m["optimizador"] == PARAMS * 2 and m["pesos"] == PARAMS * 2 + BUF_BYTES, lambda: f"estaticos(sgd-momentum, 2 bytes): {m}")
    for args, palabra in (((PARAMS, 0, "ajuste", "adamw", 4), "modo"), ((PARAMS, 0, "entrenamiento", "lion", 4), "optimizador")):
        try:
            sin_hacer(ps.estaticos, *args)
            raise Falla(f"estaticos con {palabra} «{args[2] if palabra == 'modo' else args[3]}» tiene que lanzar ValueError")
        except ValueError:
            pass
    total = (PARAMS * 16 + BUF_BYTES) / MIB
    return f"entrenar con AdamW en FP32: 16 bytes por parámetro → {total:.1f} MiB antes de la primera foto · inferir: {(PARAMS * 4 + BUF_BYTES) / MIB:.1f} MiB"


def check_contar() -> str:
    ct = modulo("contar")
    c = caso()
    m = ct.construir(c)
    p = sin_hacer(ct.parametros, m)
    exige(p == {"parametros": PARAMS, "entrenables": PARAMS, "buffers": 53_173, "buffers_bytes": BUF_BYTES},
          lambda: f"parametros(): {p}; la ResNet-50 con 13 clases tiene {PARAMS:,} parámetros y 53,173 números en buffers ({BUF_BYTES:,} bytes)")
    a, tipos = sin_hacer(ct.por_imagen, m, c["LADO"], c["CLASES"])
    exige(cerca(a, ACT), lambda: f"por_imagen(): {a:,} bytes por foto; la cuenta del kit da {ACT:,}. Si te sale el doble, cuentas un storage dos veces "
                                 "(una vista y su original); si te sale ≈ 90 MiB más, cuentas los pesos que guarda la conv")
    exige(tipos and max(tipos, key=tipos.get) == "BatchNorm2d", lambda: f"por_imagen(): el reparto por tipo {tipos}: BatchNorm2d guarda la mitad")
    pi, capa = sin_hacer(ct.pico_inferencia, m, c["LADO"])
    exige(cerca(pi, PICO), lambda: f"pico_inferencia(): {pi:,} bytes; la cuenta del kit da {PICO:,} (entrada + salida + la identidad del bloque)")
    exige(MODELO.exists(), "falta modelo.json: python pipeline/contar.py")
    d = json.loads(MODELO.read_text())
    exige(d.get("parametros") == PARAMS and cerca(d.get("activaciones_por_imagen", 0), ACT), "modelo.json no es lo que da contar.py hoy: python pipeline/contar.py")
    return f"{PARAMS:,} parámetros · {a / MIB:.1f} MiB por foto al entrenar ({tipos['BatchNorm2d'] / a * 100:.0f} % BatchNorm) · {pi / MIB:.1f} MiB al inferir"


def check_prediccion() -> str:
    c = caso_sano("CONTEXTO_MIB", "WINDOWS_MIB")
    ps = modulo("presupuesto")
    mc = modelo_cuenta()
    for n in ("laboratorio-rtx2060-al-dia", "victus15-rtx2050"):
        vram = ficha(n)["gpu"]["vram_mib"]
        for modo in ("entrenamiento", "inferencia"):
            got, quiero = sin_hacer(ps.batch_maximo, mc, modo, vram, c), maximo(modo, vram, c)
            exige(got == quiero, lambda: f"{n}, {modo}: batch máximo {got}; con la cuenta y caso.env es {quiero}")
    b = sin_hacer(ps.bloques, mc, "entrenamiento", 32, c)
    exige(b["optimizador"] == round(PARAMS * 4 * 2 / MIB, 1) and b["activaciones"] == round(ACT * 32 / MIB, 1)
          and abs(b["total"] - (b["windows"] + b["contexto"] + b["pytorch"] + b["margen"])) <= 0.2,
          lambda: f"bloques(entrenamiento, 32): {b}")
    exige(PREDICCION.exists(), "falta prediccion.json: python pipeline/presupuesto.py")
    p = json.loads(PREDICCION.read_text())
    exige(p["huellas"] == {"modelo": sha256_de(MODELO), "equipo": sha256_de(FICHA)},
          "prediccion.json no es de tu modelo.json y tu entrada/equipo.json de hoy (otra huella): python pipeline/presupuesto.py")
    hoy = sin_hacer(ps.prediccion, json.loads(MODELO.read_text()), json.loads(FICHA.read_text()), c, p["huellas"])
    exige(hoy == p, "prediccion.json no es lo que da presupuesto.py hoy (¿cambió caso.env?): python pipeline/presupuesto.py")
    e = p["modos"]["entrenamiento"]["batch_maximo"]
    return f"{p['gpu']} ({p['vram_mib']:.0f} MiB): entrenar hasta batch {e}, inferir hasta {p['modos']['inferencia']['batch_maximo']} · 2 fichas de muestra"


def check_comparar() -> str:
    c = caso()
    cm = modulo("comparar")
    exige(sin_hacer(cm.smi, "NVIDIA GeForce RTX 2060, 6144 MiB, 312 MiB, 621.47") == {"nombre": "NVIDIA GeForce RTX 2060", "total_mib": 6144.0, "usado_mib": 312.0, "driver": "621.47"},
          "smi(): «NVIDIA GeForce RTX 2060, 6144 MiB, 312 MiB, 621.47» → nombre, total_mib 6144.0, usado_mib 312.0, driver")
    try:
        sin_hacer(cm.smi, "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.")
        raise Falla("smi() con un error de nvidia-smi tiene que lanzar ValueError")
    except ValueError:
        pass
    t = sin_hacer(cm.tabla, ["batch,allocated_mib,ms", "8,90.1,31.0", "[código 1: medir.py se detuvo]"])
    exige(t == [{"batch": 8, "allocated_mib": 90.1, "ms": 31.0}], f"tabla(): {t}; batch entero, lo demás float, y la línea «[código …]» fuera")
    mc = modelo_cuenta()
    for n, (ctx, win, bm, rec) in COMPARA.items():
        med = sin_hacer(cm.medicion, secciones(leer_texto(MUESTRAS / "medicion" / f"{n}.txt")))
        r = sin_hacer(cm.comparar, med, mc, c)
        malas = [(modo, f["batch"], f["error_pct"]) for modo in ("inferencia", "entrenamiento") for f in r[modo] if abs(f["error_pct"]) > c["TOLERANCIA_PCT"]]
        exige(not malas, lambda: f"{n}: la predicción se aleja más de {c['TOLERANCIA_PCT']} % de lo medido en {malas[:3]} (modo, batch, error %). "
                                 "¿Qué bloque le falta (o le sobra) a la cuenta? Compara bloque por bloque contra lo que hace laptop/medir.py")
        b = r["batch_maximo"]
        exige((r["contexto_mib"], r["windows_mib"]) == (ctx, win), lambda: f"{n}: contexto {r['contexto_mib']} y Windows {r['windows_mib']}; son {ctx} y {win}. "
                                                                         "El contexto es lo usado en la etapa «contexto» menos Windows menos lo reservado")
        exige((b["predicho"], b["recalculado"], b["medido"], b["oom"]) == bm, lambda: f"{n}: batch máximo {b}; se esperaba predicho, recalculado, medido y oom = {bm}")
        exige(r["recomendado"] == rec and r["dentro"] is True, lambda: f"{n}: recomendado {r['recomendado']} (dentro {r['dentro']}); se esperaba {rec}")
    ensayo = "# medicion-cruda | medir.sh v1\n### versiones\nensayo=sí: en CPU\n### fin\n"
    try:
        sin_hacer(cm.medicion, secciones(ensayo))
        raise Falla("medicion() de un ensayo en CPU tiene que lanzar ValueError: no midió nada")
    except ValueError:
        pass
    return "3 mediciones de muestra: el laboratorio (recomienda 48), con un video abierto (40) y una RTX 2050 de 4 GB (24) · el ensayo, rechazado"


def check_oom() -> str:
    om = modulo("oom")
    for txt, v in (("98.00 MiB", 98.0), ("5.81 GiB", 5949.44), ("512.00 KiB", 0.5)):
        exige(sin_hacer(om.a_mib, txt) == v, f"a_mib(«{txt}») = {om.a_mib(txt)}; es {v} (1 GiB = 1024 MiB, 1 MiB = 1024 KiB)")
    for n, (v, causa) in OOMS.items():
        o = sin_hacer(om.leer, leer_texto(MUESTRAS / "oom" / f"{n}.txt"))
        got = (o["pedido_mib"], o["total_mib"], o["libre_mib"], o["pytorch_mib"], o["sin_usar_mib"], o["proceso_mib"])
        exige(got == v, lambda: f"oom/{n}: leer() da {got}; se esperaba {v} (pedido, total, libre, PyTorch, sin usar, proceso)")
        e = sin_hacer(om.explicar, o)
        exige(e["causa"] == causa and e["texto"].strip(), lambda: f"oom/{n}: causa «{e['causa']}»; es «{causa}»")
    try:
        sin_hacer(om.leer, leer_texto(MUESTRAS / "oom" / "no-es-oom.txt"))
        raise Falla("oom/no-es-oom: «an illegal memory access» no es un OOM; leer() tiene que lanzar ValueError")
    except ValueError as e:
        exige("out of memory" in str(e), f"el ValueError de no-es-oom tiene que decir «out of memory»: «{e}»")
    return "3 mensajes de muestra: no cabe, fragmentación y uno con la memoria del proceso · un error que no es OOM, rechazado"


def check_listo() -> str:
    c = caso()
    cm = modulo("comparar")
    exige(PREDICCION.exists() and COMPARACION.exists(), "faltan prediccion.json o comparacion.json: python pipeline/presupuesto.py && python pipeline/comparar.py")
    p, k = json.loads(PREDICCION.read_text()), json.loads(COMPARACION.read_text())
    exige(p["huellas"] == {"modelo": sha256_de(MODELO), "equipo": sha256_de(FICHA)}, "prediccion.json no es de tu ficha y tu modelo.json de hoy: python pipeline/presupuesto.py")
    hoy = {"medicion": sha256_de(MEDICION_CRUDA), "modelo": sha256_de(MODELO), "prediccion": sha256_de(PREDICCION)}
    for x, v in hoy.items():
        exige(k["huellas"].get(x) == v, lambda: f"comparacion.json no es de lo que hay hoy: la huella de «{x}» cambió ({str(k['huellas'].get(x))[:12]}… → {v[:12]}…). "
                                                "¿Cuál medición vale? Las viejas están en entrada/anteriores/. Con la buena en su lugar: python pipeline/comparar.py")
    r = sin_hacer(cm.comparar, cm.medicion(secciones(leer_texto(MEDICION_CRUDA))), json.loads(MODELO.read_text()), c)
    exige({x: k[x] for x in r} == r, "comparacion.json no es lo que da comparar.py hoy (¿cambió caso.env?): python pipeline/comparar.py")
    de = "con MUESTRAS" if p["muestra"] or k["muestra"] else "tu laptop"
    return f"{de}: predicho {k['batch_maximo']['predicho']}, medido {k['batch_maximo']['medido']}, OOM en {k['batch_maximo']['oom']} · para la estación 4: batch {k['recomendado']}"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "estaticos": check_estaticos, "contar": check_contar,
          "prediccion": check_prediccion, "comparar": check_comparar, "oom": check_oom, "listo": check_listo}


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
