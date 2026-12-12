"""Pasos 3 a 6: ajustar la ResNet-50 del caso (fine-tuning) en FP32 o en FP16 mixto, con acumulación de gradientes, y la
escalera de batches. Corre igual en tu Mac (MPS o CPU) y en la laptop (CUDA, dentro del contenedor que lanza laptop/entrenar.sh).

    python pipeline/entrenar.py escalera --dispositivo mps --batches 8,16,32 --salida corridas/mac/escalera.txt
    python pipeline/entrenar.py entrenar --dispositivo mps --precision fp32 --batch 16 --subconjunto 16 --epocas 2 --salida corridas/mac
    (en la laptop: bash ~/dojo/entrenar/laptop/entrenar.sh escalera | fp32 | fp16 | acum)

Contrato (lo que escribes: construir, escalador, paso, epoca, evaluar y escalera; lo demás viene hecho):
- construir(clases, pesos): la ResNet-50 de torchvision con los pesos de ImageNet `pesos` (o None: sin pesos, para pruebas), y
  su capa final (fc, 2048 → 1000) cambiada por una nueva de 2048 → `clases`. Todo se entrena: no se congela nada.
- escalador(precision, dispositivo): un torch.amp.GradScaler, prendido solo en fp16. En fp32 queda apagado: scale() devuelve la
  pérdida tal cual y step() es un optimizer.step() normal. Así paso() es el mismo código en las dos precisiones.
- paso(modelo, x, y, opt, esc, precision, acumular, i, dtype=torch.float16) → (pérdida, estado). El micro-paso i (desde 0):
  forward y pérdida dentro de torch.autocast(dtype) si precision es fp16; la pérdida dividida entre `acumular`;
  backward con esc.scale(...). Cada `acumular` micro-pasos (cuando (i + 1) % acumular == 0): esc.step(opt), esc.update() y
  opt.zero_grad(set_to_none=True). Devuelve la pérdida SIN dividir (float, puede ser nan o inf) y el estado: «acumula» (todavía
  no toca), «paso» (el optimizador se movió) o «saltado» (el escalador vio inf o NaN en los gradientes, no movió los pesos y
  bajó su escala: se nota porque la escala después de update() es menor que antes).
- epoca(modelo, cargador, opt, esc, precision, acumular, dispositivo, dtype) → {perdida, fotos_s, segundos, pasos, saltados,
  no_finitas, escala}: una vuelta al cargador con modelo.train(). fotos_s = fotos ÷ segundos, con el reloj después de
  sincronizar el dispositivo (la GPU trabaja en paralelo con Python). no_finitas = micro-pasos con la pérdida nan o inf.
  Si el número de batches no es múltiplo de `acumular`, el último paso se da con lo que se juntó (no se tira).
- evaluar(modelo, cargador, precision, dispositivo, n_clases, dtype) → {exactitud, por_clase: [aciertos, total] por label,
  matriz: n_clases × n_clases (real × predicha)}: modelo.eval() y torch.inference_mode(), con autocast si es fp16.
- escalera(modelo, opt, precision, batches, dispositivo, lado, clases, dtype) → {filas, oom}: para cada batch, fotos al azar
  (no del disco: se mide la GPU, no el disco), 3 pasos completos y el reloj en los 2 últimos. Cada fila: batch, fotos_s y la
  memoria de memoria(). Se detiene en el primer torch.OutOfMemoryError: oom = {batch, mensaje} (o None si nada se llenó).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

import torch
import torchvision
from torch import nn

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAB_ENTRENAMIENTO, CAB_ESCALERA, LABELS, MANIFEST, MIB, caso, dataset_dir, sha256_de  # noqa: E402
from mundo.preprocess import aumentar, preprocess  # noqa: E402

DTYPES = {"float16": torch.float16, "bfloat16": torch.bfloat16}


# ---------------------------------------------------------------- lo que escribes
def construir(clases: int, pesos: str | None) -> nn.Module:
    modelo = torchvision.models.resnet50(weights=pesos)       # «IMAGENET1K_V2»: se bajan la primera vez (97.8 MB)
    modelo.fc = nn.Linear(modelo.fc.in_features, clases)      # la capa final nueva, con sus pesos al azar
    return modelo


def escalador(precision: str, dispositivo: str) -> torch.amp.GradScaler:
    return torch.amp.GradScaler(dispositivo, enabled=precision == "fp16")


def paso(modelo, x, y, opt, esc, precision: str, acumular: int, i: int, dtype=torch.float16) -> tuple[float, str]:
    disp = x.device.type
    with torch.autocast(disp, dtype=dtype, enabled=precision == "fp16"):
        perdida = nn.functional.cross_entropy(modelo(x), y)  # dentro de autocast: las convoluciones van en FP16
    esc.scale(perdida / acumular).backward()                  # los gradientes se SUMAN en .grad hasta el zero_grad
    if (i + 1) % acumular:
        return perdida.item(), "acumula"
    antes = esc.get_scale()
    esc.step(opt)                                             # desescala los gradientes; si hay inf o NaN, no mueve nada
    esc.update()                                              # sin inf: la escala crece de vez en cuando; con inf: se baja a la mitad
    opt.zero_grad(set_to_none=True)
    return perdida.item(), "saltado" if esc.get_scale() < antes else "paso"


def epoca(modelo, cargador, opt, esc, precision: str, acumular: int, dispositivo: str, dtype=torch.float16) -> dict:
    modelo.train()
    opt.zero_grad(set_to_none=True)
    total = fotos = pasos = saltados = no_finitas = 0
    perdidas = []
    n = len(cargador)
    sincronizar(dispositivo)
    t = time.perf_counter()
    for i, (x, y) in enumerate(cargador):
        x, y = x.to(dispositivo, non_blocking=True), y.to(dispositivo, non_blocking=True)
        ultimo = i == n - 1
        # el último batch cierra el paso aunque no complete `acumular`: se finge que es el último micro-paso del grupo
        j = acumular - 1 if ultimo and (i + 1) % acumular else i
        p, estado = paso(modelo, x, y, opt, esc, precision, acumular, j, dtype)
        fotos += len(y)
        total += 1
        if p == p and abs(p) != float("inf"):
            perdidas.append(p)
        else:
            no_finitas += 1
        pasos += estado == "paso"
        saltados += estado == "saltado"
    sincronizar(dispositivo)
    seg = time.perf_counter() - t
    return {"perdida": sum(perdidas) / len(perdidas) if perdidas else float("nan"), "fotos_s": fotos / seg, "segundos": seg,
            "pasos": pasos, "saltados": saltados, "no_finitas": no_finitas, "escala": esc.get_scale() if esc.is_enabled() else 1.0}


def evaluar(modelo, cargador, precision: str, dispositivo: str, n_clases: int, dtype=torch.float16) -> dict:
    modelo.eval()
    matriz = [[0] * n_clases for _ in range(n_clases)]
    with torch.inference_mode(), torch.autocast(torch.device(dispositivo).type, dtype=dtype, enabled=precision == "fp16"):
        for x, y in cargador:
            pred = modelo(x.to(dispositivo)).argmax(1).cpu()
            for r, p in zip(y.tolist(), pred.tolist()):
                matriz[r][p] += 1
    por_clase = [[matriz[k][k], sum(matriz[k])] for k in range(n_clases)]
    total = sum(t for _, t in por_clase)
    return {"exactitud": sum(a for a, _ in por_clase) / total if total else float("nan"), "por_clase": por_clase, "matriz": matriz}


def escalera(modelo, opt, precision: str, batches: list[int], dispositivo: str, lado: int, clases: int, dtype=torch.float16) -> dict:
    modelo.train()
    esc = escalador(precision, torch.device(dispositivo).type)
    filas, oom = [], None
    for b in batches:
        x = y = None
        vaciar(dispositivo)
        try:
            x = torch.randn(b, 3, lado, lado, device=dispositivo)
            y = torch.randint(0, clases, (b,), device=dispositivo)
            finita = True
            for k in range(3):
                if k == 1:
                    reiniciar_pico(dispositivo)
                    sincronizar(dispositivo)
                    t = time.perf_counter()
                p, _ = paso(modelo, x, y, opt, esc, precision, 1, 0, dtype)
                finita = finita and p == p and abs(p) != float("inf")
            sincronizar(dispositivo)
            filas.append({"batch": b, "fotos_s": 2 * b / (time.perf_counter() - t), **memoria(dispositivo), "perdida_finita": finita})
        except torch.OutOfMemoryError as e:
            oom = {"batch": b, "mensaje": " ".join(str(e).split())}
            break
        finally:
            x = y = None
            opt.zero_grad(set_to_none=True)
    vaciar(dispositivo)
    return {"filas": filas, "oom": oom}


# ---------------------------------------------------------------- lo que viene hecho
def sincronizar(dispositivo: str) -> None:
    """Espera a que la GPU termine lo encargado (si no, el reloj mide solo el encargo)."""
    tipo = torch.device(dispositivo).type
    if tipo == "cuda":
        torch.cuda.synchronize()
    elif tipo == "mps":
        torch.mps.synchronize()


def reiniciar_pico(dispositivo: str) -> None:
    if torch.device(dispositivo).type == "cuda":
        torch.cuda.reset_peak_memory_stats()


def vaciar(dispositivo: str) -> None:
    import gc

    gc.collect()
    tipo = torch.device(dispositivo).type
    if tipo == "cuda":
        torch.cuda.empty_cache()
    elif tipo == "mps":
        torch.mps.empty_cache()


def memoria(dispositivo: str) -> dict:
    """En MiB. CUDA: lo de tus tensores (allocated), su pico, lo que apartó PyTorch (reserved), su pico, y lo usado en TODA la GPU
    (Windows y el contexto de CUDA incluidos). MPS solo dice lo de tus tensores y lo que el driver apartó: sin picos (nd).
    En la CPU, nada (nd)."""
    tipo = torch.device(dispositivo).type
    if tipo == "cuda":
        libre, total = torch.cuda.mem_get_info()
        return {"max_allocated_mib": torch.cuda.max_memory_allocated() / MIB, "max_reserved_mib": torch.cuda.max_memory_reserved() / MIB,
                "usado_mib": (total - libre) / MIB, "total_mib": total / MIB}
    if tipo == "mps":
        return {"max_allocated_mib": None, "max_reserved_mib": torch.mps.driver_allocated_memory() / MIB, "usado_mib": None, "total_mib": None}
    return {"max_allocated_mib": None, "max_reserved_mib": None, "usado_mib": None, "total_mib": None}


class Fotos(torch.utils.data.Dataset):
    """Las fotos de una parte del manifest (train, val o test): bytes del disco → preprocess() (o aumentar() al entrenar).
    Cada índice llega como (i, vuelta) desde Orden: el recorte al azar depende de la foto y de la época, y sale igual con la
    misma semilla, aunque lo calcule otro proceso (los workers del DataLoader son copias que no ven lo que cambia aquí)."""

    def __init__(self, filas: list[dict], raiz: Path, entrenar: bool, semilla: int):
        self.filas, self.raiz, self.entrenar, self.semilla = filas, raiz, entrenar, semilla

    def __len__(self):
        return len(self.filas)

    def __getitem__(self, k):
        i, vuelta = k
        f = self.filas[i]
        data = (self.raiz / "dataset" / f["ruta"]).read_bytes()
        x = aumentar(data, random.Random(f"{self.semilla}-{vuelta}-{i}")) if self.entrenar else preprocess(data)
        return torch.from_numpy(x), int(f["label"])


class Orden(torch.utils.data.Sampler):
    """El orden de las fotos de cada época, en el proceso principal: barajado con la semilla y la época (o en orden, al evaluar)."""

    def __init__(self, n: int, barajar: bool, semilla: int):
        self.n, self.barajar, self.semilla, self.vuelta = n, barajar, semilla, 0

    def __iter__(self):
        idx = list(range(self.n))
        if self.barajar:
            random.Random(f"{self.semilla}-orden-{self.vuelta}").shuffle(idx)
        return iter([(i, self.vuelta) for i in idx])

    def __len__(self):
        return self.n


def partes(subconjunto: int | None) -> dict[str, list[dict]]:
    """El manifest de datos.py, por parte; con subconjunto, solo las primeras N fotos de cada clase en cada parte."""
    with open(MANIFEST) as f:
        filas = list(csv.DictReader(f))
    out = {}
    for p in ("train", "val", "test"):
        xs = [r for r in filas if r["parte"] == p]
        if subconjunto:
            cuenta: dict[str, int] = {}
            pocas = []
            for r in xs:
                if cuenta.get(r["label"], 0) < subconjunto:
                    cuenta[r["label"]] = cuenta.get(r["label"], 0) + 1
                    pocas.append(r)
            xs = pocas
        out[p] = xs
    return out


def versiones(dispositivo: str) -> list[str]:
    out = [f"python={platform.python_version()}", f"torch={torch.__version__}", f"torchvision={torchvision.__version__}", f"dispositivo={dispositivo}"]
    tipo = torch.device(dispositivo).type
    if tipo == "cuda":
        p = torch.cuda.get_device_properties(0)
        out += [f"cuda={torch.version.cuda}", f"cudnn={torch.backends.cudnn.version()}", f"gpu={p.name}", f"cc={p.major}.{p.minor}",
                f"total_mib={p.total_memory / MIB:.1f}"]
    elif tipo == "mps":
        import subprocess

        chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip() or platform.machine()
        out += [f"gpu={chip} (MPS)", f"macos={platform.mac_ver()[0]}"]
    else:
        out += [f"gpu=ninguna (CPU {platform.machine()})"]
    return out


def fmt(v) -> str:
    if v is None:
        return "nd"
    if isinstance(v, bool):
        return "sí" if v else "no"
    return f"{v:.1f}" if isinstance(v, float) else str(v)


def cabecera(tipo: str) -> list[str]:
    cab = CAB_ESCALERA if tipo == "escalera" else CAB_ENTRENAMIENTO
    out = [f"{cab} | {datetime.now().astimezone().isoformat(timespec='seconds')} | {socket.gethostname()}", "", "### windows"]
    out.append(os.environ.get("SMI_WINDOWS", "[sin nvidia-smi de Windows: no es la laptop]").strip() or "[nvidia-smi.exe no respondió]")
    return out


def main() -> None:
    c = caso()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modo", choices=["escalera", "entrenar"])
    ap.add_argument("--dispositivo", default="cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
    ap.add_argument("--precision", choices=["fp32", "fp16"], default="fp32")
    ap.add_argument("--batch", type=int)
    ap.add_argument("--acumular", type=int, default=1)
    ap.add_argument("--epocas", type=int, default=c["EPOCAS"])
    ap.add_argument("--subconjunto", type=int, help="N fotos por clase en cada parte (el ensayo de la Mac)")
    ap.add_argument("--batches", help="la escalera, «16,32,48» (si no, ESCALERA de caso.env)")
    ap.add_argument("--precisiones", default="fp32,fp16")
    ap.add_argument("--sin-pesos", action="store_true", help="sin bajar los pesos de ImageNet (solo para la escalera: la memoria es la misma)")
    ap.add_argument("--salida", required=True, help="escalera: el archivo de la captura; entrenar: la carpeta de la corrida")
    a = ap.parse_args()
    if torch.device(a.dispositivo).type == "cuda" and not torch.cuda.is_available():
        sys.exit("torch.cuda.is_available() es False: el contenedor no ve la GPU (¿--gpus all? ¿el Toolkit de la estación 2?)")
    dtype = DTYPES[c["DTYPE_MIXTO"]]
    labels = c["CLASES_GRUESAS"]
    torch.manual_seed(c["SEMILLA"])
    out = cabecera(a.modo) + ["### versiones", *versiones(a.dispositivo)]
    salida = Path(a.salida)

    def soltar() -> None:
        print("\n".join(out), flush=True)

    if a.modo == "escalera":
        batches = [int(b) for b in a.batches.split(",")] if a.batches else c["ESCALERA"]
        out.append(f"modelo={c['MODELO']} lado={c['LADO']} clases={len(labels)} optimizador={c['OPTIMIZADOR']} dtype_mixto={c['DTYPE_MIXTO']} pesos={'ninguno' if a.sin_pesos else c['PESOS']}")
        for prec in a.precisiones.split(","):
            vaciar(a.dispositivo)
            modelo = construir(len(labels), None if a.sin_pesos else c["PESOS"]).to(a.dispositivo)
            opt = torch.optim.AdamW(modelo.parameters(), lr=c["LR"])
            r = escalera(modelo, opt, prec, batches, a.dispositivo, c["LADO"], len(labels), dtype)
            out += [f"### {prec}", "batch,fotos_s,max_allocated_mib,max_reserved_mib,usado_mib,total_mib,perdida_finita"]
            out += [",".join(fmt(f[k]) for k in ("batch", "fotos_s", "max_allocated_mib", "max_reserved_mib", "usado_mib", "total_mib", "perdida_finita")) for f in r["filas"]]
            out += [f"### {prec}-oom", f"batch={r['oom']['batch']}" if r["oom"] else "batch=ninguno"]
            if r["oom"]:
                out.append(f"mensaje={r['oom']['mensaje']}")
            del modelo, opt
        out.append("### fin")
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text("\n".join(out) + "\n")
        return soltar()

    # entrenar
    if not MANIFEST.exists() or json.loads(LABELS.read_text()) != labels:
        sys.exit("falta datos/manifest.csv, o datos/labels.json no es el orden de CLASES_GRUESAS: python pipeline/datos.py")
    batch = a.batch or c["BATCH_FP16" if a.precision == "fp16" else "BATCH_FP32"]
    ps = partes(a.subconjunto)
    raiz = dataset_dir(c)
    tipo = torch.device(a.dispositivo).type
    workers = c["WORKERS"]
    hacer = lambda p, ent: torch.utils.data.DataLoader(  # noqa: E731
        Fotos(ps[p], raiz, ent, c["SEMILLA"]), batch_size=batch, sampler=Orden(len(ps[p]), ent, c["SEMILLA"]), num_workers=workers,
        pin_memory=tipo == "cuda", persistent_workers=workers > 0)
    cargas = {"train": hacer("train", True), "val": hacer("val", False), "test": hacer("test", False)}
    out += ["### config", f"modo=entrenar precision={a.precision} dtype_mixto={c['DTYPE_MIXTO'] if a.precision == 'fp16' else 'no'} batch={batch} "
            f"acumular={a.acumular} batch_efectivo={batch * a.acumular} epocas={a.epocas} lr={c['LR']} optimizador={c['OPTIMIZADOR']} pesos={c['PESOS']} "
            f"workers={workers} semilla={c['SEMILLA']} subconjunto={a.subconjunto or 'no'}",
            f"fotos train={len(ps['train'])} val={len(ps['val'])} test={len(ps['test'])} manifest_sha256={sha256_de(MANIFEST)}",
            f"labels={','.join(labels)}"]
    modelo = construir(len(labels), c["PESOS"]).to(a.dispositivo)
    opt = torch.optim.AdamW(modelo.parameters(), lr=c["LR"])
    esc = escalador(a.precision, tipo)
    out += ["### epocas", "epoca,perdida,exactitud_val,fotos_s,segundos,pasos,saltados,no_finitas,escala,max_allocated_mib,max_reserved_mib"]
    reiniciar_pico(a.dispositivo)
    t0 = time.perf_counter()
    for n in range(1, a.epocas + 1):
        cargas["train"].sampler.vuelta = n
        e = epoca(modelo, cargas["train"], opt, esc, a.precision, a.acumular, a.dispositivo, dtype)
        v = evaluar(modelo, cargas["val"], a.precision, a.dispositivo, len(labels), dtype)
        m = memoria(a.dispositivo)
        out.append(",".join(fmt(x) for x in (n, f"{e['perdida']:.4f}", f"{v['exactitud']:.4f}", e["fotos_s"], e["segundos"], e["pasos"],
                                              e["saltados"], e["no_finitas"], e["escala"], m["max_allocated_mib"], m["max_reserved_mib"])))
        print(out[-1], file=sys.stderr, flush=True)
    r = evaluar(modelo, cargas["test"], a.precision, a.dispositivo, len(labels), dtype)
    out += ["### prueba", f"exactitud={r['exactitud']:.4f} fotos={sum(t for _, t in r['por_clase'])} minutos_total={(time.perf_counter() - t0) / 60:.1f}",
            "clase,aciertos,total"]
    out += [f"{labels[k]},{a_},{t_}" for k, (a_, t_) in enumerate(r["por_clase"])]
    out += ["### confusiones", "real,predicha,n"]
    pares = sorted(((r["matriz"][i][j], i, j) for i in range(len(labels)) for j in range(len(labels)) if i != j and r["matriz"][i][j]), reverse=True)
    out += [f"{labels[i]},{labels[j]},{n_}" for n_, i, j in pares[:8]]
    salida.mkdir(parents=True, exist_ok=True)
    meta = {"labels": labels, "modelo": c["MODELO"], "pesos_base": c["PESOS"], "precision": a.precision, "batch": batch, "acumular": a.acumular,
            "epocas": a.epocas, "subconjunto": a.subconjunto, "dispositivo": a.dispositivo, "manifest_sha256": sha256_de(MANIFEST),
            "exactitud_prueba": r["exactitud"], "torch": str(torch.__version__)}
    torch.save({"state_dict": {k: v.detach().cpu() for k, v in modelo.state_dict().items()}, "meta": meta}, salida / "pesos.pt")
    (salida / "labels.json").write_text(json.dumps(labels, ensure_ascii=False) + "\n")
    out += ["### pesos", f"archivo=pesos.pt sha256={sha256_de(salida / 'pesos.pt')} bytes={(salida / 'pesos.pt').stat().st_size}", "### fin"]
    (salida / "captura.txt").write_text("\n".join(out) + "\n")
    (salida / "metricas.json").write_text(json.dumps({**meta, "pesos_sha256": sha256_de(salida / "pesos.pt")}, ensure_ascii=False, indent=2) + "\n")
    soltar()


if __name__ == "__main__":
    main()
