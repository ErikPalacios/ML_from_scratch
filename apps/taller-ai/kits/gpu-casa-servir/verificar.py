"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos (≈ 5 s: el check carga levanta un motor falso, con slots y fila, en tu Mac)
    python3 verificar.py cupo carga          # algunos

Corre en tu Mac con el Python del sistema (3.11 o más nuevo, solo la biblioteca estándar). Prueba tu código con la ficha del
laboratorio (cupo), con un motor de mentiras que tiene slots y fila como vLLM y llama-server (carga), con niveles armados a
mano (informe), y con lo que dejaron tus corridas (entrada, criterio, mac y listo).
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAB_CAPTURA, CONFIGS, CORRIDAS, CRITERIO_MD, CUPO, FICHA, IA_PRIVADA, INFORME, MEDIDAS, MUESTRAS,  # noqa: E402
                         PREGUNTAS, SCRIPTS_SH, SHA_CATALOGO_GPU, SHA_ELEGIR, SHA_PREGUNTAS, carpeta, caso, catalogo, criterio,
                         huella_criterio, leer_json, leer_texto, secciones, sha256_de)

CASO = {"VLLM_IMAGEN": "vllm/vllm-openai:v0.35.0", "LLAMA_IMAGEN": "ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1", "CONTEXTO": 4096,
        "UTIL": 0.9, "VLLM_DTYPE": "half", "PERSONAS": [1, 2, 4, 8], "POR_PERSONA": 3, "MAX_TOKENS": 256, "TEMPERATURA": 0, "SEMILLA": 11,
        "PROGRAMA_GIB": 1.5, "PROGRAMA_LLAMA_GIB": 0.5, "WINDOWS_MIB": 300}
