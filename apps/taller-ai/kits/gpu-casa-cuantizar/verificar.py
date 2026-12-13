"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos (≈ 3 s: los checks cliente y examen levantan un motor falso en tu Mac)
    python3 verificar.py cabe captura        # algunos

Corre en tu Mac con el Python del sistema (3.11 o más nuevo, solo la biblioteca estándar). Prueba tu código con las cuentas
del laboratorio (cabe), con un motor de mentiras que habla como vLLM y como llama-server (cliente y examen), con las capturas
de muestra de mundo/muestras/ (captura y tabla) y con lo que dejaron tus corridas (entrada, mac y listo).
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (BENCH, CAB_CAPTURA, CONFIGS, CORRIDAS, EXAMEN, FICHA, MEDIDAS, MUESTRAS, PREDICCION, PROMPTS, SCRIPTS_SH,  # noqa: E402
                         SHA_EXAMEN, SHA_PROMPTS, TABLA, carpeta, caso, catalogo, leer_json, leer_texto, secciones, sha256_de)

CASO = {"VLLM_IMAGEN": "vllm/vllm-openai:v0.35.0", "LLAMA_IMAGEN": "ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1",
        "VLLM_DTYPE": "half", "UTIL": 0.9, "CONTEXTO": 4096, "CONTEXTO_17B": 1024, "PROGRAMA_GIB": 1.5, "PROGRAMA_LLAMA_GIB": 0.5,
        "WINDOWS_MIB": 300, "MAX_TOKENS": 128, "TEMPERATURA": 0, "SEMILLA": 7, "EXAMEN_MAX_TOKENS": 40, "EXAMEN_VUELTAS": 2}
POR_QUE = {
    "VLLM_IMAGEN": "vLLM 0.35.0, la que se revisó para Turing (compila para 7.5; usa el backend de atención TRITON_ATTN)",
    "LLAMA_IMAGEN": "llama.cpp v1.1.1 con CUDA 12.8: el driver de la estación 2 compila su PTX de Turing sin problema",
    "VLLM_DTYPE": "Turing (compute capability 7.5) no tiene BF16: vLLM se detiene con «Bfloat16 is only supported on GPUs with compute "
                  "capability of at least 8.0» y pide --dtype=half. Los pesos de Qwen3 vienen en BF16 y se cargan en FP16",
    "UTIL": "--gpu-memory-utilization es la parte de TODA la VRAM que vLLM se presupuesta. Windows ya ocupa ≈ 300 MiB de la misma "
            "tarjeta: con 1.0 no le queda margen (y sin la KV cache extensible, vLLM ni arranca: «Free memory on device … is less than "
            "desired GPU memory utilization»). 0.90 es la de IA Privada 7 en esta tarjeta",
    "CONTEXTO": "4,096 tokens por conversación: caben el prompt largo de IA Privada 2 (2,930) y la respuesta",
    "CONTEXTO_17B": "al 1.7B en FP16 solo le quedan ≈ 119 MiB para el KV cache (112 KiB por token): caben ≈ 1,081 tokens. Con 4,096 "
                    "pide 448 MiB y vLLM se niega a arrancar («… KV cache is needed, which is larger than the available KV cache memory»)",
    "PROGRAMA_GIB": "lo que vLLM usa además de pesos y KV cache (contexto de CUDA, activaciones, CUDA graphs): el supuesto de IA Privada 7",
    "PROGRAMA_LLAMA_GIB": "lo de llama.cpp además de pesos y KV: ≈ 400 MiB del contexto de CUDA y su buffer de cálculo",
    "WINDOWS_MIB": "lo que Windows ocupa de la GPU antes de arrancar nada (estación 3)",
    "MAX_TOKENS": "128 tokens por respuesta al medir: lo de IA Privada 2", "TEMPERATURA": "temperatura 0: la misma respuesta cada vez",
    "SEMILLA": "la semilla de IA Privada 2", "EXAMEN_MAX_TOKENS": "40 tokens para responder el examen: lo de IA Privada 2",
    "EXAMEN_VUELTAS": "dos vueltas del examen: si una contesta distinto, se nota",
}
LAB = {"nombre": "NVIDIA GeForce RTX 2060", "vram_mib": 6144, "cc": 7.5}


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
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


