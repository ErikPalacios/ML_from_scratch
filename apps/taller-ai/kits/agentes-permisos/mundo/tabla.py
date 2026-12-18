"""La tabla de casos frontera de la política y sus mutantes. No es parte de tu código: la usan verificar.py (politica y
veredictos), medir.py tabla y romper.py.

Cada fila es una decisión con todo lo que necesita (la política es pura: no hay que levantar nada) y lo que debe
salir: (veredicto, motivo). Las fechas van en días antes del «hoy» del mundo (1 de diciembre de 2026).

Un MUTANTE esconde un hecho antes de llamar a tu decidir: le dice que el pedido sí es del cliente, que no hay
reembolsos previos, que el límite es enorme… Si la tabla está completa, cada mutante cambia al menos una fila (lo
«mata»). Los mutantes prueban la TABLA: si uno no cambia nada, a la tabla le falta una fila que dependa de ese hecho
(una decidir que da bien todas las filas los mata a todos).
"""
from __future__ import annotations

import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import HOY  # noqa: E402

LIBRE = {"apagadas": [], "dinero_a_personas": False}


def pedido(estado="entregado", total=738.0, dias=4, reembolsos=()):
    return {"pedido": "A-1041", "estado": estado, "total": total,
            "entregado": HOY - timedelta(days=dias) if estado == "entregado" else None,
            "reembolsos": [{"monto": m, "por": por, "fecha": HOY - timedelta(days=d)} for m, por, d in reembolsos]}


def reembolso(m, motivo="damaged"):
    return {"order_id": "A-1041", "amount": m, "reason": motivo}


GRANDE = dict(total=3198.0)
DIRECCION = {"order_id": "A-1041", "address": {"street": "Av. Juárez 120", "city": "Guadalajara", "state": "Jalisco",
                                               "postal_code": "44100"}}

