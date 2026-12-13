"""Escribe las MUESTRAS del kit: capturas de la laptop y cargas del cliente, con la forma EXACTA de lo que dejan
laptop/motor.sh y pipeline/carga.py, y cifras armadas con los supuestos del laboratorio (RTX 2060 de laptop, 6 GB, Windows
con ≈ 300 MiB ocupados). No son mediciones: cada captura dice MUESTRA en su cabecera y cada carga.json trae "muestra": true.
Cuando el dueño corra la laptop, sus archivos reemplazan a estos en entrada/.

    python3 hacer_muestras.py <kit>      # escribe <kit>/mundo/muestras/{capturas,cargas}/ y llena <kit>/entrada/

Las líneas de log copian el formato de vLLM 0.35.0 (las de la estación 5) y el de llama-server 1.1.0 con -lv 4, visto en una
Mac el 2026-12-12 con -np 4 -c 8192 (n_ctx, n_ctx_seq, n_seq_max, «n_slots = 4, n_ctx_slot = 2048, kv_unified = 'false'»),
con CUDA0 en vez de MTL0. Las memorias salen de las cuentas de pipeline/cupo.py y de IA Privada 7 (10,318 tokens de KV en vLLM;
144 KiB por token en llama.cpp). Las cargas salen de una SIMULACIÓN de fila con velocidades INVENTADAS a propósito (una
persona: vLLM 42 tokens/s y llama.cpp 52, entre la GTX 1660 Ti y la RTX 2060 SUPER de la tabla pública de la estación 5;
lectura del prompt más lenta en vLLM, por su backend TRITON_ATTN en Turing): sirven para probar el pipeline, no para citarlas.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import random
import shutil
import sys
from pathlib import Path

KIT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(KIT))
from mundo.comun import CONFIGS, MEDIDAS, PREGUNTAS, catalogo, criterio, huella_criterio, leer_env  # noqa: E402

MU = KIT / "mundo" / "muestras"
HOST = "MUESTRA-laboratorio"
WIN = "NVIDIA GeForce RTX 2060, 6144 MiB, {} MiB, 621.47"
FECHA = "2026-12-12T20:{:02d}:00-06:00"
VLLM_IMG, LLAMA_IMG = "vllm/vllm-openai:v0.35.0", "ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1"
RUN = ("docker run -d --name dojo-motor --gpus all --ipc=host -p 127.0.0.1:8000:8000 -v /home/dueno/dojo/servir/cache/hf:/root/.cache/huggingface "
       "-v /home/dueno/dojo/servir/modelos:/modelos:ro -e VLLM_NO_USAGE_STATS=1 -e DO_NOT_TRACK=1 ")
AWQ = "serve Qwen/Qwen3-4B-AWQ --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3"
VCOMUN = ("--host 0.0.0.0 --port 8000 --served-model-name @C@ --dtype half --reasoning-parser qwen3 "
          "--default-chat-template-kwargs \\{\\\"enable_thinking\\\":\\ false\\}")


def vllm(pid: int, nivel: str, archivo: str, msg: str, motor: bool = True) -> str:
    quien = f"(EngineCore_DP0 pid={pid})" if motor else "(APIServer pid=1)"
    return f"{quien} {nivel} 12-12 20:0{pid % 7}:{pid % 50 + 10:02d} [{archivo}] {msg}"


def captura(config: str, minuto: int, imagen: str, a_la_vez: str, contexto: int, comando: str, antes: int, arranque: str,
            arriba: int | None, despues: int, log: list[str], error: list[str] | None = None) -> str:
    util = "omision" if a_la_vez == "omision" else "0.90"
    l = [f"# captura | motor.sh v2 | {config} | {FECHA.format(minuto)} | {HOST}", "", "### config",
         f"config={config} imagen={imagen} util={util} a_la_vez={a_la_vez} contexto={contexto}",
         "### comando", comando, "### windows-antes", WIN.format(antes), "### arranque", arranque]
    if arriba is not None:
        l += ["### windows-arriba", WIN.format(arriba)]
    l += ["### windows-despues", WIN.format(despues), "### log", *log]
    if error:
        l += ["### error", *error]
    return "\n".join(l + ["### fin", ""])


def cmd_vllm(c: str, extra: str) -> str:
    return (RUN + f"--entrypoint vllm -e VLLM_LOGGING_LEVEL=DEBUG {VLLM_IMG} {AWQ} {extra} " + VCOMUN.replace("@C@", c)).replace("  ", " ")


def log_vllm(pid: int, kv: bool = True) -> list[str]:
    l = [vllm(1, "INFO", "entrypoints/launchers/launcher.py:375", " ▄▄ ▄█ █     █     █ ▀▄▀ █  version 0.35.0", motor=False),
         vllm(pid, "DEBUG", "platforms/cuda.py:550", "Using TRITON_ATTN attention backend out of potential backends: ['TRITON_ATTN', 'FLEX_ATTENTION']."),
         vllm(pid, "DEBUG", "model_executor/.../quantization/auto_awq.py:457", "Using MarlinLinearKernel for AutoAWQMarlinLinearMethod"),
         vllm(pid, "INFO", "v1/worker/gpu/model_runner.py:461", "Model loading took 2.52 GiB memory and 37.905113 seconds")]
    if kv:
        l += [vllm(pid, "INFO", "v1/worker/gpu_worker.py:866", "Available KV cache memory: 1.42 GiB"),
              vllm(pid, "INFO", "v1/core/kv_cache_utils.py:1218", "GPU KV cache size: 10,318 tokens, Maximum concurrency for 4,096 tokens per request: 2.52x")]
    return l


def cmd_llama(c: str, np_: int, ctx: int) -> str:
    return (RUN + "-e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 -v /home/dueno/dojo/servir/cache/nv:/cache/nv "
            f"{LLAMA_IMG} -m /modelos/Qwen3-4B-Q4_K_M.gguf --alias {c} --host 0.0.0.0 --port 8000 -ngl 99 -fa on --reasoning off --metrics -lv 4 "
            f"-np {np_} -c {np_ * ctx}")


def log_llama(np_: int, ctx: int) -> list[str]:
    n = np_ * ctx
    return ["0.00.071.904 I cmn  common_param: common_params_print_info: build 13030 (6f1e2a9c0) with GNU 13.3.0 for Linux x86_64",
            "0.01.902.113 I load_tensors: offloaded 37/37 layers to GPU",
            "0.01.902.117 I load_tensors:   CPU_Mapped model buffer size =   304.28 MiB",
            "0.01.902.118 I load_tensors:        CUDA0 model buffer size =  2375.91 MiB",
            f"0.02.316.400 I llama_context: n_seq_max             = {np_}",
            f"0.02.316.402 I llama_context: n_ctx                 = {n}",
            f"0.02.316.403 I llama_context: n_ctx_seq             = {ctx}",
            "0.02.316.404 I llama_context: flash_attn            = enabled",
            "0.02.316.405 I llama_context: kv_unified            = false",
            f"0.02.331.950 I llama_kv_cache:      CUDA0 KV buffer size = {n * 144 / 1024:9.2f} MiB",
            "0.02.402.611 I sched_reserve:      CUDA0 compute buffer size =   301.75 MiB",
            "0.02.402.613 I sched_reserve:  CUDA_Host compute buffer size =    24.02 MiB",
            f"0.03.115.207 I srv    load_model: initializing, n_slots = {np_}, n_ctx_slot = {ctx}, kv_unified = 'false'"]


def escribir(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto)


CAP = MU / "capturas"
caps = {
    "vllm-omision": captura("vllm-omision", 2, VLLM_IMG, "omision", 40960, cmd_vllm("vllm-omision", ""), 309, "estado=no-arranco segundos=118 codigo=1",
                            None, 313, log_vllm(221, kv=False),
                            ["(EngineCore_DP0 pid=221)     raise ValueError(",
                             "(EngineCore_DP0 pid=221) ValueError: To serve at least one request with the model's max seq len (40960), (5.62 GiB KV cache is needed, "
                             "which is larger than the available KV cache memory (2.02 GiB). Based on the available memory, the estimated maximum model length is 14687. "
                             "The extensible KV cache already takes all device memory left after the model and its activations; decrease `max_model_len` or `max_num_seqs`, or the model needs a device with more memory. Decreasing `max_model_len` also reduces what is needed. See https://docs.vllm.ai/en/latest/configuration/conserving_memory/ for more details."[:400],
                             "(APIServer pid=1) RuntimeError: Engine core initialization failed. See root cause above. Failed core proc(s): {}"]),
    "vllm-2": captura("vllm-2", 10, VLLM_IMG, "2", 4096, cmd_vllm("vllm-2", "--max-model-len 4096 --gpu-memory-utilization 0.90 --max-num-seqs 2"),
                      311, "estado=listo segundos=208", 5859, 316, log_vllm(213)),
    "vllm-8": captura("vllm-8", 20, VLLM_IMG, "8", 4096, cmd_vllm("vllm-8", "--max-model-len 4096 --gpu-memory-utilization 0.90 --max-num-seqs 8"),
                      312, "estado=listo segundos=97", 5862, 317, log_vllm(207)),
    "llama-2": captura("llama-2", 30, LLAMA_IMG, "2", 4096, cmd_llama("llama-2", 2, 4096), 310, "estado=listo segundos=64",
                       310 + 2376 + 1152 + 302 + 402, 314, log_llama(2, 4096)),
    "llama-8": captura("llama-8", 40, LLAMA_IMG, "8", 2048, cmd_llama("llama-8", 8, 2048), 311, "estado=listo segundos=12",
                       311 + 2376 + 2304 + 302 + 402, 315, log_llama(8, 2048)),
}
for c, t in caps.items():
    escribir(CAP / f"{c}.txt", t)


# ---------------------------------------------------------------- las cargas: una simulación de fila, no una medición
# Por motor: la lectura del prompt (ms por token), el tiempo entre tokens de UNA persona (ms) y cuánto crece por cada
# conversación de más en el lote (lo que cuesta hacer batching). Inventado a propósito; ver la docstring.
MOTOR = {"vllm": {"lee_ms": 2.1, "tpot": 24.0, "crece": 0.11, "lote_prefill": 1.0},
         "llama": {"lee_ms": 1.0, "tpot": 19.0, "crece": 0.16, "lote_prefill": 0.6}}
SLOTS = {"vllm-2": 2, "vllm-8": 8, "llama-2": 2, "llama-8": 8}
c = {k: (int(v) if v.isdigit() else v) for k, v in leer_env(KIT / "caso.env").items()}
personas = [int(x) for x in c["PERSONAS"].split(",")]
banco = json.loads(PREGUNTAS.read_text())


def simular(config: str, n: int, rng: random.Random) -> tuple[list[dict], float, dict]:
    """n personas, cada una con POR_PERSONA preguntas en fila; el motor deja pasar SLOTS a la vez (las demás esperan)."""
    mt, slots = MOTOR[config.split("-")[0]], SLOTS[config]
    qs = random.Random(c["SEMILLA"] + n).sample(banco["preguntas"], n * c["POR_PERSONA"])
    fila, out, libres, eventos, ahora, pico_fila = list(qs), [], slots, [], 0.0, 0
    esperando: list[tuple[float, dict]] = []
    activos = 0

    def servir(q: dict) -> tuple[float, float, int, int]:
        nonlocal activos
        activos += 1
        b = min(activos, slots)
        prompt = 72 + len(q["texto"]) // 4
        salida = rng.choice([256, 256, 256, rng.randint(150, 255)])
        ttft = prompt * mt["lee_ms"] * (1 + mt["lote_prefill"] * 0.15 * (b - 1)) + rng.uniform(25, 60)
        tpot = mt["tpot"] * (1 + mt["crece"] * (b - 1)) * rng.uniform(0.95, 1.08)
        return ttft, tpot, prompt, salida

    for _ in range(n):                                     # cada persona manda su primera pregunta al mismo tiempo
        esperando.append((0.0, fila.pop(0)))
    while esperando or eventos:
        while esperando and libres:
            llegada, q = esperando.pop(0)
            ttft, tpot, prompt, salida = servir(q)
            espera = (ahora - llegada) * 1000
            ttft_total = espera + ttft
            e2e = ttft_total + tpot * (salida - 1)
            out.append({"id": q["id"], "ok": True, "status": 200, "error": "", "tokens_prompt": prompt, "tokens_salida": salida,
                        "ttft_ms": round(ttft_total, 1), "tpot_ms": round(tpot, 2), "e2e_ms": round(e2e, 1), "inicio_s": round(llegada, 3)})
            libres -= 1
            heapq.heappush(eventos, (llegada + e2e / 1000, id(q)))
        pico_fila = max(pico_fila, len(esperando))
        fin, _ = heapq.heappop(eventos)
        ahora, libres, activos = fin, libres + 1, activos - 1
        if fila:                                           # esa persona manda la siguiente en cuanto le contestan
            esperando.append((ahora, fila.pop(0)))
    out.sort(key=lambda m: m["inicio_s"])
    met = {"lecturas": max(1, int(ahora)), "pico_corriendo": float(min(n, slots)), "pico_en_fila": float(pico_fila),
           "kv_max": round(min(n, slots) * 420 / 10318, 4) if config.startswith("vllm") else None,
           "preemptions": 0.0 if config.startswith("vllm") else None}
    return out, round(ahora, 2), met


CARGAS = MU / "cargas"
for config in MEDIDAS:
    rng = random.Random(int(hashlib.sha256(config.encode()).hexdigest()[:8], 16))
    niveles = []
    for n in personas:
        medidas, dur, met = simular(config, n, rng)
        niveles.append({"personas": n, "duracion_s": dur, "medidas": medidas, "metricas": met})
    conf = catalogo()["configs"][config]
    d = {"muestra": True, "config": config, "motor": conf["motor"], "modelo": conf["modelo"], "url": "http://127.0.0.1:8500/v1",
         "fecha": FECHA.format(10 + MEDIDAS.index(config) * 10 + 5), "duracion_s": round(sum(x["duracion_s"] for x in niveles), 1),
         "preguntas_sha256": hashlib.sha256(PREGUNTAS.read_bytes()).hexdigest(), "criterio": criterio(), "criterio_sha256": huella_criterio(),
         "medicion": {"POR_PERSONA": c["POR_PERSONA"], "MAX_TOKENS": c["MAX_TOKENS"], "TEMPERATURA": c["TEMPERATURA"], "SEMILLA": c["SEMILLA"]},
         "niveles": niveles}
    escribir(CARGAS / f"{config}.json", json.dumps(d, ensure_ascii=False, indent=2) + "\n")

# entrada/: la ficha de MUESTRA del laboratorio, la captura de cada configuración y la carga de las que arrancaron.
ent = KIT / "entrada"
for x in CONFIGS:
    shutil.rmtree(ent / x, ignore_errors=True)
    (ent / x).mkdir(parents=True)
    shutil.copy(CAP / f"{x}.txt", ent / x / "captura.txt")
    if x in MEDIDAS:
        shutil.copy(CARGAS / f"{x}.json", ent / x / "carga.json")
shutil.copy(MU / "fichas" / "laboratorio-rtx2060-al-dia.json", ent / "equipo.json")
print(f"✓ {len(caps)} capturas y {len(MEDIDAS)} cargas de MUESTRA en mundo/muestras/; entrada/ llena con ellas")
