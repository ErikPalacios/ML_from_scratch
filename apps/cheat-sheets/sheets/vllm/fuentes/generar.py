# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["transformers==5.27.1", "jinja2==3.1.6", "openai==3.77.0", "fastapi==0.170.8", "uvicorn==0.58.0"]
# ///
"""Hoja rápida de vLLM: servir un LLM con una API compatible con OpenAI.

Las tarjetas le hablan a un vLLM de verdad, que este script levanta en el puerto 18080 y apaga al terminar. Corre en el
procesador (vLLM publica un paquete de CPU para Apple Silicon) con un modelo de medio GB, Qwen2.5-0.5B-Instruct: sirve
para ver la forma de cada respuesta, no para medir velocidad. Lo que pide una GPU NVIDIA lleva `sin_correr`.

    uv run generar.py               (Mac con Apple Silicon, uv y jq; la primera vez baja ~2.5 GB)

Las opciones están en la cabecera de `tools/hoja_rapida.py`. Si solo cambia el texto, `--render` no levanta nada.
"""

from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import PATH_LIMPIO, Hoja  # noqa: E402

VERSION = "0.36.0"
RUEDA = (f"vllm @ https://github.com/vllm-project/vllm/releases/download/v{VERSION}/"
         f"vllm-{VERSION}+cpu-cp311-abi3-macosx_11_0_arm64.whl")
MODELO = "Qwen/Qwen2.5-0.5B-Instruct"
URL = "http://localhost:18080"

# El comando con el que se levanta el servidor de la hoja: es el mismo texto de la tarjeta arrancar-1
SERVIR = f"""\
vllm serve {MODELO} \\
  --served-model-name alba-chat --port 18080 \\
  --max-model-len 2048 --max-num-seqs 8 \\
  --kv-cache-memory-bytes 1G --enforce-eager \\
  --enable-auto-tool-choice --tool-call-parser hermes \\
  --enable-prompt-tokens-details \\
  --enable-lora --lora-modules titulos=./titulos"""

ALBA_PY = '''\
from time import perf_counter
from openai import OpenAI

cliente = OpenAI()   # lee OPENAI_BASE_URL y OPENAI_API_KEY

def pedir(texto, max_tokens=30, **extra):
    """Pide en streaming y mide. Devuelve (segundos al primer token, segundos en total, usage)."""
    inicio, primero = perf_counter(), None
    for parte in cliente.chat.completions.create(
            model="alba-chat", messages=[{"role": "user", "content": texto}], max_tokens=max_tokens,
            stream=True, stream_options={"include_usage": True}, extra_body=extra):
        if primero is None and parte.choices and parte.choices[0].delta.content:
            primero = perf_counter() - inicio
    return primero, perf_counter() - inicio, parte.usage
'''

# Doce peticiones a la vez y largas: llenan los 8 lugares del servidor y dejan 4 en la fila
CARGA_PY = '''\
from concurrent.futures import ThreadPoolExecutor
from alba import pedir
with ThreadPoolExecutor(12) as grupo:
    list(grupo.map(lambda i: pedir(f"Cuenta la historia de la publicación P-10{i:02}", 120, ignore_eos=True), range(12)))
'''

MEDIR_PY = '''\
from alba import pedir
primero, total, _ = pedir("Describe una bicicleta usada", 60, ignore_eos=True)
print(f"primer token a los {primero:.1f} s, final a los {total:.1f} s")
'''

BIN = Path(tempfile.gettempdir()).resolve() / "hoja-vllm-bin"   # aquí queda el comando `vllm` que ven las tarjetas
ENTORNO = {
    "PATH": f"{BIN}:{PATH_LIMPIO}", "VLLM": URL, "OPENAI_BASE_URL": f"{URL}/v1", "OPENAI_API_KEY": "sin-llave",
    "VLLM_NO_USAGE_STATS": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_PROGRESS_BARS": "1",
    "TRANSFORMERS_VERBOSITY": "error", "PYTHONWARNINGS": "ignore",
    **{k: os.environ[k] for k in ("HF_HOME", "HF_HUB_OFFLINE", "UV_CACHE_DIR") if k in os.environ},
}


def escribir_lora(carpeta: Path) -> None:
    """Un adaptador LoRA de prueba en ceros (contesta igual que el modelo base): basta para ver cómo se sirve."""
    carpeta.mkdir()
    rango, ancho, cabecera, hasta = 8, 896, {}, 0
    for capa in range(24):
        for parte, forma in (("lora_A", [rango, ancho]), ("lora_B", [ancho, rango])):
            bytes_ = 4 * rango * ancho
            cabecera[f"base_model.model.model.layers.{capa}.self_attn.q_proj.{parte}.weight"] = {
                "dtype": "F32", "shape": forma, "data_offsets": [hasta, hasta + bytes_]}
            hasta += bytes_
    texto = json.dumps(cabecera).encode()
    (carpeta / "adapter_model.safetensors").write_bytes(struct.pack("<Q", len(texto)) + texto + bytes(hasta))
    (carpeta / "adapter_config.json").write_text(json.dumps({
        "peft_type": "LORA", "task_type": "CAUSAL_LM", "base_model_name_or_path": MODELO, "r": rango, "lora_alpha": 16,
        "lora_dropout": 0.0, "bias": "none", "target_modules": ["q_proj"], "inference_mode": True}), encoding="utf-8")


def crear_mundo(raiz: Path) -> None:
    raiz.mkdir(parents=True)
    BIN.mkdir(exist_ok=True)
    (BIN / "vllm").write_text(f"#!/bin/bash\nexec uvx --python 3.12 --from '{RUEDA}' vllm \"$@\"\n", encoding="utf-8")
    (BIN / "python").write_text(f"#!/bin/bash\nexec '{sys.executable}' \"$@\"\n", encoding="utf-8")
    for orden in ("vllm", "python"):
        (BIN / orden).chmod(0o755)
    atexit.register(shutil.rmtree, BIN, True)
    (raiz / "alba.py").write_text(ALBA_PY, encoding="utf-8")
    (raiz / "medir.py").write_text(MEDIR_PY, encoding="utf-8")
    (raiz / "carga.py").write_text(CARGA_PY, encoding="utf-8")
    escribir_lora(raiz / "titulos")
    with urllib.request.urlopen(f"https://huggingface.co/{MODELO}/resolve/main/config.json") as r:
        (raiz / "config.json").write_bytes(r.read())
    with open(raiz / "vllm.log", "wb") as log:
        proceso = subprocess.Popen(["/bin/bash", "-c", "exec " + SERVIR], cwd=raiz, stdout=log, stderr=log, start_new_session=True,
                                   env={"HOME": os.environ["HOME"], **ENTORNO})
    atexit.register(apagar, proceso)
    for _ in range(200):
        try:
            urllib.request.urlopen(f"{URL}/health", timeout=3)
            time.sleep(1)
            return
        except OSError:
            if proceso.poll() is not None:
                raise SystemExit("vLLM no arrancó:\n" + (raiz / "vllm.log").read_text()[-3000:])
            time.sleep(3)
    raise SystemExit("vLLM tardó más de 10 minutos en arrancar")


def apagar(proceso: subprocess.Popen) -> None:
    if proceso.poll() is None:
        os.killpg(proceso.pid, signal.SIGTERM)
        try:
            proceso.wait(30)
        except subprocess.TimeoutExpired:
            os.killpg(proceso.pid, signal.SIGKILL)


# Un segundo vLLM en el 18081, solo para la tarjeta que lo pide (`flags` cambia); se apaga en `despues`
def segundo(flags: str) -> dict:
    return {
        "antes": f"""
            set -m
            vllm serve {MODELO} --served-model-name alba-chat --port 18081 --max-model-len 2048 \\
              --kv-cache-memory-bytes 500M --enforce-eager {flags} > segundo.log 2>&1 < /dev/null &
            echo $! > segundo.pid
            for i in $(seq 1 120); do curl -sf -o /dev/null localhost:18081/health && exit 0; sleep 2; done
            tail -5 segundo.log; exit 1""",
        "despues": "kill -TERM -- -$(cat segundo.pid); for i in $(seq 1 30); do curl -s -o /dev/null localhost:18081/health || break; sleep 1; done",
    }


