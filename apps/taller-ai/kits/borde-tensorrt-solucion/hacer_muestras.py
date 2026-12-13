"""Escribe las MUESTRAS del kit (kits/borde-tensorrt/mundo/muestras/ y entrada/): capturas con la forma exacta de las de
capacidades.py, preparar.sh, construir.sh, medir.sh y evaluar.py, y el contrato de muestra de la estación 4. No son de
ninguna Jetson: sus números son del kit, y su cabecera lo dice («MUESTRA del kit»). Las líneas que sí siguen textos reales
(el log de trtexec 8.2.1, tegrastats, nvpmodel, nv_tegra_release, la salida de apt y pip) tienen sus fuentes en
mundo/muestras/LEEME.md.

    python3 hacer_muestras.py

Las cuentas de la muestra (no son mediciones): ResNet-50 hace ≈ 4.1 GFLOP por foto, ≈ 2.6 veces GoogLeNet, que en el log
real del foro de NVIDIA (Jetson Nano 4 GB, JetPack 4.6.1, FP32) dio 47.7 qps → FP32 ≈ 18 qps; NVIDIA publica 36 FPS en FP16
→ la muestra pone 33.6. El preprocesado en la Jetson (≈ 14 ms) es un supuesto: el kit lo midió en 1.5 ms en una Mac M4
dentro de Docker; un Cortex-A57 a 1.43 GHz es varias veces más lento.
"""
import csv
import hashlib
import json
import math
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-tensorrt"
A4 = SOL.parent / "gpu-casa-entrenar"
M = KIT / "mundo" / "muestras"
MUESTRA = "MUESTRA del kit"
HOST = "jetson-dojo"
HOME = "/home/dojo"
TRTEXEC = "/usr/src/tensorrt/bin/trtexec"
INICIO = datetime(2026, 12, 12, 11, 0, 0)
CLASES = None  # se lee de la estación 4


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S-06:00")