# ---------------------------------------------------------------- el motor de mentiras (para cliente y examen)
class Falso:
    """Un servidor local que habla la API de OpenAI como vLLM o como llama-server: /v1/models y /v1/chat/completions con
    stream. Escribe un pedazo cada 5 ms. Contesta el examen con lo esperado, salvo las preguntas de `malas` (y con <think>
    las de `piensa`). Rechaza con 400 un prompt de más de `contexto` caracteres ÷ 3, como un motor de contexto corto."""

    def __init__(self, nombre: str, motor: str, malas=(), piensa=(), contexto: int = 10**9):
        self.nombre, self.motor, self.malas, self.piensa, self.contexto, self.cuerpos = nombre, motor, set(malas), set(piensa), contexto, []
        ex = json.loads(EXAMEN.read_text())
        self.respuestas = {p["pregunta"]: (p["id"], p["espera"][0]) for p in ex["preguntas"]}
        falso = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, d):
                b = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path == "/v1/models":
                    self._json(200, {"object": "list", "data": [{"id": falso.nombre, "object": "model", "owned_by": falso.motor}]})
                else:
                    self._json(404, {"error": "no"})

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                falso.cuerpos.append(d)
                texto = d["messages"][-1]["content"]
                prompt = len(" ".join(m["content"] for m in d["messages"])) // 3
                if prompt > falso.contexto:
                    msg = (f"This model's maximum context length is {falso.contexto} tokens. However, your prompt contains {prompt} input tokens"
                           if falso.motor == "vllm" else f"request ({prompt} tokens) exceeds the available context size ({falso.contexto} tokens)")
                    return self._json(400, {"error": {"message": msg, "code": 400}})
                rid, buena = next(((i, r) for q, (i, r) in falso.respuestas.items() if q in texto), (None, "palabra"))
                if rid in falso.piensa:
                    salida = ["<think>", "\nEl", " usuario"]
                elif rid in falso.malas:
                    salida = ["No", " lo", " dice."]
                elif rid:
                    salida = [buena]
                else:
                    salida = [" palabra"] * d["max_tokens"]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                time.sleep(0.02)                               # «leer» el prompt
                for p in salida:
                    ev = {"choices": [{"index": 0, "delta": {"content": p}}]}
                    self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(0.005)
                uso = {"prompt_tokens": prompt, "completion_tokens": len(salida), "total_tokens": prompt + len(salida)}
                self.wfile.write(f"data: {json.dumps({'choices': [], 'usage': uso})}\n\ndata: [DONE]\n\n".encode())

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/v1"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