CON_FILA = {"antes": """
                "$PYTHON" carga.py > /dev/null 2>&1 < /dev/null & echo $! > carga.pid
                for i in $(seq 1 120); do curl -s $VLLM/metrics | grep -q '^vllm:num_requests_running.* 8.0' && break; sleep 0.3; done""",
            "despues": "kill $(cat carga.pid); sleep 2"}

DESPUES_DE_CARGA = {"antes": '"$PYTHON" carga.py > /dev/null'}

GPU = "pide una GPU NVIDIA."

SECCIONES = [
    {
        "id": "tokens",
        "titulo": "Tokens: lo que de verdad se cuenta",
        "corto": "Tokens",
        "que": "Un LLM no lee palabras: lee tokens, pedazos de texto con un número. El contexto, la memoria, la velocidad y el costo se miden en tokens.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "Ver en qué pedazos se parte un texto",
                "fn": "encode",
                "py": """
                    from transformers import AutoTokenizer
                    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
                    ids = tok.encode("Vendo bicicleta rodada 26")
                    print(ids)
                    print([tok.decode([i]) for i in ids])
                """,
                "params": [("AutoTokenizer", "el tokenizer: la pieza que parte el texto en tokens. Cada familia de modelos trae el suyo"),
                           ("encode", "de texto a números"), ("decode", "de números a texto"),
                           ("' bic'", "el espacio de adelante va dentro del token")],
                "ojo": "Cuenta siempre con el tokenizer del modelo que sirves: el mismo texto da otro número en otro modelo.",
            },
            {
                "titulo": "Cuántos tokens de más pide el español",
                "fn": "len(tok.encode(texto))",
                "py": """
                    from transformers import AutoTokenizer
                    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
                    for texto in ("¿La bicicleta sigue disponible y la puedes enviar a Guadalajara?",
                                  "Is the bicycle still available and can you ship it to Guadalajara?"):
                        print(len(texto.split()), "palabras,", len(tok.encode(texto)), "tokens")
                """,
                "params": [("texto.split()", "palabras: lo que contaría una persona"),
                           ("tok.encode", "tokens: lo que cuentan el modelo, la memoria y la factura")],
                "ojo": "La regla de «4 caracteres por token» salió del inglés: en español se queda corta. Mide con tus propios textos.",
            },
            {
                "titulo": "Lo que el modelo lee en un chat",
                "fn": "apply_chat_template",
                "py": """
                    from transformers import AutoTokenizer
                    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
                    mensajes = [{"role": "system", "content": "Ayudas a vender en Alba."},
                                {"role": "user", "content": "¿Qué precio le pongo?"}]
                    print(tok.apply_chat_template(mensajes, tokenize=False, add_generation_prompt=True))
                """,
                "params": [("apply_chat_template", "la plantilla de chat: junta los mensajes en un solo texto, con las marcas con las que se entrenó el modelo"),
                           ("<|im_start|>", "una marca de este modelo; vale por un solo token"),
                           ("add_generation_prompt", "deja abierto el turno del asistente, para que el modelo conteste ahí")],
                "ojo": "En /v1/chat/completions vLLM aplica la plantilla por ti. En /v1/completions no: el texto entra crudo.",
            },
            {
                "titulo": "Contar tokens como los cuenta el servidor",
                "fn": "/tokenize",
                "cmd": """
                    curl -s $VLLM/tokenize --json '{"model": "alba-chat", "prompt": "Hola"}' | jq -c '[.count, .max_model_len]'
                    curl -s $VLLM/tokenize --json '{"model": "alba-chat", "messages": [{"role": "user", "content": "Hola"}]}' | jq .count
                """,
                "params": [("prompt", "solo el texto"), ("messages", "el chat completo, con las marcas de la plantilla"),
                           (".max_model_len", "la ventana de contexto: cuántos tokens caben entre pregunta y respuesta"),
                           ("--json", "de curl 7.82 en adelante: manda un POST con ese JSON")],
                "ojo": "Un «Hola» en chat pesa mucho más que un token: la plantilla de este modelo agrega un mensaje system si no mandas uno.",
            },
            {
                "titulo": "Leer es rápido, escribir es lento",
                "fn": "pedir",
                "py": """
                    from alba import pedir
                    _, leer, uso = pedir("bici rodada 26 " * 200, max_tokens=1)
                    print(f"{uso.prompt_tokens} leídos: {leer / uso.prompt_tokens * 1000:.1f} ms cada uno")
                    _, escribir, uso = pedir("Cuenta una historia", max_tokens=200, ignore_eos=True)
                    print(f"{uso.completion_tokens} escritos: {escribir / uso.completion_tokens * 1000:.1f} ms cada uno")
                """,
                "params": [("prefill", "leer la pregunta: todos sus tokens se calculan juntos"),
                           ("decode", "escribir la respuesta: una vuelta completa del modelo por cada token"),
                           ("ignore_eos", "solo para medir: no para hasta llegar a max_tokens")],
                "ojo": "Los tiempos son de una Mac sin GPU: en una GPU la distancia es mucho mayor. Por eso una respuesta larga cuesta más que una pregunta larga.",
            },
        ],
    },
    {
        "id": "memoria",
        "titulo": "Memoria: cuántas conversaciones caben",
        "corto": "Memoria",
        "que": "La memoria de la GPU se va en dos cosas: los pesos del modelo, que son fijos, y el KV cache, que crece con cada token de cada conversación.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "Cuánto pesa el modelo",
                "fn": "parametros * bytes_",
                "py": """
                    parametros = 8e9   # un modelo «8B»: 8 mil millones de números
                    for formato, bytes_ in {"BF16": 2, "FP8": 1, "INT4": 0.5}.items():
                        print(f"{formato:5}{parametros * bytes_ / 1e9:5.0f} GB")
                """,
                "params": [("BF16", "2 bytes por número: como se publican casi todos los modelos"),
                           ("FP8", "1 byte por número"), ("INT4", "medio byte (AWQ y GPTQ)")],
                "ojo": "Es solo el modelo quieto. Si los pesos llenan la GPU, no queda lugar para atender a nadie.",
            },
            {
                "titulo": "Cuánta memoria pide cada token (KV cache)",
                "fn": "num_key_value_heads",
                "py": """
                    import json
                    c = json.load(open("config.json"))
                    por_cabeza = c["hidden_size"] // c["num_attention_heads"]
                    kv = 2 * c["num_hidden_layers"] * c["num_key_value_heads"] * por_cabeza * 2
                    print(kv, "bytes por token =", kv / 1024, "KiB")
                """,
                "params": [("KV cache", "lo que el modelo guarda de cada token que ya leyó, para no volver a calcularlo"),
                           ("el primer 2", "se guardan dos cosas: K y V"), ("el último 2", "bytes por número en BF16"),
                           ("config.json", "viene en la carpeta de cualquier modelo de Hugging Face")],
                "ojo": "Usa num_key_value_heads y no num_attention_heads: aquí son 2 contra 14, y la cuenta saldría 7 veces más grande.",
            },
            {
                "titulo": "Tu cuenta contra la de vLLM",
                "fn": "KV cache size",
                "cmd": """
                    grep -o 'KV cache size.*' vllm.log
                    echo $(( 1024 * 1024 * 1024 / 12288 ))
                """,
                "params": [("KV cache size", "cuántos tokens caben a la vez, sumando todas las conversaciones"),
                           ("Maximum concurrency", "cuántas conversaciones caben si todas llenan su contexto"),
                           ("12288", "los bytes por token de la tarjeta anterior; este servidor tiene 1 GiB para KV")],
                "ojo": "vLLM reparte el KV en bloques completos: por eso le salen unos tokens menos que a ti. Al arrancar, su número es el que manda.",
            },
            {
                "titulo": "Cuántas conversaciones caben en 24 GB",
                "fn": "kv_token",
                "py": """
                    kv_token = 128 * 1024         # bytes: Llama 3.1 8B (32 capas, 8 KV heads de 128)
                    for formato, pesos in {"BF16": 16, "FP8": 8}.items():
                        libres = (24 - pesos - 2) * 1e9 / kv_token    # 2 GB de margen, a ojo
                        for largo in (2_000, 8_000, 32_000):
                            print(f"{formato:5}{largo:>7,} tokens cada una: {int(libres / largo):>3} a la vez")
                """,
                "params": [("24", "GB de la GPU"), ("largo", "pregunta más respuesta de cada conversación"),
                           ("libres", "tokens de KV que quedan después de los pesos")],
                "ojo": "Una conversación 4 veces más larga ocupa 4 veces más. Por eso --max-model-len se fija con lo que tu producto necesita, no con lo que el modelo aguanta.",
            },
        ],
    },
    {
        "id": "arrancar",
        "titulo": "Arrancar el servidor",
        "corto": "Arrancar",
        "que": "vllm serve baja el modelo, lo carga y levanta un servidor HTTP con la misma API que OpenAI.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Levantar un modelo",
                "fn": "vllm serve",
                "cmd": SERVIR,
                "correr": "grep -oE 'version [0-9.]+|Loading weights took [0-9.]+ seconds|KV cache size: [0-9,]+ tokens|Application startup complete' vllm.log",
                "params": [("--served-model-name", "el nombre con el que lo piden los clientes"),
                           ("--max-model-len", "tokens máximos por conversación, pregunta más respuesta"),
                           ("--max-num-seqs", "cuántas conversaciones avanzan a la vez, como máximo"),
                           ("--enforce-eager", "arranca antes y genera más lento: para probar, no para producción"),
                           ("lo demás", "se explica en API (herramientas), Batching (detalle de tokens) y Grandes (LoRA)")],
                "ojo": "Es el servidor que contesta en toda la hoja. Sin --max-model-len toma el contexto completo del modelo; sin --port, usa el 8000.",
            },
            {
                "titulo": "¿Ya está listo?",
                "fn": "/health",
                "cmd": """
                    curl -s -o /dev/null -w '%{http_code}\\n' $VLLM/health
                    curl -s $VLLM/version
                """,
                "params": [("200", "el motor vive y ya atiende"), ("503", "el motor murió: hay que reiniciar el servidor"),
                           ("nadie contesta", "todavía está cargando el modelo")],
                "ojo": "Un modelo grande tarda minutos en cargar. En Kubernetes dale un startupProbe largo a /health, o lo reinicia antes de que termine.",
            },
            {
                "titulo": "Qué modelo sirve y con cuánto contexto",
                "fn": "/v1/models",
                "cmd": "curl -s $VLLM/v1/models | jq '.data[0] | {id, root, max_model_len}'",
                "params": [("id", "el nombre que va en el campo model de cada petición"), ("root", "el modelo que hay detrás"),
                           ("max_model_len", "el contexto con el que arrancó")],
                "ojo": "Es lo primero que revisas si un cliente recibe un 404: casi siempre pide otro nombre.",
            },
            {
                "titulo": "Las flags de memoria en una GPU",
                "fn": "--gpu-memory-utilization",
                "cmd": """
                    vllm serve Qwen/Qwen2.5-7B-Instruct \\
                      --served-model-name alba-chat --dtype auto \\
                      --max-model-len 8192 --max-num-seqs 64 \\
                      --gpu-memory-utilization 0.5
                """,
                "sin_correr": GPU,
                "params": [("--gpu-memory-utilization", "qué parte de la GPU puede usar este vLLM, entre 0 y 1: pesos más KV cache. 0.5 de una GPU de 48 GB son 24"),
                           ("--dtype auto", "el formato en que viene el modelo (es el valor por defecto)"),
                           ("--max-num-seqs", "es un tope, no reserva KV cache: subirlo no hace que quepan más")],
                "ojo": "Desde la v0.34, en NVIDIA vLLM mide la memoria libre y toma lo que puede: la documentación recomienda no poner esta flag, salvo que compartas la GPU con otro proceso, como aquí.",
            },
            {
                "titulo": "Con Docker",
                "fn": "--ipc=host",
                "cmd": """
                    docker run --gpus all --ipc=host -p 8000:8000 \\
                      -v ~/.cache/huggingface:/root/.cache/huggingface \\
                      -e HF_TOKEN \\
                      vllm/vllm-openai:v0.36.0 \\
                      --model Qwen/Qwen2.5-7B-Instruct --max-model-len 8192
                """,
                "sin_correr": GPU,
                "params": [("--gpus all", "le presta las GPUs al contenedor"),
                           ("--ipc=host", "memoria compartida de sobra: la usan los procesos de vLLM entre ellos, sobre todo con varias GPUs"),
                           ("-v …/huggingface", "guarda el modelo afuera: el siguiente arranque no lo vuelve a bajar"),
                           ("HF_TOKEN", "solo para modelos que piden permiso en Hugging Face")],
                "ojo": "La imagen ya ejecuta vllm serve: después de su nombre van solo las flags. Fija la versión: los valores por defecto cambian de una a otra.",
            },
            {
                "titulo": "Pedir una llave para entrar",
                "fn": "--api-key",
                "cmd": """
                    # el servidor del puerto 18081 arrancó con --api-key clave-de-prueba
                    codigo() { curl -s -o /dev/null -w '%{http_code}\\n' "$@"; }
                    codigo localhost:18081/v1/models
                    codigo localhost:18081/v1/models -H 'Authorization: Bearer clave-de-prueba'
                    codigo localhost:18081/metrics
                """,
                **segundo("--api-key clave-de-prueba"),
                "params": [("--api-key", "una llave que comparten todos; también se lee de VLLM_API_KEY"),
                           ("401", "sin llave, o con otra"), ("Authorization: Bearer", "así la manda también el cliente de openai")],
                "ojo": "Solo protege /v1, /v2, /inference y /cohere: /metrics quedó abierto, y también /invocations, que genera texto. No expongas vLLM a internet: ponle enfrente un gateway.",
            },
        ],
    },
    {
        "id": "api",
        "titulo": "Pedirle respuestas",
        "corto": "API",
        "que": "La misma API que OpenAI: cualquier cliente de openai funciona si le cambias la dirección.",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "La primera petición",
                "fn": "messages",
                "json": """
                    {
                      "model": "alba-chat",
                      "messages": [
                        {"role": "system", "content": "Contestas en una frase corta."},
                        {"role": "user", "content": "¿Conviene limpiar la bicicleta antes de venderla?"}
                      ],
                      "max_tokens": 60,
                      "temperature": 0
                    }
                """,
                "archivo": "pedido.json",
                "correr": "curl -s $VLLM/v1/chat/completions --json @pedido.json | jq -r '.choices[0].message.content, .choices[0].finish_reason, .usage.completion_tokens'",
                "params": [("messages", "la conversación: system da las instrucciones, user pregunta"),
                           ("max_tokens", "tope de tokens de la respuesta"), ("temperature", "0: siempre el token más probable; más alto, más variado"),
                           ("finish_reason", "por qué paró: stop, terminó solo; length, lo cortó el tope")],
                "ojo": "Este modelo pesa medio GB y dice disparates: aquí importa la forma de la respuesta. Uno de 7B o más contesta mucho mejor con la misma petición.",
            },
            {
                "titulo": "Desde Python, con el cliente de openai",
                "fn": "base_url",
                "py": """
                    from openai import OpenAI
                    cliente = OpenAI(base_url="http://localhost:18080/v1", api_key="sin-llave")
                    r = cliente.chat.completions.create(
                        model="alba-chat", temperature=0, max_tokens=40,
                        messages=[{"role": "user", "content": "Escribe un saludo corto en español para una persona que vende bicicletas"}])
                    print(r.choices[0].message.content)
                    print(r.usage.prompt_tokens, "+", r.usage.completion_tokens, "=", r.usage.total_tokens)
                """,
                "params": [("base_url", "la dirección de tu vLLM, terminada en /v1"),
                           ("api_key", "el cliente la exige; si vLLM arrancó sin --api-key, vale cualquier texto"),
                           ("extra_body", "aquí van las opciones que solo tiene vLLM, como top_k"),
                           ("usage", "cuántos tokens entraron y cuántos salieron")],
                "ojo": "Sin base_url, el cliente le habla a OpenAI: tus textos salen de tu red. También lee la dirección de OPENAI_BASE_URL.",
            },
            {
                "titulo": "Un stream por dentro (SSE)",
                "fn": '"stream"',
                "json": """
                    {
                      "model": "alba-chat",
                      "messages": [{"role": "user", "content": "Di hola"}],
                      "max_tokens": 4,
                      "temperature": 0,
                      "stream": true,
                      "stream_options": {"include_usage": true}
                    }
                """,
                "archivo": "stream.json",
                "correr": "curl -sN $VLLM/v1/chat/completions --json @stream.json | grep -oE '\"delta\":\\{[^}]*\\}|\"finish_reason\":\"[a-z]+\"|\"usage\":.\"prompt_tokens\":[0-9]+|\\[DONE\\]'",
                "params": [("SSE", "Server-Sent Events: una sola respuesta HTTP que llega en renglones data: {…}"),
                           ("delta", "el pedazo nuevo de texto; el primero trae solo el rol"),
                           ("include_usage", "agrega al final un evento con el conteo de tokens"),
                           ("-N", "que curl enseñe cada evento cuando llega"), ("grep", "deja solo lo que cambia de cada evento")],
                "ojo": "Si el stream se corta sin [DONE], la respuesta quedó a medias aunque el código HTTP haya sido 200.",
            },
            {
                "titulo": "Recibir el stream en Python",
                "fn": "stream=True",
                "py": """
                    from openai import OpenAI
                    partes = OpenAI().chat.completions.create(
                        model="alba-chat", temperature=0, max_tokens=25, stream=True,
                        messages=[{"role": "user", "content": "Escribe en español un título para vender una guitarra"}])
                    for parte in partes:
                        if parte.choices and parte.choices[0].delta.content:
                            print(parte.choices[0].delta.content, end="|", flush=True)
                """,
                "params": [("stream=True", "la respuesta llega token por token, en vez de esperar a que termine"),
                           ("delta.content", "el pedazo nuevo; aquí van separados con | para que se vean"),
                           ("flush=True", "que se vea de inmediato en la pantalla")],
                "ojo": "Revisa parte.choices antes de usarlo: el evento de usage trae la lista vacía y choices[0] truena.",
            },
            {
                "titulo": "Que siempre conteste un JSON con tu forma",
                "fn": "response_format",
                "json": """
                    {
                      "model": "alba-chat", "temperature": 0,
                      "messages": [{"role": "user", "content": "Publicación: iPhone 13 usado. Precio: 7999 pesos. Saca la categoría y el precio."}],
                      "response_format": {"type": "json_schema", "json_schema": {"name": "ficha", "schema": {
                        "type": "object",
                        "properties": {
                          "categoria": {"enum": ["Bicicletas", "Celulares", "Guitarras", "Joyería"]},
                          "precio_mxn": {"type": "integer", "maximum": 100000}},
                        "required": ["categoria", "precio_mxn"], "additionalProperties": false}}}
                    }
                """,
                "archivo": "ficha.json",
                "correr": "curl -s $VLLM/v1/chat/completions --json @ficha.json | jq '.choices[0].message.content | fromjson'",
                "params": [("json_schema", "vLLM solo deja salir tokens que cumplen el esquema (salida estructurada)"),
                           ("enum", "los únicos valores permitidos"),
                           ("maximum", "pon un tope: sin él, el esquema acepta un número de cualquier largo, y un modelo chico puede seguir escribiendo cifras"),
                           ("fromjson", "content llega como texto: hay que convertirlo")],
                "ojo": "Garantiza la forma, no que el dato sea cierto: aquí el precio está bien, pero un iPhone no es una guitarra. Con un max_tokens corto, el JSON también sale cortado.",
            },
            {
                "titulo": "Que elija una opción de una lista",
                "fn": "structured_outputs",
                "py": """
                    from openai import OpenAI
                    r = OpenAI().chat.completions.create(
                        model="alba-chat", temperature=0,
                        messages=[{"role": "user", "content": "¿Qué se vende? Guitarra acústica Yamaha, 3200 pesos"}],
                        extra_body={"structured_outputs": {"choice": ["Bicicletas", "Celulares", "Guitarras", "Joyería"]}})
                    r.choices[0].message.content
                """,
                "params": [("choice", "contesta exactamente uno de estos textos"),
                           ("regex, json, grammar", "otras formas de limitar la salida; una sola por petición"),
                           ("extra_body", "porque structured_outputs es de vLLM, no de OpenAI")],
                "ojo": "Siempre contesta algo de la lista, aunque ninguna opción sirva: agrega una como «Otra».",
            },
            {
                "titulo": "Que pida usar una función tuya (tool calling)",
                "fn": '"tools"',
                "json": """
                    {
                      "model": "alba-chat", "temperature": 0,
                      "messages": [{"role": "user", "content": "¿Cuánto cuesta la publicación P-1003?"}],
                      "tools": [{"type": "function", "function": {
                        "name": "ver_publicacion",
                        "description": "Da el precio y el estado de una publicación",
                        "parameters": {"type": "object",
                                       "properties": {"id": {"type": "string"}},
                                       "required": ["id"]}}}]
                    }
                """,
                "archivo": "herramienta.json",
                "correr": "curl -s $VLLM/v1/chat/completions --json @herramienta.json | jq '.choices[0] | .finish_reason, .message.tool_calls[0].function'",
                "params": [("tools", "las funciones que el modelo puede pedir"), ("tool_calls", "cuál quiere usar y con qué argumentos (un texto JSON)"),
                           ("--enable-auto-tool-choice", "el servidor tiene que arrancar con esta flag…"),
                           ("--tool-call-parser", "…y con el lector de su familia: hermes para Qwen2.5")],
                "ojo": "vLLM no ejecuta nada: tu código corre la función y manda el resultado en un mensaje con role tool. Valida los argumentos antes de usarlos.",
            },
        ],
    },
    {
        "id": "batching",
        "titulo": "Atender a muchos a la vez",
        "corto": "Batching",
        "que": "En cada paso, vLLM avanza un token de todas las conversaciones juntas. Si una termina, otra entra en el paso siguiente: eso es batching continuo.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "De una en una contra ocho a la vez",
                "fn": "ThreadPoolExecutor",
                "py": """
                    from concurrent.futures import ThreadPoolExecutor
                    from time import perf_counter
                    from alba import pedir
                    for a_la_vez in (1, 8):
                        inicio = perf_counter()
                        with ThreadPoolExecutor(a_la_vez) as grupo:
                            usos = list(grupo.map(lambda i: pedir(f"Describe la publicación P-10{i:02}", 60, ignore_eos=True)[2], range(8)))
                        tokens = sum(u.completion_tokens for u in usos)
                        print(f"{a_la_vez} a la vez: {tokens} tokens, {tokens / (perf_counter() - inicio):.0f} por segundo")
                """,
                "params": [("ThreadPoolExecutor", "manda varias peticiones al mismo tiempo"),
                           ("batching continuo", "el modelo lee sus pesos una vez por paso y avanza a todas: por eso rinde más")],
                "ojo": "No juntes tú las peticiones en lotes: mándalas en cuanto llegan y vLLM las acomoda.",
            },
            {
                "titulo": "Cuántas corren y cuántas esperan",
                "fn": "num_requests_waiting",
                "cmd": """
                    # mientras llegan 12 peticiones a la vez, a un servidor con --max-num-seqs 8
                    curl -s $VLLM/metrics | grep -E '^vllm:(num_requests_running|num_requests_waiting|kv_cache_usage_perc)\\{'
                """,
                **CON_FILA,
                "params": [("num_requests_running", "avanzando en este momento"), ("num_requests_waiting", "en la fila"),
                           ("kv_cache_usage_perc", "qué parte del KV cache está ocupada, de 0 a 1")],
                "ojo": "Fila con KV libre: el tope es --max-num-seqs. Fila con el KV cerca de 1: falta memoria, y subir --max-num-seqs lo empeora.",
            },
            {
                "titulo": "Cuidar a los que ya están escribiendo",
                "fn": "--max-num-batched-tokens",
                "cmd": """
                    vllm serve Qwen/Qwen2.5-7B-Instruct --max-model-len 8192 \\
                      --max-num-batched-tokens 2048 \\
                      --scheduling-policy priority
                """,
                "sin_correr": GPU,
                "params": [("--max-num-batched-tokens", "tokens por paso, entre lo que se lee y lo que se escribe. Una pregunta más larga se lee en partes"),
                           ("2048", "bajo: las respuestas fluyen parejas. Alto: el primer token de las preguntas largas llega antes"),
                           ("--scheduling-policy priority", "atiende primero el número más chico del campo priority; sin la flag, por orden de llegada")],
                "ojo": "Es un intercambio entre dos esperas, no una mejora gratis: cámbialo midiendo con tu tráfico.",
            },
            {
                "titulo": "No volver a leer lo que ya se leyó (prefix caching)",
                "fn": "cached_tokens",
                "py": """
                    from alba import pedir
                    reglas = "Eres el asistente de Alba. Contesta corto, amable y sin inventar precios. " * 25
                    for pregunta in ("¿Sigue disponible la P-1001?", "¿Haces envíos a Puebla?"):
                        _, _, uso = pedir(reglas + pregunta, max_tokens=5)
                        print(uso.prompt_tokens, "de entrada,", uso.prompt_tokens_details.cached_tokens, "ya leídos")
                """,
                "params": [("prefix caching", "si dos peticiones empiezan igual, la segunda reusa el KV de ese comienzo. Viene prendido"),
                           ("cached_tokens", "cuántos tokens se ahorró; sale si arrancas con --enable-prompt-tokens-details")],
                "ojo": "Solo cuenta lo idéntico desde el primer token, y en bloques completos: de 128 tokens aquí, de 64 en NVIDIA desde la v0.34. Baja el tiempo al primer token; no acelera la escritura.",
            },
            {
                "titulo": "Que dos clientes no compartan esa caché",
                "fn": "cache_salt",
                "py": """
                    from alba import pedir
                    reglas = "Instrucciones de la tienda: contesta corto y sin inventar precios. " * 25
                    for sal in ("V-201", "V-201", "V-202"):
                        _, _, uso = pedir(reglas + "¿Tienes factura?", max_tokens=5, cache_salt=sal)
                        print(sal, uso.prompt_tokens_details.cached_tokens, "ya leídos")
                """,
                "params": [("cache_salt", "un texto que separa las cachés: solo reusan las peticiones con la misma sal")],
                "ojo": "Sin sal, alguien puede adivinar por el tiempo de respuesta si otro cliente ya mandó un texto. Con sal pierdes el reúso entre clientes.",
            },
        ],
    },
    {
        "id": "metricas",
        "titulo": "Medir qué tan rápido contesta",
        "corto": "Métricas",
        "que": "Dos números de quien espera: cuánto tarda el primer token (TTFT) y cuánto cada uno de los demás (TPOT). Y uno del servidor: tokens por segundo.",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "TTFT y TPOT de una petición",
                "fn": "TPOT",
                "py": """
                    from time import perf_counter
                    from openai import OpenAI
                    inicio, llegadas = perf_counter(), []
                    for parte in OpenAI().chat.completions.create(model="alba-chat", stream=True, max_tokens=40,
                            messages=[{"role": "user", "content": "Describe una bicicleta usada"}]):
                        if parte.choices and parte.choices[0].delta.content:
                            llegadas.append(perf_counter() - inicio)
                    print(f"TTFT {llegadas[0]:.2f} s")
                    print(f"TPOT {(llegadas[-1] - llegadas[0]) / (len(llegadas) - 1) * 1000:.0f} ms")
                """,
                "params": [("TTFT", "time to first token: fila más lectura de la pregunta"),
                           ("TPOT", "time per output token: el promedio entre tokens, sin contar el primero"),
                           ("ITL", "inter-token latency: cada una de esas pausas por separado")],
                "ojo": "50 ms de TPOT son 20 tokens por segundo para quien lee. Sin stream=True no puedes medir ninguno de los dos.",
            },
            {
                "titulo": "p50 y p95 con varias personas a la vez",
                "fn": "quantiles",
                "py": """
                    from concurrent.futures import ThreadPoolExecutor
                    from statistics import quantiles
                    from alba import pedir
                    with ThreadPoolExecutor(8) as grupo:
                        ttft = list(grupo.map(lambda i: pedir(f"¿Qué opinas de la P-10{i:02}?")[0], range(24)))
                    cortes = quantiles(ttft, n=20)
                    print(f"p50 {cortes[9]:.2f} s   p95 {cortes[18]:.2f} s")
                """,
                "params": [("p50", "la mitad esperó menos que esto"), ("p95", "95 de cada 100 esperaron menos: es lo que prometes"),
                           ("n=20", "parte los datos en 20: el corte 19 (cortes[18]) es el p95")],
                "ojo": "Con 24 peticiones el p95 depende de una o dos. Para decidir algo, mide cientos.",
            },
            {
                **DESPUES_DE_CARGA,
                "titulo": "Los contadores del servidor",
                "fn": "/metrics",
                "cmd": "curl -s $VLLM/metrics | grep -E '^vllm:(prompt_tokens|generation_tokens|num_preemptions)_total|^vllm:request_success_total.*\"(stop|length|abort)\"'",
                "params": [("prompt_tokens_total", "tokens leídos desde que arrancó"), ("generation_tokens_total", "tokens escritos"),
                           ("request_success_total", "peticiones terminadas, por finish_reason"),
                           ("num_preemptions_total", "veces que faltó KV y sacó a una conversación para recalcularla después")],
                "ojo": "Son contadores que solo suben: lo útil es cuánto subieron por segundo (rate en Prometheus). Muchos length: respuestas cortadas. Preemptions que suben: falta memoria.",
            },
            {
                **DESPUES_DE_CARGA,
                "titulo": "El TTFT promedio, sin Prometheus",
                "fn": "time_to_first_token_seconds",
                "cmd": """
                    curl -s $VLLM/metrics | grep -E '^vllm:time_to_first_token_seconds_(sum|count)' |
                      awk '/_sum/ {s = $2} /_count/ {n = $2} END {printf "%.2f s en %d peticiones\\n", s / n, n}'
                """,
                "params": [("_sum y _count", "segundos sumados y número de peticiones desde que arrancó"),
                           ("inter_token_latency_seconds", "lo mismo para la pausa entre tokens"),
                           ("p95 en Prometheus", "histogram_quantile(0.95, sum by (le) (rate(vllm:time_to_first_token_seconds_bucket[5m])))")],
                "ojo": "Se mide dentro de vLLM: no ve la red, ni el gateway, ni un proxy que guarde el stream. Mídelo también desde el cliente.",
            },
            {
                "titulo": "Una prueba de carga con la herramienta de vLLM",
                "fn": "vllm bench serve",
                "cmd": """
                    vllm bench serve --base-url $VLLM --model Qwen/Qwen2.5-0.5B-Instruct \\
                      --served-model-name alba-chat --dataset-name random --num-prompts 16 --max-concurrency 8 \\
                      --random-input-len 128 --random-output-len 24 --ignore-eos --disable-tqdm \\
                      --percentile-metrics ttft,tpot --metric-percentiles 95 2>&1 | grep -E 'Success|Failed|Output token|P95'
                """,
                "params": [("--max-concurrency", "cuántas peticiones a la vez: repite la prueba con 1, 8, 32…"),
                           ("--random-input-len", "tokens de entrada y de salida: usa los de tu producto"),
                           ("--metric-percentiles", "por defecto solo da el p99"),
                           ("--ignore-eos", "todas escriben lo mismo, para que las pruebas se puedan comparar")],
                "ojo": "Sube la concurrencia hasta que el p95 rompa lo que prometiste: la anterior es la capacidad de ese servidor. Los números de aquí son de una Mac sin GPU.",
            },
        ],
    },
    {
        "id": "cuantizacion",
        "titulo": "Modelos grandes: menos bits, más GPUs y LoRA",
        "corto": "Grandes",
        "que": "Si el modelo no cabe, hay dos caminos: guardar sus números con menos bits (cuantizar) o repartirlo entre varias GPUs.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Cuántas GPUs de 80 GB pide un 70B",
                "fn": "pesos * 1.2",
                "py": """
                    for formato, bytes_ in {"BF16": 2, "FP8": 1, "INT4": 0.5}.items():
                        pesos = 70.6 * bytes_                              # GB de un Llama 3.3 70B
                        gpus = next(n for n in (1, 2, 4, 8) if n * 80 * 0.9 > pesos * 1.2)
                        print(f"{formato:5}{pesos:6.0f} GB de pesos → {gpus} GPU, {gpus * 72 - pesos:.0f} GB para KV")
                """,
                "params": [("0.9", "deja libre un 10 % de cada GPU"), ("* 1.2", "al menos 20 % más que los pesos, para atender a alguien (regla a ojo)"),
                           ("(1, 2, 4, 8)", "se reparte entre un número que divida parejo sus cabezas de atención")],
                "ojo": "Un modelo que cabe justo arranca, pero atiende a muy pocos: lo que sobra para KV es tu capacidad.",
            },
            {
                "titulo": "¿Este modelo ya viene cuantizado?",
                "fn": "quantization_config",
                "cmd": """
                    curl -sL https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-AWQ/resolve/main/config.json |
                      jq -c '.quantization_config | {quant_method, bits, group_size}'
                """,
                "params": [("quant_method", "cómo se cuantizó: awq, gptq, compressed-tensors…"), ("bits", "4: cada peso ocupa medio byte"),
                           ("group_size", "cuántos pesos comparten una misma escala")],
                "ojo": "Si sale null, el modelo no está cuantizado. Si sale algo, vLLM lo lee solo: no pongas --quantization.",
            },
            {
                "titulo": "Servir un modelo cuantizado",
                "fn": "--quantization",
                "cmd": """
                    # ya cuantizado (AWQ, GPTQ, FP8): sin flags extra
                    vllm serve Qwen/Qwen2.5-7B-Instruct-AWQ --max-model-len 8192
                    # uno en BF16, bajado a FP8 mientras carga
                    vllm serve Qwen/Qwen2.5-7B-Instruct --quantization fp8_per_tensor
                """,
                "sin_correr": GPU,
                "params": [("AWQ, GPTQ", "4 bits: la cuarta parte de la memoria que en BF16"),
                           ("FP8", "8 bits: la mitad. Acelera la cuenta en GPUs que lo traen de fábrica (Ada, Hopper, Blackwell)"),
                           ("--quantization fp8_per_tensor", "cuantiza al cargar, sin preparar nada antes")],
                "ojo": "Cuantizar cambia las respuestas: antes de ponerlo en producción, compáralo con el original en tus casos difíciles.",
            },
            {
                "titulo": "Partir un modelo entre varias GPUs",
                "fn": "--tensor-parallel-size",
                "cmd": """
                    # 1 máquina con 2 GPUs de 48 GB
                    vllm serve Qwen/Qwen2.5-72B-Instruct-AWQ --tensor-parallel-size 2 --max-model-len 8192
                    # 2 máquinas de 8 GPUs: tensor adentro de cada una, pipeline entre las dos
                    vllm serve $MODELO --tensor-parallel-size 8 --pipeline-parallel-size 2 \\
                      --distributed-executor-backend ray
                """,
                "sin_correr": "pide varias GPUs NVIDIA.",
                "params": [("--tensor-parallel-size", "parte cada capa entre las GPUs: todas trabajan en cada token"),
                           ("--pipeline-parallel-size", "reparte las capas: unas GPUs hacen las primeras y otras las últimas"),
                           ("ray", "el programa que une las dos máquinas. Se instala aparte y se arranca antes en ambas; el comando va en una sola"),
                           ("$MODELO", "uno tan grande que no cabe en una sola máquina")],
                "ojo": "Con tensor, las GPUs se hablan en cada capa: pide una conexión rápida entre ellas (NVLink). Si el modelo cabe en una, no lo partas. Con dos máquinas y sin decirle cómo se unen, vLLM no arranca: solo cuenta las GPUs de la suya.",
            },
            {
                "titulo": "Más capacidad: copias del modelo",
                "fn": "--data-parallel-size",
                "cmd": """
                    # 4 copias completas de un modelo que cabe en una GPU
                    vllm serve Qwen/Qwen2.5-7B-Instruct --data-parallel-size 4 --max-num-seqs 64
                """,
                "sin_correr": "pide varias GPUs NVIDIA.",
                "params": [("--data-parallel-size", "cuántas copias; vLLM reparte las peticiones desde un solo puerto"),
                           ("--max-num-seqs", "aplica a cada copia: aquí caben hasta 256 en total"),
                           ("GPUs que pide", "copias × tensor × pipeline")],
                "ojo": "Cada copia tiene su propio KV cache: una pregunta con el mismo comienzo solo lo reusa si cae en la misma copia.",
            },
            {
                "titulo": "Varios ajustes finos sobre un solo modelo (LoRA)",
                "fn": '"titulos"',
                "json": """
                    {
                      "model": "titulos",
                      "messages": [{"role": "user", "content": "Bici rodada 26, poco uso"}],
                      "max_tokens": 20
                    }
                """,
                "archivo": "lora.json",
                "correr": """
                    curl -s $VLLM/v1/models | jq -c '.data[] | {id, parent}'
                    curl -s $VLLM/v1/chat/completions --json @lora.json | jq -c '[.model, .usage.completion_tokens]'
                """,
                "params": [("LoRA", "un archivo chico que ajusta un modelo base para una tarea"),
                           ("--enable-lora", "el servidor arranca con esto y con --lora-modules titulos=./titulos"),
                           ("parent", "el modelo base sobre el que va"), ("--max-loras", "cuántos distintos caben en un mismo paso (por defecto, 1)")],
                "ojo": "Este adaptador es de prueba, sin entrenar. Uno con rank mayor que --max-lora-rank (16 por defecto) no carga.",
            },
        ],
    },
    {
        "id": "gateway",
        "titulo": "Lo que va enfrente: el gateway",
        "corto": "Gateway",
        "que": "Los clientes no le hablan directo a vLLM: le hablan a un servicio que cobra tokens, pone límites de tiempo y corta lo que ya nadie espera.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "Cobrar tokens, no peticiones",
                "fn": "cuota",
                "py": """
                    from transformers import AutoTokenizer
                    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
                    cuota = 1000                       # tokens por minuto de V-201
                    for texto, max_tokens in [("¿Sigue disponible?", 100), ("bici rodada 26 " * 100, 300), ("Hola", 500)]:
                        cobro = len(tok.encode(texto)) + max_tokens
                        pasa = cobro <= cuota
                        cuota -= cobro if pasa else 0
                        print(f"cobra {cobro}: {'pasa' if pasa else '429, sin cuota'}; quedan {cuota}")
                """,
                "params": [("cobro", "la pregunta más el tope de la respuesta: al entrar no sabes cuánto va a escribir. En un chat, cuenta también la plantilla"),
                           ("429", "código HTTP de «te pasaste de tu límite»; manda también Retry-After"),
                           ("al terminar", "devuelve la diferencia con lo que diga usage")],
                "ojo": "Un límite de peticiones por minuto trata igual a un «Hola» que a un texto de 8,000 tokens. Un max_tokens exagerado aparta cuota que nadie usa.",
            },
            {
                "titulo": "No esperar para siempre",
                "fn": "timeout",
                "py": """
                    from openai import OpenAI
                    cliente = OpenAI(timeout=0.5, max_retries=0)
                    cliente.chat.completions.create(
                        model="alba-chat", max_tokens=300,
                        messages=[{"role": "user", "content": "Escribe una historia larga"}])
                """,
                "params": [("timeout", "segundos sin recibir nada; por defecto son 600"),
                           ("max_retries", "reintentos automáticos; por defecto 2, también ante un 429 o un 503")],
                "ojo": "Con los valores por defecto, un servidor lleno recibe cada petición hasta 3 veces, justo cuando menos puede.",
            },
            {
                "titulo": "Si el cliente se va, vLLM deja de escribir",
                "fn": "generation_tokens_total",
                "cmd": """
                    escritos() { curl -s $VLLM/metrics | awk '/^vllm:generation_tokens_total/ {print "tokens escritos:", $2}'; }
                    escritos
                    curl -sN -m 3 $VLLM/v1/chat/completions --json @historia.json > /dev/null   # pide 1,500 tokens
                    sleep 1; escritos
                    sleep 5; escritos
                """,
                "antes": """echo '{"model": "alba-chat", "messages": [{"role": "user", "content": "Escribe una historia larga"}], "max_tokens": 1500, "stream": true, "ignore_eos": true}' > historia.json""",
                "params": [("-m 3", "curl corta la conexión a los 3 segundos"),
                           ("generation_tokens_total", "deja de subir: vLLM notó el corte, soltó el KV y puede atender a otro")],
                "ojo": "Solo pasa si cada servicio de en medio también cierra su conexión. En esta prueba (v0.36), el corte no subió el contador abort de request_success_total: cuenta los cortes en tu gateway.",
            },
            {
                "titulo": "Decir «ahora no» en vez de hacer fila",
                "fn": "--max-num-queued-reqs",
                "cmd": """
                    # el servidor del puerto 18081 arrancó con --max-num-queued-reqs 2
                    for i in 1 2 3 4; do
                      curl -s -o /dev/null -w '%{http_code}\\n' localhost:18081/v1/chat/completions --json @pedido.json &
                    done; wait
                """,
                "antes": segundo("--max-num-queued-reqs 2")["antes"].replace("&& exit 0", "&& break").replace("tail -5 segundo.log; exit 1",
                    """echo '{"model": "alba-chat", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 60, "ignore_eos": true}' > pedido.json"""),
                "despues": segundo("")["despues"],
                "params": [("--max-num-queued-reqs", "peticiones adentro a la vez, entre las que corren y las que esperan; sin la flag no hay tope"),
                           ("503", "«estoy lleno»: el cliente puede ir a otra copia o reintentar luego")],
                "ojo": "Sin tope, la fila crece sin fin y todos esperan más de lo que aguantan. Un no rápido es mejor que un sí de un minuto.",
            },
        ],
    },
    {
        "id": "diagnostico",
        "titulo": "Cuando algo falla",
        "corto": "Fallas",
        "que": "Los errores que más salen, tal como los escribe vLLM, y qué mirar primero.",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "No arranca: pediste más contexto que el del modelo",
                "fn": "--max-model-len",
                "cmd": """
                    vllm serve Qwen/Qwen2.5-0.5B-Instruct --port 18081 --max-model-len 65536 2>&1 |
                      grep -o 'User-specified max_model_len.*config.json)'
                """,
                "params": [("max_position_embeddings", "el contexto máximo del modelo, según su config.json")],
                "ojo": "La causa viene en medio de un error muy largo: busca la línea que dice Value error. Baja --max-model-len; no fuerces el tope, porque más allá de él las respuestas salen mal.",
            },
            {
                "titulo": "No arranca: no cabe ni una conversación",
                "fn": "KV cache is needed",
                "cmd": """
                    vllm serve Qwen/Qwen2.5-0.5B-Instruct --port 18081 --enforce-eager --kv-cache-memory-bytes 100M 2>&1 |
                      grep '^ValueError' | grep -oE 'To serve.*KV cache is needed|available KV cache memory .[0-9.]+ GiB.|estimated maximum model length is [0-9]+'
                """,
                "params": [("KV cache is needed", "lo que pide una sola conversación con el contexto completo"),
                           ("available", "lo que quedó libre después de cargar los pesos"),
                           ("estimated maximum", "el --max-model-len que sí cabe")],
                "ojo": "Aquí le dejamos 100 MB a propósito. En una GPU pasa cuando los pesos casi la llenan: baja --max-model-len, usa un modelo cuantizado o más GPUs.",
            },
            {
                "titulo": "CUDA out of memory: quién ocupa la GPU",
                "fn": "nvidia-smi",
                "cmd": """
                    nvidia-smi --query-gpu=memory.used,memory.total --format=csv
                    nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv
                """,
                "sin_correr": GPU,
                "params": [("memory.used", "si ya está ocupada antes de arrancar, hay otro proceso"),
                           ("--query-compute-apps", "cuál es: otro vLLM, un notebook que olvidaste…"),
                           ("pid", "el número de proceso, para cerrarlo si es tuyo")],
                "ojo": "vLLM llena la GPU a propósito: verla casi llena mientras sirve es normal. Lo malo es que esté llena antes de arrancar.",
            },
            {
                "titulo": "400: la pregunta no cabe en el contexto",
                "fn": "maximum context length",
                "cmd": """
                    curl -s $VLLM/v1/chat/completions --json @largo.json | jq -r '.error | .code, (.message | split(". ")[:2][])'
                """,
                "antes": """"$PYTHON" -c 'import json; print(json.dumps({"model": "alba-chat", "messages": [{"role": "user", "content": "bici rodada 26 " * 600}]}))' > largo.json""",
                "params": [("largo.json", "una pregunta con más de 2,048 tokens, el contexto de este servidor"),
                           ("at least", "vLLM deja de contar en cuanto se pasa: la pregunta puede ser mucho más larga")],
                "ojo": "Recorta mensajes viejos completos. Cortar el texto a la mitad se lleva las instrucciones o la pregunta.",
            },
            {
                "titulo": "404: ese modelo no existe",
                "fn": "does not exist",
                "cmd": """
                    curl -s $VLLM/v1/chat/completions --json '{"model": "gpt-4o", "messages": [{"role": "user", "content": "Hola"}]}' |
                      jq -c '.error | [.code, .message]'
                """,
                "params": [("model", "tiene que ser el --served-model-name o un LoRA cargado"),
                           ("Valid aliases", "los nombres que sí atiende")],
                "ojo": "Un 404 también sale si la dirección está mal: a base_url le falta /v1, por ejemplo. Lee el mensaje antes de tocar el servidor.",
            },
            {
                "titulo": "El primer token tarda: ¿fila o lectura?",
                "fn": "request_queue_time_seconds",
                "cmd": """
                    # después de mandar 12 peticiones a la vez a un servidor con 8 lugares
                    for m in request_queue_time_seconds request_prefill_time_seconds; do
                      curl -s $VLLM/metrics | grep -E "^vllm:${m}_(sum|count)" |
                        awk -v m=$m '/_sum/ {s = $2} /_count/ {n = $2} END {printf "%s: %.3f s en promedio\\n", m, s / n}'
                    done
                """,
                **DESPUES_DE_CARGA,
                "params": [("request_queue_time_seconds", "esperando lugar: faltan copias o memoria"),
                           ("request_prefill_time_seconds", "leyendo la pregunta: acórtala o pon primero lo que se repite")],
                "ojo": "Es el promedio desde que arrancó el servidor. En producción, míralo de los últimos minutos con rate().",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Corren sin error y dan un resultado malo.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "Una respuesta cortada que parece completa",
                "fn": "finish_reason",
                "py": """
                    from openai import OpenAI
                    r = OpenAI().chat.completions.create(model="alba-chat", temperature=0, max_tokens=25,
                        messages=[{"role": "user", "content": "Dame 5 consejos para vender una guitarra"}])
                    print(r.choices[0].message.content)
                """,
                "bien": """
                    from openai import OpenAI
                    r = OpenAI().chat.completions.create(model="alba-chat", temperature=0, max_tokens=25,
                        messages=[{"role": "user", "content": "Dame 5 consejos para vender una guitarra"}])
                    if r.choices[0].finish_reason == "length":
                        print("cortada: sube max_tokens o pide algo más corto")
                """,
                "params": [("length", "llegó a max_tokens o al final del contexto"), ("stop", "terminó sola")],
                "ojo": "El código HTTP es 200 en los dos casos. Cuenta cuántas length tienes: es una medida de calidad.",
            },
            {
                "titulo": "Medir con una petición a la vez",
                "fn": "--max-concurrency",
                "cmd": """
                    vllm bench serve --base-url $VLLM --model Qwen/Qwen2.5-0.5B-Instruct --served-model-name alba-chat \\
                      --dataset-name random --random-input-len 64 --random-output-len 24 --ignore-eos --disable-tqdm \\
                      --num-prompts 16 --max-concurrency 1 2>&1 | grep -E 'Output token|Mean T'
                """,
                "bien": """
                    vllm bench serve --base-url $VLLM --model Qwen/Qwen2.5-0.5B-Instruct --served-model-name alba-chat \\
                      --dataset-name random --random-input-len 64 --random-output-len 24 --ignore-eos --disable-tqdm \\
                      --num-prompts 16 --max-concurrency 8 2>&1 | grep -E 'Output token|Mean T'
                """,
                "params": [("Output token throughput", "tokens por segundo de todo el servidor"), ("Mean TTFT, Mean TPOT", "lo que siente cada persona")],
                "ojo": "Con una sola, cada persona espera menos y el servidor rinde menos: no te dice cuántas aguanta. Mide con la concurrencia que vas a tener.",
            },
            {
                "titulo": "Contar palabras como si fueran tokens",
                "fn": "split()",
                "py": """
                    texto = "iPhone 13 128 GB, 7,999 MXN, pub. P-1005: https://alba.example/p/1005"
                    print(len(texto.split()), "¿tokens?")
                """,
                "bien": """
                    from transformers import AutoTokenizer
                    tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-0.5B-Instruct")
                    texto = "iPhone 13 128 GB, 7,999 MXN, pub. P-1005: https://alba.example/p/1005"
                    print(len(tok.encode(texto)), "tokens")
                """,
                "params": [("números, claves y ligas", "se parten en muchos tokens: ahí falla más la cuenta de palabras")],
                "ojo": "Si tu gateway estima de menos, deja pasar preguntas que vLLM rechaza con un 400.",
            },
            {
                "titulo": "Hablarle a un modelo de chat sin su plantilla",
                "fn": "completions",
                "py": """
                    from openai import OpenAI
                    r = OpenAI().completions.create(model="alba-chat", temperature=0, max_tokens=40,
                        prompt="¿Cómo empaco una guitarra para enviarla?")
                    print(r.choices[0].text)
                """,
                "bien": """
                    from openai import OpenAI
                    r = OpenAI().chat.completions.create(model="alba-chat", temperature=0, max_tokens=40,
                        messages=[{"role": "user", "content": "¿Cómo empaco una guitarra para enviarla?"}])
                    print(r.choices[0].message.content)
                """,
                "params": [("/v1/completions", "continúa el texto tal cual, sin marcas de quién habla"),
                           ("/v1/chat/completions", "aplica la plantilla de chat del modelo")],
                "ojo": "Pasa lo mismo si arrancas con un --chat-template de otra familia: contesta raro o no sabe cuándo parar, y nadie avisa.",
            },
            {
                "titulo": "guided_json ya no hace nada",
                "fn": "guided_json",
                "py": """
                    from openai import OpenAI
                    forma = {"type": "object", "properties": {"precio": {"type": "integer"}}, "required": ["precio"], "additionalProperties": False}
                    r = OpenAI().chat.completions.create(model="alba-chat", temperature=0, max_tokens=40,
                        messages=[{"role": "user", "content": "Bici rodada 26. Precio: 2100 pesos. Saca el precio."}],
                        extra_body={"guided_json": forma})
                    print(r.choices[0].message.content)
                """,
                "bien": """
                    from openai import OpenAI
                    forma = {"type": "object", "properties": {"precio": {"type": "integer"}}, "required": ["precio"], "additionalProperties": False}
                    r = OpenAI().chat.completions.create(model="alba-chat", temperature=0, max_tokens=40,
                        messages=[{"role": "user", "content": "Bici rodada 26. Precio: 2100 pesos. Saca el precio."}],
                        extra_body={"structured_outputs": {"json": forma}})
                    print(r.choices[0].message.content)
                """,
                "params": [("guided_*", "los nombres viejos, que siguen en muchos tutoriales; se quitaron en la v0.12"),
                           ("structured_outputs", "el nombre de ahora; response_format también sirve")],
                "ojo": "vLLM contesta 200 con texto libre y solo deja un aviso en su propio log. Valida siempre el JSON que recibes.",
            },
            {
                "titulo": "Lo que cambia, al principio de la pregunta",
                "fn": "reglas",
                "py": """
                    from alba import pedir
                    reglas = "Eres el asistente de Alba: contesta corto y no inventes precios. " * 25
                    for vendedor in ("V-201", "V-202", "V-203"):
                        _, _, uso = pedir(f"Atiendes a {vendedor}. " + reglas, max_tokens=5)
                        print(uso.prompt_tokens_details.cached_tokens, "ya leídos")
                """,
                "bien": """
                    from alba import pedir
                    reglas = "Eres el asistente de Alba: contesta corto y no inventes precios. " * 25
                    for vendedor in ("V-201", "V-202", "V-203"):
                        _, _, uso = pedir(reglas + f"Atiendes a {vendedor}.", max_tokens=5)
                        print(uso.prompt_tokens_details.cached_tokens, "ya leídos")
                """,
                "params": [("ya leídos", "tokens que se reusan del prefix caching")],
                "ojo": "Un nombre, la hora o un id al comienzo cambian todo lo que sigue: vLLM vuelve a leer las reglas completas cada vez. Lo fijo primero, lo variable al final.",
            },
            {
                "titulo": "Un gateway que junta el stream y lo suelta al final",
                "fn": "StreamingResponse",
                "py": """
                    import httpx2
                    from fastapi import FastAPI, Request, Response
                    app, cliente = FastAPI(), httpx2.AsyncClient(base_url="http://localhost:18080", timeout=60)

                    @app.post("/v1/chat/completions")
                    async def chat(pedido: Request):
                        r = await cliente.post("/v1/chat/completions", content=await pedido.body(),
                                               headers={"content-type": "application/json"})
                        return Response(r.content, media_type="text/event-stream")
                """,
                "bien": """
                    import httpx2
                    from fastapi import FastAPI, Request
                    from fastapi.responses import StreamingResponse
                    app, cliente = FastAPI(), httpx2.AsyncClient(base_url="http://localhost:18080", timeout=60)

                    @app.post("/v1/chat/completions")
                    async def chat(pedido: Request):
                        cuerpo = await pedido.body()
                        async def eventos():
                            async with cliente.stream("POST", "/v1/chat/completions", content=cuerpo,
                                                      headers={"content-type": "application/json"}) as r:
                                async for parte in r.aiter_raw():
                                    yield parte
                        return StreamingResponse(eventos(), media_type="text/event-stream")
                """,
                "archivo": "gateway.py",
                "antes": """
                    "$PYTHON" -m uvicorn gateway:app --port 18083 > gateway.log 2>&1 < /dev/null & echo $! > gateway.pid
                    for i in $(seq 1 60); do curl -s -o /dev/null localhost:18083/docs && break; sleep 0.5; done
                """,
                "despues": "kill $(cat gateway.pid)",
                "correr": "OPENAI_BASE_URL=http://localhost:18083/v1 python medir.py",
                "bien_correr": "OPENAI_BASE_URL=http://localhost:18083/v1 python medir.py",
                "params": [("httpx2", "el cliente HTTP que ya usa openai por dentro"), ("cliente.post", "espera la respuesta completa antes de seguir"),
                           ("cliente.stream", "reenvía cada pedazo en cuanto llega"),
                           ("medir.py", "pide un stream a través del gateway, que corre en el puerto 18083, y mide")],
                "ojo": "Dentro de vLLM el TTFT se ve perfecto: solo se nota midiendo desde el cliente. Un proxy, o una compresión en medio del camino, puede hacer lo mismo.",
            },
        ],
    },
]