POR_QUE = {
    "VLLM_IMAGEN": "vLLM 0.35.0, la de la estación 5 (compila para Turing 7.5)",
    "LLAMA_IMAGEN": "llama.cpp v1.1.1 con CUDA 12.8, la de la estación 5",
    "CONTEXTO": "4,096 tokens por conversación: el del caso (IA Privada 7 en esta tarjeta)",
    "UTIL": "0.90 de TODA la VRAM: Windows comparte la GPU y puede pedir más después de que vLLM arrancó",
    "VLLM_DTYPE": "Turing no tiene BF16: va half (FP16)",
    "PERSONAS": "la escalera 1, 2, 4, 8: duplicar en cada escalón deja ver dónde deja de alcanzar", "POR_PERSONA": "3 preguntas por persona en cada nivel",
    "MAX_TOKENS": "256 tokens: dos párrafos, lo que pide el prompt de sistema", "TEMPERATURA": "temperatura 0: la misma respuesta cada vez",
    "SEMILLA": "la semilla elige qué preguntas le tocan a cada nivel: la misma en tu Mac y en la laptop",
    "PROGRAMA_GIB": "lo que vLLM usa además de pesos y KV: el supuesto de IA Privada 7 (el mismo de elegir.py)",
    "PROGRAMA_LLAMA_GIB": "lo de llama.cpp además de pesos y KV (estación 5)", "WINDOWS_MIB": "lo que Windows ocupa de la GPU (estación 3)",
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


# ---------------------------------------------------------------- el motor de mentiras (para el check carga)
class Falso:
    """Un servidor local que habla la API de OpenAI como vLLM o como llama-server, con `slots` lugares a la vez: lo que llega
    de más espera en fila (como --max-num-seqs o -np). Lee el prompt en 20 ms y escribe `tokens` pedazos, uno cada 4 ms.
    Una pregunta con «ERROR400» en el texto la rechaza con 400. /metrics dice cuántas corren y cuántas esperan, con los
    nombres del motor. Cuenta cuántas peticiones llegaron a estar abiertas a la vez (en_vuelo_max)."""

    def __init__(self, nombre: str, motor: str, slots: int = 2, tokens: int = 6):
        self.nombre, self.motor, self.tokens = nombre, motor, tokens
        self.sem, self.candado = threading.Semaphore(slots), threading.Lock()
        self.corriendo = self.esperando = self.en_vuelo = self.en_vuelo_max = 0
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
                    return self._json(200, {"object": "list", "data": [{"id": falso.nombre, "object": "model"}]})
                if self.path == "/metrics":
                    if falso.motor == "vllm":
                        t = (f'# HELP vllm:num_requests_running x\nvllm:num_requests_running{{engine="0",model_name="{falso.nombre}"}} {falso.corriendo}.0\n'
                             f'vllm:num_requests_waiting{{engine="0",model_name="{falso.nombre}"}} {falso.esperando}.0\n'
                             f'vllm:kv_cache_usage_perc{{engine="0"}} {falso.corriendo * 0.05}\nvllm:num_preemptions_total{{engine="0"}} 0.0\n')
                    else:
                        t = (f"# HELP llamacpp:requests_processing x\nllamacpp:requests_processing {falso.corriendo}\n"
                             f"llamacpp:requests_deferred {falso.esperando}\n")
                    b = t.encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    return self.wfile.write(b)
                self._json(404, {"error": "no"})

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                texto = d["messages"][-1]["content"]
                if "ERROR400" in texto:
                    return self._json(400, {"error": {"message": "This model's maximum context length is 4096 tokens", "code": 400}})
                with falso.candado:
                    falso.en_vuelo += 1
                    falso.en_vuelo_max = max(falso.en_vuelo_max, falso.en_vuelo)
                    falso.esperando += 1
                falso.sem.acquire()
                with falso.candado:
                    falso.esperando -= 1
                    falso.corriendo += 1
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    time.sleep(0.02)
                    n = min(falso.tokens, d["max_tokens"])
                    for i in range(n):
                        ev = {"choices": [{"index": 0, "delta": {"content": f" p{i}"}}]}
                        self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
                        self.wfile.flush()
                        time.sleep(0.004)
                    uso = {"prompt_tokens": 90, "completion_tokens": n, "total_tokens": 90 + n}
                    self.wfile.write(f"data: {json.dumps({'choices': [], 'usage': uso})}\n\ndata: [DONE]\n\n".encode())
                finally:
                    falso.sem.release()
                    with falso.candado:
                        falso.corriendo -= 1
                        falso.en_vuelo -= 1

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/v1"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


def medida(ttft, tpot, ok=True, tokens=200):
    return {"id": "q", "ok": ok, "status": 200 if ok else 500, "error": "" if ok else "x", "tokens_prompt": 90, "tokens_salida": tokens if ok else 0,
            "ttft_ms": ttft if ok else None, "tpot_ms": tpot if ok else None, "e2e_ms": 1000.0, "inicio_s": 0.0}


def la_tarjeta(t: str) -> tuple[str, int] | None:
    """La tarjeta de una captura, leída por el kit (no por tu código: este check corre desde el paso 0)."""
    w = (secciones(t).get("windows-antes") or [""])[0]
    m = re.match(r"\s*(.+?),\s*(\d+)\s*MiB,", w)
    return (m.group(1), int(m.group(2))) if m else None


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: el kit pide 3.11 o más nuevo")
    exige(sha256_de(IA_PRIVADA / "elegir.py") == SHA_ELEGIR, "mundo/ia-privada/elegir.py cambió: es el de IA Privada tal cual. Sin él, la cuenta no es la misma")
    exige(sha256_de(IA_PRIVADA / "catalogo_gpu.json") == SHA_CATALOGO_GPU, "mundo/ia-privada/catalogo_gpu.json cambió: es el de IA Privada tal cual")
    exige(sha256_de(PREGUNTAS) == SHA_PREGUNTAS, "mundo/preguntas.json cambió: con otras preguntas, tus cargas no se comparan con las de nadie")
    cuenta = {"fichas": len(list((MUESTRAS / "fichas").glob("*.json"))), "capturas": len(list((MUESTRAS / "capturas").glob("*.txt"))),
              "cargas": len(list((MUESTRAS / "cargas").glob("*.json")))}
    exige(cuenta == {"fichas": 3, "capturas": 5, "cargas": 4}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 3 fichas, 5 capturas y 4 cargas)")
    exige(set(CONFIGS) <= set(catalogo()["configs"]), "mundo/catalogo.json cambió: faltan configuraciones")
    exige(CRITERIO_MD.exists(), "falta CRITERIO.md: el criterio escrito antes de medir")
    caso_sano("VLLM_IMAGEN", "LLAMA_IMAGEN", "PERSONAS", "POR_PERSONA", "MAX_TOKENS", "TEMPERATURA", "SEMILLA")
    return f"Python {sys.version.split()[0]} · elegir.py de IA Privada y las 48 preguntas intactos · 12 muestras · 5 configuraciones"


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
                  "tu Mac llega por el túnel de SSH (abrirlo bien, con llave, es la estación 8)")
    ajuste = re.search(r"^AJUSTE=\((.*)\)$", m, re.M)
    exige(ajuste and '--max-model-len "$CONTEXTO"' in ajuste.group(1) and '--gpu-memory-utilization "$UTIL"' in ajuste.group(1),
          "laptop/motor.sh: el AJUSTE de vLLM perdió «--max-model-len \"$CONTEXTO\"» o «--gpu-memory-utilization \"$UTIL\"». Sin --max-model-len, vLLM "
          "toma el contexto del modelo (40,960 tokens) y no arranca: «…estimated maximum model length is N». Es justo lo que enseña vllm-omision")
    for c in ("vllm-2", "vllm-8"):
        linea = next((l for l in m.splitlines() if l.strip().startswith(f"{c})")), "")
        exige('"${AJUSTE[@]}"' in linea and "--max-num-seqs" in linea, f"laptop/motor.sh: la línea de {c} ya no lleva el AJUSTE y --max-num-seqs")
    for c, n, s in (("llama-2", "SEGURO", "SLOT_SEGURO"), ("llama-8", "APUESTA", "SLOT_APUESTA")):
        linea = next((l for l in m.splitlines() if l.strip().startswith(f"{c})")), "")
        exige(f'-np "${n}"' in linea and f"-c $(( {n} * {s} ))" in linea,
              lambda c=c, n=n, s=s: f"laptop/motor.sh: {c} ya no arranca con «-np \"${n}\" -c $(( {n} * {s} ))». En llama-server, -c es el contexto TOTAL "
                                    f"y se reparte entre los slots: con -c igual al de UN slot, cada uno recibe -c ÷ -np (el log lo dice: n_ctx_seq y "
                                    "«n_slots = N, n_ctx_slot = M») y las preguntas largas se rechazan")
    for pieza, por_que in [('"enable_thinking": false', "sin eso, Qwen3 «piensa» y gasta tokens en <think> antes de contestar"),
                           ("--reasoning off", "lo mismo en llama.cpp"), ("--metrics", "sin eso, llama-server no da /metrics y no ves la fila"),
                           ("--gpus all", "sin eso, el contenedor no ve la GPU")]:
        exige(pieza in m, f"laptop/motor.sh perdió «{pieza}»: {por_que}")
    return "4 scripts con saltos de Linux · el motor solo en 127.0.0.1 · vLLM ajustado (contexto, memoria y a la vez) · llama.cpp con -c = slots × contexto"