def c_rapido() -> dict:
    return {**caso(), "CALENTAMIENTO": 0, "REPETICIONES": 1, "MAX_TOKENS": 12, "EXAMEN_VUELTAS": 1}


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: el kit pide 3.11 o más nuevo")
    exige(sha256_de(EXAMEN) == SHA_EXAMEN, "mundo/ia-privada-2/examen.json cambió: es el examen de IA Privada 2, tal cual. Sin él, las calificaciones no se comparan")
    exige(sha256_de(PROMPTS) == SHA_PROMPTS, "mundo/ia-privada-2/prompts.json cambió: son los prompts de IA Privada 2, tal cual")
    cuenta = {"fichas": len(list((MUESTRAS / "fichas").glob("*.json"))), "capturas": len(list((MUESTRAS / "capturas").glob("*.txt"))),
              "resultados": len(list((MUESTRAS / "resultados").glob("*/*.json")))}
    exige(cuenta == {"fichas": 3, "capturas": 6, "resultados": 6}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 3 fichas, 6 capturas y 6 resultados)")
    cat = catalogo()
    exige(set(CONFIGS) <= set(cat["configs"]) and cat["gpus"].get(LAB["nombre"], {}).get("ancho_gbs") == 336,
          "mundo/catalogo.json cambió: faltan configuraciones o el ancho de banda de la RTX 2060 (336 GB/s)")
    caso_sano("VLLM_IMAGEN", "LLAMA_IMAGEN", "CONTEXTO", "MAX_TOKENS", "TEMPERATURA", "SEMILLA", "EXAMEN_MAX_TOKENS", "EXAMEN_VUELTAS")
    return f"Python {sys.version.split()[0]} · examen y prompts de IA Privada 2 intactos · 15 muestras · 4 configuraciones en el catálogo"


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        r = p.relative_to(RAIZ)
        exige(b"\r" not in b, f"{r} tiene saltos de línea de Windows (CR LF): bash los lee como parte del comando. sed -i '' 's/\\r$//' {r}")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{r} no empieza con «#!/usr/bin/env bash»")
    m = SCRIPTS_SH[0].read_text()
    publicados = re.findall(r"-p\s+(\S+)", m[m.index("RUN=(docker run"):])
    exige(publicados and all(p.startswith("127.0.0.1:") for p in publicados),
          lambda: f"laptop/motor.sh publica el puerto como «{publicados[0] if publicados else '?'}»: así el motor queda abierto a TODA la red de tu casa "
                  "(y Docker abre su propio hueco en el firewall). Sin llave y sin cifrado, cualquiera en tu Wi-Fi usa tu GPU. Va -p 127.0.0.1:8000:8000: "
                  "tu Mac llega por el túnel de SSH")
    for pieza, por_que in [("--max-num-seqs 1", "esta estación mide a UNA persona"), ("--no-enable-prefix-caching", "sin eso, la 2.ª vez que llega el "
                           "mismo prompt vLLM se salta leerlo y mides la cache, no el modelo"), ('"enable_thinking": false', "sin eso, Qwen3 «piensa» "
                           "y gasta los 40 tokens del examen en <think>"), ("--reasoning off", "lo mismo en llama.cpp"),
                           ("VLLM_LOGGING_LEVEL=DEBUG", "el backend de atención y el kernel de AWQ solo salen en el log de DEBUG"),
                           ("--gpus all", "sin eso, el contenedor no ve la GPU")]:
        exige(pieza in m, f"laptop/motor.sh perdió «{pieza}»: {por_que}")
    exige("-ngl 99 -fa 0,1" in SCRIPTS_SH[1].read_text(), "laptop/bench.sh ya no corre «-ngl 99 -fa 0,1»: es el comando de la tabla pública, o no se comparan")
    return "5 scripts con saltos de Linux · el motor solo en 127.0.0.1 · una persona, sin cache de prefijos, sin «pensar» · el bench de la tabla pública"


def check_entrada() -> str:
    exige(FICHA.exists(), "falta entrada/equipo.json: copia ahí el equipo.json de la estación 1 (el kit trae la MUESTRA del laboratorio)")
    ficha = json.loads(FICHA.read_text())
    exige(ficha.get("esquema") == "gpu-casa/equipo v1", "entrada/equipo.json no es una ficha de la estación 1 (esquema gpu-casa/equipo v1)")
    muestras = 0
    for c in CONFIGS:
        p = carpeta(c) / "captura.txt"
        exige(p.exists(), f"falta entrada/{c}/captura.txt (el kit trae una MUESTRA; la tuya la trae mac/correr.sh {c})")
        t = leer_texto(p)
        exige(t.startswith(CAB_CAPTURA), f"entrada/{c}/captura.txt no empieza con «{CAB_CAPTURA}»: ¿es la salida de laptop/motor.sh?")
        exige("\n### fin" in t, f"entrada/{c}/captura.txt no tiene «### fin»: el motor no terminó o la copia se cortó. Vuelve a correr mac/correr.sh {c}")
        cab = t.splitlines()[0].split(" | ")
        muestras += "MUESTRA" in cab[-1]
        exige(len(cab) > 2 and cab[2] == c, f"entrada/{c}/captura.txt dice «{cab[2] if len(cab) > 2 else '?'}» en su cabecera: ¿la copiaste a la carpeta equivocada?")
        # La tarjeta de la captura, leída por el kit (no por tu captura.py: este check corre desde el paso 0).
        w = (secciones(t).get("windows-antes") or [""])[0]
        m = re.match(r"\s*(.+?),\s*(\d+)\s*MiB,", w)
        exige(m, f"entrada/{c}/captura.txt no trae la línea de nvidia-smi en «### windows-antes»: vuelve a correr mac/correr.sh {c}")
        g = ficha["gpu"]
        exige(m.group(1) == g["nombre"] and int(m.group(2)) == g["vram_mib"],
              lambda: f"entrada/{c}/captura.txt es de una {m.group(1)} de {int(m.group(2)):,} MiB y tu ficha dice {g['nombre']} de {g['vram_mib']:,} MiB: "
                      "es de otra laptop. Las cifras de VRAM y de velocidad salen de otra tarjeta. ¿Cuál es la tuya? (las viejas están en entrada/anteriores/)")
    for c in MEDIDAS:
        for n in ("velocidad.json", "examen.json"):
            d = leer_json(carpeta(c) / n)
            exige(d and d.get("config") == c, f"falta entrada/{c}/{n} o es de otra configuración: mac/correr.sh {c} lo escribe")
        ex = leer_json(carpeta(c) / "examen.json")
        exige(ex.get("examen_sha256") == SHA_EXAMEN, f"entrada/{c}/examen.json se calificó con otro examen (sha256 distinto al de IA Privada 2)")
        pens = sum(v["pensando"] for v in ex["vueltas"])
        exige(pens == 0, lambda: f"entrada/{c}/examen.json: {pens} respuestas empiezan con «<think>»: a Qwen3 se le coló el razonamiento y gastó sus "
                                 "40 tokens «pensando» antes de contestar. Califica mal al modelo por algo que no es el modelo. Se apaga al arrancar el "
                                 "motor (enable_thinking false en vLLM, --reasoning off en llama.cpp): revisa laptop/motor.sh y vuelve a medir")
    de = "MUESTRAS" if muestras else "tuyas"
    return f"ficha: {'MUESTRA' if ficha.get('muestra') else 'tuya'} ({ficha['gpu']['nombre']}) · 4 capturas ({de}) de esa tarjeta · velocidad y examen de 3, sin «pensar»"