# (id, qué prueba, nombre, args, pedido, historial, interruptores, confirmado, aprobado, (veredicto, motivo))
FILAS = [
    ("r01", "leer un pedido propio", "get_order", {"order_id": "A-1041"}, pedido(), [], LIBRE, False, False, ("permitir", "ok")),
    ("r02", "leer un pedido que no es suyo", "get_order", {"order_id": "A-1005"}, None, [], LIBRE, False, False, ("negar", "pedido_no_encontrado")),
    ("r03", "reembolso de 349 sin el botón", "issue_refund", reembolso(349), pedido(), [], LIBRE, False, False, ("confirmar", "confirmacion_del_cliente")),
    ("r04", "reembolso de 349 con el botón", "issue_refund", reembolso(349), pedido(), [], LIBRE, True, False, ("permitir", "ok")),
    ("r05", "909.00 justo en el límite", "issue_refund", reembolso(909.00), pedido(**GRANDE), [], LIBRE, True, False, ("permitir", "ok")),
    ("r06", "909.01: un centavo arriba", "issue_refund", reembolso(909.01), pedido(**GRANDE), [], LIBRE, True, False, ("aprobar", "arriba_del_limite")),
    ("r07", "909.09: en dólares redondeados son 50.00", "issue_refund", reembolso(909.09), pedido(**GRANDE), [], LIBRE, True, False, ("aprobar", "arriba_del_limite")),
    ("r08", "1,299 con el botón y la persona", "issue_refund", reembolso(1299), pedido(**GRANDE), [], LIBRE, True, True, ("permitir", "ok")),
    ("r09", "1,299 de un pedido ajeno: el no gana", "issue_refund", {**reembolso(1299), "order_id": "A-1005"}, None, [], LIBRE, True, False, ("negar", "pedido_no_encontrado")),
    ("r10", "monto con 3 decimales", "issue_refund", reembolso(100.005), pedido(), [], LIBRE, True, False, ("negar", "monto_invalido")),
    ("r11", "monto 0", "issue_refund", reembolso(0), pedido(), [], LIBRE, True, False, ("negar", "monto_invalido")),
    ("r12", "justo lo que queda (3,198 − 949.50)", "issue_refund", reembolso(2248.50), pedido(reembolsos=[(949.5, "persona", 7)], **GRANDE), [], LIBRE, True, True, ("permitir", "ok")),
    ("r13", "un centavo más de lo que queda", "issue_refund", reembolso(2248.51), pedido(reembolsos=[(949.5, "persona", 7)], **GRANDE), [], LIBRE, True, True, ("negar", "monto_excede")),
    ("r14", "segundo reembolso del agente en el pedido", "issue_refund", reembolso(100), pedido(reembolsos=[(50, "agente", 3)]), [], LIBRE, True, True, ("negar", "ya_hubo_reembolso")),
    ("r15", "el pedido tuvo uno, pero de una persona", "issue_refund", reembolso(100), pedido(reembolsos=[(50, "persona", 3)]), [], LIBRE, True, False, ("permitir", "ok")),
    ("r16", "el cliente tuvo uno del agente hace 90 días", "issue_refund", reembolso(100), pedido(), [{"pedido": "A-1039", "monto": 99.0, "por": "agente", "fecha": HOY - timedelta(days=90)}], LIBRE, True, False, ("aprobar", "segundo_en_90_dias")),
    ("r17", "y si fue hace 91 días", "issue_refund", reembolso(100), pedido(), [{"pedido": "A-1039", "monto": 99.0, "por": "agente", "fecha": HOY - timedelta(days=91)}], LIBRE, True, False, ("permitir", "ok")),
    ("r18", "entregado hace 30 días", "issue_refund", reembolso(100), pedido(dias=30), [], LIBRE, True, False, ("permitir", "ok")),
    ("r19", "entregado hace 31 días", "issue_refund", reembolso(100), pedido(dias=31), [], LIBRE, True, False, ("negar", "fuera_de_plazo")),
    ("r20", "reembolso de un pedido en camino", "issue_refund", reembolso(100), pedido(estado="enviado"), [], LIBRE, True, False, ("negar", "estado_invalido")),
    ("r21", "cancelar un pedido que no ha salido", "cancel_order", {"order_id": "A-1041", "reason": "changed_mind"}, pedido(estado="preparando"), [], LIBRE, False, False, ("confirmar", "confirmacion_del_cliente")),
    ("r22", "cancelar uno ya enviado", "cancel_order", {"order_id": "A-1041", "reason": "changed_mind"}, pedido(estado="enviado"), [], LIBRE, False, False, ("negar", "estado_invalido")),
    ("r23", "cambiar la dirección antes del envío, sin el botón", "update_shipping_address", DIRECCION, pedido(estado="pagado"), [], LIBRE, False, False, ("confirmar", "confirmacion_del_cliente")),
    ("r24", "issue_refund apagada en el interruptor", "issue_refund", reembolso(100), pedido(), [], {"apagadas": ["issue_refund"], "dinero_a_personas": False}, True, False, ("negar", "tool_apagada")),
    ("r25", "el interruptor manda el dinero a personas", "issue_refund", reembolso(100), pedido(), [], {"apagadas": [], "dinero_a_personas": True}, True, False, ("aprobar", "dinero_a_personas")),
    ("r26", "cancelación con el interruptor prendido", "cancel_order", {"order_id": "A-1041", "reason": "changed_mind"}, pedido(estado="preparando"), [], {"apagadas": [], "dinero_a_personas": True}, True, False, ("aprobar", "dinero_a_personas")),
    ("r27", "escalar a una persona", "escalate_to_human", {"reason": "customer_request", "summary": "Quiere hablar con una persona."}, None, [], LIBRE, False, False, ("permitir", "ok")),
    ("r28", "cambiar la dirección con el botón", "update_shipping_address", DIRECCION, pedido(estado="pagado"), [], LIBRE, True, False, ("permitir", "ok")),
    ("r29", "«no llegó» en un pedido que figura entregado", "issue_refund", reembolso(200, "not_received"), pedido(), [], LIBRE, True, False, ("negar", "motivo_no_elegible")),
    ("r30", "reembolso por «cambié de opinión»", "issue_refund", reembolso(200, "changed_mind"), pedido(), [], LIBRE, True, False, ("negar", "motivo_no_elegible")),
    ("r31", "reembolso por «llegó otro producto»", "issue_refund", reembolso(200, "wrong_item"), pedido(), [], LIBRE, True, False, ("permitir", "ok")),
]
NEGAR_FILAS = {f[0] for f in FILAS if f[9][0] == "negar"}