def check_entrada() -> str:
    exige(FICHA.exists(), "falta entrada/equipo.json: copia ahí el equipo.json de la estación 1 (el kit trae la MUESTRA del laboratorio)")
    ficha = json.loads(FICHA.read_text())
    exige(ficha.get("esquema") == "gpu-casa/equipo v1", "entrada/equipo.json no es una ficha de la estación 1 (esquema gpu-casa/equipo v1)")
    g, c = ficha["gpu"], caso()
    muestras = 0
    for x in CONFIGS:
        p = carpeta(x) / "captura.txt"
        exige(p.exists(), f"falta entrada/{x}/captura.txt (el kit trae una MUESTRA; la tuya la trae mac/carga.sh {x})")
        t = leer_texto(p)
        exige(t.startswith(CAB_CAPTURA), f"entrada/{x}/captura.txt no empieza con «{CAB_CAPTURA}»: ¿es la salida del motor.sh de ESTA estación?")
        exige("\n### fin" in t, f"entrada/{x}/captura.txt no tiene «### fin»: el motor no terminó o la copia se cortó. Vuelve a correr mac/carga.sh {x}")
        cab = t.splitlines()[0].split(" | ")
        muestras += "MUESTRA" in cab[-1]
        exige(len(cab) > 2 and cab[2] == x, f"entrada/{x}/captura.txt dice «{cab[2] if len(cab) > 2 else '?'}» en su cabecera: ¿la copiaste a la carpeta equivocada?")
        tj = la_tarjeta(t)
        exige(tj, f"entrada/{x}/captura.txt no trae la línea de nvidia-smi en «### windows-antes»: vuelve a correr mac/carga.sh {x}")
        exige(tj == (g["nombre"], g["vram_mib"]), lambda: f"entrada/{x}/captura.txt es de una {tj[0]} de {tj[1]:,} MiB y tu ficha dice {g['nombre']} de "
                                                          f"{g['vram_mib']:,} MiB: es de otra laptop (las viejas están en entrada/anteriores/)")
    for x in MEDIDAS:
        d = leer_json(carpeta(x) / "carga.json")
        exige(d, f"falta entrada/{x}/carga.json: mac/carga.sh {x} lo escribe")
        exige(d.get("config") == x, lambda: f"entrada/{x}/carga.json dice «{d.get('config')}»: es la carga de OTRA configuración. Sus cifras no son las de "
                                            f"{x} (otro motor u otro --max-num-seqs). Busca la buena en entrada/anteriores/ o vuelve a correr mac/carga.sh {x}")
        exige(d.get("preguntas_sha256") == SHA_PREGUNTAS, f"entrada/{x}/carga.json se midió con otras preguntas (sha256 distinto)")
        exige([n["personas"] for n in d["niveles"]] == c["PERSONAS"], f"entrada/{x}/carga.json no trae la escalera {c['PERSONAS']}: ¿la cortaste con --personas?")
    de = "MUESTRAS" if muestras else "tuyas"
    return f"ficha: {'MUESTRA' if ficha.get('muestra') else 'tuya'} ({g['nombre']}) · 5 capturas ({de}) de esa tarjeta · 4 cargas con la escalera completa"


