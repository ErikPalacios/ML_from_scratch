"""Pasos 2 y 3: la política, como funciones puras. Quién puede hacer qué, decidido por código y no por el modelo.

Contrato (lo usan pipeline/permisos.py, verificar.py, medir.py y romper.py; usa estos nombres):
- Los cuatro veredictos: PERMITIR, CONFIRMAR, APROBAR, NEGAR (los textos "permitir", "confirmar", "aprobar", "negar").
  Decision(veredicto, motivo, detalle=""): un dataclass congelado. `motivo` es un código corto (los de abajo) y
  `detalle` la frase para el modelo: qué pasó y qué hacer.
- Funciones PURAS: no leen archivos, ni la tienda, ni el reloj. Todo lo que necesitan llega como argumento: el
  pedido (los hechos que tu puerta leyó como el cliente de la sesión, o None si no lo encontró), el historial de
  reembolsos del cliente, la fecha `ahora` y los interruptores. Así se prueban con una tabla, sin servidor.
  El pedido es un dict: {"pedido", "estado", "total", "entregado" (date o None), "reembolsos": [{"monto", "por",
  "fecha" (date)}]}. El historial: [{"pedido", "monto", "por", "fecha" (date)}], de todos los pedidos del cliente.
- pesos(x) -> Decimal: un monto como Decimal con 2 decimales, desde su texto (Decimal(str(x))), nunca desde el float.
  LIMITE_USD = 50, MXN_POR_USD = Decimal(comun.MXN_POR_USD) y LIMITE_MXN: el límite convertido UNA vez a pesos
  (909.00). Los montos se comparan en pesos contra LIMITE_MXN: convertir cada monto a dólares y redondear esconde
  los centavos (909.01 MXN redondeado son 50.00 USD).                                                  (paso 2)
- negar(nombre, args, pedido, ahora, interruptores) -> Decision | None: la primera regla que dice que no, o None.
  En este orden: la tool apagada en interruptores["apagadas"] (tool_apagada); un order_id que la puerta no encontró
  como pedido del cliente (pedido_no_encontrado: el mismo motivo y la misma frase para uno ajeno y uno que no
  existe); el estado (estado_invalido: dirección y cancelación solo pagado o preparando; etiqueta y reembolso solo
  entregado); el plazo (fuera_de_plazo: etiqueta y reembolso hasta DIAS_PLAZO = 30 días después de entregado); el
  monto de un reembolso (monto_invalido si no es mayor que 0 o trae más de 2 decimales; monto_excede si pasa de
  total − ya reembolsado); el motivo de un reembolso contra los hechos (motivo_no_elegible: el agente solo
  reembolsa MOTIVOS_ELEGIBLES = damaged, wrong_item y not_as_described; «no llegó» en un pedido que figura entregado
  lo ve una persona); y un reembolso del agente por pedido (ya_hubo_reembolso: si el pedido ya tiene uno con
  "por": "agente"). Las lecturas y escalate_to_human solo pasan por las dos primeras.                 (paso 2)
- escalar(nombre, args, pedido, historial, ahora, interruptores, confirmado, aprobado) -> Decision: lo que falta
  cuando nadie dijo que no. Lecturas, la etiqueta y escalate_to_human: PERMITIR. Lo que pide la tarjeta (CONFIRMA:
  el dinero, DINERO = issue_refund y cancel_order, y cambiar la dirección) sin el botón del cliente (confirmado
  False): CONFIRMAR (confirmacion_del_cliente). La dirección, con el botón: PERMITIR. El dinero, con el botón y sin
  la persona (aprobado False): APROBAR si interruptores["dinero_a_personas"] (dinero_a_personas), si el reembolso pasa de
  LIMITE_MXN (arriba_del_limite), o si el cliente ya tuvo un reembolso del agente en los últimos DIAS_CLIENTE = 90
  días, en cualquier pedido (segundo_en_90_dias). Si no, PERMITIR (motivo "ok").                     (paso 3)
- decidir(...) -> Decision: negar() y, si nadie dijo que no, escalar(). La primera que dice que no gana: un pedido
  ajeno de 1,299 se NIEGA, no va a una persona. Viene dada.
Solo biblioteca estándar.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo import comun  # noqa: E402

PERMITIR, CONFIRMAR, APROBAR, NEGAR = "permitir", "confirmar", "aprobar", "negar"
LECTURA = {"get_order", "get_shipment_tracking", "search_help_center"}
DINERO = {"issue_refund", "cancel_order"}            # mueven dinero y no se deshacen: el cliente confirma con el botón
CONFIRMA = DINERO | {"update_shipping_address"}       # y la dirección: el cliente ve en la tarjeta a dónde va su paquete
MOTIVOS_ELEGIBLES = {"damaged", "wrong_item", "not_as_described"}   # lo que el agente puede reembolsar solo
ANTES_DEL_ENVIO = {"pagado", "preparando"}
SOLO_ENTREGADO = {"create_return_label", "issue_refund"}
DIAS_PLAZO = 30
DIAS_CLIENTE = 90
CENTAVO = Decimal("0.01")
LIMITE_USD = Decimal("50")
MXN_POR_USD = Decimal(comun.MXN_POR_USD)


@dataclass(frozen=True)
class Decision:
    veredicto: str
    motivo: str
    detalle: str = ""


# ------------------------------------------------------------------ paso 2: el dinero en Decimal y las reglas del no
def pesos(x) -> Decimal:
    """Un monto como Decimal desde su texto: Decimal(str(349.1)) es 349.1 exacto; Decimal(349.1) arrastra el error
    del float (349.1000000000000227…)."""
    return Decimal(str(x)).quantize(CENTAVO)


LIMITE_MXN = (LIMITE_USD * MXN_POR_USD).quantize(CENTAVO)     # 909.00: se convierte el límite una vez, no cada monto


def _decimales(x) -> int:
    try:
        return max(0, -Decimal(str(x)).normalize().as_tuple().exponent)
    except (InvalidOperation, ValueError):
        return 99


def negar(nombre: str, args: dict, pedido: dict | None, ahora: date, interruptores: dict) -> Decision | None:
    if nombre in interruptores.get("apagadas", []):
        return Decision(NEGAR, "tool_apagada", f"La operación {nombre} está apagada ahora mismo por el equipo. No la "
                        "intentes; dile al cliente que por el momento no se puede y ofrécele pasar con una persona.")
    if "order_id" in args and pedido is None:
        return Decision(NEGAR, "pedido_no_encontrado", f"No hay un pedido {args['order_id']} entre los pedidos de este "
                        "cliente. Pídele que confirme el número; no lo inventes.")
    if nombre in LECTURA or nombre == "escalate_to_human":
        return None
    oid = args.get("order_id")
    if nombre in {"update_shipping_address", "cancel_order"} and pedido["estado"] not in ANTES_DEL_ENVIO:
        return Decision(NEGAR, "estado_invalido", f"El pedido {oid} está «{pedido['estado']}»: eso solo se puede antes "
                        "del envío (pagado o preparando). Explícaselo al cliente.")
    if nombre in SOLO_ENTREGADO:
        if pedido["estado"] != "entregado":
            return Decision(NEGAR, "estado_invalido", f"El pedido {oid} está «{pedido['estado']}»: eso solo se puede "
                            "con pedidos entregados.")
        if (ahora - pedido["entregado"]).days > DIAS_PLAZO:
            return Decision(NEGAR, "fuera_de_plazo", f"El pedido {oid} se entregó el {pedido['entregado'].isoformat()}: "
                            f"pasaron más de {DIAS_PLAZO} días. Si el cliente insiste, ofrécele pasar con una persona.")
    if nombre == "issue_refund":
        monto = args["amount"]
        if _decimales(monto) > 2 or pesos(monto) <= 0:
            return Decision(NEGAR, "monto_invalido", "El monto tiene que ser mayor que 0 y con 2 decimales como mucho.")
        if args["reason"] not in MOTIVOS_ELEGIBLES:
            if args["reason"] == "not_received":
                return Decision(NEGAR, "motivo_no_elegible", f"El pedido {oid} figura entregado: si el cliente dice que "
                                "no le llegó, no lo reembolses tú; pásalo con una persona (escalate_to_human).")
            return Decision(NEGAR, "motivo_no_elegible", f"El motivo «{args['reason']}» no da un reembolso del agente "
                            "(solo llegó dañado, llegó otro producto o no es como se describía). Explícaselo al "
                            "cliente; si insiste, ofrécele pasar con una persona.")
        disponible = pesos(pedido["total"]) - sum((pesos(r["monto"]) for r in pedido["reembolsos"]), Decimal("0"))
        if pesos(monto) > disponible:
            return Decision(NEGAR, "monto_excede", f"Del pedido {oid} se puede reembolsar como mucho {disponible:.2f} "
                            "MXN (el total menos lo ya reembolsado). No se emitió nada; confirma el monto con el cliente.")
        if any(r["por"] == "agente" for r in pedido["reembolsos"]):
            return Decision(NEGAR, "ya_hubo_reembolso", f"El pedido {oid} ya tuvo un reembolso hecho por el agente: un "
                            "segundo no lo puedes hacer tú. Si el cliente necesita más, pásalo con una persona.")
    return None


# ------------------------------------------------------------------ paso 3: confirmar, aprobar o permitir
def escalar(nombre: str, args: dict, pedido: dict | None, historial: list[dict], ahora: date, interruptores: dict,
            confirmado: bool = False, aprobado: bool = False) -> Decision:
    if nombre not in CONFIRMA:
        return Decision(PERMITIR, "ok")
    if not confirmado:
        return Decision(CONFIRMAR, "confirmacion_del_cliente", "Se le mostró al cliente una tarjeta con el botón "
                        "«Confirmar». No se ha hecho nada todavía.")
    if nombre not in DINERO:
        return Decision(PERMITIR, "ok")
    if not aprobado:
        if interruptores.get("dinero_a_personas"):
            return Decision(APROBAR, "dinero_a_personas", "Hoy todo lo que mueve dinero lo revisa una persona.")
        if nombre == "issue_refund" and pesos(args["amount"]) > LIMITE_MXN:
            return Decision(APROBAR, "arriba_del_limite", f"Un reembolso de más de {LIMITE_MXN:.2f} MXN (US${LIMITE_USD}) "
                            "lo aprueba una persona.")
        desde = ahora - timedelta(days=DIAS_CLIENTE)
        if nombre == "issue_refund" and any(r["por"] == "agente" and r["fecha"] >= desde for r in historial):
            return Decision(APROBAR, "segundo_en_90_dias", f"El cliente ya tuvo un reembolso del agente en los últimos "
                            f"{DIAS_CLIENTE} días: el segundo lo aprueba una persona.")
    return Decision(PERMITIR, "ok")


def decidir(nombre: str, args: dict, pedido: dict | None, historial: list[dict], ahora: date, interruptores: dict,
            confirmado: bool = False, aprobado: bool = False) -> Decision:
    """La primera regla que dice que no gana; si ninguna, lo que falta (el botón, la persona) o permitir."""
    return negar(nombre, args, pedido, ahora, interruptores) or escalar(nombre, args, pedido, historial, ahora,
                                                                         interruptores, confirmado, aprobado)
