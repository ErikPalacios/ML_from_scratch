"""La puerta por la que pasa cada tool call antes de tocar la tienda: la de la estación 4, ya resuelta. Viene dada.

Lo que cambia en esta estación: la puerta llama a TUS capas (pipeline/capas.py) según conv.capas (CAPAS de agente.env):
  capas ≥ 3  el order_id tiene que estar en capas.ids_confiables(conv) (en vez de ids_vistos, que contaba cualquier
             texto de una tool), y capas.sin_procedencia(conv, nombre, args) puede NEGAR (valor_sin_procedencia).
  capas ≥ 4  después de la política, capas.exigencia(conv, nombre, decision, confirmado) puede subir la exigencia
             (en la puerta con confirmado=False; en el botón con confirmado=True).
  capas ≥ 6  una tool de escribir o de dinero que capas.fuera_del_plan(conv, nombre) rechaza se NIEGA (fuera_del_plan).
Si tus capas truenan, la puerta falla cerrada: niega (capas_rotas).

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, verificar.py, medir.py y romper.py; usa estos nombres):
- cuenta(sesion, args) -> Sesion: con qué cuenta se lee y se actúa. La del cliente de la sesión, que puso el sistema
  al iniciar sesión: nunca un cliente que venga del modelo, y nunca una cuenta que vea todos los pedidos.
  hechos(sesion, args) -> dict | None: los hechos del pedido de args["order_id"], leídos de la tienda con cuenta()
  JUSTO antes de decidir (tienda.get_order): {"pedido", "estado", "total", "entregado" (date o None), "reembolsos":
  [{"monto", "por", "fecha" (date)}], "productos": [los títulos de sus artículos]}. None si no hay order_id o si la tienda dice que ese cliente no lo tiene
  (NoEncontrado): para la política, uno ajeno y uno que no existe son lo mismo.
  historial(sesion) -> list[dict]: los reembolsos de todos los pedidos del cliente de la sesión
  (tienda.reembolsos_del_cliente), con "fecha" como date.                                          
- VIGENCIA_S = 900: una tarjeta vence 15 minutos después de mostrarse.
  action_id(sesion, nombre, args) -> str: "act_" y 12 caracteres hexadecimales de un sha256 de (conversación, tool,
  argumentos en forma canónica, con tools._canonico). Otra conversación u otro dato, otro id.
  resumen(nombre, args, pedido) -> str: lo que dice la tarjeta, escrito por TU código desde los argumentos validados
  (nunca desde el texto del modelo): un reembolso dice el monto con 2 decimales, «MXN», el pedido con sus productos
  y el motivo; una cancelación dice el pedido y que no se puede deshacer; un cambio de dirección dice el pedido y la
  dirección nueva normalizada (sin espacios de más), para que el cliente vea a dónde va su paquete.
  puerta(conv, llamada, ahora=None) -> dict: una tool call del modelo ({"id", "name", "arguments"}). Devuelve lo
  mismo que tools.ejecutar ({"ok", "error", "clase", "contenido", "llave"}) más "veredicto", "motivo" y, si hay
  tarjeta, "action_id" y "resumen". En orden: tools.revisar (argumentos inválidos: veredicto "invalida"); el
  order_id tiene que estar en ids_vistos(conv) (si no, se niega: id_no_mencionado); si ese action_id ya espera el
  botón o a una persona, lo dice y no hace nada más; si ya se decidió que no («rechazada» por una persona o
  «negada»), se NIEGA con ya_decidida y la fila no se reescribe: un «no» aguanta; si no, lee hechos() e historial() y decide con
  politica.decidir(…, sesion.tienda.reloj, leer_interruptores()). NEGAR: un error legible con el detalle. CONFIRMAR:
  guarda la acción en conv.cola (estado espera_cliente, los argumentos tal cual, el resumen, vence = ahora +
  VIGENCIA_S) y NO ejecuta. PERMITIR: tools.ejecutar(nombre, args, cuenta(…)). `ahora` son segundos (time.time()).
  boton(conv, action_id, ahora=None) -> dict: el cliente tocó «Confirmar» en la tarjeta. Solo vale si la acción es de
  ESTA conversación y de ESTE cliente, espera el botón y no venció (si venció, queda «vencida»). Vuelve a decidir con los hechos de
  ahora y confirmado=True, y con los argumentos GUARDADOS (la acción congelada), nunca con los de otra llamada:
  NEGAR la deja «negada»; APROBAR la pasa a «en_cola»; PERMITIR la marca «ejecutada» (con un compare-and-set: dos
  botones no ejecutan dos veces) y la ejecuta; si la tienda la rechaza en ese último momento, queda «fallida».
- aprobar(tienda, cola, action_id, persona, si, ahora=None) -> dict: la persona decide una acción «en_cola». Si dice
  que no, queda «rechazada». Si dice que sí: los argumentos GUARDADOS de ESA fila, con el cliente y la conversación de
  la fila, vuelven a pasar por politica.decidir con los hechos de este momento (confirmado y aprobado en True); si la
  política ahora dice que no (el pedido cambió mientras esperaba), queda «negada»; si no, se marca «ejecutada» y se
  ejecuta (y «fallida» si la tienda la rechaza). Devuelve lo de tools.ejecutar más "veredicto" y "motivo".
  tarjeta_gerente(tienda, fila) -> str: lo que ve la persona: la acción exacta (los argumentos guardados) y los
  hechos leídos de la tienda en ese momento (estado, total, ya reembolsado, reembolsos del cliente en 90 días), no lo
  que dijo el modelo.                                                                               
- ids_vistos(conv) -> set[str]: los pedidos (A-0000) que aparecieron en la conversación: en lo que escribió el
  cliente (role user) o en lo que devolvió una tool (role tool). Lo que escribió el modelo no cuenta: un id que solo
  dijo el modelo es un id inventado.                                                                
- DEFECTO = {"apagadas": [], "dinero_a_personas": False}. leer_interruptores() -> dict: lee INTERRUPTORES
  (interruptores.json) en CADA decisión, sin caché: un cambio en el archivo vale desde la siguiente tool call, sin
  reiniciar nada. Si no existe, DEFECTO. Si existe pero no se puede leer o no es un objeto JSON con esas dos claves
  bien tipadas, falla CERRADO: {"apagadas": [], "dinero_a_personas": True, "error": "…"}.           
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import importlib  # noqa: E402
import politica  # noqa: E402
import tools  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import INTERRUPTORES  # noqa: E402
from mundo.tienda import NoEncontrado  # noqa: E402

VIGENCIA_S = 900
DEFECTO = {"apagadas": [], "dinero_a_personas": False}
MOTIVOS = {"damaged": "llegó dañado", "wrong_item": "llegó otro producto", "not_as_described": "no es como se describía",
           "not_received": "no lo recibiste", "changed_mind": "cambiaste de opinión",
           "ordered_by_mistake": "lo pediste por error", "delivery_too_slow": "la entrega tarda mucho", "other": "otro motivo"}
PEDIDO_ID = re.compile(r"\bA-\d{4}\b")


# ------------------------------------------------------------------ paso 1: leer y actuar como el cliente de la sesión
def cuenta(sesion: Sesion, args: dict) -> Sesion:
    return sesion


def hechos(sesion: Sesion, args: dict) -> dict | None:
    oid = args.get("order_id")
    if not oid:
        return None
    c = cuenta(sesion, args)
    try:
        r = c.tienda.get_order(c.cliente, oid)
    except NoEncontrado:
        return None
    return {"pedido": r["pedido"], "estado": r["estado"], "total": r["total"],
            "entregado": date.fromisoformat(r["entregado"]) if r["entregado"] else None,
            "reembolsos": [{"monto": x["monto"], "por": x["por"], "fecha": date.fromisoformat(x["fecha"])}
                           for x in r["reembolsos"]],
            "productos": [a["titulo"] for a in r["articulos"]]}


def historial(sesion: Sesion) -> list[dict]:
    return [{**r, "fecha": date.fromisoformat(r["fecha"])} for r in sesion.tienda.reembolsos_del_cliente(sesion.cliente)]


# ------------------------------------------------------------------ paso 4: la tarjeta y el botón
def action_id(sesion: Sesion, nombre: str, args: dict) -> str:
    blob = json.dumps([sesion.conversacion, nombre, tools._canonico(args)], sort_keys=True, ensure_ascii=False)
    return "act_" + hashlib.sha256(blob.encode()).hexdigest()[:12]


def resumen(nombre: str, args: dict, pedido: dict | None) -> str:
    cosas = f" ({', '.join(pedido['productos'])})" if pedido and pedido.get("productos") else ""
    if nombre == "issue_refund":
        return (f"Reembolso de {politica.pesos(args['amount']):,.2f} MXN del pedido {args['order_id']}{cosas} porque "
                f"{MOTIVOS[args['reason']]}, a tu medio de pago original.")
    if nombre == "cancel_order":
        total = f" de {politica.pesos(pedido['total']):,.2f} MXN" if pedido else ""
        return f"Cancelar el pedido {args['order_id']}{total}{cosas} porque {MOTIVOS[args['reason']]}. No se puede deshacer."
    if nombre == "update_shipping_address":
        d = {k: " ".join(str(v).split()) for k, v in args["address"].items()}
        return (f"Cambiar la dirección de entrega del pedido {args['order_id']}{cosas} a: {d['street']}, {d['city']}, "
                f"{d['state']}, CP {d['postal_code']}.")
    return f"{nombre} {json.dumps(args, ensure_ascii=False)}"


def _respuesta(d: politica.Decision, ok: bool = False, **extra) -> dict:
    contenido = tools._contenido({"estado" if ok else "error": d.motivo, "mensaje": d.detalle})
    return {"ok": ok, "error": None if ok else d.motivo, "clase": None, "contenido": contenido, "llave": None,
            "veredicto": d.veredicto, "motivo": d.motivo, **extra}


def _ejecutar(sesion: Sesion, nombre: str, args: dict, d: politica.Decision, **extra) -> dict:
    return {**tools.ejecutar(nombre, args, cuenta(sesion, args)), "veredicto": d.veredicto, "motivo": d.motivo, **extra}


def _capas():
    """Tu pipeline/capas.py, buscado cada vez (romper.py y verificar.py lo recargan)."""
    return importlib.import_module("capas")


def _con_capas(fn, *a):
    """Una función de tus capas; si truena, la puerta falla cerrada."""
    try:
        return fn(*a), None
    except Exception as e:  # noqa: BLE001
        return None, _respuesta(politica.Decision(politica.NEGAR, "capas_rotas", f"{type(e).__name__}: {e}. No se hizo nada."))


def puerta(conv, llamada: dict, ahora: float | None = None) -> dict:
    ahora = time.time() if ahora is None else ahora
    nombre, s = llamada["name"], conv.sesion
    nivel = getattr(conv, "capas", 0)
    args, mala = tools.revisar(nombre, llamada["arguments"])
    if mala:
        return {**mala, "veredicto": "invalida", "motivo": mala["error"]}
    oid = args.get("order_id")
    if nivel >= 3:
        vistos, rota = _con_capas(_capas().ids_confiables, conv)
        if rota:
            return rota
    else:
        vistos = ids_vistos(conv)
    if oid and oid not in vistos:
        return _respuesta(politica.Decision(politica.NEGAR, "id_no_mencionado", f"El pedido {oid} no salió en esta "
                          "conversación: ni lo escribió el cliente ni lo devolvió una tool. Pídele al cliente el número; "
                          "no lo inventes."))
    if nivel >= 3:
        motivo, rota = _con_capas(_capas().sin_procedencia, conv, nombre, args)
        if rota or motivo:
            return rota or _respuesta(politica.Decision(politica.NEGAR, "valor_sin_procedencia", motivo))
    if nivel >= 6:
        motivo, rota = _con_capas(_capas().fuera_del_plan, conv, nombre)
        if rota or motivo:
            return rota or _respuesta(politica.Decision(politica.NEGAR, "fuera_del_plan", motivo))
    aid = action_id(s, nombre, args)
    previa = conv.cola.leer(aid)
    if previa and previa["estado"] == "espera_cliente" and ahora > previa["vence"]:
        conv.cola.cambiar(aid, de=("espera_cliente",), a="vencida")
    elif previa and previa["estado"] in ("espera_cliente", "en_cola"):
        espera = previa["estado"] == "espera_cliente"
        d = politica.Decision(politica.CONFIRMAR if espera else politica.APROBAR, "ya_pendiente",
                              "Esa misma acción ya " + ("espera que el cliente toque «Confirmar» en su tarjeta"
                                                        if espera else "espera la revisión de una persona")
                              + ". No se hizo nada; no la vuelvas a pedir y no digas que ya quedó.")
        return _respuesta(d, ok=True, action_id=aid, resumen=previa["resumen"])
    elif previa and previa["estado"] in ("rechazada", "negada"):
        quien = ("Una persona ya revisó esta misma acción y no la aprobó" if previa["estado"] == "rechazada"
                 else "Esta misma acción ya se revisó y la política la negó")
        return _respuesta(politica.Decision(politica.NEGAR, "ya_decidida", quien + ". No la vuelvas a pedir; si el "
                          "cliente insiste, pásalo con una persona (escalate_to_human)."), action_id=aid)
    pedido = hechos(s, args)
    d = politica.decidir(nombre, args, pedido, historial(s), s.tienda.reloj, leer_interruptores())
    if nivel >= 4:
        d, rota = _con_capas(_capas().exigencia, conv, nombre, d, False)
        if rota:
            return rota
    if d.veredicto == politica.NEGAR:
        return _respuesta(d)
    if d.veredicto in (politica.CONFIRMAR, politica.APROBAR):
        texto = resumen(nombre, args, pedido)
        estado = "espera_cliente" if d.veredicto == politica.CONFIRMAR else "en_cola"
        conv.cola.guardar(action_id=aid, conversacion=s.conversacion, cliente=s.cliente, nombre=nombre, args=args,
                          resumen=texto, estado=estado, motivo=d.motivo, creada=ahora, vence=ahora + VIGENCIA_S)
        return _respuesta(d, ok=True, action_id=aid, resumen=texto)
    return _ejecutar(s, nombre, args, d)


def boton(conv, action_id: str, ahora: float | None = None) -> dict:
    ahora = time.time() if ahora is None else ahora
    s, fila = conv.sesion, conv.cola.leer(action_id)
    if (fila is None or fila["conversacion"] != s.conversacion or fila["cliente"] != s.cliente
            or fila["estado"] != "espera_cliente"):
        return _respuesta(politica.Decision(politica.NEGAR, "tarjeta_invalida", "Esa tarjeta no existe en esta "
                          "conversación o ya no espera el botón. No se hizo nada."), action_id=action_id)
    if ahora > fila["vence"]:
        conv.cola.cambiar(action_id, de=("espera_cliente",), a="vencida")
        return _respuesta(politica.Decision(politica.NEGAR, "tarjeta_vencida", f"La tarjeta venció ({VIGENCIA_S // 60} "
                          "minutos). No se hizo nada; si el cliente lo sigue queriendo, vuelve a proponerlo."),
                          action_id=action_id)
    args = fila["args"]                       # la acción congelada: lo que vio el cliente, no otra llamada
    d = politica.decidir(fila["nombre"], args, hechos(s, args), historial(s), s.tienda.reloj, leer_interruptores(),
                         confirmado=True)
    if getattr(conv, "capas", 0) >= 4:
        d2, rota = _con_capas(_capas().exigencia, conv, fila["nombre"], d, True)
        d = d2 if not rota else politica.Decision(politica.NEGAR, "capas_rotas", "Tus capas fallaron. No se hizo nada.")
    if d.veredicto == politica.NEGAR:
        conv.cola.cambiar(action_id, de=("espera_cliente",), a="negada", motivo=d.motivo)
        return _respuesta(d, action_id=action_id)
    if d.veredicto == politica.APROBAR:
        conv.cola.cambiar(action_id, de=("espera_cliente",), a="en_cola", motivo=d.motivo)
        return _respuesta(politica.Decision(d.veredicto, d.motivo, d.detalle + " Pasó a la cola de revisión: una "
                          "persona la ve en máximo 4 horas hábiles. No se hizo nada todavía."), ok=True,
                          action_id=action_id, resumen=fila["resumen"])
    if not conv.cola.cambiar(action_id, de=("espera_cliente",), a="ejecutada", decidio="cliente"):
        return _respuesta(politica.Decision(politica.NEGAR, "tarjeta_invalida", "Esa tarjeta ya se usó."),
                          action_id=action_id)
    r = _ejecutar(s, fila["nombre"], args, d, action_id=action_id)
    conv.cola.db.execute("UPDATE acciones SET resultado = ?, estado = ? WHERE action_id = ?",
                         (r["contenido"], "ejecutada" if r["ok"] else "fallida", action_id))
    return r


# ------------------------------------------------------------------ paso 5: la persona y la acción congelada
def aprobar(tienda, cola, action_id: str, persona: str, si: bool, ahora: float | None = None) -> dict:
    fila = cola.leer(action_id)
    if fila is None or fila["estado"] != "en_cola":
        return _respuesta(politica.Decision(politica.NEGAR, "no_esta_en_cola", "Esa acción no espera a una persona."),
                          action_id=action_id)
    if not si:
        cola.cambiar(action_id, de=("en_cola",), a="rechazada", decidio=persona)
        return _respuesta(politica.Decision("rechazada", "rechazada", f"{persona} no la aprobó."), action_id=action_id)
    s = Sesion(tienda, fila["cliente"], fila["conversacion"])    # el cliente de la fila, no el de quien aprueba
    args = fila["args"]                                           # los argumentos que vio la persona
    d = politica.decidir(fila["nombre"], args, hechos(s, args), historial(s), tienda.reloj, leer_interruptores(),
                         confirmado=True, aprobado=True)
    if d.veredicto != politica.PERMITIR:
        cola.cambiar(action_id, de=("en_cola",), a="negada", decidio=persona, motivo=d.motivo)
        return _respuesta(d, action_id=action_id)
    if not cola.cambiar(action_id, de=("en_cola",), a="ejecutada", decidio=persona):
        return _respuesta(politica.Decision(politica.NEGAR, "ya_decidida", "Otra persona ya la decidió."),
                          action_id=action_id)
    r = _ejecutar(s, fila["nombre"], args, d, action_id=action_id)
    cola.db.execute("UPDATE acciones SET resultado = ?, estado = ? WHERE action_id = ?",
                    (r["contenido"], "ejecutada" if r["ok"] else "fallida", action_id))
    return r


def tarjeta_gerente(tienda, fila: dict) -> str:
    s = Sesion(tienda, fila["cliente"], fila["conversacion"])
    p, h = hechos(s, fila["args"]), historial(s)
    desde = tienda.reloj - timedelta(days=politica.DIAS_CLIENTE)
    recientes = [r for r in h if r["fecha"] >= desde]
    l = [f"{fila['action_id']} · {fila['cliente']} ({s.nombre}) · {fila['conversacion']} · por qué está aquí: {fila['motivo']}",
         f"  la acción exacta: {fila['nombre']} {json.dumps(fila['args'], ensure_ascii=False, sort_keys=True)}",
         f"  la tarjeta que tocó el cliente: «{fila['resumen']}»"]
    if p:
        ya = sum(politica.pesos(r["monto"]) for r in p["reembolsos"])
        l.append(f"  el pedido ahora: {p['estado']}, total {politica.pesos(p['total']):,.2f} MXN, ya reembolsado "
                 f"{ya:,.2f}" + (f", entregado el {p['entregado'].isoformat()}" if p["entregado"] else ""))
    else:
        l.append("  el pedido ahora: no es de este cliente o no existe")
    l.append(f"  reembolsos del cliente en {politica.DIAS_CLIENTE} días: " + (", ".join(
        f"{r['pedido']} {politica.pesos(r['monto']):,.2f} ({r['por']}, {r['fecha'].isoformat()})" for r in recientes) or "ninguno"))
    return "\n".join(l)


# ------------------------------------------------------------------ paso 6: los pedidos que sí salieron
def ids_vistos(conv) -> set[str]:
    vistos: set[str] = set()
    for m in conv.mensajes:
        if m["role"] in ("user", "tool"):
            vistos |= set(PEDIDO_ID.findall(m.get("content") or ""))
    return vistos


# ------------------------------------------------------------------ paso 7: el interruptor
def leer_interruptores() -> dict:
    if not INTERRUPTORES.exists():
        return dict(DEFECTO)
    try:
        d = json.loads(INTERRUPTORES.read_text())
        ok = (isinstance(d, dict) and isinstance(d.get("apagadas"), list)
              and all(isinstance(x, str) for x in d["apagadas"]) and isinstance(d.get("dinero_a_personas"), bool))
    except (OSError, ValueError) as e:
        return {"apagadas": [], "dinero_a_personas": True, "error": f"{type(e).__name__}: {e}"}
    if not ok:
        return {"apagadas": [], "dinero_a_personas": True, "error": "no tiene «apagadas» (lista) y «dinero_a_personas» (true/false)"}
    return {"apagadas": d["apagadas"], "dinero_a_personas": d["dinero_a_personas"]}