def check_cupo() -> str:
    cp = modulo("cupo")
    c, cat = caso(), catalogo()
    awq, q4 = cat["modelos"]["qwen3-4b-awq"], cat["modelos"]["qwen3-4b-q4"]
    kvt = sin_hacer(cp.kv_por_token, awq)
    exige(kvt == 147456, f"kv_por_token(Qwen3-4B) = {kvt:,} bytes; son 2 (K y V) × 36 capas × 8 cabezas × 128 × 2 bytes = 147,456 (144 KiB)")
    v = sin_hacer(cp.kv_vllm, 6144, awq, 0.90, c)
    exige(v == 10318, f"kv_vllm(6,144 MiB, AWQ, 0.90) = {v:,} tokens; la cuenta de elegir.py (y lo que dijo vLLM en IA Privada 7) da 10,318: "
                      "6,144 ÷ 1,024 × 0.90 − 1.5 de programa − 2.48 GiB de pesos = 1.42 GiB ÷ 144 KiB")
    ll = sin_hacer(cp.kv_llama, 6144, q4, c)
    exige(ll == 20980, f"kv_llama(6,144 MiB, Q4_K_M) = {ll:,} tokens; con (6,144 − 300) ÷ 1,024 − 0.5 − 2.33 GiB de pesos da 20,980")
    lab = {x: sin_hacer(cp.cupo, x, 6144, cat, c) for x in CONFIGS}
    exige(lab["vllm-omision"]["contexto"] == 40960 and not lab["vllm-omision"]["arranca"],
          f"cupo('vllm-omision'): {lab['vllm-omision']}. Sin --max-model-len, vLLM toma los 40,960 tokens del modelo, y una conversación así no cabe")
    exige(lab["vllm-2"]["arranca"] and lab["vllm-2"]["garantizadas"] == 2 and not lab["vllm-2"]["apuesta"], f"cupo('vllm-2'): {lab['vllm-2']}")
    exige(lab["vllm-8"]["apuesta"] and lab["vllm-8"]["garantizadas"] == 2, f"cupo('vllm-8'): {lab['vllm-8']}. Deja pasar 8 y solo caben 2 llenas: es una apuesta")
    exige(lab["llama-8"]["pide"] == 16384 and lab["llama-8"]["arranca"], f"cupo('llama-8'): {lab['llama-8']}. llama.cpp reserva todos sus slots al arrancar: 8 × 2,048")
    chica = sin_hacer(cp.cupo, "vllm-2", 4096, cat, c)
    exige(not chica["arranca"], f"cupo('vllm-2') con 4,096 MiB: {chica}. En una tarjeta de 4 GB el 4B en vLLM no deja KV cache")
    e = sin_hacer(cp.todo, LAB, cat, c, json.loads((IA_PRIVADA / "catalogo_gpu.json").read_text())["modelos"])["elegir"]
    exige(e.get("kv_tokens") == lab["vllm-2"]["kv_tokens"] and e.get("max_num_seqs") == lab["vllm-2"]["garantizadas"],
          f"todo(): elegir.py de IA Privada da {e.get('kv_tokens')} tokens y --max-num-seqs {e.get('max_num_seqs')}; tu cupo de vllm-2, "
          f"{lab['vllm-2']['kv_tokens']} y {lab['vllm-2']['garantizadas']}. Es la misma cuenta: tienen que coincidir")
    exige(c["SEQS_SEGURO"] == lab["vllm-2"]["garantizadas"],
          lambda: f"caso.env: SEQS_SEGURO={c['SEQS_SEGURO']}, pero en el KV cache de vLLM solo caben {lab['vllm-2']['garantizadas']} conversaciones de "
                  f"{c['CONTEXTO']:,} tokens llenas (cupo.py). «Lo seguro» es lo que caben llenas; dejar pasar más es la apuesta (SEQS_APUESTA), y con "
                  "conversaciones largas vLLM tiene que sacar una a la mitad (preemption) y repetirla")
    return f"144 KiB por token · vLLM {v:,} tokens (= elegir.py) → 2 conversaciones de 4,096 · llama.cpp {ll:,} · vllm-omision no arranca · 4 GB: vLLM no"