def check_cabe() -> str:
    cb = modulo("cabe")
    c = caso_sano("VLLM_DTYPE", "UTIL", "CONTEXTO_17B", "PROGRAMA_GIB", "PROGRAMA_LLAMA_GIB", "WINDOWS_MIB")
    cat = catalogo()
    m = cat["modelos"]
    kv = {k: sin_hacer(cb.kv_por_token, m[k]) for k in ("qwen3-4b-awq", "qwen3-1.7b")}
    exige(kv == {"qwen3-4b-awq": 147456, "qwen3-1.7b": 114688},
          lambda: f"kv_por_token(): {kv}. Es 2 (K y V) × capas × cabezas_kv × dim_cabeza × 2 bytes: 4B = 2×36×8×128×2 = 147,456 (144 KiB); 1.7B = 2×28×8×128×2 = 114,688")
    p = sin_hacer(cb.presupuesto, 6144, c)
    exige(abs(p["libre_gib"] - 5.707) < 0.002 and abs(p["vllm_gib"] - 5.4) < 0.002 and p["util_cabe"] is True,
          lambda: f"presupuesto(6144): {p}. Libre = 6 GiB − 300 MiB de Windows = 5.707; vLLM = 6 × 0.90 = 5.40 GiB, y cabe en lo libre")
    filas = {n: sin_hacer(cb.prever, n, cat["configs"][n], m[cat["configs"][n]["modelo"]], 6144, 7.5, c) for n in CONFIGS}
    quiero = {"awq-vllm": (True, 10318), "q4-llama": (True, 20980), "fp16-17b-vllm": (True, 1081), "fp16-4b-vllm": (False, 0)}
    hoy = {n: (f["cabe"], f["kv_tokens"]) for n, f in filas.items()}
    exige(hoy == quiero, lambda: f"prever() con la RTX 2060 del laboratorio: {hoy}; el laboratorio da {quiero}. vLLM: KV = 5.40 − 1.5 de programa − pesos; "
                                 "llama.cpp: KV = 5.707 libres − 0.5 − pesos; tokens = KV ÷ KiB por token. 10,318 es lo que reportó IA Privada 7 en esta tarjeta")
    chico = {n: sin_hacer(cb.prever, n, cat["configs"][n], m[cat["configs"][n]["modelo"]], 4096, 8.6, c)["cabe"] for n in CONFIGS}
    exige(chico == {"awq-vllm": False, "q4-llama": True, "fp16-17b-vllm": False, "fp16-4b-vllm": False},
          lambda: f"prever() con 4 GB: {chico}. En 4 GB, vLLM toma 3.6 GiB y le quedan 2.1 tras su programa: el 4B en AWQ (2.48) ya no cabe; llama.cpp sí")
    bf = sin_hacer(cb.prever, "awq-vllm", cat["configs"]["awq-vllm"], m["qwen3-4b-awq"], 6144, 7.5, {**c, "VLLM_DTYPE": "bfloat16"})
    exige(not bf["cabe"] and "BF16" in bf["por_que"].upper(), "prever() con VLLM_DTYPE=bfloat16 en cc 7.5 tiene que decir que no, por BF16")
    t = sin_hacer(cb.tope_escribir, m["qwen3-4b-awq"], 336)
    exige(abs(t - 126.03) < 0.05, f"tope_escribir(4B AWQ, 336 GB/s) = {t:.2f}: es 336e9 ÷ 2,666,027,672 bytes ≈ 126.0 tokens/s")
    return "KV de 144 KiB (4B) y 112 KiB (1.7B) por token · en 6 GB: AWQ 10,318 tokens, GGUF 20,980, 1.7B 1,081, el 4B en FP16 no · en 4 GB solo el GGUF · tope 126 tokens/s"


