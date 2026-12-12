"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/ (y un ONNX de
prueba en una carpeta temporal, que se borra).

    python verificar.py                      # todos (≈ 5 s: el check exportar exporta la ResNet-50 otra vez)
    python verificar.py datos paso           # algunos

Corre en tu Mac, con el venv del kit (Python 3.11 o más nuevo, PyTorch 2.15 para CPU, onnx y onnxruntime). Prueba tu código
con modelos de juguete en la CPU (paso y entrenar), con los índices reales del dataset (datos), con las capturas de muestra de
mundo/muestras/ (comparar) y con lo que dejaron tus corridas (mac, exportar y listo).
"""
from __future__ import annotations

import json
import math
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAB_ENTRENAMIENTO, CAB_ESCALERA, CAPTURAS, COMPARACION, CORRIDAS, DATOS_JSON, ESCALERA, FICHA, GROCERY,  # noqa: E402
                         LABELS, MAC, MANIFEST, MODELO, MUESTRAS, SCRIPTS_SH, caso, dataset_dir, leer_texto, secciones, sha256_de)

IMAGEN = "pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime"
CLASES = ["Juice", "Yoghurt", "Milk", "Soy-Milk", "Soyghurt", "Apple", "Melon", "Pear", "Satsumas", "Orange", "Pepper", "Tomato", "Potato"]
CASO = {"MODELO": "resnet50", "PESOS": "IMAGENET1K_V2", "LADO": 224, "RESIZE": 256, "OPTIMIZADOR": "adamw", "SEMILLA": 0, "OPSET": 13,
        "PARIDAD_DMAX": 0.001, "LIBRE_MIN_MIB": 512, "DATASET_COMMIT": "fc80ba90f803d79d0383df52c5a4ac5de99ff6fc"}
POR_QUE = {
    "MODELO": "el caso es una ResNet-50", "PESOS": "los pesos de ImageNet de torchvision (V2: 80.858 % de top-1)",
    "LADO": "fotos de 224 × 224: lo que espera la ResNet-50 y lo que va a recibir la Jetson",
    "RESIZE": "lado corto a 256 y recorte central de 224: el preprocesado del contrato de exportación (el mismo de c01-export)",
    "OPTIMIZADOR": "AdamW, el de la estación 3: con otro, la memoria medida no es la del presupuesto",
    "SEMILLA": "la misma semilla para que dos corridas se puedan comparar",
    "OPSET": "TensorRT 8.2, el de la Jetson Nano (JetPack 4.6), entiende ONNX hasta el opset 13",
    "PARIDAD_DMAX": "la tolerancia de la paridad FP32 contra FP32 del contrato de exportación",
    "LIBRE_MIN_MIB": "lo que se deja libre al recomendar un batch (estación 3)",
    "DATASET_COMMIT": "el commit fijado del Grocery Store Dataset: sus índices son los de mundo/grocery/",
}
# Las 13 clases en los índices del commit fijado: train, val, test (fase 0 del plan; las contó datos.py del kit).
CUENTAS = {"Juice": (247, 29, 219), "Yoghurt": (181, 20, 172), "Milk": (182, 26, 164), "Soy-Milk": (60, 0, 58), "Soyghurt": (51, 10, 47),
           "Apple": (278, 22, 276), "Melon": (154, 20, 153), "Pear": (116, 5, 108), "Satsumas": (70, 5, 68), "Orange": (57, 5, 56),
           "Pepper": (112, 15, 110), "Tomato": (127, 8, 100), "Potato": (75, 10, 70)}
TAMANOS = {"348x348": 3224, "348x464": 240, "464x348": 22}
PARAMS = 23_534_669   # la ResNet-50 con 13 clases (estación 3)
# Lo que da comparar() con cada escalera de muestra y las 3 corridas de muestra del laboratorio (sin la Mac):
# batch máximo FP32 y FP16, OOM FP32 y FP16, aceleración, ¿FP16 sano?, recomendado.
COMPARA = {
    "laboratorio-rtx2060": ((48, 96), (64, 112), 1.79, True, {"precision": "fp16", "batch": 96}),
    "pavilion-gtx1660ti": ((48, 96), (64, 112), 1.09, False, {"precision": "fp32", "batch": 48}),
    "victus15-rtx2050": ((32, 64), (48, 80), 1.73, True, {"precision": "fp16", "batch": 48}),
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


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


def captura(p: Path, cab: str) -> dict:
    exige(p.exists(), f"falta {p.relative_to(RAIZ)} (el kit trae una MUESTRA; la tuya llega con scp desde la laptop)")
    try:
        t = leer_texto(p)
    except ValueError as e:
        raise Falla(str(e))
    exige(t.startswith(cab), f"{p.relative_to(RAIZ)} no empieza con «{cab}»: ¿es la salida de entrenar.py? Si dice «se detuvo», la corrida falló: lee su sección error")
    exige("\n### fin" in t, f"{p.relative_to(RAIZ)} no tiene «### fin»: la corrida no terminó o la copia se cortó. Vuelve a traerla con scp (o a correr)")
    s = secciones(t)
    s["_muestra"] = "MUESTRA" in t.splitlines()[0]
    return s


def juguete(entrada: int = 3 * 8 * 8, clases: int = 3):
    import torch

    torch.manual_seed(0)
    return torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(entrada, clases))


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: PyTorch 2.15 en la Mac pide 3.11 o más nuevo")
    try:
        import onnx
        import onnxruntime
        import torch
        import torchvision
    except ModuleNotFoundError as e:
        raise Falla(f"{e}: ¿activaste el venv? source .venv/bin/activate (y pip install -r requirements.txt)")
    exige(torch.__version__.startswith("2.15."), f"PyTorch {torch.__version__}: el kit fija 2.15.0 (requirements.txt), la misma versión del contenedor de la laptop")
    exige(torchvision.__version__.startswith("0.29."), f"torchvision {torchvision.__version__}: con PyTorch 2.15 va la 0.29")
    cuenta = {"fichas": len(list((MUESTRAS / "fichas").glob("*.json"))), "capturas": len(list((MUESTRAS / "capturas").glob("*.txt")))}
    exige(cuenta == {"fichas": 3, "capturas": 6}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 3 fichas y 6 capturas)")
    faltan = [n for n in ("classes.csv", "train.txt", "val.txt", "test.txt", "LICENSE") if not (GROCERY / n).exists()]
    exige(not faltan, f"faltan en mundo/grocery/: {faltan} (los índices del dataset vienen con el kit)")
    caso_sano("MODELO", "PESOS", "LADO", "RESIZE", "OPTIMIZADOR", "SEMILLA", "OPSET", "PARIDAD_DMAX", "LIBRE_MIN_MIB", "DATASET_COMMIT")
    return (f"Python {sys.version.split()[0]} · PyTorch {torch.__version__}, torchvision {torchvision.__version__}, onnx {onnx.__version__}, "
            f"onnxruntime {onnxruntime.__version__} · 9 muestras · los índices del dataset · caso.env del laboratorio")


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        r = p.relative_to(RAIZ)
        exige(b"\r" not in b, f"{r} tiene saltos de línea de Windows (CR LF): bash los lee como parte del comando. sed -i '' 's/\\r$//' {r}")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{r} no empieza con «#!/usr/bin/env bash»")
    sh = SCRIPTS_SH[0].read_text()
    exige(f'IMAGEN="{IMAGEN}"' in sh, f"laptop/entrenar.sh: la imagen tiene que ser {IMAGEN} (PyTorch 2.15.0, la misma de tu Mac y de la estación 3)")
    run = sh[sh.index("docker run"):sh.index('"$IMAGEN" "$@"')]
    exige("--gpus all" in run, "laptop/entrenar.sh: el docker run perdió --gpus all; sin eso, el contenedor no ve la GPU (torch.cuda.is_available() da False)")
    exige("--ipc=host" in run or "--shm-size" in run,
          "laptop/entrenar.sh: el docker run perdió --ipc=host. Los workers del DataLoader le pasan los batches al proceso principal por memoria "
          "compartida (/dev/shm), y Docker le da 64 MB al contenedor: un batch de 96 fotos ya pesa ≈ 55 MiB. En la laptop se cae con "
          "un «bus error» en un worker. PyTorch pide --ipc=host o --shm-size en su README")
    exige("iconic-images-and-descriptions" in SCRIPTS_SH[1].read_text(), "datos/bajar.sh ya no quita la carpeta de iconic images")
    return f"entrenar.sh y bajar.sh con saltos de Linux · la imagen {IMAGEN.split(':')[1]} con --gpus all y --ipc=host"


def check_entrada() -> str:
    exige(FICHA.exists(), "falta entrada/equipo.json: copia ahí el equipo.json de la estación 1 (el kit trae la MUESTRA del laboratorio)")
    f = json.loads(FICHA.read_text())
    exige(f.get("esquema") == "gpu-casa/equipo v1", "entrada/equipo.json no es una ficha de la estación 1 (esquema gpu-casa/equipo v1)")
    gpu = f"{f['gpu']['nombre']}, {f['gpu']['vram_mib']} MiB"
    todas = {"escalera": captura(ESCALERA, CAB_ESCALERA), **{k: captura(p, CAB_ENTRENAMIENTO) for k, p in CAPTURAS.items()}}
    for k, s in todas.items():
        w = (s.get("windows") or [""])[0]
        exige(w.startswith(gpu + ","), lambda: f"la captura «{k}» es de «{', '.join(w.split(', ')[:2])}» y la ficha de «{gpu}»: no son la misma tarjeta. "
                                                "El batch máximo y las fotos/s salen de otra laptop. ¿Cuál es la tuya? (las viejas están en entrada/anteriores/)")
    quiero = {"fp32": ("fp32", 1), "fp16": ("fp16", 1), "acum": ("fp32", None)}
    for k, (prec, acum) in quiero.items():
        cfg = todas[k]["config"][0]
        exige(f"precision={prec} " in cfg and (f"acumular={acum} " in cfg if acum else "acumular=1 " not in cfg),
              lambda: f"entrada/entrenamiento-{k}.txt no es la corrida «{k}» (su config: {cfg[:90]}…): ¿se cruzaron los archivos al copiarlos?")
    de = "MUESTRAS" if any(s["_muestra"] for s in todas.values()) else "tuyas"
    return f"ficha: {'MUESTRA' if f['muestra'] else 'tuya'} ({gpu}) · escalera y 3 corridas: {de}, de la misma tarjeta, cada una en su archivo"


def check_datos() -> str:
    d = modulo("datos")
    c = caso()
    gruesas = sin_hacer(d.leer_clases, GROCERY / "classes.csv")
    exige(isinstance(gruesas, dict) and len(gruesas) == 43 and gruesas.get(0) == "Apple" and gruesas.get(19) == "Juice",
          lambda: f"leer_clases(): {len(gruesas)} clases gruesas; classes.csv tiene 43 ids gruesos (0 a 42; su README dice 42), el 0 es Apple y el 19 es Juice")
    filas = sin_hacer(d.leer_parte, GROCERY / "train.txt")
    exige(filas and filas[0] == ("train/Fruit/Apple/Golden-Delicious/Golden-Delicious_001.jpg", 0, 0),
          lambda: f"leer_parte(train.txt): la primera fila es {filas[:1]}; es («train/Fruit/Apple/Golden-Delicious/Golden-Delicious_001.jpg», 0, 0): ruta, id fino, id grueso")
    for malo, palabra in (([("iconic-images-and-descriptions/Fruit/Apple/x.jpg", 0, 0)], "iconic"), (filas[:1], "clase")):
        try:
            sin_hacer(d.elegir, malo, gruesas, ["Apple"] if palabra == "iconic" else ["Apple", "Manzana"])
            raise Falla(f"elegir() con {'una ruta de iconic images' if palabra == 'iconic' else 'una clase que no existe (Manzana)'} tiene que lanzar ValueError")
        except ValueError:
            pass
    quiero = c["CLASES_GRUESAS"]
    try:
        man = {p: sin_hacer(d.elegir, sin_hacer(d.leer_parte, GROCERY / f"{p}.txt"), gruesas, quiero) for p in ("train", "val", "test")}
    except ValueError as e:
        raise Falla(f"elegir() con los índices de mundo/grocery/: {e}")
    exige(all(f["label"] == quiero.index(f["clase"]) for p in man for f in man[p]), "elegir(): label tiene que ser la posición de la clase en CLASES_GRUESAS")
    k = sin_hacer(d.contar, man, quiero)
    mal = [n for n in CUENTAS if (k["train"].get(n), k["val"].get(n), k["test"].get(n)) != CUENTAS[n]]
    exige(not mal, lambda: f"contar(): {mal[0]} da {(k['train'].get(mal[0]), k['val'].get(mal[0]), k['test'].get(mal[0]))}; los índices dicen {CUENTAS[mal[0]]} (train, val, test)")
    raiz = dataset_dir(c)
    exige((raiz / ".bajado-sha256").exists(), f"faltan las fotos en {raiz.relative_to(RAIZ)}/: bash datos/bajar.sh (≈ 124 MB, una sola vez)")
    rutas = [f["ruta"] for p in man for f in man[p]]
    t = sin_hacer(d.tamanos, raiz, rutas)
    exige(t["tamanos"] == TAMANOS and t["lado_corto_min"] == 348 and not t["faltan"],
          lambda: f"tamanos(): {t['tamanos']}, lado corto mínimo {t['lado_corto_min']}, faltan {len(t['faltan'])}; son {TAMANOS}, 348 y 0")
    exige(MANIFEST.exists() and DATOS_JSON.exists(), "falta datos/manifest.csv: python pipeline/datos.py")
    exige(json.loads(LABELS.read_text()) == quiero, "datos/labels.json no es CLASES_GRUESAS de caso.env en su orden: python pipeline/datos.py")
    dj = json.loads(DATOS_JSON.read_text())
    exige(dj.get("manifest_sha256") == sha256_de(MANIFEST) and dj.get("huellas", {}).get("train.txt") == sha256_de(GROCERY / "train.txt"),
          "datos/ no es de los índices de hoy (otra huella): python pipeline/datos.py")
    return f"{len(quiero)} clases · {len(rutas):,} fotos (train {sum(x[0] for x in CUENTAS.values()):,}, val 175, test 1,601) · Soy-Milk sin val · todas de 348 px o más"


def check_paso() -> str:
    import torch

    c = caso()
    exige(c.get("DTYPE_MIXTO") == "float16",
          f"caso.env: DTYPE_MIXTO={c.get('DTYPE_MIXTO')}. Turing (la RTX 2060, capacidad 7.5) no tiene tensor cores de BF16: llegaron con Ampere (8.0). "
          "Ojo: torch.cuda.is_bf16_supported() dice True en Turing, porque por omisión cuenta la emulación (including_emulation=True); "
          "corre, pero sin la aceleración. En Turing, FP16 con GradScaler")
    e = modulo("entrenar")
    m = sin_hacer(e.construir, 13, None)
    n = sum(p.numel() for p in m.parameters())
    exige(n == PARAMS and m.fc.out_features == 13 and all(p.requires_grad for p in m.parameters()),
          lambda: f"construir(13, None): {n:,} parámetros, fc de salida {m.fc.out_features}; son {PARAMS:,} y 13, y todo entrenable (no se congela nada)")
    esc = sin_hacer(e.escalador, "fp16", "cpu")
    exige(isinstance(esc, torch.amp.GradScaler) and esc.is_enabled() and not e.escalador("fp32", "cpu").is_enabled(),
          "escalador(): un torch.amp.GradScaler prendido en fp16 y apagado en fp32")
    # acumular 2 medios batches = un batch entero (con SGD, que no tiene estado): mismos pesos al final
    x, y = torch.randn(8, 3, 8, 8), torch.tensor([0, 1, 2, 0, 1, 2, 0, 1])
    a, b = juguete(), juguete()
    oa, ob = torch.optim.SGD(a.parameters(), lr=0.5), torch.optim.SGD(b.parameters(), lr=0.5)
    ea, eb = e.escalador("fp32", "cpu"), e.escalador("fp32", "cpu")
    r1 = sin_hacer(e.paso, a, x[:4], y[:4], oa, ea, "fp32", 2, 0)
    r2 = sin_hacer(e.paso, a, x[4:], y[4:], oa, ea, "fp32", 2, 1)
    r = sin_hacer(e.paso, b, x, y, ob, eb, "fp32", 1, 0)
    exige(r1[1] == "acumula" and r2[1] == "paso" and r[1] == "paso", lambda: f"paso(): estados {r1[1]}, {r2[1]} (acumular=2) y {r[1]} (acumular=1); son acumula, paso y paso")
    exige(all(torch.allclose(p, q, atol=1e-6) for p, q in zip(a.parameters(), b.parameters())),
          "paso(): 2 micro-pasos de 4 fotos con acumular=2 no dejan los mismos pesos que 1 paso de 8. ¿Divides la pérdida entre acumular? "
          "¿El zero_grad va solo después del step (si no, el segundo micro-paso borra el gradiente del primero)?")
    exige(abs(r1[0] - torch.nn.functional.cross_entropy(juguete()(x[:4]), y[:4]).item()) < 1e-5,
          "paso(): devuelve la pérdida SIN dividir entre acumular (la que se compara entre corridas)")
    # FP16 en la CPU: autocast y GradScaler; un inf en la entrada → el escalador salta el paso y baja la escala
    m16 = juguete()
    o16 = torch.optim.SGD(m16.parameters(), lr=0.5)
    e16 = e.escalador("fp16", "cpu")
    antes = [p.detach().clone() for p in m16.parameters()]
    ok = sin_hacer(e.paso, m16, x, y, o16, e16, "fp16", 1, 0)
    exige(ok[1] == "paso" and e16.get_scale() == 65536.0, lambda: f"paso(fp16) normal: {ok[1]}, escala {e16.get_scale()}; es paso y 65536 (2**16, la de arranque)")
    antes = [p.detach().clone() for p in m16.parameters()]
    xi = x.clone()
    xi[0, 0, 0, 0] = float("inf")
    mal = sin_hacer(e.paso, m16, xi, y, o16, e16, "fp16", 1, 0)
    exige(mal[1] == "saltado" and math.isnan(mal[0]) and e16.get_scale() == 32768.0 and all(torch.equal(p, q) for p, q in zip(m16.parameters(), antes)),
          lambda: f"paso(fp16) con un inf: {mal[1]}, pérdida {mal[0]}, escala {e16.get_scale()}; es saltado, nan, 32768 (la mitad) y los pesos sin moverse")
    return f"{PARAMS:,} parámetros, todos entrenables · acumular 2 × 4 = 1 × 8 · FP16: un inf salta el paso y la escala baja de 65,536 a 32,768"


def check_epoca() -> str:
    import torch

    e = modulo("entrenar")
    torch.manual_seed(0)
    xs, ys = torch.randn(10, 3, 8, 8), torch.tensor([0, 0, 1, 2, 0, 1, 0, 2, 0, 0])
    carga = torch.utils.data.DataLoader(torch.utils.data.TensorDataset(xs, ys), batch_size=4)
    resultados = {}
    for acum, pasos in ((1, 3), (2, 2), (4, 1)):
        m = juguete()
        r = sin_hacer(e.epoca, m, carga, torch.optim.SGD(m.parameters(), lr=0.1), sin_hacer(e.escalador, "fp32", "cpu"), "fp32", acum, "cpu")
        faltan = {"perdida", "fotos_s", "segundos", "pasos", "saltados", "no_finitas", "escala"} - set(r)
        exige(not faltan, f"epoca(): faltan {faltan}")
        exige(r["pasos"] == pasos and r["saltados"] == 0 and r["no_finitas"] == 0 and r["fotos_s"] > 0 and math.isfinite(r["perdida"]),
              lambda: f"epoca() con 10 fotos en batches de 4 y acumular={acum}: {r['pasos']} pasos; son {pasos} (el último batch cierra el paso con lo que juntó)")
        resultados[acum] = r
    fija = juguete()
    with torch.no_grad():
        fija[1].weight.zero_()
        fija[1].bias.copy_(torch.tensor([1.0, 0.0, 0.0]))
    v = sin_hacer(e.evaluar, fija, carga, "fp32", "cpu", 3)
    exige(abs(v["exactitud"] - 0.6) < 1e-9 and v["por_clase"] == [[6, 6], [0, 2], [0, 2]] and v["matriz"] == [[6, 0, 0], [2, 0, 0], [2, 0, 0]],
          lambda: f"evaluar() con un modelo que siempre dice 0: {v}; exactitud 0.6, por_clase [[6, 6], [0, 2], [0, 2]], matriz real × predicha")
    exige(not fija.training, "evaluar(): el modelo tiene que quedar en eval() (BatchNorm usa sus promedios, no los del batch)")
    return "epoca(): 3, 2 y 1 pasos del optimizador con acumular 1, 2 y 4 (10 fotos en batches de 4) · evaluar(): exactitud y matriz de confusión"


def check_escalera() -> str:
    import torch

    e = modulo("entrenar")

    class Llena(torch.nn.Module):   # una «GPU» de juguete: con más de 4 fotos, OOM
        def __init__(self):
            super().__init__()
            self.l = juguete()

        def forward(self, x):
            if x.shape[0] > 4:
                raise torch.OutOfMemoryError("CUDA out of memory. Tried to allocate 98.00 MiB. GPU 0 has a total capacity of 6.00 GiB")
            return self.l(x)

    m = Llena()
    r = sin_hacer(e.escalera, m, torch.optim.AdamW(m.parameters()), "fp32", [2, 4, 8, 16], "cpu", 8, 3)
    exige([f["batch"] for f in r["filas"]] == [2, 4] and r["oom"] and r["oom"]["batch"] == 8 and "out of memory" in r["oom"]["mensaje"],
          lambda: f"escalera() con un OOM en el 8: filas {[f['batch'] for f in r['filas']]}, oom {r['oom']}; son [2, 4] y el OOM en 8 (con su mensaje), y ahí se detiene")
    exige(all(f["fotos_s"] > 0 and f["perdida_finita"] is True for f in r["filas"]), "escalera(): cada fila con fotos_s y perdida_finita")
    return "escalera() con una «GPU» de juguete que se llena con más de 4 fotos: filas 2 y 4, y se detiene en el OOM del 8 con su mensaje"


def check_mac() -> str:
    exige((MAC / "escalera.txt").exists() and (MAC / "captura.txt").exists(),
          "faltan corridas/mac/escalera.txt o corridas/mac/captura.txt: el paso 6 en tu Mac (la escalera chica y el ensayo con pocas fotos)")
    caps = {"escalera.txt": captura(MAC / "escalera.txt", CAB_ESCALERA), "captura.txt": captura(MAC / "captura.txt", CAB_ENTRENAMIENTO)}
    for n, s in caps.items():
        v = dict(x.split("=", 1) for x in s["versiones"] if "=" in x)
        exige(v.get("dispositivo") in ("mps", "cpu"), lambda: f"corridas/mac/{n} dice dispositivo={v.get('dispositivo')}: es la corrida de la Mac (mps, o cpu si no hay)")
        exige(v.get("torch", "").startswith("2.15."), f"corridas/mac/{n}: PyTorch {v.get('torch')}; el kit es 2.15")
    esc, ent = caps["escalera.txt"], caps["captura.txt"]
    gpu = dict(x.split("=", 1) for x in esc["versiones"] if "=" in x).get("gpu", "?")
    f32 = next((l.split(",")[1] for l in esc.get("fp32", [])[1:] if l.startswith("32,")), "nd")
    m = re.search(r"exactitud=([\d.]+)", " ".join(ent.get("prueba", [])))
    exige(m, "corridas/mac/captura.txt no tiene la exactitud de prueba (### prueba)")
    exactitud = float(m.group(1))
    exige(exactitud >= 0.5, f"la corrida de la Mac acabó con exactitud de prueba {exactitud}: con 16 fotos por clase y 2 épocas, la ResNet-50 "
                            "con pesos de ImageNet pasa de 0.5. ¿Se entrenó con los pesos de ImageNet? ¿La pérdida bajó de una época a otra?")
    sha = re.search(r"sha256=(\w+)", " ".join(ent.get("pesos", [])))
    pesos = MAC / "pesos.pt"
    exige(sha and pesos.exists() and sha256_de(pesos) == sha.group(1), "corridas/mac/pesos.pt no es el de su captura (otra huella): vuelve a correr el paso 6")
    ultima = ent["epocas"][-1].split(",")
    return f"{gpu}: {f32} fotos/s en FP32 con batch 32 · el ensayo: {ultima[3]} fotos/s en la época {ultima[0]}, exactitud de prueba {exactitud:.4f}"


def check_comparar() -> str:
    cm = modulo("comparar")
    c = caso()
    t = sin_hacer(cm.tabla, ["batch,fotos_s,usado_mib,perdida_finita", "16,40.5,nd,sí", "[código 1: entrenar.py se detuvo]"])
    exige(t == [{"batch": 16, "fotos_s": 40.5, "usado_mib": None, "perdida_finita": True}], f"tabla(): {t}; int, float, nd → None, sí → True, y la línea «[código …]» fuera")
    k = sin_hacer(cm.kv, ["exactitud=0.9250 fotos=1601 minutos_total=3.6", "gpu=Apple M4 (MPS)"])
    exige(k == {"exactitud": 0.925, "fotos": 1601, "minutos_total": 3.6, "gpu": "Apple M4 (MPS)"}, f"kv(): {k}; un valor puede llevar espacios (gpu=Apple M4 (MPS))")
    ent = {k_: sin_hacer(cm.entrenamiento, secciones(leer_texto(MUESTRAS / "capturas" / f"entrenamiento-laboratorio-{k_}.txt"))) for k_ in ("fp32", "fp16", "acum")}
    exige((ent["fp32"]["fotos_s"], ent["fp16"]["saltados"], ent["acum"]["batch_efectivo"]) == (71.85, 3, 64),
          lambda: f"entrenamiento(): fotos/s de fp32 {ent['fp32']['fotos_s']} (la mediana de las épocas 2 a 5: 71.85), saltados de fp16 "
                  f"{ent['fp16']['saltados']} (3), batch efectivo de acum {ent['acum']['batch_efectivo']} (64)")
    for n, (mx, oom, acel, sano, rec) in COMPARA.items():
        esc = sin_hacer(cm.escalera, secciones(leer_texto(MUESTRAS / "capturas" / f"escalera-{n}.txt")))
        r = sin_hacer(cm.comparar, esc, ent, None, None, c)
        b = r["batch_maximo"]
        exige((b["fp32"], b["fp16"]) == mx and (b["oom"]["fp32"], b["oom"]["fp16"]) == oom,
              lambda: f"{n}: batch máximo {b['fp32']} y {b['fp16']}, OOM en {b['oom']}; son {mx} y {oom}")
        exige(r["velocidad"]["aceleracion"] == acel and r["fp16_sano"] is sano,
              lambda: f"{n}: aceleración {r['velocidad']['aceleracion']}, FP16 sano {r['fp16_sano']}; son {acel} y {sano}")
        exige(r["recomendado"] == rec, lambda: f"{n}: recomienda {r['recomendado']}; es {rec}")
    try:
        sin_hacer(cm.escalera, {"cabecera": [], "fp32": ["batch,fotos_s", "16,80.1"]})
        raise Falla("escalera() de una captura sin «### fin» tiene que lanzar ValueError: se cortó, y su máximo sería falso")
    except ValueError:
        pass
    return "3 escaleras de muestra: el laboratorio (FP16 × 1.79, batch 96), una GTX 1660 Ti con NaN (FP32, 48) y una RTX 2050 de 4 GB (FP16, 48)"


def check_exportar() -> str:
    import numpy as np
    import onnx

    c = caso()
    ex = modulo("exportar")
    exige((MODELO / "model.onnx").exists() and (MODELO / "export.json").exists(), "falta modelo/model.onnx: python pipeline/exportar.py")
    rv = sin_hacer(ex.revisar, MODELO / "model.onnx", c["OPSET"])
    exige(rv["opset"] <= 13, f"modelo/model.onnx dice opset {rv['opset']}: la Jetson entiende hasta el 13")
    exige(sin_hacer(ex.opset_escrito, MODELO / "model.onnx") == rv["opset"], "opset_escrito() y revisar() no dicen el mismo opset")
    try:
        sin_hacer(ex.revisar, MODELO / "model.onnx", rv["opset"] - 1)
        raise Falla(f"revisar() con opset_max {rv['opset'] - 1} tiene que lanzar ValueError: el archivo dice {rv['opset']}")
    except ValueError:
        pass
    labels = c["CLASES_GRUESAS"]
    exp = json.loads((MODELO / "export.json").read_text())
    try:
        modelo, meta = sin_hacer(ex.cargar, RAIZ / exp["pesos"], labels)
    except ValueError as e:
        raise Falla(f"cargar({exp['pesos']}): {e}")
    with tempfile.TemporaryDirectory() as tmp:   # otra vez, con lo que dice caso.env hoy: el opset que queda escrito
        ruta = Path(tmp) / "prueba.onnx"
        sin_hacer(ex.exportar, modelo, ruta, c["OPSET"], c["EXPORTADOR"])
        try:
            otro = sin_hacer(ex.revisar, ruta, c["OPSET"])
        except ValueError as e:
            raise Falla(f"exportar() con EXPORTADOR={c['EXPORTADOR']} y OPSET={c['OPSET']}, y revisar(): {e}. Lo que pediste no es lo que quedó escrito")
        x = np.random.default_rng(0).standard_normal((4, 3, 224, 224)).astype(np.float32)
        p = sin_hacer(ex.paridad, modelo, ruta, x, c["PARIDAD_DMAX"])
    exige(p["ok"] and p["batch1"]["dmax"] <= c["PARIDAD_DMAX"] and p["batch4"]["top1_iguales"] == 4,
          lambda: f"paridad() con 4 fotos al azar: {({k: v for k, v in p.items() if k != 'logits'})}")
    m = onnx.load(str(MODELO / "model.onnx"), load_external_data=False)
    exige(m.graph.output[0].type.tensor_type.shape.dim[1].dim_value == len(labels), "modelo/model.onnx no tiene una salida por clase")
    return (f"modelo/model.onnx: opset {rv['opset']}, {rv['entrada']} → {rv['salida']} · exportado otra vez con {c['EXPORTADOR']}: opset {otro['opset']} · "
            f"paridad en 4 fotos: {p['batch1']['dmax']:.1e} ≤ {c['PARIDAD_DMAX']}")


def check_listo() -> str:
    c = caso()
    labels = c["CLASES_GRUESAS"]
    cm = modulo("comparar")
    exige(COMPARACION.exists(), "falta comparacion.json: python pipeline/comparar.py")
    k = json.loads(COMPARACION.read_text())
    hoy = {"escalera": sha256_de(ESCALERA), **{n: sha256_de(p) for n, p in CAPTURAS.items()}}
    for n in ("escalera.txt", "captura.txt"):
        if (MAC / n).exists():
            hoy[f"mac-{n}"] = sha256_de(MAC / n)
    for x, v in hoy.items():
        exige(k["huellas"].get(x) == v, lambda: f"comparacion.json no es de lo que hay hoy: la huella de «{x}» cambió ({str(k['huellas'].get(x))[:12]}… → {v[:12]}…). "
                                                "¿Cuál captura vale? Las viejas están en entrada/anteriores/. Con la buena en su lugar: python pipeline/comparar.py")
    leer = lambda p: secciones(leer_texto(p))  # noqa: E731
    r = sin_hacer(cm.comparar, cm.escalera(leer(ESCALERA)), {n: cm.entrenamiento(leer(p)) for n, p in CAPTURAS.items()},
                  cm.escalera(leer(MAC / "escalera.txt")) if (MAC / "escalera.txt").exists() else None,
                  cm.entrenamiento(leer(MAC / "captura.txt")) if (MAC / "captura.txt").exists() else None, c)
    exige({x: k[x] for x in r} == r, "comparacion.json no es lo que da comparar.py hoy (¿cambió caso.env?): python pipeline/comparar.py")
    exp = json.loads((MODELO / "export.json").read_text()) if (MODELO / "export.json").exists() else None
    exige(exp, "falta modelo/export.json: python pipeline/exportar.py")
    for n in ("onnx", "labels", "preprocesado", "paridad"):
        f = MODELO / ("model.onnx" if n == "onnx" else f"{n}.json")
        exige(f.exists() and sha256_de(f) == exp[f"{n}_sha256"], f"modelo/{f.name} no es el que dejó exportar.py (otra huella): python pipeline/exportar.py")
    pesos = RAIZ / exp["pesos"]
    exige(pesos.exists() and sha256_de(pesos) == exp["pesos_sha256"], f"modelo/ salió de un {exp['pesos']} que ya no es el mismo: python pipeline/exportar.py")
    for n in ("laptop-fp16", "laptop-fp32"):
        if (CORRIDAS / n / "pesos.pt").exists() and exp["pesos"] == "corridas/mac/pesos.pt":
            raise Falla(f"ya trajiste corridas/{n}/pesos.pt, y modelo/ sigue saliendo del ensayo de la Mac: python pipeline/exportar.py")
    cadena = {"caso.env": labels, "datos/labels.json": json.loads(LABELS.read_text()) if LABELS.exists() else None,
              "modelo/labels.json": json.loads((MODELO / "labels.json").read_text())}
    import torch

    cadena[exp["pesos"]] = torch.load(pesos, map_location="cpu", weights_only=True)["meta"]["labels"]
    malos = [n for n, v in cadena.items() if v != cadena[exp["pesos"]]]
    exige(not malos, lambda: f"las clases no están en el mismo orden en {', '.join(malos)} que en {exp['pesos']} (con el que se entrenó): "
                             f"{cadena[malos[0]][:3]}… contra {cadena[exp['pesos']][:3]}…. La salida k del modelo es la clase k de SU lista: "
                             "si la lista cambia de orden, la Jetson diría Apple donde hay Juice, sin ningún error")
    de = "con MUESTRAS de la laptop" if k["muestra"] else "tu laptop"
    modelo_de = "del ensayo de la Mac (pocas fotos: no es el modelo del caso)" if exp["entrenado"]["subconjunto"] else f"de la corrida {exp['entrenado']['precision']} de {exp['entrenado']['dispositivo']}"
    rec = k["recomendado"]
    return f"{de}: {rec['precision'].upper()} con batch {rec['batch']} · modelo/ (opset {exp['opset']}) {modelo_de} · 13 clases en el mismo orden en todos lados"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "datos": check_datos, "paso": check_paso,
          "epoca": check_epoca, "escalera": check_escalera, "mac": check_mac, "comparar": check_comparar, "exportar": check_exportar, "listo": check_listo}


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