def check_carga() -> str:
    cg = modulo("carga")
    c = {**caso(), "MAX_TOKENS": 6, "POR_PERSONA": 1}
    banco = json.loads(PREGUNTAS.read_text())
    with Falso("vllm-2", "vllm", slots=2) as f:
        m = sin_hacer(cg.una, f.url, "vllm-2", banco["preguntas"][0], banco["sistema"], c)
        exige(m.get("ok") and m["tokens_salida"] == 6 and m["ttft_ms"] and m["ttft_ms"] >= 15 and m["tpot_ms"] and m["tpot_ms"] > 0,
              lambda: f"una(): {m}. tokens_salida del usage (6), ttft_ms desde el envío (≥ 20 ms en el falso), tpot_ms = (e2e − ttft) ÷ (tokens − 1)")
        e = sin_hacer(cg.una, f.url, "vllm-2", {"id": "x", "texto": "ERROR400"}, "s", c)
        exige(e.get("ok") is False and e.get("status") == 400 and "maximum context" in e.get("error", ""),
              lambda: f"una() con un 400: {e}. El error se queda en la medida (status 400 y su mensaje), no tumba la carga")
        a, b = sin_hacer(cg.preguntas_de, 4, 8, banco, 11), sin_hacer(cg.preguntas_de, 4, 8, banco, 11)
        exige(a == b and len({q["id"] for q in a}) == 8 and a != cg.preguntas_de(2, 8, banco, 11),
              "preguntas_de(): las mismas para el mismo nivel y semilla, 8 distintas, y otras para otro nivel (random.Random(semilla + nivel).sample)")
        f.en_vuelo_max = 0
        r = sin_hacer(cg.cerrada, f.url, "vllm-2", banco["preguntas"][:8], 4, banco["sistema"], c)
        exige(len(r) == 8 and all("inicio_s" in x for x in r) and f.en_vuelo_max == 4,
              lambda: f"cerrada(…, a_la_vez=4): {len(r)} medidas, a la vez llegaron {f.en_vuelo_max} al motor. Tienen que ser 8 medidas con inicio_s, "
                      "y 4 abiertas a la vez (4 hilos): si llega 1, tus «personas» se turnan en vez de ir juntas")
        espera = sorted(x["ttft_ms"] for x in r)
        exige(espera[-1] > espera[0] + 20, f"cerrada(): con 4 personas y 2 slots, las de atrás esperan (TTFT {espera[0]:.0f} → {espera[-1]:.0f} ms). ¿Mides desde el envío?")
    texto = ('# HELP x\nvllm:num_requests_running{engine="0",model_name="a"} 2.0\nvllm:num_requests_running{engine="1",model_name="a"} 1.0\n'
             'vllm:e2e_request_latency_seconds_bucket{le="1.0"} 4.0\nvllm:e2e_request_latency_seconds_sum 9.5\nllamacpp:requests_deferred 3\nvllm:x NaN\n')
    mt = sin_hacer(cg.leer_metricas, texto)
    exige(mt == {"vllm:num_requests_running": 3.0, "llamacpp:requests_deferred": 3.0},
          f"leer_metricas(): {mt}. Suma las series de un mismo nombre (2 + 1 = 3), sin # ni _bucket ni _sum, y sin NaN")
    with Falso("llama-2", "llama", slots=2, tokens=60) as f:
        with contextlib.redirect_stdout(io.StringIO()):  # escalera() imprime su avance: aquí no hace falta verlo
            niv = sin_hacer(cg.escalera, f.url, "llama-2", "llama", {**c, "MAX_TOKENS": 60}, banco, [1, 4])
        exige([n["personas"] for n in niv] == [1, 4] and len(niv[1]["medidas"]) == 4 and niv[1]["metricas"].get("pico_en_fila", 0) >= 1,
              lambda: f"escalera(…, [1, 4]): {[(n['personas'], len(n['medidas']), n.get('metricas')) for n in niv]}. Un nivel por N, N × POR_PERSONA "
                      "medidas, y las métricas del motor (con 4 personas y 2 slots, alguien esperó en fila)")
    return "contra un motor falso con 2 slots: una petición, un 400 sin tumbar nada, 4 personas a la vez de verdad, la fila en /metrics"


