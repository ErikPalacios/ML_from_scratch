"""Escribe las MUESTRAS del kit: capturas de la laptop, resultados del cliente y el bench, con la forma EXACTA de lo que
dejan laptop/motor.sh, laptop/bench.sh y pipeline/cliente.py, y cifras armadas con los supuestos del laboratorio (RTX 2060
de laptop, 6 GB, Windows con ≈ 300 MiB ocupados). No son mediciones: cada captura dice MUESTRA en su cabecera y cada JSON
trae "muestra": true. Cuando el dueño corra la laptop, sus archivos reemplazan a estos en entrada/.

    python3 hacer_muestras.py <kit>      # escribe <kit>/mundo/muestras/{capturas,resultados}/ y llena <kit>/entrada/

Las líneas de log copian el formato de vLLM 0.35.0 y de llama.cpp (el de llama-server 1.1.0 con -lv 4, visto en una Mac
el 2026-12-12, con CUDA0 en vez de MTL0). Las cifras de memoria salen de las cuentas de pipeline/cabe.py y de IA Privada 7
(Qwen3-4B-AWQ en una RTX 2060: 1.42 GiB de KV cache, 10,318 tokens). Las de velocidad son inventadas a propósito, entre
la RTX 2060 SUPER y la GTX 1660 Ti de la tabla pública: sirven para probar el pipeline, no para citarlas.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

KIT = Path(sys.argv[1]).resolve()
MU = KIT / "mundo" / "muestras"
HOST = "MUESTRA-laboratorio"
WIN = "NVIDIA GeForce RTX 2060, 6144 MiB, {} MiB, 581.57"
FECHA = "2026-12-12T19:{:02d}:00-06:00"


def vllm(pid: int, nivel: str, archivo: str, msg: str, motor: bool = True) -> str:
    quien = f"(EngineCore_DP0 pid={pid})" if motor else "(APIServer pid=1)"
    return f"{quien} {nivel} 12-12 19:0{pid % 7}:{pid % 50 + 10:02d} [{archivo}] {msg}"


def captura(config: str, minuto: int, comando: str, antes: int, arranque: str, arriba: int | None, despues: int, log: list[str],
            error: list[str] | None = None, win: str = WIN, host: str = HOST) -> str:
    l = [f"# captura | motor.sh v1 | {config} | {FECHA.format(minuto)} | {host}", "", "### config",
         f"config={config} imagen={IMAGENES[config]} util=0.90"]
    l += ["### comando", comando, "### windows-antes", win.format(antes), "### arranque", arranque]
    if arriba is not None:
        l += ["### windows-arriba", win.format(arriba)]
    l += ["### windows-despues", win.format(despues), "### log", *log]
    if error:
        l += ["### error", *error]
    l += ["### fin", ""]
    return "\n".join(l)


IMAGENES = {"awq-vllm": "vllm/vllm-openai:v0.35.0", "fp16-17b-vllm": "vllm/vllm-openai:v0.35.0", "fp16-4b-vllm": "vllm/vllm-openai:v0.35.0",
            "q4-llama": "ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1"}
RUN = ("docker run -d --name dojo-motor --gpus all --ipc=host -p 127.0.0.1:8000:8000 -v /home/dueno/dojo/cuantizar/cache/hf:/root/.cache/huggingface "
       "-v /home/dueno/dojo/cuantizar/modelos:/modelos:ro -e VLLM_NO_USAGE_STATS=1 -e DO_NOT_TRACK=1 ")
VCOMUN = ("--host 0.0.0.0 --port 8000 --served-model-name {c} --dtype half --max-num-seqs 1 --gpu-memory-utilization 0.90 --no-enable-prefix-caching "
          "--reasoning-parser qwen3 --default-chat-template-kwargs \\{\\\"enable_thinking\\\":\\ false\\}").replace("{c}", "@C@")


def comando_vllm(c: str, extra: str) -> str:
    return RUN + "--entrypoint vllm -e VLLM_LOGGING_LEVEL=DEBUG vllm/vllm-openai:v0.35.0 serve " + extra + " " + VCOMUN.replace("@C@", c)


def log_vllm(pid: int, version_extra: list[str], pesos: str, kv: list[str]) -> list[str]:
    return [vllm(1, "INFO", "api_server.py:1838", "vLLM API server version 0.35.0", motor=False),
            vllm(pid, "DEBUG", "cuda.py:412", "Using TRITON_ATTN attention backend out of potential backends: ['TRITON_ATTN', 'FLEX_ATTENTION']."),
            *version_extra,
            vllm(pid, "INFO", "gpu_model_runner.py:3104", f"Model loading took {pesos} GiB memory and 38.412907 seconds"),
            *kv]


def escribir(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto)


def jdump(p: Path, d) -> None:
    escribir(p, json.dumps(d, ensure_ascii=False, indent=2) + "\n")


CAP = MU / "capturas"
caps = {
    "awq-vllm": captura("awq-vllm", 2, comando_vllm("awq-vllm", "Qwen/Qwen3-4B-AWQ --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 --max-model-len 4096"),
                        312, "estado=listo segundos=214", 5861, 318,
                        log_vllm(213, [vllm(213, "DEBUG", "awq_marlin.py:296", "Using MarlinLinearKernel for AutoAWQMarlinLinearMethod")], "2.52",
                                 [vllm(213, "INFO", "gpu_worker.py:402", "Available KV cache memory: 1.42 GiB"),
                                  vllm(213, "INFO", "kv_cache_utils.py:1311", "GPU KV cache size: 10,318 tokens"),
                                  vllm(213, "INFO", "kv_cache_utils.py:1316", "Maximum concurrency for 4,096 tokens per request: 2.52x")])),
    "fp16-17b-vllm": captura("fp16-17b-vllm", 12, comando_vllm("fp16-17b-vllm", "Qwen/Qwen3-1.7B --revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e --max-model-len 1024"),
                             314, "estado=listo segundos=187", 5852, 320,
                             log_vllm(207, [], "3.80",
                                      [vllm(207, "INFO", "gpu_worker.py:402", "Available KV cache memory: 0.12 GiB"),
                                       vllm(207, "INFO", "kv_cache_utils.py:1311", "GPU KV cache size: 1,123 tokens"),
                                       vllm(207, "INFO", "kv_cache_utils.py:1316", "Maximum concurrency for 1,024 tokens per request: 1.10x")])),
    "fp16-4b-vllm": captura("fp16-4b-vllm", 20, comando_vllm("fp16-4b-vllm", "Qwen/Qwen3-4B --revision 1cfa9a7208912126459214e8b04321603b3df60c --load-format dummy --max-model-len 4096"),
                            316, "estado=no-arranco segundos=96 codigo=1", None, 318,
                            [vllm(1, "INFO", "api_server.py:1838", "vLLM API server version 0.35.0", motor=False),
                             vllm(219, "DEBUG", "cuda.py:412", "Using TRITON_ATTN attention backend out of potential backends: ['TRITON_ATTN', 'FLEX_ATTENTION']."),
                             vllm(219, "ERROR", "core.py:842", "EngineCore failed to start.")],
                            ["(EngineCore_DP0 pid=219)     param_data = torch.empty(shape, dtype=dtype, device=device)",
                             "(EngineCore_DP0 pid=219) torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 194.00 MiB. GPU 0 has a total capacity of 6.00 GiB of which 0 bytes is free. Of the allocated memory 5.07 GiB is allocated by PyTorch, and 12.31 MiB is reserved by PyTorch but unallocated.",
                             "(APIServer pid=1) RuntimeError: Engine core initialization failed. See root cause above. Failed core proc(s): {}"]),
    "q4-llama": captura("q4-llama", 30, RUN + "-e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 -v /home/dueno/dojo/cuantizar/cache/nv:/cache/nv "
                        "ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1 -m /modelos/Qwen3-4B-Q4_K_M.gguf --alias q4-llama --host 0.0.0.0 --port 8000 -c 4096 "
                        "-np 1 -ngl 99 -fa on --reasoning off --metrics -lv 4",
                        311, "estado=listo segundos=71", 3894, 315,
                        ["0.00.071.904 I cmn  common_param: common_params_print_info: build 13030 (6f1e2a9c0) with GNU 13.3.0 for Linux x86_64",
                         "0.01.902.113 I load_tensors: offloaded 37/37 layers to GPU",
                         "0.01.902.117 I load_tensors:   CPU_Mapped model buffer size =   304.28 MiB",
                         "0.01.902.118 I load_tensors:        CUDA0 model buffer size =  2375.91 MiB",
                         "0.02.316.402 I llama_context: n_ctx                 = 4096",
                         "0.02.316.404 I llama_context: flash_attn            = enabled",
                         "0.02.331.950 I llama_kv_cache:      CUDA0 KV buffer size =   576.00 MiB",
                         "0.02.402.611 I sched_reserve:      CUDA0 compute buffer size =   301.75 MiB",
                         "0.02.402.613 I sched_reserve:  CUDA_Host compute buffer size =    16.02 MiB"]),
}
for c, t in caps.items():
    escribir(CAP / f"{c}.txt", t)

# La captura de OTRA laptop (una RTX 2050 de 4 GB): la falla «captura-otra» la pone en entrada/awq-vllm/.
escribir(CAP / "otra-rtx2050-awq-vllm.txt",
         captura("awq-vllm", 41, comando_vllm("awq-vllm", "Qwen/Qwen3-4B-AWQ --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 --max-model-len 4096"),
                 402, "estado=listo segundos=233", 3815, 405,
                 log_vllm(201, [vllm(201, "DEBUG", "awq_marlin.py:296", "Using MarlinLinearKernel for AutoAWQMarlinLinearMethod")], "2.52",
                          [vllm(201, "INFO", "gpu_worker.py:402", "Available KV cache memory: 0.21 GiB"),
                           vllm(201, "INFO", "kv_cache_utils.py:1311", "GPU KV cache size: 1,529 tokens"),
                           vllm(201, "INFO", "kv_cache_utils.py:1316", "Maximum concurrency for 4,096 tokens per request: 0.37x")]),
                 win="NVIDIA GeForce RTX 2050, 4096 MiB, {} MiB, 581.57", host="MUESTRA-victus15"))

escribir(CAP / "bench.txt", "\n".join([
    f"# bench | bench.sh v1 | {FECHA.format(50)} | {HOST}", "", "### comando",
    "docker run --rm --gpus all -v /home/dueno/dojo/cuantizar/modelos:/modelos:ro -e CUDA_CACHE_PATH=/cache/nv -e CUDA_CACHE_MAXSIZE=4294967296 "
    "-v /home/dueno/dojo/cuantizar/cache/nv:/cache/nv ghcr.io/ggml-org/llama.cpp:full-cuda12-v1.1.1 --bench -m /modelos/llama-2-7b.Q4_0.gguf -ngl 99 -fa 0,1",
    "### windows-antes", WIN.format(309), "### dispositivo", "  Device 0: NVIDIA GeForce RTX 2060, compute capability 7.5, VMM: yes", "### tabla",
    "| model                          |       size |     params | backend    | ngl | fa |            test |                  t/s |",
    "| ------------------------------ | ---------: | ---------: | ---------- | --: | -: | --------------: | -------------------: |",
    "| llama 7B Q4_0                  |   3.56 GiB |     6.74 B | CUDA       |  99 |  0 |           pp512 |      1184.62 ± 11.40 |",
    "| llama 7B Q4_0                  |   3.56 GiB |     6.74 B | CUDA       |  99 |  0 |           tg128 |         49.83 ± 0.21 |",
    "| llama 7B Q4_0                  |   3.56 GiB |     6.74 B | CUDA       |  99 |  1 |           pp512 |      1297.05 ± 8.77 |",
    "| llama 7B Q4_0                  |   3.56 GiB |     6.74 B | CUDA       |  99 |  1 |           tg128 |         50.61 ± 0.18 |",
    "", "build: 6f1e2a9c0 (13030)", "### duracion", "segundos=168", "### fin", ""]))

# Lo que deja pipeline/cliente.py en tu Mac para cada configuración que arrancó.
SHA_P = "2b1a76ca287122196551b30c8717ae712096c9b0415628170ef8dc0a48476226"
SHA_E = "6701b8339dc8f3bf8207ac6a7b4066a92c3ae7b54865a911630528a1d439cc23"
EX = json.loads((KIT / "mundo" / "ia-privada-2" / "examen.json").read_text())
MED = {"MAX_TOKENS": 128, "CALENTAMIENTO": 1, "REPETICIONES": 3, "TEMPERATURA": 0, "SEMILLA": 7}
MODELO = {"awq-vllm": ("vllm", "qwen3-4b-awq"), "q4-llama": ("llama", "qwen3-4b-q4"), "fp16-17b-vllm": ("vllm", "qwen3-1.7b")}
# (escribe corto, lee corto, escribe largo, lee largo, ttft corto ms)
VEL = {"awq-vllm": (52.8, 410.0, 47.9, 905.0), "q4-llama": (61.4, 690.0, 55.2, 1262.0), "fp16-17b-vllm": (66.1, 530.0, None, None)}


def muestra(tps, prefill, prompt):
    ttft = round(prompt / prefill * 1000, 1)
    return {"ttft_ms": ttft, "prompt_tokens": prompt, "tokens": 128, "decode_tps": tps, "prefill_tps": prefill,
            "total_s": round(ttft / 1000 + 127 / tps, 3), "texto": "MUESTRA: aquí va el texto que escribió el modelo"}


def velocidad(c):
    motor, modelo = MODELO[c]
    ec, pc, el, pl = VEL[c]
    m = {"corto": [muestra(round(ec + d, 1), round(pc + 3 * d, 1), 68) for d in (0.1, 0.0, -0.2)]}
    if el is None:
        err = {"error": "HTTP 400: This model's maximum context length is 1024 tokens. However, your prompt contains 2930 input tokens, which exceeds this "
                        "limit even without any output tokens. Please reduce the length of the input prompt."}
        m["largo"] = [err, err, err]
        med_l = {"error": err["error"]}
    else:
        m["largo"] = [muestra(round(el + d, 1), round(pl + 4 * d, 1), 2930) for d in (0.2, 0.0, -0.1)]
        med_l = {k: m["largo"][1][k] for k in ("ttft_ms", "prefill_tps", "decode_tps")}
    return {"muestra": True, "config": c, "motor": motor, "modelo": modelo, "url": "http://127.0.0.1:8500/v1", "fecha": FECHA.format(10),
            "prompts_sha256": SHA_P, "medicion": MED, "muestras": m,
            "mediana": {"corto": {k: m["corto"][1][k] for k in ("ttft_ms", "prefill_tps", "decode_tps")}, "largo": med_l}}


def examen(c, malas=(), pensando=False):
    vueltas = []
    for _ in range(2):
        rs = []
        for p in EX["preguntas"]:
            bien = p["id"] not in malas
            r = p["espera"][0] if bien else "No lo dice el fragmento."
            if pensando and p["id"] in ("E01", "E02", "E03"):
                r, bien = "<think>\nEl usuario pregunta por", False
            rs.append({"id": p["id"], "respuesta": r, "bien": bien})
        vueltas.append({"aciertos": sum(x["bien"] for x in rs), "total": len(rs), "pensando": sum("<think>" in x["respuesta"] for x in rs), "respuestas": rs})
    motor, modelo = MODELO[c]
    return {"muestra": True, "config": c, "motor": motor, "modelo": modelo, "url": "http://127.0.0.1:8500/v1", "fecha": FECHA.format(11),
            "examen_sha256": SHA_E, "medicion": {"EXAMEN_MAX_TOKENS": 40, "EXAMEN_VUELTAS": 2, "TEMPERATURA": 0, "SEMILLA": 7}, "vueltas": vueltas}


RES = MU / "resultados"
ids = [p["id"] for p in EX["preguntas"]]
for c in MODELO:
    jdump(RES / c / "velocidad.json", velocidad(c))
jdump(RES / "awq-vllm" / "examen.json", examen("awq-vllm"))
jdump(RES / "q4-llama" / "examen.json", examen("q4-llama", malas=(ids[7],)))
jdump(RES / "fp16-17b-vllm" / "examen.json", examen("fp16-17b-vllm", malas=(ids[4], ids[9])))
jdump(RES / "con-thinking-examen.json", examen("awq-vllm", pensando=True))      # la falla «con-thinking»

# entrada/: lo del laboratorio, para que el pipeline corra de punta a punta antes de tu laptop.
ENT = KIT / "entrada"
for c in ["awq-vllm", "q4-llama", "fp16-17b-vllm", "fp16-4b-vllm"]:
    (ENT / c).mkdir(parents=True, exist_ok=True)
    shutil.copy(CAP / f"{c}.txt", ENT / c / "captura.txt")
    for f in ("velocidad.json", "examen.json"):
        if (RES / c / f).exists():
            shutil.copy(RES / c / f, ENT / c / f)
shutil.copy(CAP / "bench.txt", ENT / "bench.txt")
print(f"muestras en {MU.relative_to(KIT)}/ y entrada/ llena con las del laboratorio")