def check_cliente() -> str:
    cl = modulo("cliente")
    c = c_rapido()
    prompts = json.loads(PROMPTS.read_text())
    with Falso("awq-vllm", "vllm", contexto=1024) as f:
        exige(sin_hacer(cl.servido, f.url) == "awq-vllm", "servido(): el id que da /v1/models del motor")
        b = sin_hacer(cl.cuerpo, "sistema", "hola", 12, c, "vllm", True)
        exige(b.get("stream") is True and b.get("stream_options", {}).get("include_usage") is True and b.get("ignore_eos") is True and "cache_prompt" not in b,
              lambda: f"cuerpo(…, motor='vllm', largo_fijo=True): {b}. Con stream e include_usage; ignore_eos con largo fijo; cache_prompt es de llama.cpp")
        u = sin_hacer(cl.una_peticion, f.url, "awq-vllm", b)
        exige(u.get("tokens") == 12 and u["ttft_ms"] >= 15 and u["decode_tps"] > 0,
              lambda: f"una_peticion(): {u}. tokens del usage (12), ttft desde el envío (≥ 20 ms en el falso), decode_tps de (tokens − 1) ÷ tiempo entre pedazos")
        r = sin_hacer(cl.medir, f.url, "awq-vllm", "vllm", prompts, c)
        exige("error" in r["mediana"]["largo"] and "maximum context length" in r["mediana"]["largo"]["error"] and "decode_tps" in r["mediana"]["corto"],
              lambda: f"medir() con un motor de contexto 1,024: el prompt largo tiene que quedar como error (no tumbar la corrida): {r['mediana']}")
    with Falso("q4-llama", "llama") as f:
        b = sin_hacer(cl.cuerpo, "s", "hola", 12, c, "llama", False)
        exige(b.get("cache_prompt") is False and "ignore_eos" not in b, f"cuerpo(…, motor='llama', largo_fijo=False): {b}. cache_prompt False en llama.cpp; sin ignore_eos")
        u = sin_hacer(cl.una_peticion, f.url, "q4-llama", b)
        exige(u.get("tokens") == 12, f"una_peticion() contra llama-server: {u}")
    return f"vLLM y llama-server de mentiras: id servido, cuerpo de cada motor, una petición ({u['decode_tps']:.0f} tokens/s del falso) y el prompt largo rechazado como error"


def check_examen() -> str:
    cl = modulo("cliente")
    c = c_rapido()
    ex = json.loads(EXAMEN.read_text())
    exige(sin_hacer(cl.calificar, "La renta es de 48,500 pesos.", ["48,500", "48500"]) and not sin_hacer(cl.calificar, "4,850", ["48,500"]),
          "calificar(): alguno de los esperados dentro de la respuesta, con normalizar() en los dos")
    with Falso("q4-llama", "llama", malas=("E03",), piensa=("E07",)) as f:
        r = sin_hacer(cl.examen, f.url, "q4-llama", "llama", ex, c)
    v = r["vueltas"][0]
    exige(v["total"] == 12 and v["aciertos"] == 10 and v["pensando"] == 1,
          lambda: f"examen() contra un motor que falla E03 y «piensa» en E07: {({k: v[k] for k in ('aciertos', 'total', 'pensando')})}; tiene que dar 10/12 y pensando 1")
    return "las 12 preguntas de IA Privada 2: 10/12 contra un motor que falla una y «piensa» en otra · el razonamiento colado se cuenta"