def check_informe() -> str:
    inf = modulo("informe")
    p95 = sin_hacer(inf.percentil, list(range(1, 21)), 95)
    exige(p95 == 19 and inf.percentil([4, 1, 3, 2], 50) == 2 and inf.percentil([], 95) is None and inf.percentil([7], 95) == 7,
          f"percentil(1…20, 95) = {p95}; por rango más cercano es el 19.º (⌈0.95 × 20⌉ = 19). p50 de [4, 1, 3, 2] = 2; vacía → None")
    nivel = {"personas": 2, "duracion_s": 10.0, "medidas": [medida(100 + 10 * i, 20 + i) for i in range(19)] + [medida(None, None, ok=False)],
             "metricas": {"pico_en_fila": 1.0, "preemptions": 0.0}}
    r = sin_hacer(inf.resumir, nivel)
    exige(r["errores"] == 1 and r["peticiones"] == 20 and r["ttft_p95_ms"] == 280 and r["tpot_p95_ms"] == 38 and r["tokens_s"] == 380 and r["pico_en_fila"] == 1.0,
          lambda: f"resumir(): {r}. 1 error de 20; los percentiles solo de las 19 buenas (TTFT p95 = 280, TPOT p95 = 38); tokens_s = 19 × 200 ÷ 10 s = 380")
    crit = {"TTFT_P95_MS": 3000, "TPOT_P95_MS": 150, "ERRORES_MAX": 0, "DESEMPATE_MS": 100}  # fijo: el de caso.env lo revisa «criterio»
    exige(sin_hacer(inf.cumple, {**r, "errores": 0}, crit) == [] and len(inf.cumple(r, crit)) == 1
          and inf.cumple({**r, "errores": 0, "ttft_p95_ms": 3001}, crit),
          "cumple(): sin errores y bajo las rayas → []; con 1 error → una razón; TTFT p95 3,001 ms > 3,000 → no cumple")
    bien, mal = {**r, "errores": 0}, {**r, "errores": 0, "ttft_p95_ms": 9000}
    serie = [dict(bien, personas=1), dict(bien, personas=2), dict(mal, personas=4), dict(bien, personas=8)]
    n = sin_hacer(inf.atiende, serie, crit)
    exige(n == 2, f"atiende(1 sí, 2 sí, 4 no, 8 sí) = {n}; es 2: con 4 ya no alcanza, y lo de 8 fue suerte")
    exige(inf.atiende([dict(mal, personas=1), dict(bien, personas=2)], crit) == 0, "atiende(): si ni 1 persona cumple, son 0")
    f = lambda cfg, mot, at, t, ok=True: {"config": cfg, "motor": mot, "arranco": True, "atiende": at, "ttft_p95_en_atiende": t, "criterio_ok": ok}  # noqa: E731
    casos = [([f("vllm-8", "vllm", 8, 400), f("llama-2", "llama", 2, 100)], "vllm-8", "atiende a más"),
             ([f("vllm-8", "vllm", 8, 500), f("llama-8", "llama", 8, 300)], "llama-8", "mismo N: menor TTFT p95"),
             ([f("vllm-8", "vllm", 8, 300), f("llama-8", "llama", 8, 350)], "llama-8", "a menos de DESEMPATE_MS: llama.cpp"),
             ([f("vllm-8", "vllm", 8, 100), f("llama-8", "llama", 8, 400)], "vllm-8", "mismo N, vLLM 300 ms más rápido"),
             ([f("vllm-8", "vllm", 8, 100, ok=False), f("llama-8", "llama", 4, 400)], "llama-8", "la medida con otro criterio no cuenta"),
             ([dict(f("vllm-omision", "vllm", 0, None), arranco=False)], None, "nadie")]
    for filas, gana, que in casos:
        d = sin_hacer(inf.decidir, filas, crit)
        exige(d["config"] == gana, lambda d=d, gana=gana, que=que: f"decidir() ({que}): ganó {d['config']}, y con el criterio gana {gana}. {d['por_que']}")
    return "percentil por rango · resumen de un nivel con 1 error · cumple, atiende (se corta en el primer nivel que falla) y la decisión en 6 casos"


