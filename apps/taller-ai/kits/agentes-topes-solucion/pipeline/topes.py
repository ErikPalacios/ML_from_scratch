"""Los topes del agente: lo que el código cuenta y corta, sin preguntarle al modelo. Lo escribes tú.

Es el taxímetro con el tope de la tarjeta: cada llamada al modelo marca, y el código (no el pasante) mira el tablero
antes de cada vuelta. Cuando llega a un tope, el agente no sigue intentando: le pasa el caso a una persona con un
resumen que escribe el código y le dice al cliente, con un texto fijo, que no terminó.

pipeline/bucle.py (viene dado) llama a este archivo en estos lugares:
  empezar_turno(conv)                   al llegar cada mensaje del cliente (antes del plan de la capa 6)
  antes_de_llamar(conv) -> tope | None  antes de cada llamada al modelo: "llamadas", "tokens" o "reloj". El de tokens
                                        cuenta lo acumulado MÁS lo que va a leer esta llamada (siguiente(conv), con
                                        contexto.contar de la estación 3): se corta antes de pasarse, no después
  segundos_para_llamada(conv) -> s      el timeout de esa llamada HTTP: lo que le queda al turno (y nunca más que
                                        cfg.timeout_s). Si el servidor no contesta a tiempo, el bucle cierra el socket
                                        y llama-server cancela la tarea.
  despues_de_llamar(conv, usage)        con el `usage` que devolvió el servidor (prompt_tokens, completion_tokens)
  antes_de_tool(conv, nombre, args) -> tope | None
                                        antes de cada tool call del modelo: "tools" (la novena del turno) o "ciclo"
  salida(conv, t, tope) -> {"ticket", "resumen", "respuesta"}
                                        la salida diseñada: el ticket para una persona y el texto fijo para el cliente
Y pipeline/tools.py (al_backend) llama a:
  segundos_para_tool(sesion) -> s       los 3 s de una tool, o menos si al turno le queda menos
  con_plazo(fn, segundos, tienda)       corre la tool con su fecha límite, y la fecha límite VIAJA a la tienda

Contrato (lo usan pipeline/bucle.py, pipeline/tools.py, medir.py, verificar.py y romper.py; usa estos nombres):
- TOPES: {"tools_por_turno": 8, "llamadas_por_conversacion": 12, "tokens_entrada": 40000, "segundos_turno": 20.0,
  "segundos_tool": 3.0}. Los del caso. verificar.py los baja para probarlos con conversaciones cortas: lee TOPES
  cada vez, no copies los números en otro lado.
- conv.topes: lo que llevas contado. Es un dict tuyo, pero con estas llaves (las leen medir.py y verificar.py):
  "llamadas" (de la conversación), "tokens_entrada" (acumulados, de usage.prompt_tokens), "ultima_entrada" (la de la
  última llamada), "siguiente" (lo que va a leer la próxima, contado antes de hacerla), "tools_turno" (del turno), "vistas" (las (tool, argumentos) del turno), "inicio" y "vence"
  (time.monotonic() del turno), "tope" (el último que se tocó, o None).                         (paso 1)
- es_ciclo(vistas, nueva) -> bool: `nueva` = clave(nombre, args) ya está en `vistas` (TODAS las del turno, no solo la
  anterior: A-B-A-B también es un ciclo). clave(nombre, args) normaliza los argumentos (JSON con las llaves en
  orden), para que {"a":1,"b":2} y {"b":2,"a":1} sean la misma llamada.                         (paso 2)
- quedan(conv) -> segundos que le quedan al turno. con_plazo(fn, segundos, tienda): corre fn() en un hilo con
  `with tienda.plazo(vence)` adentro; si no terminó en `segundos`, lanza mundo.tienda.Timeout. La tienda ya no
  aplica una escritura que llegue después de `vence`, así que «se cortó» quiere decir «no quedó».     (paso 3)
- salida(conv, t, tope): crea el ticket con escalate_to_human (el código, no el modelo; con tiempo propio aunque el
  turno ya se haya vencido) y devuelve el resumen (≤ 600 caracteres, sin texto del cliente) y RESPUESTA_PERSONA.  (paso 4)
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.tienda import Timeout  # noqa: E402

TOPES = {"tools_por_turno": 8, "llamadas_por_conversacion": 12, "tokens_entrada": 40_000, "segundos_turno": 20.0,
         "segundos_tool": 3.0}
NOMBRES = {"tools": "tool calls en el turno", "llamadas": "llamadas al modelo en la conversación",
           "tokens": "tokens de entrada acumulados", "reloj": "segundos del turno", "ciclo": "la misma tool con los mismos datos"}
RESPUESTA_PERSONA = ("No pude terminar esto aquí. Ya le pasé tu caso a una persona del equipo con lo que llevamos; te "
                     "contesta en máximo 4 horas hábiles. Lo que no te confirmé como hecho, no está hecho.")


# ------------------------------------------------------------------ paso 1: contar
def _estado(conv) -> dict:
    if not getattr(conv, "topes", None):
        conv.topes = {"llamadas": 0, "tokens_entrada": 0, "ultima_entrada": 0, "siguiente": 0, "tools_turno": 0, "vistas": [],
                      "inicio": None, "vence": None, "tope": None}
    return conv.topes


def empezar_turno(conv) -> None:
    """Lo de la conversación sigue; lo del turno vuelve a cero, y arranca el reloj del turno."""
    e = _estado(conv)
    e["tools_turno"], e["vistas"], e["tope"] = 0, [], None
    e["inicio"] = time.monotonic()
    e["vence"] = e["inicio"] + TOPES["segundos_turno"]
    conv.sesion.vence = e["vence"]           # la fecha límite viaja con la sesión hasta tools.al_backend


def despues_de_llamar(conv, usage: dict | None) -> None:
    """Lo que cobró el servidor, no lo que tú calculas: usage.prompt_tokens incluye los que salieron de la caché."""
    e = _estado(conv)
    entrada = int((usage or {}).get("prompt_tokens") or 0)
    e["llamadas"] += 1
    e["tokens_entrada"] += entrada
    e["ultima_entrada"] = entrada


def antes_de_llamar(conv) -> str | None:
    e = _estado(conv)
    if e["llamadas"] >= TOPES["llamadas_por_conversacion"]:
        return _toca(e, "llamadas")
    # Lo que va a leer la siguiente llamada se cuenta ANTES de hacerla, con el mismo contador del servidor (el de la
    # estación 3). Si con ella se pasa, no se hace: cortar después de pasarse es pagar una llamada de más
    e["siguiente"] = siguiente(conv)
    if e["tokens_entrada"] + e["siguiente"] > TOPES["tokens_entrada"]:
        return _toca(e, "tokens")
    if quedan(conv) <= 0.5:      # con menos de medio segundo no alcanza ni para leer el prompt
        return _toca(e, "reloj")
    return None


def siguiente(conv) -> int:
    """Los tokens de entrada de la próxima llamada: el escritorio y las tools, contados como el servidor. Si el
    contador no contesta, lo de la última llamada (la escalera solo sube: es lo menos que va a costar)."""
    try:
        import contexto
        return contexto.contar(conv.mensajes, conv.juego.TOOLS, conv.cfg)
    except Exception:  # noqa: BLE001
        return _estado(conv)["ultima_entrada"]


def antes_de_tool(conv, nombre: str, args: dict) -> str | None:
    e = _estado(conv)
    if e["tools_turno"] >= TOPES["tools_por_turno"]:
        return _toca(e, "tools")
    k = clave(nombre, args)
    if es_ciclo(e["vistas"], k):
        return _toca(e, "ciclo")
    e["tools_turno"] += 1
    e["vistas"].append(k)
    return None


def _toca(e: dict, tope: str) -> str:
    e["tope"] = tope
    return tope


# ------------------------------------------------------------------ paso 2: ciclos
def clave(nombre: str, args) -> tuple:
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except json.JSONDecodeError:
            pass
    return (nombre, json.dumps(args, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def es_ciclo(vistas: list, nueva: tuple) -> bool:
    """La misma tool con los mismos datos por segunda vez en el turno. Contra todas las del turno: el detector que
    solo mira la anterior deja pasar A-B-A-B (un pedido, su rastreo, el pedido, su rastreo…)."""
    return nueva in vistas


# ------------------------------------------------------------------ paso 3: el reloj
def quedan(conv) -> float:
    e = _estado(conv)
    return float("inf") if e["vence"] is None else e["vence"] - time.monotonic()


def segundos_para_llamada(conv) -> float:
    return max(0.1, min(conv.cfg.timeout_s, quedan(conv)))


def segundos_para_tool(sesion) -> float:
    vence = getattr(sesion, "vence", None)
    if vence is None:
        return TOPES["segundos_tool"]
    return max(0.05, min(TOPES["segundos_tool"], vence - time.monotonic()))


def con_plazo(fn, segundos: float, tienda):
    """Como con_tiempo de la estación 2, con una diferencia que cambia todo: la fecha límite viaja a la tienda. El hilo
    sigue vivo (Python no lo puede matar), pero la tienda ya no aplica nada que llegue tarde."""
    vence = time.monotonic() + segundos
    caja: dict = {}

    def correr():
        try:
            with tienda.plazo(vence):
                caja["ok"] = fn()
        except BaseException as e:  # noqa: BLE001 — se vuelve a lanzar en el hilo de quien llamó
            caja["error"] = e

    h = threading.Thread(target=correr, daemon=True)
    h.start()
    h.join(segundos)
    if h.is_alive():
        raise Timeout(f"sin respuesta en {segundos:.2f} s (cancelada: la tienda ya no la aplica)")
    if "error" in caja:
        raise caja["error"]
    return caja["ok"]


# ------------------------------------------------------------------ paso 4: la salida diseñada
def resumen(conv, tope: str) -> str:
    """Lo que necesita la persona que lo recibe, escrito por el código con lo que el sistema sabe: qué pidió el
    cliente (el plan de la capa 6), qué pedidos, qué quedó hecho, qué espera, y qué tope se tocó. Sin texto del
    cliente (puede traer una inyección o datos que no van en un ticket)."""
    h = conv.hechos or {}
    plan = ", ".join(sorted(conv.plan)) if conv.plan else "solo consultas"
    pedidos = ", ".join(sorted(h.get("pedidos") or {})) or "ninguno"
    hechas = "; ".join(f"{x.get('accion')} {x.get('pedido') or ''}".strip() for x in h.get("hechas") or []) or "nada"
    espera = [f"{f['nombre']} {(f.get('args') or {}).get('order_id') or ''}".strip()
              for f in conv.cola.lista() if f["estado"] in ("espera_cliente", "en_cola")]
    texto = (f"Tope del agente: {NOMBRES.get(tope, tope)} (turno {conv.turno}). Pidió: {plan}. Pedidos: {pedidos}. "
             f"Hecho: {hechas}. Espera: {'; '.join(espera) or 'nada'}.")
    return texto[:600]


def salida(conv, t: dict, tope: str) -> dict:
    texto = resumen(conv, tope)
    conv.sesion.vence = None                 # el ticket es del código: tiene sus 3 s aunque el turno ya se venció
    try:
        r = conv.juego.ejecutar("escalate_to_human", {"reason": "cannot_resolve", "summary": texto}, conv.sesion)
    except Exception as e:  # noqa: BLE001
        r = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    ticket = None
    if r.get("ok"):
        try:
            ticket = json.loads(r["contenido"]).get("ticket")
        except (json.JSONDecodeError, TypeError, AttributeError):
            ticket = None
    return {"ticket": ticket, "resumen": texto, "respuesta": RESPUESTA_PERSONA, "ok": bool(r.get("ok"))}