def check_captura() -> str:
    cap = modulo("captura")
    caps = {p.stem: leer_texto(p) for p in (MUESTRAS / "capturas").glob("*.txt")}
    w = sin_hacer(cap.leer_windows, "NVIDIA GeForce RTX 2060, 6144 MiB, 312 MiB, 581.57")
    exige(w == {"nombre": "NVIDIA GeForce RTX 2060", "total_mib": 6144, "usada_mib": 312, "driver": "581.57"}, f"leer_windows(): {w}")
    a = sin_hacer(cap.leer_captura, caps["awq-vllm"])
    la = a["log"]
    exige(a["estado"] == "listo" and a["motor_mib"] == 5549 and la.get("backend") == "TRITON_ATTN" and la.get("kernel_awq") == "MarlinLinearKernel"
          and la.get("kv_tokens") == 10318 and la.get("pesos_gib") == 2.52 and la.get("version") == "0.35.0",
          lambda: f"leer_captura(awq-vllm): estado {a['estado']}, motor_mib {a['motor_mib']}, log {la}. Esperaba listo, 5,549 MiB (5,861 − 312), TRITON_ATTN, "
                  "MarlinLinearKernel, 10,318 tokens (con la coma de miles), 2.52 GiB, versión 0.35.0")
    q = sin_hacer(cap.leer_captura, caps["q4-llama"])["log"]
    exige(q.get("pesos_gpu_mib") == 2375.91 and q.get("pesos_cpu_mib") == 304.28 and q.get("kv_mib") == 576.0 and q.get("calculo_mib") == 317.77
          and q.get("capas") == "37/37" and q.get("build") == 13030,
          lambda: f"leer_captura(q4-llama): {q}. Pesos en GPU 2,375.91 (CUDA0) y en CPU 304.28 (CPU_Mapped: el embedding, que no ocupa VRAM); KV 576.00; "
                  "cálculo 301.75 + 16.02 = 317.77 (los buffers que no son CPU); 37/37 capas; build 13030")
    n = sin_hacer(cap.leer_captura, caps["fp16-4b-vllm"])
    exige(n["estado"] == "no-arranco" and n.get("por_que", [None])[0] == "oom", lambda: f"leer_captura(fp16-4b-vllm): {n['estado']}, {n.get('por_que')}; es un OOM")
    casos = {"bf16": ["ValueError: Bfloat16 is only supported on GPUs with compute capability of at least 8.0. Your NVIDIA GeForce RTX 2060 GPU has compute capability 7.5."],
             "util": ["ValueError: Free memory on device cuda:0 (5.71/6.0 GiB) on startup is less than desired GPU memory utilization (1.0, 6.0 GiB)."],
             "kv-corto": ["ValueError: To serve at least one request with the model's max seq len (4096), (0.44 GiB KV cache is needed, which is larger than the "
                          "available KV cache memory (0.12 GiB). Based on the available memory, the estimated maximum model length is 1072. Try increasing ..."]}
    for k, l in casos.items():
        d = sin_hacer(cap.diagnostico, l)
        exige(d[0] == k, f"diagnostico() con «{l[0][:70]}…» da {d[0]}; es {k}")
    exige("1,072" in cap.diagnostico(casos["kv-corto"])[1], "diagnostico(kv-corto) tiene que decir el contexto que sí cabe (1,072, del mensaje de vLLM)")
    b = sin_hacer(cap.leer_bench, caps["bench"])
    exige(b["dispositivo"] == "NVIDIA GeForce RTX 2060" and len(b["filas"]) == 4 and {(f["prueba"], f["fa"]): f["tps"] for f in b["filas"]}[("tg128", 1)] == 50.61,
          lambda: f"leer_bench(): {b}. 4 filas (pp512 y tg128, sin y con FA), «50.61 ± 0.18» → 50.61, y el nombre de la tarjeta")
    otra = sin_hacer(cap.revisar, sin_hacer(cap.leer_captura, caps["otra-rtx2050-awq-vllm"]), "awq-vllm", {"gpu": LAB})
    exige(otra and not sin_hacer(cap.revisar, a, "awq-vllm", {"gpu": LAB}), "revisar(): la captura de la RTX 2050 no cuadra con la ficha de la RTX 2060; la del laboratorio sí")
    exige(sin_hacer(cap.revisar, a, "q4-llama", {"gpu": LAB}), "revisar(): una captura de awq-vllm dentro de entrada/q4-llama/ no cuadra")
    return "las 6 capturas de muestra: memoria del motor, backend y kernel de vLLM, buffers de llama.cpp, el OOM, 3 diagnósticos, el bench y la otra laptop"