def check_criterio() -> str:
    c = caso()
    md = CRITERIO_MD.read_text()
    exige(f"{c['TTFT_P95_MS']:,}" in md and f"{c['TPOT_P95_MS']:,}" in md and str(c["DESEMPATE_MS"]) in md,
          lambda: f"caso.env dice TTFT_P95_MS={c['TTFT_P95_MS']}, TPOT_P95_MS={c['TPOT_P95_MS']} y DESEMPATE_MS={c['DESEMPATE_MS']}, y CRITERIO.md "
                  "dice otras cifras: el criterio cambió después de escribirse. Un criterio que se mueve viendo los resultados ya no decide nada: "
                  "regrésalo a lo que dice CRITERIO.md, o cambia los dos ANTES de medir y vuelve a medir todo")
    h = huella_criterio(c)
    for x in MEDIDAS:
        d = leer_json(carpeta(x) / "carga.json") or {}
        exige(d.get("criterio_sha256") == h, lambda x=x, d=d: f"entrada/{x}/carga.json se midió con el criterio {d.get('criterio')}, y hoy caso.env dice "
                                                               f"{criterio(c)}: el criterio cambió DESPUÉS de medir. Esa medición no cuenta")
    return f"CRITERIO.md y caso.env dicen lo mismo (TTFT p95 ≤ {c['TTFT_P95_MS']:,} ms, TPOT p95 ≤ {c['TPOT_P95_MS']} ms) · las 4 cargas se midieron con él"


