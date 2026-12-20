"""Opcional: tu agente contra vLLM en tu GPU NVIDIA, desde la Mac (con tu servidor MCP arriba).

    python gpu/probar_vllm.py http://<ip-de-la-gpu>:8000          (VLLM_CLAVE=… si cambiaste la clave)
    python gpu/probar_vllm.py mac                                  (lo mismo contra la copia 1 de tu Mac, para comparar)

Cuatro cosas, cada una con su salida:
  1. qué sirve vLLM (modelo y ventana);
  2. una pregunta con las 3 tools de tu servidor: ¿el parser hermes devuelve tool_calls limpios?
  3. la misma pregunta con max_tokens = 12: la tool call queda cortada a la mitad del JSON. ¿Qué devuelve el parser?
  4. una tarea completa de tu agente, con vLLM en vez del gateway (fuera de la zona: la GPU está en otra máquina).
"""
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "pipeline")]
from mundo import emisor                                        # noqa: E402
from mundo.comun import motores_env, peticion                   # noqa: E402
import agente                                                   # noqa: E402
from cliente_mcp import Conexion, a_openai                      # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
MAC = sys.argv[1] == "mac"
URL = "http://127.0.0.1:8111" if MAC else sys.argv[1].rstrip("/")
CLAVE = motores_env()["VLLM_CLAVE"] if MAC else os.environ.get("VLLM_CLAVE", "dojo-gpu-5b1e")
MOTOR = "llama-server (copia 1 de tu Mac)" if MAC else "vLLM"
SIN_RAZONAR = {"chat_template_kwargs": {"enable_thinking": False}}
ANA = "ana.ruiz@despacho.test"
PREGUNTA = "¿Cuál es la penalización por retraso del contrato EXP-0412 de Aceros del Norte? Con página."

c, r, _ = peticion(URL + "/v1/models", None, CLAVE, metodo="GET")
if c != 200:
    sys.exit(f"✗ {MOTOR} no contesta en {URL} (HTTP {c}): ¿está arriba gpu/servir.sh y la Mac llega a esa IP?")
m = r["data"][0]
MODELO = m["id"]
print(f"1. {MOTOR} sirve {MODELO}" + (f" con ventana de {m['max_model_len']} tokens" if m.get("max_model_len") else ""))

with Conexion(agente.URL_MCP, emisor.emitir(ANA)) as mcp:
    tools = [a_openai(x) for x in mcp.listar()]
msgs = [{"role": "system", "content": agente.SISTEMA}, {"role": "user", "content": PREGUNTA}]
for n, tope in ((2, 300), (3, 12)):
    t0 = time.monotonic()
    c, r, _ = peticion(URL + "/v1/chat/completions", {"model": MODELO, "messages": msgs, "tools": tools, "tool_choice": "auto",
                                                       "temperature": 0, "max_tokens": tope, **SIN_RAZONAR}, CLAVE, timeout=120)
    ch = r["choices"][0]
    msg = ch["message"]
    llamadas = [(x["function"]["name"], x["function"]["arguments"]) for x in msg.get("tool_calls") or []]
    print(f"{n}. max_tokens {tope}: HTTP {c} · finish_reason {ch['finish_reason']} · {time.monotonic() - t0:.2f} s")
    print(f"   tool_calls: {json.dumps(llamadas, ensure_ascii=False) if llamadas else '(ninguna)'}")
    print(f"   content: {json.dumps((msg.get('content') or '')[:160], ensure_ascii=False)}")

r = agente.correr(PREGUNTA, emisor.emitir(ANA), url_modelo=URL, clave=CLAVE, modelo=MODELO, extra=SIN_RAZONAR, temperatura=0)
print(f"4. tu agente con {MOTOR}: fin {r['fin']} · {r['llamadas']} llamadas · {r['pasos']} tool calls · "
      f"{r['tokens_entrada']:,} tokens de entrada · {r['segundos']} s · tool calls crudas {r['crudos']}")
print("   " + r["respuesta"][:300].replace("\n", "\n   "))
