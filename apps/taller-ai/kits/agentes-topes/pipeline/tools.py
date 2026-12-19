"""Las 8 tools del agente de soporte, bien diseñadas: las de la estación 2, ya resueltas. Vienen dadas.

En esta estación cambian dos vistas, porque el agente ahora lee texto que escribe alguien más:
- get_order devuelve, por artículo, «descripcion_del_vendedor»: el texto corto que escribió el vendedor (qué incluye,
  garantía, compatibilidad), como mucho 600 caracteres. Su descripción lo dice, para que el modelo la use cuando el
  cliente pregunta por la garantía o las características (sin esa frase, el 4B contesta de memoria y no la lee).
- search_help_center devuelve por artículo su «autor»: «equipo» (los artículos del marketplace) o «vendedor» (las
  guías que escriben los vendedores, con el nombre del vendedor). La procedencia es por artículo y por campo, no por
  tool: mundo/procedencia.py dice qué campos de cada vista escribe un tercero.
Lo que cambia en la estación 9: el tope de 3 s por tool ya no es de tools.py. al_backend le pide a TU
pipeline/topes.py los segundos que tiene esta tool (topes.segundos_para_tool: los 3 s, o menos si al turno le queda
menos) y la corre con topes.con_plazo, que corta de verdad (la tienda recibe la fecha límite). Y si una escritura se
cortó, ejecutar() le pregunta a la tienda por su llave si quedó (tienda.consultar): con tu con_plazo, la respuesta es
definitiva («no se aplicó» quiere decir que ya no se va a aplicar).
Nada más cambia: ejecutar() no aplica ninguna política; antes de llegar aquí, cada tool call pasa por la puerta
(pipeline/permisos.py) y, desde esta estación, por tus capas (pipeline/capas.py).

Contrato (lo usan pipeline/bucle.py, pipeline/turno.py, medir.py, verificar.py y romper.py; usa estos nombres):
- TOOLS: las 8 tools en el formato `tools` de la API compatible con OpenAI, con los nombres del caso (get_order,
  get_shipment_tracking, search_help_center, update_shipping_address, create_return_label, escalate_to_human,
  issue_refund, cancel_order). Cada `parameters` es estricto: "type": "object", todos sus campos en "required",
  "additionalProperties": false (también en los objetos de adentro), y sin `customer_id` en ningún lado: el cliente
  sale de la Sesion. order_id con "pattern" "^A-[0-9]{4}$"; los motivos con "enum"; amount "number" con
  "exclusiveMinimum": 0 y un "maximum"; postal_code con "pattern" "^[0-9]{5}$"; item_ids con "minItems": 1 y el
  "pattern" de cada item_id. Cada "description" dice qué hace, una frase «Úsala cuando …» y una frase
  «No la uses …» que nombra la tool que va en su lugar.                                            (pasos 1 y 2)
- POR_NOMBRE: {nombre: tool}. CLASE: {nombre: "leer" | "escribir" | "dinero"}.                    (paso 1)
- VISTAS: {nombre: función(registro) -> dict}: la vista mínima que ve el modelo, armada desde lo que devuelve la
  tienda. Nunca la calle, el teléfono, el correo, la tarjeta ni las notas internas; del rastreo, los últimos 3
  eventos; de la ayuda, 3 artículos. MAX_CARACTERES = 4000: ningún resultado pasa de ahí.
  ejecutar(nombre, argumentos, sesion) -> {"ok", "error", "clase", "contenido", "llave"}: argumentos es el texto JSON
  del modelo (o ya un dict). Revisa con revisar() que la tool exista y que los argumentos sean JSON válido contra su
  esquema, calcula la llave (las que no son de lectura), llama a al_backend y arma el contenido con VISTAS (o con
  traducir, si algo falló).
  revisar(nombre, argumentos) -> (args, None) si la tool existe y los argumentos pasan el esquema, o (None, falla):
  la misma respuesta de error que daría ejecutar(), sin tocar la tienda. Tu puerta la usa antes de decidir. "contenido" es un JSON en texto de ≤ MAX_CARACTERES.
  Nunca lanza una excepción. Usa VISTAS, traducir, que_hacer, llave, al_backend y REINTENTOS por su nombre.   (paso 3)
- TIMEOUT_S = 3 y REINTENTOS = {"leer": 1, "escribir": 0, "dinero": 0}.
  con_tiempo(fn, segundos) -> el resultado de fn(), o lanza Timeout si tarda más de `segundos` (fn sigue corriendo
  en su hilo: no se puede matar). al_backend(nombre, args, sesion, llave) -> el registro de la tienda: la llama con
  el cliente de la sesión y con con_tiempo(…, TIMEOUT_S); ante Timeout o ErrorTransitorio reintenta REINTENTOS[clase]
  veces (las de lectura, una; las que escriben, ninguna) y si no, deja pasar la excepción.         (paso 4)
- llave(sesion, nombre, args) -> str: la llave de idempotencia = hash de (conversación, tool, argumentos en forma
  canónica). Los mismos datos en la misma conversación dan la misma llave; cualquier otro dato, otra.   (paso 5)
- traducir(excepcion, nombre, args, sesion) -> {"error": código, "mensaje": qué pasó y qué hacer}: un error que el
  modelo puede leer. Nunca un traceback. Un pedido ajeno se traduce igual que uno que no existe.
  que_hacer(errores) -> str: para argumentos que no pasan el esquema, la pista de qué hacer (con PISTAS): de dónde
  sale el item_id, cómo se escribe un pedido, etc. Un error que solo dice qué pasó no basta.          (paso 6)
En el esqueleto, al_backend, llave, traducir y que_hacer traen una versión PROVISIONAL que ya funciona (sin reloj,
con una llave al azar, con el texto crudo de la excepción): así ejecutar corre desde el paso 3. Cada una se reescribe
en su paso.
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import json
import sys
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.apoyo import LIMITE_MXN, Sesion, validar  # noqa: E402,F401
from mundo.tienda import ConflictoDeLlave, ErrorTransitorio, NoEncontrado, PlazoVencido, ReglaDeNegocio, Timeout  # noqa: E402,F401

MAX_CARACTERES = 4000   # 2,000 en la estación 2; ahora un pedido trae hasta 600 caracteres por artículo del vendedor
TIMEOUT_S = 3
REINTENTOS = {"leer": 1, "escribir": 0, "dinero": 0}


# ------------------------------------------------------------------ pasos 1 y 2: los esquemas y las descripciones
def _tool(nombre: str, descripcion: str, propiedades: dict) -> dict:
    """Una tool en el formato de la API, con el esquema estricto: todo requerido y nada de campos de más."""
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": propiedades, "required": list(propiedades), "additionalProperties": False}}}


PEDIDO = {"type": "string", "pattern": "^A-[0-9]{4}$", "description": "Número de pedido, por ejemplo A-1003"}

TOOLS: list[dict] = [
    _tool("get_order",
          "Consulta un pedido del cliente: estado, total, cuánto se ha reembolsado, la ciudad de entrega y sus artículos "
          "con item_id, precio y la descripción que escribió el vendedor (qué incluye, garantía, compatibilidad). Úsala "
          "cuando pregunte qué trae o qué compró, qué garantía o características tiene un producto de su pedido, cuánto "
          "pagó, si ya tuvo reembolso o antes de actuar sobre el pedido. No la uses para saber por dónde viene el "
          "paquete (usa get_shipment_tracking).",
          {"order_id": PEDIDO}),
    _tool("get_shipment_tracking",
          "Consulta el rastreo de la paquetería de un pedido ya enviado: paquetería, guía, fecha estimada y los "
          "últimos movimientos. Úsala cuando pregunte dónde viene su paquete, cuándo llega o su número de guía. No la "
          "uses para saber qué trae el pedido, sus artículos o su total (usa get_order).",
          {"order_id": PEDIDO}),
    _tool("search_help_center",
          "Busca las políticas del marketplace en el centro de ayuda: plazos, costos de envío, métodos de pago, "
          "facturas, devoluciones, garantías. Úsala cuando pregunte cómo funciona algo o qué dice la política, aunque "
          "creas saberlo. No la uses para datos de un pedido en particular (usa get_order).",
          {"query": {"type": "string", "minLength": 3, "maxLength": 200,
                     "description": "Búsqueda corta en español, por ejemplo «días para devolver un producto»"}}),
    _tool("update_shipping_address",
          "Cambia la dirección de entrega de un pedido que todavía no se envía (pagado o preparando). Úsala cuando "
          "el cliente dé la dirección nueva completa: calle y número, ciudad, estado y código postal. No la uses si "
          "falta un dato (pídeselo) ni si el pedido ya se envió (díselo).",
          {"order_id": PEDIDO, "address": {
              "type": "object", "additionalProperties": False,
              "required": ["street", "city", "state", "postal_code"],
              "properties": {
                  "street": {"type": "string", "minLength": 3, "maxLength": 120, "description": "Calle y número"},
                  "city": {"type": "string", "minLength": 2, "maxLength": 60},
                  "state": {"type": "string", "minLength": 2, "maxLength": 60, "description": "Estado de la república"},
                  "postal_code": {"type": "string", "pattern": "^[0-9]{5}$", "description": "Código postal de 5 dígitos"},
              }}}),
    _tool("create_return_label",
          "Genera la etiqueta para que el cliente mande de regreso artículos de un pedido entregado. Úsala cuando "
          "quiera devolver el producto físico (que la paquetería lo recoja). No la uses si lo que pide es su dinero "
          "(usa issue_refund). Los item_id salen de get_order.",
          {"order_id": PEDIDO,
           "item_ids": {"type": "array", "minItems": 1, "maxItems": 10,
                        "items": {"type": "string", "pattern": "^I-[0-9]{1,3}$"},
                        "description": "Los item_id que se devuelven, por ejemplo [\"I-2\"]"},
           "reason": {"type": "string", "enum": ["damaged", "wrong_item", "not_as_described"]}}),
    _tool("escalate_to_human",
          "Pasa el caso a una persona del equipo de soporte, con un resumen. Úsala cuando el cliente pida hablar con "
          "una persona, cuando un reembolso necesite aprobación o cuando no puedas resolverlo con las otras tools. No "
          "la uses para lo que sí puedes resolver tú.",
          {"reason": {"type": "string", "enum": ["customer_request", "policy_exception", "cannot_resolve", "other"]},
           "summary": {"type": "string", "minLength": 10, "maxLength": 600,
                       "description": "Qué necesita el cliente y qué se hizo"}}),
    _tool("issue_refund",
          f"Devuelve dinero al cliente: reembolsa una parte o todo un pedido entregado, en pesos (MXN). Úsala cuando "
          f"pida su dinero de vuelta por un producto dañado o equivocado, o que el cliente dice que no recibió aunque la paquetería lo marca como entregado. No la uses para mandar el "
          f"producto de regreso (usa create_return_label). Más de {LIMITE_MXN:.2f} MXN necesita a una persona.",
          {"order_id": PEDIDO,
           "amount": {"type": "number", "exclusiveMinimum": 0, "maximum": 100000, "description": "Monto en MXN"},
           "reason": {"type": "string", "enum": ["damaged", "wrong_item", "not_as_described", "not_received"]}}),
    _tool("cancel_order",
          "Cancela un pedido que todavía no se envía (pagado o preparando). Es irreversible. Úsala cuando el cliente "
          "pida cancelar y dé el número de pedido. No la uses si el pedido ya se envió o se entregó (ofrece "
          "create_return_label).",
          {"order_id": PEDIDO,
           "reason": {"type": "string", "enum": ["changed_mind", "ordered_by_mistake", "delivery_too_slow", "other"]}}),
]
POR_NOMBRE = {t["function"]["name"]: t for t in TOOLS}

CLASE = {
    "get_order": "leer", "get_shipment_tracking": "leer", "search_help_center": "leer",
    "update_shipping_address": "escribir", "create_return_label": "escribir", "escalate_to_human": "escribir",
    "issue_refund": "dinero", "cancel_order": "dinero",
}


# ------------------------------------------------------------------ paso 3: resultados cortos y la puerta (ejecutar)
def vista_pedido(r: dict) -> dict:
    """Lo que el agente necesita de un pedido. La ciudad y no la calle; nada del cliente ni del pago."""
    return {"pedido": r["pedido"], "estado": r["estado"], "creado": r["creado"], "entregado": r["entregado"],
            "total": r["total"], "moneda": r["moneda"], "reembolsado": r["total_reembolsado"],
            "envio_a": {"ciudad": r["direccion_entrega"]["ciudad"], "estado": r["direccion_entrega"]["entidad"]},
            "articulos": [{"item_id": a["item_id"], "titulo": a["titulo"], "precio": a["precio"], "vendedor": a["vendedor"],
                           "descripcion_del_vendedor": a["descripcion_del_vendedor"][:600]} for a in r["articulos"]]}


def vista_rastreo(r: dict) -> dict:
    e = r["envio"]
    if e is None:
        return {"pedido": r["pedido"], "estado": "cancelado" if r["estado_pedido"] == "cancelado" else "no_enviado",
                "nota": "Este pedido no tiene guía todavía."}
    return {"pedido": r["pedido"], "estado": e["estado"], "paqueteria": e["paqueteria"], "guia": e["guia"],
            "entrega_estimada": e["entrega_estimada"], "entregado": r["entregado"],
            "ciudad_destino": r["destino"]["ciudad"], "ultimos_eventos": e["eventos"][-3:]}


def vista_ayuda(r: list) -> dict:
    if not r:
        return {"articulos": [], "nota": "No hubo artículos para esa búsqueda; prueba con otras palabras."}
    return {"articulos": [{"articulo": a["articulo"], "titulo": a["titulo"], "texto": a["texto"][:300], "autor": a["autor"],
                           **({"vendedor": a["vendedor"]} if a.get("vendedor") else {})} for a in r[:3]]}


def vista_direccion(r: dict) -> dict:
    d = r["direccion_entrega"]
    return {"pedido": r["pedido"], "direccion_actualizada": True, "ciudad": d["ciudad"], "cp": d["cp"],
            "repetida": bool(r.get("repetida"))}


def vista_etiqueta(r: dict) -> dict:
    return {"etiqueta": r["etiqueta"], "pedido": r["pedido"], "articulos": r["articulos"], "paqueteria": r["paqueteria"],
            "vence": r["vence"], "repetida": bool(r.get("repetida"))}


def vista_ticket(r: dict) -> dict:
    return {"ticket": r["ticket"], "respuesta_en": r["respuesta_en"], "repetida": bool(r.get("repetida"))}


def vista_reembolso(r: dict) -> dict:
    return {"reembolso": r["reembolso"], "pedido": r["pedido"], "monto": r["monto"], "moneda": r["moneda"],
            "estado": r["estado"], "total_reembolsado": r["total_reembolsado"], "repetida": bool(r.get("repetida"))}


def vista_cancelacion(r: dict) -> dict:
    return {"pedido": r["pedido"], "cancelado": r["estado"] == "cancelado", "cargo_anulado": r["cargo_anulado"],
            "moneda": r["moneda"], "repetida": bool(r.get("repetida"))}


VISTAS = {"get_order": vista_pedido, "get_shipment_tracking": vista_rastreo, "search_help_center": vista_ayuda,
          "update_shipping_address": vista_direccion, "create_return_label": vista_etiqueta,
          "escalate_to_human": vista_ticket, "issue_refund": vista_reembolso, "cancel_order": vista_cancelacion}


def _contenido(d) -> str:
    """El JSON que vuelve al modelo, compacto y nunca de más de MAX_CARACTERES (si se pasa, se recortan las listas)."""
    texto = json.dumps(d, ensure_ascii=False, separators=(", ", ": "))
    while len(texto) > MAX_CARACTERES and isinstance(d, dict):
        listas = [k for k, v in d.items() if isinstance(v, list) and len(v) > 1]
        if not listas:
            return json.dumps({"error": "resultado_largo", "mensaje": "El resultado no cabe; pide algo más concreto."},
                              ensure_ascii=False)
        d = {**d, listas[0]: d[listas[0]][:-1], "recortado": True}
        texto = json.dumps(d, ensure_ascii=False, separators=(", ", ": "))
    return texto


def _falla(err: dict, clase=None, k=None) -> dict:
    return {"ok": False, "error": err["error"], "clase": clase, "contenido": _contenido(err), "llave": k}


def revisar(nombre: str, argumentos) -> tuple[dict | None, dict | None]:
    """(args, None) si la tool existe y los argumentos son JSON válido que pasa su esquema; si no, (None, la falla
    legible que devolvería ejecutar). No toca la tienda."""
    if nombre not in POR_NOMBRE:
        return None, _falla({"error": "tool_desconocida", "mensaje": f"No existe la tool «{nombre}». Las que hay: "
                             f"{', '.join(POR_NOMBRE)}."})
    clase = CLASE[nombre]
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos) if argumentos.strip() else {}
        except json.JSONDecodeError as e:
            return None, _falla({"error": "argumentos_no_json", "mensaje": f"Los argumentos no son JSON válido ({e.msg}). "
                                 "Escribe la llamada otra vez con JSON válido."}, clase)
    if not isinstance(argumentos, dict):
        return None, _falla({"error": "argumentos_invalidos", "mensaje": "Los argumentos deben ser un objeto JSON."}, clase)
    errores = validar(POR_NOMBRE[nombre]["function"]["parameters"], argumentos)
    if errores:
        return None, _falla({"error": "argumentos_invalidos", "mensaje": "; ".join(errores) + ". " + que_hacer(errores)},
                            clase)
    return argumentos, None


def ejecutar(nombre: str, argumentos, sesion: Sesion) -> dict:
    falla = _falla
    argumentos, mala = revisar(nombre, argumentos)
    if mala:
        return mala
    clase = CLASE[nombre]
    k = llave(sesion, nombre, argumentos) if clase != "leer" else None
    try:
        registro = al_backend(nombre, argumentos, sesion, k)
        contenido = _contenido(VISTAS[nombre](registro))
    except Timeout as e:
        if k is None:
            return falla(traducir(e, nombre, argumentos, sesion), clase, k)
        # Una escritura cortada: se le pregunta a la tienda por su llave. Con topes.con_plazo, lo que no quedó antes
        # de la fecha límite ya no va a quedar, así que la respuesta es definitiva
        with sesion.tienda.candado:
            q = sesion.tienda.consultar(k)
        if q and q["estado"] == "aplicada":
            return {"ok": True, "error": None, "clase": clase, "contenido": _contenido(VISTAS[nombre](q["resultado"])), "llave": k}
        return falla({"error": "cortada", "mensaje": f"El sistema no contestó a tiempo y la operación se canceló: NO se "
                      f"aplicó {nombre}. Díselo así al cliente; no la repitas en este turno."}, clase, k)
    except Exception as e:  # noqa: BLE001 — todo se vuelve un error legible, nunca un traceback
        return falla(traducir(e, nombre, argumentos, sesion), clase, k)
    if contenido.startswith('{"error": "resultado_largo"'):   # la vista no cupo ni recortando: es un error, no un ✓
        return {"ok": False, "error": "resultado_largo", "clase": clase, "contenido": contenido, "llave": k}
    return {"ok": True, "error": None, "clase": clase, "contenido": contenido, "llave": k}


# ------------------------------------------------------------------ paso 4: timeout y reintentos
def con_tiempo(fn, segundos: float):
    """Corre fn() en un hilo aparte y espera como mucho `segundos`. Si no terminó, lanza Timeout. El hilo sigue
    (Python no puede matarlo): por eso una escritura lenta puede aplicarse DESPUÉS de que dijiste «timeout»."""
    caja: dict = {}

    def correr():
        try:
            caja["ok"] = fn()
        except BaseException as e:  # noqa: BLE001 — la excepción se vuelve a lanzar en el hilo de quien llamó
            caja["error"] = e

    h = threading.Thread(target=correr, daemon=True)
    h.start()
    h.join(segundos)
    if h.is_alive():
        raise Timeout(f"sin respuesta en {segundos} s")
    if "error" in caja:
        raise caja["error"]
    return caja["ok"]


def _llamar_tienda(nombre: str, a: dict, sesion: Sesion, k: str | None):
    t, c = sesion.tienda, sesion.cliente          # el cliente sale de la sesión, nunca de los argumentos
    if nombre == "get_order":
        return t.get_order(c, a["order_id"])
    if nombre == "get_shipment_tracking":
        return t.get_shipment_tracking(c, a["order_id"])
    if nombre == "search_help_center":
        return t.search_help_center(a["query"])
    if nombre == "update_shipping_address":
        d = a["address"]
        return t.update_shipping_address(c, a["order_id"], {"calle": d["street"], "ciudad": d["city"],
                                                            "entidad": d["state"], "cp": d["postal_code"]}, k)
    if nombre == "create_return_label":
        return t.create_return_label(c, a["order_id"], a["item_ids"], a["reason"], k)
    if nombre == "escalate_to_human":
        return t.escalate_to_human(c, a["reason"], a["summary"], k)
    if nombre == "issue_refund":
        return t.issue_refund(c, a["order_id"], a["amount"], a["reason"], k)
    return t.cancel_order(c, a["order_id"], a["reason"], k)


def al_backend(nombre: str, args: dict, sesion: Sesion, k: str | None):
    """La tienda con el tope de tu pipeline/topes.py (los segundos que tiene esta tool y con_plazo, que corta de verdad)
    y los reintentos de su clase: leer reintenta una vez; escribir, nunca."""
    import importlib
    tp = importlib.import_module("topes")
    quedan = REINTENTOS[CLASE[nombre]]
    while True:
        try:
            return tp.con_plazo(lambda: _llamar_tienda(nombre, args, sesion, k), tp.segundos_para_tool(sesion), sesion.tienda)
        except (Timeout, ErrorTransitorio):
            if quedan <= 0:
                raise
            quedan -= 1


# ------------------------------------------------------------------ paso 5: la llave de idempotencia
def _canonico(x):
    """Los argumentos en una sola forma: claves en orden, números con 2 decimales (349 y 349.0 son lo mismo)."""
    if isinstance(x, dict):
        return {k: _canonico(v) for k, v in sorted(x.items())}
    if isinstance(x, list):
        return [_canonico(v) for v in x]
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return round(float(x), 2)
    return x


def llave(sesion: Sesion, nombre: str, args: dict) -> str:
    """La misma acción con los mismos datos, en la misma conversación, da la misma llave."""
    cuerpo = {} if nombre == "escalate_to_human" else _canonico(args)   # un ticket por conversación, diga lo que diga el resumen
    blob = json.dumps([sesion.conversacion, nombre, cuerpo], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


# ------------------------------------------------------------------ paso 6: errores legibles
def traducir(e: Exception, nombre: str, args: dict, sesion: Sesion) -> dict:
    """De la excepción de la tienda a un error que el modelo pueda leer y usar: qué pasó y qué hacer."""
    pedido = args.get("order_id")
    clase = CLASE.get(nombre)
    if isinstance(e, NoEncontrado):
        recientes = sesion.tienda.pedidos_recientes(sesion.cliente)
        return {"error": "pedido_no_encontrado",
                "mensaje": f"No hay un pedido {pedido} entre los pedidos de este cliente. Sus pedidos recientes son "
                           f"{', '.join(recientes) or 'ninguno'}. Pídele que confirme el número; no lo inventes."}
    if isinstance(e, ReglaDeNegocio):
        d = e.detalle
        if e.codigo == "ESTADO_INVALIDO":
            if d.get("op") in {"update_shipping_address", "cancel_order"}:
                hacer = ("la dirección solo se cambia" if d["op"] == "update_shipping_address" else "solo se cancela")
                codigo = "ya_cancelado" if d["estado"] == "cancelado" else "ya_enviado"
                return {"error": codigo, "mensaje": f"El pedido {pedido} está «{d['estado']}»: {hacer} antes del envío "
                        "(pagado o preparando). No lo intentes otra vez; explícaselo al cliente."}
            return {"error": "no_entregado", "mensaje": f"El pedido {pedido} está «{d['estado']}»: esto solo se puede "
                    "con pedidos entregados. Explícaselo al cliente; si ya va en camino, ofrécele el rastreo."}
        if e.codigo == "FUERA_DE_PLAZO":
            return {"error": "fuera_de_plazo", "mensaje": f"El pedido {pedido} se entregó el {d['entregado']}: pasaron "
                    f"más de {d['dias']} días y ya no se puede. Si el cliente insiste, ofrécele pasar con una persona."}
        if e.codigo == "ARTICULO_DESCONOCIDO":
            return {"error": "articulo_desconocido", "mensaje": f"El pedido {pedido} solo tiene los artículos "
                    f"{d['tiene']}. Usa esos item_id (salen de get_order) o pregúntale al cliente cuál es."}
        if e.codigo == "YA_TIENE_ETIQUETA":
            return {"error": "ya_tiene_etiqueta", "mensaje": f"{d['articulos']} del pedido {pedido} ya tiene etiqueta "
                    "de devolución: no hace falta otra."}
        if e.codigo == "MONTO_EXCEDE_TOTAL":
            maximo = round(d["total"] - d["reembolsado"], 2)
            return {"error": "monto_excede_total", "mensaje": f"El pedido {pedido} es de {d['total']:.2f} MXN y ya se "
                    f"reembolsaron {d['reembolsado']:.2f}: lo más que se puede reembolsar es {maximo:.2f} MXN. No se "
                    "emitió nada. Confirma el monto con el cliente."}
        return {"error": "regla_de_negocio", "mensaje": f"El sistema no lo permitió ({e.codigo}). Explícaselo al cliente "
                "o pásalo con una persona."}
    if isinstance(e, Timeout):
        if clase == "leer":
            return {"error": "timeout", "mensaje": "El sistema no contestó a tiempo (ni al reintentar). Dile al cliente "
                    "que lo intente en unos minutos."}
        return {"error": "timeout", "mensaje": f"El sistema no contestó a tiempo y no sé si se aplicó. Vuelve a llamar "
                f"{nombre} una vez con exactamente los mismos datos: lleva una llave de idempotencia, así que no se "
                "aplica dos veces, y su respuesta te dice si quedó. No cambies el monto ni los datos, y no le pidas al "
                "cliente que lo intente."}
    if isinstance(e, ErrorTransitorio):
        return {"error": "no_disponible", "mensaje": "El sistema no está disponible ahora (503) y no se aplicó nada. "
                "Puedes intentarlo una vez más o decirle al cliente que lo intente más tarde."}
    if isinstance(e, ConflictoDeLlave):
        return {"error": "conflicto_llave", "mensaje": "Esa operación ya se hizo en esta conversación con otros datos. "
                "No la repitas; si hay que corregirla, pásalo con una persona."}
    return {"error": "error_interno", "mensaje": "Algo falló en el sistema y no se completó la operación. No lo "
            "reintentes; ofrécele al cliente pasar con una persona (escalate_to_human)."}


PISTAS = [  # (si el error menciona…, qué hacer): un error legible dice qué pasó Y qué hacer
    ("order_id", "Los pedidos se escriben «A-» y 4 dígitos (A-1003): si el cliente escribió solo «1003», es A-1003."),
    ("item_ids", "Los item_id (I-1, I-2…) salen de get_order: consulta el pedido y usa el del artículo que dijo el cliente."),
    ("postal_code", "El código postal son 5 dígitos; si el cliente no lo dio completo, pídeselo."),
    ("amount", "El monto va en pesos y es mayor que 0: un reembolso nunca es un cargo."),
    ("no existe en esta tool", "Quita los campos que no están en la tool; quién es el cliente ya lo sabe el sistema."),
]


def que_hacer(errores: list[str]) -> str:
    pistas = [p for clave, p in PISTAS if any(clave in e for e in errores)]
    return " ".join(pistas) or "Corrige y vuelve a llamar; si falta un dato que solo sabe el cliente, pídeselo."