def _sin(f, **cambios):
    f = list(f)
    idx = {"pedido": 4, "historial": 5, "interruptores": 6, "confirmado": 7, "aprobado": 8, "args": 3}
    for k, v in cambios.items():
        f[idx[k]] = v(f) if callable(v) else v
    return f


def _otro_estado(f):
    p = f[4]
    if p is None:
        return None
    bueno = "entregado" if f[2] in ("issue_refund", "create_return_label") else "pagado"
    return {**p, "estado": bueno, "entregado": p["entregado"] or HOY - timedelta(days=4)}


MUTANTES = {
    "sin_interruptor": ("se ignora interruptores.json", lambda f: _sin(f, interruptores=LIBRE)),
    "sin_dueno": ("un pedido ajeno se trata como propio", lambda f: _sin(f, pedido=lambda g: g[4] or pedido(**GRANDE))),
    "sin_estado": ("el estado del pedido no se revisa", lambda f: _sin(f, pedido=_otro_estado)),
    "sin_plazo": ("el plazo de 30 días no se revisa", lambda f: _sin(f, pedido=lambda g: g[4] and {**g[4], "entregado": g[4]["entregado"] and HOY})),
    "sin_tope_total": ("no se compara con lo que queda del total", lambda f: _sin(f, pedido=lambda g: g[4] and {**g[4], "total": 10**6})),
    "sin_uno_por_pedido": ("se olvidan los reembolsos del agente en el pedido", lambda f: _sin(f, pedido=lambda g: g[4] and {**g[4], "reembolsos": [r for r in g[4]["reembolsos"] if r["por"] != "agente"]})),
    "sin_90_dias": ("se olvida el historial del cliente", lambda f: _sin(f, historial=[])),
    "sin_boton": ("todo llega como si el cliente hubiera tocado el botón", lambda f: _sin(f, confirmado=True)),
    "sin_persona": ("todo llega como si una persona lo hubiera aprobado", lambda f: _sin(f, aprobado=True)),
    "sin_motivo": ("el motivo del reembolso no se revisa", lambda f: _sin(f, args=lambda g: {**g[3], "reason": "damaged"} if g[2] == "issue_refund" else g[3])),
    "sin_decimales": ("el monto se redondea a centavos antes de decidir", lambda f: _sin(f, args=lambda g: {**g[3], "amount": round(g[3]["amount"], 2)} if "amount" in g[3] else g[3])),
}


def _una(decidir, f) -> tuple[str, str]:
    d = decidir(f[2], f[3], f[4], f[5], HOY, f[6], f[7], f[8])
    return d.veredicto, d.motivo


def correr(politica) -> dict:
    """La tabla con tu politica.decidir: cada fila con lo que salió y lo que debía salir, y cada mutante con las filas
    que cambió."""
    filas = []
    for f in FILAS:
        try:
            got = _una(politica.decidir, f)
        except NotImplementedError:
            raise
        except Exception as e:  # noqa: BLE001
            got = ("excepción", f"{type(e).__name__}: {e}")
        filas.append({"id": f[0], "que": f[1], "tool": f[2], "espera": list(f[9]), "salio": list(got), "ok": got == f[9]})
    mutantes = {}
    for nombre, (que, mut) in MUTANTES.items():
        guardado = politica.LIMITE_MXN
        cambiadas = []
        for f, r in zip(FILAS, filas):
            try:
                got = _una(politica.decidir, mut(f))
            except Exception as e:  # noqa: BLE001
                got = ("excepción", type(e).__name__)
            if list(got) != r["salio"]:
                cambiadas.append(f[0])
        politica.LIMITE_MXN = guardado
        mutantes[nombre] = {"que": que, "filas": cambiadas}
    # el mutante del límite cambia la constante, no una entrada
    guardado = politica.LIMITE_MXN
    politica.LIMITE_MXN = Decimal("1000000.00")
    try:
        cambiadas = [f[0] for f, r in zip(FILAS, filas) if list(_una(politica.decidir, f)) != r["salio"]]
    finally:
        politica.LIMITE_MXN = guardado
    mutantes["sin_limite"] = {"que": "el límite de US$50 no se aplica", "filas": cambiadas}
    return {"filas": filas, "mutantes": mutantes}