def normalizar(texto: str) -> str:
    """Quita avisos que no son de vLLM: dos copias de ffmpeg en esta Mac, y el de bajar de Hugging Face sin cuenta."""
    return re.sub(r"^(objc\[\d+\]:|Warning: You are sending unauthenticated requests to the HF Hub).*\n?", "", texto, flags=re.M)


def versiones() -> list[str]:
    from importlib.metadata import version
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    return [
        f"Servidor: vLLM {VERSION} para CPU en macOS ({chip}, sin GPU), con {MODELO} en el puerto 18080",
        f"Cliente: Python {sys.version.split()[0]}, openai {version('openai')}, transformers {version('transformers')}",
        f"Lo que pide GPU no se corrió: se revisó en la documentación y el código de vLLM v{VERSION} (25 de diciembre de 2026), docs.vllm.ai",
    ]


Hoja(
    id="vllm",
    titulo="Serving de LLMs con vLLM",
    h1="vLLM: servir un LLM",
    kicker="Hoja rápida · serving de LLMs",
    descripcion="Hoja rápida de vLLM: tokens, KV cache, vllm serve, la API compatible con OpenAI, batching, TTFT y TPOT, cuantización y los errores que no truenan.",
    lead=("%%N%% tarjetas en %%S%% pestañas para levantar un LLM con vLLM, pedirle respuestas y saber cuántas personas aguanta. "
          "Las salidas son de un vLLM real, sin GPU y con un modelo diminuto: <b>mira la forma, no lo que dice ni lo rápido que va</b>. "
          "Lo que pide una GPU NVIDIA lo dice en su tarjeta."),
    datos_titulo="<b>De dónde parten las tarjetas:</b> un vLLM encendido, dos variables y un archivo <code>alba.py</code>",
    datos=[
        ("Las variables", f"$VLLM            {URL}\nOPENAI_BASE_URL  {URL}/v1\nOPENAI_API_KEY   sin-llave\n\nEn tu máquina, vLLM usa el puerto 8000\nsi no le pasas --port."),
        ("El modelo", f"{MODELO}\nnombre servido: alba-chat\ncontexto: 2,048 tokens\n8 conversaciones a la vez\nKV cache: 1 GiB"),
        ("alba.py", ALBA_PY),
    ],
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    entorno=ENTORNO,
    normalizar=normalizar,
    tope=420,
).main()