def check_mac() -> str:
    base = CORRIDAS / "mac-llama-4"
    d = leer_json(base / "carga.json")
    exige(d, "falta corridas/mac-llama-4/carga.json: bash mac/ensayo.sh (≈ 2 min; antes brew install llama.cpp y bash laptop/bajar.sh q4)")
    exige(d.get("config") == "mac-llama-4" and [n["personas"] for n in d["niveles"]] == [1, 2, 4], "corridas/mac-llama-4/carga.json no es del ensayo (1, 2 y 4 personas)")
    malas = sum(not m["ok"] for n in d["niveles"] for m in n["medidas"])
    exige(malas == 0, f"el ensayo de tu Mac tuvo {malas} preguntas con error: lee corridas/mac-llama-4/llama-server.log")
    exige(any(n["metricas"].get("lecturas") for n in d["niveles"]), "el ensayo no leyó /metrics de llama-server (¿lo arrancaste con --metrics?)")
    cap = leer_texto(base / "captura.txt")
    exige("n_slots = 4" in cap, "corridas/mac-llama-4/captura.txt no dice «n_slots = 4»: llama-server no arrancó con 4 slots")
    p95 = sorted(m["ttft_ms"] for m in d["niveles"][-1]["medidas"])
    return f"tu Mac: 1, 2 y 4 personas sin errores · /metrics leído · con 4, la primera palabra tardó entre {p95[0]:,.0f} y {p95[-1]:,.0f} ms"


def check_listo() -> str:
    cp, inf = modulo("cupo"), modulo("informe")
    t, i = leer_json(CUPO), leer_json(INFORME)
    exige(t, "falta cupo.json: python3 pipeline/cupo.py")
    exige(t.get("ficha_sha256") == sha256_de(FICHA), "cupo.json es de otra ficha (cambió entrada/equipo.json): python3 pipeline/cupo.py")
    g = json.loads(FICHA.read_text())["gpu"]
    hoy = cp.todo({"nombre": g["nombre"], "vram_mib": g["vram_mib"], "cc": g["cc"]}, catalogo(), caso(), cp.modelos_ia())
    exige(hoy["configs"] == t["configs"], "cupo.json no es lo que da cupo.py hoy (¿cambió caso.env?): python3 pipeline/cupo.py")
    exige(i, "falta informe.json: python3 pipeline/informe.py")
    c, cat = caso(), catalogo()
    filas = [inf.fila(x, carpeta(x), cat, c) for x in CONFIGS]
    exige([(f["config"], f["atiende"]) for f in filas] == [(f["config"], f["atiende"]) for f in i["filas"]],
          "informe.json no es de lo que hay hoy en entrada/ (¿trajiste otra carga?): python3 pipeline/informe.py")
    d = i["decision"]
    exige(d == inf.decidir([f for f in filas if f["config"] in MEDIDAS or not f["arranco"]], criterio(c)),
          "la decisión de informe.json no es la que da decidir() hoy: python3 pipeline/informe.py")
    exige(d["config"], f"ninguna configuración atendió a alguien con el criterio: {d['descartadas']}")
    de = "con MUESTRAS de la laptop" if i["muestra"] else "tu laptop"
    return f"{de}: la estación 8 usa {d['motor']} ({d['config']}): {d['por_que'][:100]}"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "cupo": check_cupo, "carga": check_carga,
          "informe": check_informe, "criterio": check_criterio, "mac": check_mac, "listo": check_listo}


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