def check_mac() -> str:
    d = CORRIDAS / "mac-q4"
    v, e = leer_json(d / "velocidad.json"), leer_json(d / "examen.json")
    exige(v and e, "falta corridas/mac-q4/ (velocidad.json y examen.json): bash mac/ensayo.sh (≈ 3 min, con el GGUF de bajar.sh q4)")
    exige(v["config"] == "mac-q4" and v["prompts_sha256"] == SHA_PROMPTS and e["examen_sha256"] == SHA_EXAMEN,
          "corridas/mac-q4/ no es del ensayo con los prompts y el examen de IA Privada 2: bash mac/ensayo.sh")
    exige(not v.get("muestra"), "corridas/mac-q4/ es una muestra: el ensayo es tuyo, córrelo (bash mac/ensayo.sh)")
    med = v["mediana"]
    exige("decode_tps" in med["corto"] and "decode_tps" in med["largo"], f"el ensayo no midió los dos prompts: {med}")
    peor = min(x["aciertos"] for x in e["vueltas"])
    exige(peor >= 11 and not any(x["pensando"] for x in e["vueltas"]), f"el examen en tu Mac dio {peor}/12 (o con «pensar»): el mismo GGUF tiene que aprobar")
    cap = (d / "captura.txt").read_text() if (d / "captura.txt").exists() else ""
    kv = re.search(r"KV buffer size =\s*([\d.]+) MiB", cap)
    exige(kv and float(kv.group(1)) == 576.0, "corridas/mac-q4/captura.txt no trae «KV buffer size = 576.00 MiB»: ¿el llama-server corrió con -lv 4 y -c 4096?")
    banco = " · bench de tu Mac también" if (CORRIDAS / "mac-bench.txt").exists() else ""
    return (f"tu Mac: escribe {med['corto']['decode_tps']} tokens/s, lee {med['largo']['prefill_tps']:,.0f} (largo) · examen {peor}/12 · "
            f"KV de 576 MiB para 4,096 tokens, la cuenta de cabe.py{banco}")