def sha(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def leer_env(p):
    out = {}
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


# ---------------------------------------------------------------- tegrastats y nvpmodel (la forma de B1 y del foro)
def tegra(rng, n, *, ram0, ram1, gpu_pct, gpu_mhz=921, cpu_on=4, cpu_mhz=1479, temp0=31.0, temp1=44.0, swap=0, potencia=(4200, 6400)):
    out = []
    for i in range(n):
        f = i / max(1, n - 1)
        ram = int(ram0 + (ram1 - ram0) * min(1, f * 3) + rng.randint(-12, 12))
        cpus = []
        for c in range(4):
            if c >= cpu_on:
                cpus.append("off")
            else:
                p = rng.randint(55, 100) if c == 0 else rng.randint(2, 18)
                cpus.append(f"{p}%@{cpu_mhz}")
        g = max(0, min(99, gpu_pct + rng.randint(-3, 0))) if gpu_pct else rng.randint(0, 4)
        t = temp0 + (temp1 - temp0) * (1 - math.exp(-3 * f))
        pin = int(potencia[0] + (potencia[1] - potencia[0]) * (g / 99) + rng.randint(-60, 60))
        pgpu = int((pin - 1900) * 0.62) if g else rng.randint(0, 40)
        pcpu = int(pin * 0.17)
        out.append(f"RAM {ram}/3956MB (lfb {rng.randint(60, 180)}x4MB) SWAP {swap}/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) "
                   f"CPU [{','.join(cpus)}] EMC_FREQ 0%@1600 GR3D_FREQ {g}%@{gpu_mhz} APE 25 PLL@{t - 2:.1f}C CPU@{t:.1f}C "
                   f"PMIC@50C GPU@{t - 1.5:.1f}C AO@{t + 5:.1f}C thermal@{t - 1:.2f}C POM_5V_IN {pin}/{pin - 40} POM_5V_GPU {pgpu}/{pgpu - 20} "
                   f"POM_5V_CPU {pcpu}/{pcpu - 5}")
    return out


NV_MAXN = ["NVPM WARN: fan mode is not set!", "NV Power Mode: MAXN", "0"]
NV_5W = ["NVPM WARN: fan mode is not set!", "NV Power Mode: 5W", "1"]


def memoria(disp_mib, swapfree_mib=1978):
    return [f"MemTotal:        4050944 kB", f"MemAvailable:    {disp_mib * 1024 + 412} kB", "SwapTotal:       2025472 kB",
            f"SwapFree:        {swapfree_mib * 1024 + 512} kB"]


# ---------------------------------------------------------------- el log de trtexec 8.2.1
class Log:
    def __init__(self, t):
        self.t, self.l = t, []

    def avanza(self, s):
        self.t += timedelta(seconds=s)

    def _p(self, nivel, msg):
        self.l.append(f"[{self.t.strftime('%m/%d/%Y-%H:%M:%S')}] [{nivel}] {msg}")

    def i(self, msg=""):
        self._p("I", msg)

    def w(self, msg):
        self._p("W", msg)

    def e(self, msg):
        self._p("E", msg)


def opciones(lg, *, cmd_build, precision, onnx, engine_guardar="", engine_cargar="", workspace=16, calib="", warmup=200, duracion=3,
             skip=False, avg=10, percentil=99):
    I = lg.i
    I("=== Model Options ===")
    if onnx:
        I("Format: ONNX"); I(f"Model: {onnx}")
    else:
        I("Format: *"); I("Model: ")
    I("Output:")
    I("=== Build Options ===")
    I("Max batch: explicit batch"); I(f"Workspace: {workspace} MiB"); I("minTiming: 1"); I("avgTiming: 8")
    I(f"Precision: {precision}"); I(f"Calibration: {calib}"); I("Refit: Disabled"); I("Sparsity: Disabled"); I("Safe mode: Disabled")
    I("DirectIO mode: Disabled"); I("Restricted mode: Disabled"); I(f"Save engine: {engine_guardar}"); I(f"Load engine: {engine_cargar}")
    I("Profiling verbosity: 0"); I("Tactic sources: Using default tactic sources"); I("timingCacheMode: local"); I("timingCacheFile: ")
    I("Input(s)s format: fp32:CHW"); I("Output(s)s format: fp32:CHW")
    I("Input build shape: input=1x3x224x224+1x3x224x224+1x3x224x224"); I("Input calibration shapes: model")
    I("=== System Options ==="); I("Device: 0"); I("DLACore: "); I("Plugins:")
    I("=== Inference Options ==="); I("Batch: Explicit"); I("Input inference shape: input=1x3x224x224"); I("Iterations: 10")
    I(f"Duration: {duracion}s (+ {warmup}ms warm up)"); I("Sleep time: 0ms"); I("Idle time: 0ms"); I("Streams: 1"); I("ExposeDMA: Disabled")
    I("Data transfers: Enabled"); I("Spin-wait: Disabled"); I("Multithreading: Disabled"); I("CUDA Graph: Disabled")
    I("Separate profiling: Disabled"); I("Time Deserialize: Disabled"); I("Time Refit: Disabled")
    I(f"Skip inference: {'Enabled' if skip else 'Disabled'}"); I("Inputs:")
    I("=== Reporting Options ==="); I("Verbose: Disabled"); I(f"Averages: {avg} inferences"); I(f"Percentile: {percentil}")
    I("Dump refittable layers:Disabled"); I("Dump output: Disabled"); I("Profile: Disabled"); I("Export timing to JSON file: ")
    I("Export output to JSON file: "); I("Export profile to JSON file: "); I("")
    I("=== Device Information ==="); I("Selected Device: NVIDIA Tegra X1"); I("Compute Capability: 5.3"); I("SMs: 1")
    I("Compute Clock Rate: 0.9216 GHz"); I("Device Global Memory: 3964 MiB"); I("Shared Memory per SM: 64 KiB")
    I("Memory Bus Width: 64 bits (ECC disabled)"); I("Memory Clock Rate: 0.01275 GHz"); I(""); I("TensorRT version: 8.2.1")


def capas(nodos):
    """Las capas fusionadas como las lista TensorRT (Conv + Relu, Conv + Add + Relu) a partir de los nodos del ONNX de la 4."""
    out, i = [], 0
    while i < len(nodos):
        n, op = nodos[i]
        if op == "Conv" and i + 1 < len(nodos) and nodos[i + 1][1] == "Relu":
            out.append(f"{n} + {nodos[i + 1][0]}"); i += 2
        elif op == "Conv" and i + 2 < len(nodos) and nodos[i + 1][1] == "Conv" and nodos[i + 2][1] == "Add":
            out.append(nodos[i + 1][0]); out.append(f"{n} + {nodos[i + 2][0]} + {nodos[i + 3][0]}"); i += 4
        elif op == "Conv" and i + 1 < len(nodos) and nodos[i + 1][1] == "Add":
            out.append(f"{n} + {nodos[i + 1][0]} + {nodos[i + 2][0]}"); i += 3
        elif op == "Flatten":
            out.append(f"{n}"); i += 1
        elif op == "Gemm":
            out.append(f"{n}"); out.append(f"(Unnamed Layer* {len(nodos) + 6}) [Shuffle]"); i += 1
        else:
            out.append(n); i += 1
    return out


def nodos_resnet():
    """Los nombres de nodos del exportador clásico de PyTorch para una ResNet-50 (los del model.onnx de la estación 4)."""
    out = [("/conv1/Conv", "Conv"), ("/relu/Relu", "Relu"), ("/maxpool/MaxPool", "MaxPool")]
    for capa, bloques in ((1, 3), (2, 4), (3, 6), (4, 3)):
        for b in range(bloques):
            p = f"/layer{capa}/layer{capa}.{b}"
            out += [(f"{p}/conv1/Conv", "Conv"), (f"{p}/relu/Relu", "Relu"), (f"{p}/conv2/Conv", "Conv"), (f"{p}/relu_1/Relu", "Relu"),
                    (f"{p}/conv3/Conv", "Conv")]
            if b == 0:
                out.append((f"{p}/downsample/downsample.0/Conv", "Conv"))
            out += [(f"{p}/Add", "Add"), (f"{p}/relu_2/Relu", "Relu")]
    return out + [("/avgpool/GlobalAveragePool", "GlobalAveragePool"), ("/Flatten", "Flatten"), ("/fc/Gemm", "Gemm")]


def construir(p, rng, *, segundos, engine_mib, engine_bytes, ram_pico, workspace=1024, t=None):
    t = t or INICIO
    onnx = f"{HOME}/dojo/modelo/model.onnx"
    eng = f"{HOME}/dojo/motores/resnet50-{p}.engine"
    bandera = {"fp32": "", "fp16": " --fp16", "int8": " --int8"}[p]
    cmd = f"{TRTEXEC} --onnx={onnx} --saveEngine={eng} --workspace={workspace} --shapes=input:1x3x224x224 --buildOnly{bandera}"
    lg = Log(t + timedelta(seconds=2))
    lg.l.append(f"&&&& RUNNING TensorRT.trtexec [TensorRT v8201] # {cmd}")
    opciones(lg, cmd_build=cmd, precision={"fp32": "FP32", "fp16": "FP32+FP16", "int8": "FP32+INT8"}[p], onnx=onnx, engine_guardar=eng,
             workspace=workspace, calib="Dynamic" if p == "int8" else "", skip=True)
    lg.avanza(2)
    lg.i("[TRT] [MemUsageChange] Init CUDA: CPU +229, GPU +0, now: CPU 248, GPU 2311 (MiB)")
    lg.i("[TRT] [MemUsageSnapshot] Begin constructing builder kernel library: CPU 248 MiB, GPU 2340 MiB")
    lg.avanza(1)
    lg.i("[TRT] [MemUsageSnapshot] End constructing builder kernel library: CPU 277 MiB, GPU 2373 MiB")
    lg.i("Start parsing network model")
    lg.i("[TRT] ----------------------------------------------------------------")
    for k, v in (("Input filename:   ", onnx), ("ONNX IR version:  ", "0.0.7"), ("Opset version:    ", "13"), ("Producer name:    ", "pytorch"),
                 ("Producer version: ", "2.15.0"), ("Domain:           ", ""), ("Model version:    ", "0"), ("Doc string:       ", "")):
        lg.i(f"[TRT] {k}{v}")
    lg.i("[TRT] ----------------------------------------------------------------")
    lg.w("[TRT] onnx2trt_utils.cpp:366: Your ONNX model has been generated with INT64 weights, while TensorRT does not natively support "
         "INT64. Attempting to cast down to INT32.")
    lg.avanza(1)
    lg.i("Finish parsing network model")
    if p == "int8":
        lg.i("FP32 and INT8 precisions have been specified - more performance might be enabled by additionally specifying --fp16 or --best")
    lg.i("[TRT] ---------- Layers Running on DLA ----------")
    lg.i("[TRT] ---------- Layers Running on GPU ----------")
    for c in capas(nodos_resnet()):
        lg.i(f"[TRT] [GpuLayer] {c}")
    lg.avanza(2)
    lg.i("[TRT] [MemUsageChange] Init cuBLAS/cuBLASLt: CPU +158, GPU +157, now: CPU 532, GPU 2648 (MiB)")
    lg.avanza(1)
    lg.i("[TRT] [MemUsageChange] Init cuDNN: CPU +241, GPU +240, now: CPU 773, GPU 2888 (MiB)")
    if p == "int8":
        lg.w("[TRT] Int8 support requested on hardware without native Int8 support, performance will be negatively affected.")
    lg.i("[TRT] Local timing cache in use. Profiling results in this builder pass will not be stored.")
    lg.avanza(segundos - 14)
    lg.i("[TRT] Detected 1 inputs and 1 output network tensors.")
    lg.avanza(1)
    lg.i(f"[TRT] Total Host Persistent Memory: {rng.randint(110000, 140000)}")
    lg.i(f"[TRT] Total Device Persistent Memory: {rng.randint(800000, 1400000)}")
    lg.i("[TRT] Total Scratch Memory: 0")
    lg.i(f"[TRT] [MemUsageStats] Peak memory usage of TRT CPU/GPU memory allocators: CPU {engine_mib // 3} MiB, GPU {engine_mib + 210} MiB")
    lg.i(f"[TRT] [BlockAssignment] Algorithm ShiftNTopDown took {rng.uniform(4, 9):.5f}ms to assign 4 blocks to 57 nodes requiring "
         f"{4816896 if p == 'fp32' else 2408448} bytes.")
    lg.i(f"[TRT] Total Activation Memory: {4816896 if p == 'fp32' else 2408448}")
    lg.i("[TRT] [MemUsageChange] Init cuBLAS/cuBLASLt: CPU +0, GPU +0, now: CPU 1201, GPU 3302 (MiB)")
    lg.i("[TRT] [MemUsageChange] Init cuDNN: CPU +0, GPU +0, now: CPU 1201, GPU 3302 (MiB)")
    lg.i(f"[TRT] [MemUsageChange] TensorRT-managed allocation in building engine: CPU +0, GPU +{engine_mib}, now: CPU 0, GPU {engine_mib} (MiB)")
    lg.i(f"[TRT] [MemUsageChange] Init CUDA: CPU +0, GPU +0, now: CPU {1180 + engine_mib}, GPU 3260 (MiB)")
    lg.i(f"[TRT] Loaded engine size: {engine_mib} MiB")
    lg.i(f"[TRT] [MemUsageChange] Init cuBLAS/cuBLASLt: CPU +0, GPU +0, now: CPU {1181 + engine_mib}, GPU 3260 (MiB)")
    lg.i(f"[TRT] [MemUsageChange] Init cuDNN: CPU +0, GPU +0, now: CPU {1181 + engine_mib}, GPU 3260 (MiB)")
    lg.i(f"[TRT] [MemUsageChange] TensorRT-managed allocation in engine deserialization: CPU +0, GPU +{engine_mib}, now: CPU 0, GPU {engine_mib} (MiB)")
    construido = segundos - rng.uniform(1.1, 1.9)
    lg.i(f"Engine built in {construido:.5g} sec.")
    lg.l.append(f"&&&& PASSED TensorRT.trtexec [TensorRT v8201] # {cmd}")
    eng_sha = sha(f"muestra {p} engine")
    tg = tegra(rng, segundos // 2, ram0=1290, ram1=ram_pico, gpu_pct=72, temp0=31.5, temp1=43.0, potencia=(3400, 5600))
    disp0 = 3301
    s = [f"# construir | construir.sh v1 | {p} | {iso(t)} | host {HOST} | {MUESTRA}", "", "### onnx",
         "archivo model.onnx", "bytes 94056924", f"sha256 {ONNX_SHA}", "ir_version 7", "productor pytorch 2.15.0", "opset 13",
         "opsets ai.onnx=13", "entrada input [batch, 3, 224, 224] float32", "salida logits [batch, 13] float32", "nodos 122",
         "### memoria antes"] + memoria(disp0) + ["### nvpmodel"] + NV_MAXN + ["### comando", cmd]
    s += ["### trtexec"] + lg.l + ["### codigo", "0", "### segundos", str(segundos), "### engine", f"bytes {engine_bytes}", f"sha256 {eng_sha}",
          "### memoria despues", f"MemAvailable:    {(disp0 - 8) * 1024 + 180} kB", "SwapFree:        2025472 kB", "### tegrastats"] + tg + ["### fin"]
    return "\n".join(s) + "\n", eng_sha


def construir_alto(motivo, t):
    onnx_lineas = ["archivo model.onnx", "bytes 94056924", f"sha256 {ONNX_SHA}", "ir_version 7", "productor pytorch 2.15.0",
                   "opset 13", "opsets ai.onnx=13", "entrada input [batch, 3, 224, 224] float32", "salida logits [batch, 13] float32", "nodos 122"]
    disp = 3301
    if motivo == "opset":
        onnx_lineas = ["archivo model.onnx", "bytes 94071388", "sha256 " + sha("muestra onnx opset 18"), "ir_version 8",
                       "productor pytorch 2.15.0", "opset 18", "opsets ai.onnx=18", "entrada input [batch, 3, 224, 224] float32",
                       "salida logits [batch, 13] float32", "nodos 122",
                       "✗ el ONNX dice opset 18 y aquí se acepta hasta el 13 (TensorRT 8.2 entiende hasta el 13): exporta otra vez con "
                       "opset_version=13 y el exportador clásico (estación 4 de «Tu GPU en casa»)"]
        alto = ["opset: el ONNX no pasa la revisión de arriba (opset > 13 o el archivo no se pudo leer). No se llama a trtexec."]
    else:
        disp = 2018
        alto = [f"memoria: hay {disp} MiB disponibles y construir pide 2324 (WORKSPACE_MIB 1024 + RESERVA_CONSTRUIR_MIB 1300).",
                "¿Está el escritorio prendido (estación 1) u otro programa usando la GPU? No se llama a trtexec."]
    s = [f"# construir | construir.sh v1 | fp16 | {iso(t)} | host {HOST} | {MUESTRA}", "", "### onnx"] + onnx_lineas + \
        ["### memoria antes"] + memoria(disp, 1978) + ["### nvpmodel"] + NV_MAXN + ["### alto"] + alto + ["### fin"]
    return "\n".join(s) + "\n"


def medir(p, rng, eng_sha, engine_bytes, engine_mib, *, gpu_ms, nv=NV_MAXN, gpu_mhz=921, cpu_on=4, t=None, warmup_ms=2000, duracion=30):
    t = t or INICIO
    eng = f"{HOME}/dojo/motores/resnet50-{p}.engine"
    cmd = f"{TRTEXEC} --loadEngine={eng} --shapes=input:1x3x224x224 --warmUp={warmup_ms} --duration={duracion} --avgRuns=10 --percentile=99"
    lg = Log(t + timedelta(seconds=1))
    lg.l.append(f"&&&& RUNNING TensorRT.trtexec [TensorRT v8201] # {cmd}")
    opciones(lg, cmd_build=cmd, precision="FP32", onnx="", engine_cargar=eng, warmup=warmup_ms, duracion=duracion)
    lg.avanza(1)
    lg.i("[TRT] [MemUsageChange] Init CUDA: CPU +224, GPU +0, now: CPU 248, GPU 2302 (MiB)")
    lg.i(f"[TRT] Loaded engine size: {engine_mib} MiB")
    lg.avanza(2)
    lg.i(f"[TRT] [MemUsageChange] Init cuBLAS/cuBLASLt: CPU +158, GPU +158, now: CPU {420 + engine_mib}, GPU {2490 + engine_mib} (MiB)")
    lg.i(f"[TRT] [MemUsageChange] Init cuDNN: CPU +240, GPU +241, now: CPU {660 + engine_mib}, GPU {2731 + engine_mib} (MiB)")
    lg.i(f"[TRT] [MemUsageChange] TensorRT-managed allocation in engine deserialization: CPU +0, GPU +{engine_mib}, now: CPU 0, GPU {engine_mib} (MiB)")
    lg.i(f"Engine loaded in {rng.uniform(5.5, 7.5):.5g} sec.")
    lg.i(f"[TRT] [MemUsageChange] Init cuBLAS/cuBLASLt: CPU +0, GPU +0, now: CPU {640 + engine_mib}, GPU {2731 + engine_mib} (MiB)")
    lg.i(f"[TRT] [MemUsageChange] Init cuDNN: CPU +0, GPU +0, now: CPU {640 + engine_mib}, GPU {2731 + engine_mib} (MiB)")
    act = 5 if p != "fp16" else 2
    lg.i(f"[TRT] [MemUsageChange] TensorRT-managed allocation in IExecutionContext creation: CPU +0, GPU +{act}, now: CPU 0, GPU {engine_mib + act} (MiB)")
    lg.i("Using random values for input input")
    lg.i("Created input binding for input with dimensions 1x3x224x224")
    lg.i("Using random values for output logits")
    lg.i("Created output binding for logits with dimensions 1x13")
    lg.i("Starting inference")
    h2d, d2h, enq = 0.0907, 0.0031, 2.71
    total = gpu_ms + h2d + d2h + 0.21                     # lo que tarda una vuelta de punta a punta (sin cola: 1 stream)
    warm_n = int(warmup_ms / total)
    n = int(duracion * 1000 / total) + 1                   # trtexec sigue hasta pasar la duración
    lat = sorted(rng.gauss(gpu_ms, gpu_ms * 0.006) for _ in range(n))
    lg.avanza(warmup_ms / 1000 + duracion)
    lg.i(f"Warmup completed {warm_n} queries over {warmup_ms} ms")
    wall = n * total / 1000
    lg.i(f"Timing trace has {n} queries over {wall:.6g} s")
    lg.i("")
    lg.i("=== Trace details ===")
    lg.i("Trace averages of 10 runs:")
    for k in range(n // 10):
        g = rng.gauss(gpu_ms, gpu_ms * 0.002)
        lg.i(f"Average on 10 runs - GPU latency: {g:.6g} ms - Host latency: {g + h2d + d2h:.6g} ms (end to end {g + h2d + d2h + 0.0095:.6g} ms, "
             f"enqueue {rng.gauss(enq, 0.08):.6g} ms)")
    lg.i("")

    def est(v):
        v = sorted(v)
        return (f"min = {v[0]:.6g} ms, max = {v[-1]:.6g} ms, mean = {sum(v) / len(v):.6g} ms, median = {v[len(v) // 2]:.6g} ms, "
                f"percentile(99%) = {v[int(0.99 * len(v))]:.6g} ms")
    lg.i("=== Performance summary ===")
    lg.i(f"Throughput: {n / wall:.6g} qps")
    lg.i(f"Latency: {est([x + h2d + d2h for x in lat])}")
    lg.i(f"End-to-End Host Latency: {est([x + h2d + d2h + 0.0095 for x in lat])}")
    lg.i(f"Enqueue Time: {est([rng.gauss(enq, 0.25) for _ in lat])}")
    lg.i(f"H2D Latency: {est([rng.gauss(h2d, 0.004) for _ in lat])}")
    lg.i(f"GPU Compute Time: {est(lat)}")
    lg.i(f"D2H Latency: {est([abs(rng.gauss(d2h, 0.0006)) for _ in lat])}")
    lg.i(f"Total Host Walltime: {wall:.6g} s")
    lg.i(f"Total GPU Compute Time: {sum(lat) / 1000:.6g} s")
    lg.i("Explanations of the performance metrics are printed in the verbose logs.")
    lg.i("")
    lg.l.append(f"&&&& PASSED TensorRT.trtexec [TensorRT v8201] # {cmd}")
    temp1 = {"fp32": 47.5, "fp16": 46.0, "int8": 47.0}[p] if nv is NV_MAXN else 39.5
    tg = tegra(rng, int(duracion + warmup_ms / 1000 + 9), ram0=1310, ram1=1310 + engine_mib * 2 + 520, gpu_pct=99, gpu_mhz=gpu_mhz,
               cpu_on=cpu_on, cpu_mhz=1479 if cpu_on == 4 else 918, temp0=34.0, temp1=temp1,
               potencia=(4300, 7600) if nv is NV_MAXN else (3100, 4900))
    s = [f"# medir | medir.sh v1 | {p} | {iso(t)} | host {HOST} | {MUESTRA}", "", "### engine", f"bytes {engine_bytes}", f"sha256 {eng_sha}",
         "### nvpmodel"] + nv + ["### comando", cmd, "### trtexec"] + lg.l + ["### codigo", "0", "### tegrastats"] + tg + ["### fin"]
    return "\n".join(s) + "\n"


# ---------------------------------------------------------------- el contrato y las predicciones
def fotos_test():
    clases = {}
    with open(A4 / "mundo" / "grocery" / "classes.csv") as f:
        for r in csv.reader(f):
            if r[1].strip().isdigit():
                clases[int(r[3])] = r[2].strip()
    out = []
    for linea in (A4 / "mundo" / "grocery" / "test.txt").read_text().splitlines():
        if linea.strip():
            ruta, _, g = (x.strip() for x in linea.split(","))
            if clases[int(g)] in CLASES and "iconic" not in ruta:
                out.append({"ruta": ruta, "clase": clases[int(g)], "label": CLASES.index(clases[int(g)])})
    return out


def fotos_paridad(fotos, n=32):
    por = {}
    for f in fotos:
        por.setdefault(f["label"], []).append(f)
    out, k = [], 0
    while len(out) < n:
        for lab in sorted(por):
            if k < len(por[lab]) and len(out) < n:
                out.append(por[lab][k])
        k += 1
    return out


CONFUSIONES = {"Satsumas": ("Orange", 0.55), "Orange": ("Satsumas", 0.5), "Soy-Milk": ("Milk", 0.5), "Milk": ("Soy-Milk", 0.45),
               "Soyghurt": ("Yoghurt", 0.55), "Yoghurt": ("Soyghurt", 0.5), "Juice": ("Milk", 0.3), "Pepper": ("Tomato", 0.35),
               "Tomato": ("Pepper", 0.35), "Potato": ("Apple", 0.3), "Apple": ("Pear", 0.45), "Pear": ("Apple", 0.5), "Melon": ("Pepper", 0.3)}
TASA_ERROR = {"Satsumas": 0.13, "Orange": 0.09, "Soy-Milk": 0.07, "Milk": 0.05, "Soyghurt": 0.08, "Yoghurt": 0.07, "Juice": 0.03,
              "Pepper": 0.03, "Tomato": 0.04, "Potato": 0.03, "Apple": 0.04, "Pear": 0.06, "Melon": 0.02}


def logits_de(rng, label, *, mal=False, margen=None):
    z = [rng.gauss(-1.2, 1.1) for _ in CLASES]
    clase = CLASES[label]
    vecino = CLASES.index(CONFUSIONES[clase][0])
    if mal:
        otra = vecino if rng.random() < CONFUSIONES[clase][1] * 1.6 else rng.choice([k for k in range(len(CLASES)) if k != label])
        z[otra] = rng.uniform(5.0, 8.5)
        z[label] = z[otra] - rng.uniform(0.3, 2.5)
    elif margen is not None:                    # casi empate: aquí es donde FP16 puede cambiar la respuesta
        z[label] = rng.uniform(6.0, 8.0)
        z[vecino] = z[label] - margen
    else:
        z[label] = rng.uniform(7.5, 13.5)
        z[vecino] = max(z[vecino], z[label] - rng.uniform(3.5, 8.0))
    return z


def evaluar(p, fotos, base, rng, *, eng_sha, engine_bytes, ruido, ms_inf, paridad_ref, tensores_sha, bgr=False, limite=0, t=None):
    """base: los logits «verdaderos» FP32 de cada foto (de la muestra); p agrega su ruido; bgr cambia todo."""
    t = t or INICIO
    vistas = fotos[:limite] if limite else fotos
    rp = [f["ruta"] for f in paridad_ref["fotos"]]
    idx = {f["ruta"]: i for i, f in enumerate(fotos)}
    pred, filas, aciertos, pre, inf = {}, [], 0, [], []
    for f in vistas:
        z = [v + rng.gauss(0, ruido) for v in base[f["ruta"]]]
        if bgr:
            if rng.random() < 0.29:
                z[f["label"]] -= rng.uniform(4, 9)
            z = [v + rng.gauss(0, 1.4) for v in z]
        k = max(range(len(z)), key=lambda i: z[i])
        aciertos += int(k == f["label"])
        mp = max(8.0, rng.lognormvariate(math.log(14.2), 0.13))
        mi = ms_inf + abs(rng.gauss(0, ms_inf * 0.012)) + (rng.uniform(3, 9) if rng.random() < 0.01 else 0)
        pre.append(mp); inf.append(mi)
        filas.append(f"{f['ruta']},{f['label']},{k},{z[k]:.4f},{mp:.2f},{mi:.2f}")
        pred[f["ruta"]] = z
    lin_eng, lin_punta, lin_pre = [], [], ["ruta,dmax,dmedia"]
    for j, r in enumerate(rp):
        ref = paridad_ref["fotos"][j]["logits"]
        eng = [v + rng.gauss(0, ruido * 0.6) for v in ref]
        if bgr:
            punta = pred.get(r) or [v + rng.gauss(0, 1.4) for v in ref]
        else:
            punta = [v + rng.gauss(0, 0.12) + rng.gauss(0, ruido) for v in ref]
        lin_eng.append(json.dumps({"ruta": r, "logits": [round(v, 5) for v in eng]}))
        lin_punta.append(json.dumps({"ruta": r, "logits": [round(v, 5) for v in punta]}))
        dm = rng.uniform(0.25, 0.75) if not bgr else rng.uniform(3.6, 4.6)
        lin_pre.append(f"{r},{dm:.5f},{(rng.uniform(0.004, 0.012) if not bgr else rng.uniform(0.9, 1.3)):.6f}")
    n = len(filas)
    segundos = sum(pre) / 1000 + sum(inf) / 1000 + n * 0.0042 + 64 * 0.05
    pre_sha = sha("muestra preprocess bgr") if bgr else PREPROCESS_SHA
    cab = f"# evaluar | evaluar.py v1 | {p} | {iso(t)} | host {HOST}" + (f" | limite {limite}" if limite else "") + f" | {MUESTRA}"
    s = [cab, "", "### motor", f"archivo resnet50-{p}.engine", f"bytes {engine_bytes}", f"sha256 {eng_sha}",
         "entrada input 1x3x224x224 float32", "salida logits 1x13 float32",
         "### versiones", "python 3.6.9", "numpy 1.13.3", "pillow 8.4.0", "libjpeg 9.0 turbo=no", f"preprocess_sha256 {pre_sha}",
         "### contrato", f"onnx_sha256 {ONNX_SHA}", f"labels_sha256 {LABELS_SHA}", f"paridad_sha256 {PARIDAD_SHA}", f"tensores_sha256 {tensores_sha}",
         "### paridad_engine"] + lin_eng + ["### paridad"] + lin_punta + ["### preprocesado"] + lin_pre + \
        ["### predicciones", "ruta,label,top1,logit_top1,ms_pre,ms_inf"] + filas + \
        ["### resumen", f"fotos {n}", f"aciertos {aciertos}", f"exactitud {aciertos / n:.4f}", f"pre_ms_media {sum(pre) / n:.2f}",
         f"inf_ms_media {sum(inf) / n:.2f}", f"segundos {segundos:.1f}", "### fin"]
    return "\n".join(s) + "\n", aciertos


def capacidades(t):
    s = [f"# capacidades | capacidades.py v1 | {iso(t)} | host {HOST} | {MUESTRA}", "",
         "### tensorrt", "version 8.2.1.8",
         "### builder", "platform_has_fast_fp16 True", "platform_has_fast_int8 False", "num_DLA_cores 0",
         "### cuda", "libcudart libcudart.so", "compute_capability 5.3",
         "### modelo", "NVIDIA Jetson Nano Developer Kit",
         "### l4t", "# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022",
         "### memoria", "MemTotal:        4050944 kB", "MemAvailable:    3380612 kB", "SwapTotal:       2025472 kB", "SwapFree:        2025472 kB",
         "### nvpmodel"] + NV_MAXN + ["### python", "3.6.9 aarch64", "### fin"]
    return "\n".join(s) + "\n"


def preparar(t, foto):
    """La forma real la dio preparar.sh en un contenedor ubuntu:18.04 de ARM (2026-12-12); aquí, con el usuario dojo y TensorRT."""
    s = [f"# preparar | preparar.sh v1 | {iso(t)} | host {HOST} | {MUESTRA}", "",
         "### antes", "python 3.6.9 aarch64", "pip no está", "numpy no está", "pillow no está", "tensorrt 8.2.1.8",
         "### apt",
         "Setting up python-pip-whl (9.0.1-2.3~ubuntu1.18.04.8) ...",
         "Setting up libgfortran4:arm64 (7.5.0-3ubuntu1~18.04) ...",
         "Setting up liblapack3:arm64 (3.7.1-4ubuntu1) ...",
         "update-alternatives: using /usr/lib/aarch64-linux-gnu/lapack/liblapack.so.3 to provide /usr/lib/aarch64-linux-gnu/liblapack.so.3 "
         "(liblapack.so.3-aarch64-linux-gnu) in auto mode",
         "Setting up python3-pip (9.0.1-2.3~ubuntu1.18.04.8) ...",
         "Setting up python3-numpy (1:1.13.3-2ubuntu1) ...",
         "Processing triggers for libc-bin (2.27-3ubuntu1.6) ...",
         "Processing triggers for man-db (2.8.3-2ubuntu0.1) ...",
         "### pip",
         "Collecting pip==21.3.1",
         "  Downloading https://files.pythonhosted.org/packages/a4/6d/6463d49a933f547439d6b5b98b46af8742cc03ae83543e4d7688c2420f8b/pip-21.3.1-py3-none-any.whl (1.7MB)",
         "Installing collected packages: pip",
         "Successfully installed pip-21.3.1",
         "### pillow",
         "  Downloading Pillow-8.4.0-cp36-cp36m-manylinux_2_17_aarch64.manylinux2014_aarch64.whl (3.0 MB)",
         "Installing collected packages: Pillow",
         "Successfully installed Pillow-8.4.0",
         "### despues", "python 3.6.9 aarch64", f"pip 21.3.1 {HOME}/.local/lib/python3.6/site-packages",
         "numpy 1.13.3 /usr/lib/python3/dist-packages", f"pillow 8.4.0 {HOME}/.local/lib/python3.6/site-packages exif_transpose=si",
         "tensorrt 8.2.1.8",
         "### prueba", f"foto {foto}", "tensor 3x224x224 float32 media -0.3151 min -2.1179 max 1.6153",
         f"preprocess_sha256 {PREPROCESS_SHA}", "### fin"]
    return "\n".join(s) + "\n"


def main():
    global CLASES, ONNX_SHA, LABELS_SHA, PARIDAD_SHA, PREPROCESS_SHA
    env4 = leer_env(A4 / "caso.env")
    CLASES = [c.strip() for c in env4["CLASES_GRUESAS"].split(",")]
    PREPROCESS_SHA = leer_env(KIT / "caso.env")["PREPROCESS_SHA256"]
    rng = random.Random(20261212)
    fotos = fotos_test()
    assert len(fotos) == 1601, len(fotos)

    # el contrato de muestra (la forma exacta de lo que deja pipeline/exportar.py de la estación 4)
    cm = M / "contrato"
    shutil.rmtree(cm, ignore_errors=True)
    cm.mkdir(parents=True)
    (cm / "labels.json").write_text(json.dumps(CLASES, ensure_ascii=False) + "\n")
    shutil.copy(SOL / "receta-preprocesado.json", cm / "preprocesado.json")
    par = fotos_paridad(fotos)
    base = {}
    for f in fotos:
        clase = CLASES[f["label"]]
        mal = rng.random() < TASA_ERROR[clase]
        cerca = (not mal) and rng.random() < 0.004
        base[f["ruta"]] = logits_de(rng, f["label"], mal=mal, margen=rng.uniform(0.01, 0.06) if cerca else None)
    paridad = {"nota": f"{MUESTRA}: la forma de paridad.json de la estación 4 (pipeline/exportar.py), con logits inventados. Lo que dio "
                       "PyTorch (FP32) con estas fotos de test, preprocesadas con mundo/preprocess.py. La Jetson compara su engine contra esto.",
               "dataset_commit": env4["DATASET_COMMIT"],
               "fotos": [{"ruta": f["ruta"], "label": f["label"], "top1": max(range(13), key=lambda i: base[f["ruta"]][i]),
                          "logits": [round(v, 5) for v in base[f["ruta"]]]} for f in par]}
    (cm / "paridad.json").write_text(json.dumps(paridad, ensure_ascii=False, indent=2) + "\n")
    ONNX_SHA = sha("muestra onnx resnet50 opset 13")
    LABELS_SHA = hashlib.sha256((cm / "labels.json").read_bytes()).hexdigest()
    PARIDAD_SHA = hashlib.sha256((cm / "paridad.json").read_bytes()).hexdigest()
    pre_sha = hashlib.sha256((cm / "preprocesado.json").read_bytes()).hexdigest()
    aciertos_par = sum(int(x["top1"] == x["label"]) for x in paridad["fotos"])
    export = {"muestra": True, "pesos": "corridas/laptop-fp16/pesos.pt", "pesos_sha256": sha("muestra pesos laptop-fp16"),
              "entrenado": {"precision": "fp16", "batch": 96, "acumular": 1, "epocas": 5, "subconjunto": 0, "dispositivo": "cuda",
                            "exactitud_prueba": 0.9519},
              "onnx_sha256": ONNX_SHA, "labels_sha256": LABELS_SHA, "preprocesado_sha256": pre_sha, "paridad_sha256": PARIDAD_SHA,
              "opset": 13, "exportador": "clasico", "entrada": "input['batch', 3, 224, 224]", "salida": "logits['batch', 13]",
              "torch": "2.15.0", "onnx": "1.23.2", "onnxruntime": "1.32.0",
              "paridad": {"fotos": 32, "batch1": {"top1_iguales": 32, "dmax": 1.1444091796875e-05},
                          "batch32": {"top1_iguales": 32, "dmax": 9.5367431640625e-06}, "ok": True},
              "aciertos_paridad": aciertos_par}
    (cm / "export.json").write_text(json.dumps(export, ensure_ascii=False, indent=2) + "\n")
    with open(cm / "indice.csv", "w", newline="") as f:
        f.write("ruta,label,clase\n")
        for x in fotos:
            f.write(f"{x['ruta']},{x['label']},{x['clase']}\n")
    tensores_sha = sha("muestra tensores paridad")
    (cm / "tensores-paridad.json").write_text(json.dumps({
        "nota": f"{MUESTRA}: la forma de lo que deja mac/tensores.py. Los tensores que vio PyTorch en la paridad (mundo/preprocess.py de "
                "la estación 4 en esta Mac). La Jetson los pasa por su engine para medir solo el engine. Hecho con el venv de la estación 4.",
        "fotos": [x["ruta"] for x in par], "forma": [32, 3, 224, 224], "npy_sha256": tensores_sha, "pillow": "13.0.0", "libjpeg": "6.2",
        "libjpeg_turbo": True, "numpy": "2.5.5", "onnxruntime": "1.32.0", "ort_vs_paridad_dmax": 1.28e-05, "ort_vs_paridad_top1_iguales": 32},
        ensure_ascii=False, indent=2) + "\n")

    lab = M / "laboratorio"
    var = M / "variantes"
    for d in (lab, var):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    t = INICIO
    (lab / "capacidades.txt").write_text(capacidades(t))
    (lab / "preparar.txt").write_text(preparar(t + timedelta(minutes=2), fotos[0]["ruta"]))
    motores = {"fp32": dict(segundos=253, engine_mib=91, engine_bytes=95684731, ram_pico=2684, gpu_ms=55.62, ms_inf=57.1, ruido=0.0011),
               "fp16": dict(segundos=437, engine_mib=47, engine_bytes=49208516, ram_pico=2741, gpu_ms=29.48, ms_inf=31.2, ruido=0.012),
               "int8": dict(segundos=301, engine_mib=92, engine_bytes=96339870, ram_pico=2702, gpu_ms=56.31, ms_inf=None, ruido=None)}
    shas, minuto = {}, 10
    for p, d in motores.items():
        texto, shas[p] = construir(p, rng, segundos=d["segundos"], engine_mib=d["engine_mib"], engine_bytes=d["engine_bytes"],
                                   ram_pico=d["ram_pico"], t=t + timedelta(minutes=minuto))
        (lab / f"construir-{p}.txt").write_text(texto)
        minuto += d["segundos"] // 60 + 2
    for p, d in motores.items():
        (lab / f"medir-{p}.txt").write_text(medir(p, rng, shas[p], d["engine_bytes"], d["engine_mib"], gpu_ms=d["gpu_ms"], t=t + timedelta(minutes=minuto)))
        minuto += 2
    resumen = {}
    for p in ("fp32", "fp16"):
        d = motores[p]
        texto, resumen[p] = evaluar(p, fotos, base, rng, eng_sha=shas[p], engine_bytes=d["engine_bytes"], ruido=d["ruido"], ms_inf=d["ms_inf"],
                                    paridad_ref=paridad, tensores_sha=tensores_sha, t=t + timedelta(minutes=minuto))
        (lab / f"evaluar-{p}.txt").write_text(texto)
        minuto += 4
    # variantes
    (var / "construir-opset18.txt").write_text(construir_alto("opset", t + timedelta(minutes=minuto)))
    (var / "construir-sin-memoria.txt").write_text(construir_alto("memoria", t + timedelta(minutes=minuto + 1)))
    d = motores["fp16"]
    (var / "medir-fp16-5w.txt").write_text(medir("fp16", rng, shas["fp16"], d["engine_bytes"], d["engine_mib"], gpu_ms=43.6, nv=NV_5W,
                                                 gpu_mhz=640, cpu_on=2, t=t + timedelta(minutes=minuto + 3)))
    texto, resumen["bgr"] = evaluar("fp16", fotos, base, rng, eng_sha=shas["fp16"], engine_bytes=d["engine_bytes"], ruido=d["ruido"],
                                    ms_inf=d["ms_inf"], paridad_ref=paridad, tensores_sha=tensores_sha, bgr=True, t=t + timedelta(minutes=minuto + 6))
    (var / "evaluar-fp16-bgr.txt").write_text(texto)
    texto, _ = evaluar("fp32", fotos, base, rng, eng_sha=shas["fp32"], engine_bytes=motores["fp32"]["engine_bytes"], ruido=0.0011, ms_inf=57.1,
                       paridad_ref=paridad, tensores_sha=tensores_sha, limite=50, t=t + timedelta(minutes=minuto + 9))
    (var / "evaluar-fp32-corta.txt").write_text(texto)

    # entrada/: las 10 del laboratorio y el contrato
    ent = KIT / "entrada"
    for x in ent.glob("*.txt"):
        x.unlink()
    shutil.rmtree(ent / "contrato", ignore_errors=True)
    ent.mkdir(exist_ok=True)
    for x in sorted(lab.glob("*.txt")):
        shutil.copy(x, ent / x.name)
    shutil.copytree(cm, ent / "contrato")
    print(f"✓ muestras: {len(list(lab.glob('*.txt')))} del laboratorio, {len(list(var.glob('*.txt')))} variantes, contrato de "
          f"{len(list(cm.iterdir()))} archivos · exactitud fp32 {resumen['fp32']}/1601, fp16 {resumen['fp16']}/1601, bgr {resumen['bgr']}/1601 · "
          f"paridad: {aciertos_par}/32 bien")


if __name__ == "__main__":
    main()