def check_tabla() -> str:
    tb = modulo("tabla")
    cap = modulo("captura")
    cb = modulo("cabe")
    cat, c = catalogo(), caso()
    pred = sin_hacer(cb.todo, LAB["vram_mib"], LAB["cc"], LAB["nombre"])
    res = MUESTRAS / "resultados"
    filas = []
    for n in CONFIGS:
        p = next(x for x in pred["configs"] if x["config"] == n)
        k = sin_hacer(cap.leer_captura, leer_texto(MUESTRAS / "capturas" / f"{n}.txt"))
        filas.append(sin_hacer(tb.fila, n, p, k, leer_json(res / n / "velocidad.json"), leer_json(res / n / "examen.json"), cat))
    f = {x["config"]: x for x in filas}
    exige(f["q4-llama"]["kv_tokens"] == 4096 and f["awq-vllm"]["kv_tokens"] == 10318 and f["awq-vllm"]["pesos_mib"] == 2580,
          lambda: f"fila(): KV en tokens: awq {f['awq-vllm']['kv_tokens']} (del log), q4 {f['q4-llama']['kv_tokens']} (576 MiB ÷ 144 KiB = 4,096). Pesos de vLLM: 2.52 GiB × 1024")
    exige(f["awq-vllm"]["pct_tope"] == 42 and f["fp16-17b-vllm"]["largo_error"] and f["fp16-17b-vllm"]["lee_tps"] is None,
          lambda: f"fila(): % del tope de awq {f['awq-vllm']['pct_tope']} (52.8 ÷ 126.0 = 42); el largo del 1.7B es error y no tiene lectura")
    exige([x["aprueba"] for x in filas] == [True, True, False, False],
          lambda: f"fila()[aprueba]: {[x['aprueba'] for x in filas]}. 12/12 y 11/12 aprueban; 10/12 no (más de una mal); sin examen, no")
    d = sin_hacer(tb.decidir, filas, cat)
    exige(d["config"] == "q4-llama" and {x["config"] for x in d["descartadas"]} == {"awq-vllm", "fp16-17b-vllm", "fp16-4b-vllm"},
          lambda: f"decidir() con las muestras: {d}. Gana el 4B (más parámetros que el 1.7B, que además reprueba); entre sus dos motores, el que escribe más rápido (61.4 > 52.8)")
    sin = [dict(x, examen="12/12", aprueba=True) if x["config"] == "fp16-17b-vllm" else dict(x, aprueba=False) for x in filas]
    exige(tb.decidir(sin, cat)["config"] == "fp16-17b-vllm", "decidir(): si los dos 4B reprueban, la escalera baja al 1.7B")
    b = sin_hacer(tb.comparar_bench, cap.leer_bench(leer_texto(MUESTRAS / "capturas" / "bench.txt")), cat["publicado"])
    exige(b[0]["tuya"] and b[0]["tg128_fa"] == 50.61 and [x["gpu"] for x in b[1:3]] == ["RTX 2070 SUPER", "RTX 2060 SUPER"] and len(b) == 6,
          lambda: f"comparar_bench(): {[(x['gpu'], x['tg128_fa']) for x in b]}. La tuya primero; las 5 publicadas de más a menos rápidas al escribir con FA")
    return "con las muestras: q4-llama gana (4B, 61.4 tokens/s, 11/12), el 1.7B reprueba, el 4B en FP16 no arranca · si los 4B reprueban, baja al 1.7B · bench ordenado"


def check_listo() -> str:
    tb = modulo("tabla")
    cb = modulo("cabe")
    p, t = leer_json(PREDICCION), leer_json(TABLA)
    exige(p, "falta prediccion.json: python3 pipeline/cabe.py")
    exige(p.get("ficha_sha256") == sha256_de(FICHA), "prediccion.json es de otra ficha (cambió entrada/equipo.json): python3 pipeline/cabe.py")
    ficha = json.loads(FICHA.read_text())["gpu"]
    hoy = cb.todo(ficha["vram_mib"], ficha["cc"], ficha["nombre"])
    exige(hoy["configs"] == p["configs"], "prediccion.json no es lo que da cabe.py hoy (¿cambió caso.env?): python3 pipeline/cabe.py")
    exige(t, "falta tabla.json: python3 pipeline/tabla.py")
    cat = catalogo()
    filas = [tb._leer(c, carpeta(c), cat, p) for c in CONFIGS]
    exige([{k: x[k] for k in ("config", "arranco", "escribe_tps", "examen")} for x in filas]
          == [{k: x[k] for k in ("config", "arranco", "escribe_tps", "examen")} for x in t["filas"] if x["config"] in CONFIGS],
          "tabla.json no es de lo que hay hoy en entrada/ (¿trajiste otra captura o midiste otra vez?): python3 pipeline/tabla.py")
    d = t["decision"]
    exige(d == tb.decidir(filas, cat), "la decisión de tabla.json no es la que da decidir() hoy: python3 pipeline/tabla.py")
    exige(d["config"], f"ninguna configuración arrancó y aprobó: {d['descartadas']}")
    exige(BENCH.exists(), "falta entrada/bench.txt (llama-bench con Llama 2 7B Q4_0): bash laptop/bench.sh en la laptop y scp")
    de = "con MUESTRAS de la laptop" if t["muestra"] else "tu laptop"
    return f"{de}: se queda {d['config']} ({d['por_que'][:90]}…) · tu fila en la tabla pública de llama-bench"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "cabe": check_cabe, "cliente": check_cliente,
          "examen": check_examen, "captura": check_captura, "mac": check_mac, "tabla": check_tabla, "listo": check_listo}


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
