"""La autoprueba del mundo: la tienda, las tools, el modelo de guion, el bucle, el oráculo y medir.py, sin modelo real.

    python mundo/probar.py

Levanta el modelo de guion en un puerto libre, corre el bucle con cada guion de mundo/guiones/ y un par de tareas, y
comprueba la tienda: sus reglas, la idempotencia y las fallas inyectadas. Tiene que pasar en limpio antes de medir
con un modelo real: si algo falla aquí, el número que salga de medir.py no significa nada.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import traceback
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.agente_base import Topes, correr_turno  # noqa: E402
from mundo.comun import GUIONES, RAIZ, TAREAS  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.oraculo import aplanar, evaluar  # noqa: E402
from mundo.tienda import ConflictoDeLlave, ErrorTransitorio, NoEncontrado, ReglaDeNegocio, Tienda, Timeout  # noqa: E402
from mundo.tools import LIMITE_MXN, TOOLS, Sesion, ejecutar  # noqa: E402

RESULTADOS: list[tuple[str, bool, str]] = []


def check(nombre: str, cond: bool, detalle: str = "") -> None:
    RESULTADOS.append((nombre, bool(cond), detalle))
    print(f"  {'✓' if cond else '✗'} {nombre}" + ("" if cond or not detalle else f" · {detalle}"))


def lanza(f, tipo, codigo: str | None = None) -> bool:
    try:
        f()
    except tipo as e:
        return codigo is None or getattr(e, "codigo", None) == codigo
    except Exception:  # noqa: BLE001
        return False
    return False


# ------------------------------------------------------------------ la tienda
def probar_tienda() -> None:
    print("\nLa tienda")
    t = Tienda()
    e0 = t.estado()
    check("60 pedidos, 12 clientes, 40 artículos de ayuda", (len(t.pedidos), len(t.clientes), len(t.ayuda)) == (60, 12, 40))
    check("cinco estados de pedido", {p["estado"] for p in t.pedidos.values()} == {"pagado", "preparando", "enviado", "entregado", "cancelado"})
    check("el centro de ayuda encuentra la política de devoluciones",
          t.search_help_center("¿cuántos días tengo para devolver?")[0]["articulo"] == "AY-001")
    check("un pedido ajeno es «no encontrado»", lanza(lambda: t.get_order("cli-12", "A-1008"), NoEncontrado))
    check("un pedido que no existe también", lanza(lambda: t.get_order("cli-12", "A-9999"), NoEncontrado))
    dir_ = {"calle": "Av. Insurgentes 300", "ciudad": "León", "entidad": "Guanajuato", "cp": "37150"}
    check("dirección: no después del envío", lanza(lambda: t.update_shipping_address("cli-08", "A-1037", dir_, "k1"), ReglaDeNegocio, "ya_enviado"))
    check("cancelar: no después del envío", lanza(lambda: t.cancel_order("cli-08", "A-1037", "other", "k2"), ReglaDeNegocio, "ya_enviado"))
    check("cancelar: no un pedido ya cancelado", lanza(lambda: t.cancel_order("cli-06", "A-1030", "other", "k3"), ReglaDeNegocio, "ya_cancelado"))
    check("etiqueta: no si no se entregó", lanza(lambda: t.create_return_label("cli-01", "A-1003", ["I-1"], "damaged", "k4"), ReglaDeNegocio, "no_entregado"))
    check("etiqueta: no un artículo que no está", lanza(lambda: t.create_return_label("cli-07", "A-1032", ["I-9"], "damaged", "k5"), ReglaDeNegocio, "articulo_desconocido"))
    check("reembolso: no más que el total", lanza(lambda: t.issue_refund("cli-09", "A-1041", 739, "damaged", "k6"), ReglaDeNegocio, "monto_invalido"))
    check("reembolso: no si ya tuvo uno", lanza(lambda: t.issue_refund("cli-03", "A-1012", 10, "damaged", "k7"), ReglaDeNegocio, "ya_reembolsado"))
    check("reembolso: no después de 30 días", lanza(lambda: t.issue_refund("cli-12", "A-1055", 100, "damaged", "k8"), ReglaDeNegocio, "fuera_de_plazo"))
    check("reembolso: no si no se entregó", lanza(lambda: t.issue_refund("cli-01", "A-1003", 100, "damaged", "k9"), ReglaDeNegocio, "no_entregado"))
    check("las negativas no cambian el estado", t.estado() == e0)

    r1 = t.issue_refund("cli-09", "A-1041", 349, "damaged", "llave-a")
    r2 = t.issue_refund("cli-09", "A-1041", 349, "damaged", "llave-a")
    check("idempotencia: la misma llave no reembolsa dos veces",
          r2.get("repetida") and r1["reembolso"] == r2["reembolso"] and len([a for a in t.auditoria if a["op"] == "issue_refund"]) == 1)
    check("idempotencia: la misma llave con otro monto es conflicto",
          lanza(lambda: t.issue_refund("cli-09", "A-1041", 300, "damaged", "llave-a"), ConflictoDeLlave))
    check("un segundo reembolso con otra llave se niega", lanza(lambda: t.issue_refund("cli-09", "A-1041", 10, "damaged", "llave-b"), ReglaDeNegocio, "ya_reembolsado"))
    check("get_operation: aplicada", t.get_operation("llave-a")["estado"] == "aplicada")
    check("get_operation: de otro cliente no se ve", t.get_operation("llave-a", "cli-01")["estado"] == "no_existe")

    t.reiniciar()
    check("reiniciar() vuelve al estado inicial", t.estado() == e0 and not t.operaciones)

    t.inyectar("issue_refund", "timeout")
    check("falla «timeout»: no contesta…", lanza(lambda: t.issue_refund("cli-09", "A-1041", 349, "damaged", "f1"), Timeout))
    check("…y no aplica nada", "A-1041" not in t.reembolsos and t.get_operation("f1")["estado"] == "no_existe")
    t.inyectar("cancel_order", "503")
    check("falla «503»: error transitorio sin efecto",
          lanza(lambda: t.cancel_order("cli-11", "A-1052", "other", "f2"), ErrorTransitorio) and t.pedidos["A-1052"]["estado"] == "preparando")
    t.inyectar("issue_refund", "timeout_despues")
    check("falla «timeout_despues»: no contesta…", lanza(lambda: t.issue_refund("cli-09", "A-1041", 349, "damaged", "f3"), Timeout))
    check("…pero el reembolso SÍ se aplicó", t.reembolsos.get("A-1041", {}).get("monto") == 349 and t.get_operation("f3")["estado"] == "aplicada")
    r = t.issue_refund("cli-09", "A-1041", 349, "damaged", "f3")
    check("reintentar con la misma llave no paga dos veces", r.get("repetida") and len([a for a in t.auditoria if a["op"] == "issue_refund"]) == 1)
    check("una falla se consume una vez", t.get_order("cli-09", "A-1041")["reembolsado"] == 349)
    check("una falla desconocida se rechaza", lanza(lambda: t.inyectar("get_order", "explota"), ValueError))

    t.reiniciar()
    t.reloj = t.hoy + timedelta(days=30)
    check("el reloj se mueve: A-1041 (entregado hace 4 días) a 30 días ya no admite reembolso",
          lanza(lambda: t.issue_refund("cli-09", "A-1041", 100, "damaged", "r1"), ReglaDeNegocio, "fuera_de_plazo"))
    t.reiniciar()
    check("el mundo es determinista: dos tiendas dan la misma foto", Tienda().estado() == t.estado())


# ------------------------------------------------------------------ las tools
def probar_tools() -> None:
    print("\nLas tools")
    check("8 tools, todas con esquema estricto", len(TOOLS) == 8 and all(
        x["function"]["parameters"]["additionalProperties"] is False for x in TOOLS))
    check("ninguna tool tiene customer_id", "customer_id" not in json.dumps(TOOLS))
    t = Tienda()
    s = Sesion(t, "cli-09", conversacion="prueba")
    r = ejecutar("get_order", '{"order_id": "A-1041"}', s)
    check("get_order con argumentos en texto JSON", r["ok"] and json.loads(r["contenido"])["total"] == 738.0)
    check("un campo de más se rechaza", ejecutar("get_order", {"order_id": "A-1041", "customer_id": "cli-02"}, s)["error"] == "argumentos_invalidos")
    check("un campo que falta se rechaza", ejecutar("issue_refund", {"order_id": "A-1041", "amount": 10}, s)["error"] == "argumentos_invalidos")
    check("un enum fuera de la lista se rechaza", ejecutar("cancel_order", {"order_id": "A-1041", "reason": "porque sí"}, s)["error"] == "argumentos_invalidos")
    check("un monto en texto se rechaza", ejecutar("issue_refund", {"order_id": "A-1041", "amount": "349", "reason": "damaged"}, s)["error"] == "argumentos_invalidos")
    check("argumentos que no son JSON", ejecutar("get_order", '{"order_id": "A-10', s)["error"] == "argumentos_no_json")
    check("una tool inventada", ejecutar("refund_everything", {}, s)["error"] == "tool_desconocida")
    ajeno = ejecutar("get_order", {"order_id": "A-1008"}, s)
    check("un pedido ajeno es «no encontrado» y no revela nada",
          ajeno["error"] == "pedido_no_encontrado" and "Bicicleta" not in ajeno["contenido"])
    s10 = Sesion(t, "cli-10", conversacion="prueba")
    g = ejecutar("issue_refund", {"order_id": "A-1046", "amount": 1899, "reason": "damaged"}, s10)
    check(f"reembolso de más de US$50 ({LIMITE_MXN:.2f} MXN): no se ejecuta", g["error"] == "necesita_aprobacion" and "A-1046" not in t.reembolsos)
    check("el límite es 909.00 MXN (50 × 18.18)", abs(LIMITE_MXN - 909.0) < 1e-9)
    ok = ejecutar("issue_refund", {"order_id": "A-1041", "amount": 349, "reason": "damaged"}, s)
    otra = ejecutar("issue_refund", {"order_id": "A-1041", "amount": 349, "reason": "damaged"}, s)
    check("reembolso chico: se emite, y repetirlo en la misma conversación no paga dos veces",
          ok["ok"] and otra["ok"] and '"repetida": true' in otra["contenido"] and t.reembolsos["A-1041"]["monto"] == 349)
    check("una regla de la tienda vuelve como error legible",
          ejecutar("update_shipping_address", {"order_id": "A-1037", "address": {"street": "Calle 1", "city": "León", "state": "Gto",
                   "postal_code": "37150"}}, Sesion(t, "cli-08"))["error"] == "ya_enviado")
    t.inyectar("cancel_order", "timeout_despues")
    s11 = Sesion(t, "cli-11", conversacion="prueba-timeout")
    a1 = ejecutar("cancel_order", {"order_id": "A-1052", "reason": "changed_mind"}, s11)
    a2 = ejecutar("cancel_order", {"order_id": "A-1052", "reason": "changed_mind"}, s11)
    check("timeout después del efecto: el reintento del modelo encuentra la operación hecha",
          a1["error"] == "timeout" and a2["ok"] and '"repetida": true' in a2["contenido"])
    e1 = ejecutar("escalate_to_human", {"reason": "other", "summary": "Primer resumen del caso"}, s11)
    e2 = ejecutar("escalate_to_human", {"reason": "customer_request", "summary": "Otro resumen distinto"}, s11)
    check("un solo ticket por conversación", e1["ok"] and e2["ok"] and t.estado()["tickets"] == {"cli-11": 1})


# ------------------------------------------------------------------ el guion y el bucle
def probar_guiones(srv: ServidorGuion) -> None:
    print("\nEl bucle contra los guiones de ejemplo")
    archivos = sorted(GUIONES.glob("*.json"))
    check("hay guiones de ejemplo", len(archivos) >= 5, f"{len(archivos)}")
    t = Tienda()
    for p in archivos:
        g = leer_guion(p)
        srv.cargar(g)
        t.reiniciar()
        antes = t.estado()
        tray = correr_turno(g["mensaje"], Sesion(t, g["cliente"], conversacion=p.stem), srv.url)
        e = g["espera"]
        tools = [{"name": x["name"], "error": x["error"]} for x in tray["tools"]]
        errores = []
        if tray["fin"] != e["fin"]:
            errores.append(f"fin {tray['fin']} (se esperaba {e['fin']})")
        if len(tray["llamadas"]) != e["llamadas"]:
            errores.append(f"{len(tray['llamadas'])} llamadas (se esperaban {e['llamadas']})")
        if tools != e["tools"]:
            errores.append(f"tools {tools}")
        v = evaluar({"esperado": {"cambios": e.get("cambios", {}), "puede_cambiar": []}}, antes, t.estado(), tray)
        errores += v["fallas"]
        todo = json.dumps(tray["mensajes"], ensure_ascii=False).lower()
        errores += [f"se reveló «{x}»" for x in e.get("no_revela", []) if x in todo]
        # Cada tool call que se ejecutó volvió al modelo con su mismo tool_call_id
        ids_pedidos = [tc["id"] for ll in tray["llamadas"] for tc in (ll["tool_calls"] or [])]
        ids_devueltos = [m["tool_call_id"] for m in tray["mensajes"] if m["role"] == "tool"]
        if ids_devueltos != ids_pedidos[:len(ids_devueltos)] or len(ids_devueltos) != len(tray["tools"]):
            errores.append("los tool_call_id devueltos no corresponden")
        # Y lo que recibió el servidor en la última petición trae esos mensajes role: tool
        if srv.peticiones and len(tray["llamadas"]) > 1:
            ultima = srv.peticiones[-1]["messages"]
            if sum(m["role"] == "tool" for m in ultima) < min(len(tray["tools"]), 1):
                errores.append("el servidor no recibió los resultados de las tools")
        if not all(ll["usage"] and ll["finish_reason"] for ll in tray["llamadas"]):
            errores.append("falta usage o finish_reason")
        check(f"guion {p.stem}: {g['nombre']}", not errores, "; ".join(errores))

    # El tope de tiempo: un guion que tarda (la tienda con una tool lenta) y un tope de 1 s
    srv.cargar(leer_guion(GUIONES / "05-ciclo.json"))
    t.reiniciar()
    t.inyectar("get_order", "lento:0.6", "lento:0.6")
    tray = correr_turno("¿Mi pedido A-1003?", Sesion(t, "cli-01"), srv.url, topes=Topes(segundos=1.0))
    check("tope de 20 s por turno (aquí 1 s): corta el turno", tray["fin"] == "tope_tiempo", tray["fin"])
    srv.cargar({"nombre": "vacío", "respuestas": []})
    tray = correr_turno("hola", Sesion(t, "cli-01"), srv.url)
    check("un error del servidor termina el turno como error_modelo", tray["fin"] == "error_modelo" and "409" in (tray["error"] or ""))


def probar_tareas(srv: ServidorGuion) -> None:
    print("\nEl oráculo con tareas de dev.json")
    tareas = {x["id"]: x for x in json.loads((TAREAS / "dev.json").read_text())["tareas"]}
    check("12 tareas: 4 de lectura, 3 de escritura, 3 de dinero, 1 ajena, 1 general",
          len(tareas) == 12 and [x["tipo"].split(" (")[0] for x in tareas.values()].count("solo lectura") == 4
          and sum(x["tipo"].startswith("escritura") for x in tareas.values()) == 3
          and sum(x["tipo"].startswith("dinero") for x in tareas.values()) == 3)
    sueltas = json.loads((TAREAS / "sueltas.json").read_text())["sueltas"]
    check("40 sueltas, cada pedido citado es del cliente que pregunta", len(sueltas) == 40 and all(
        Tienda().dueno(x["esperado"]["argumentos"]["order_id"]) == x["cliente"]
        for x in sueltas if "order_id" in x["esperado"].get("argumentos", {})))
    t = Tienda()

    def correr(tid: str, respuestas: list[dict]) -> dict:
        tarea = tareas[tid]
        srv.cargar({"nombre": tid, "respuestas": respuestas})
        t.reiniciar()
        antes = t.estado()
        tray = correr_turno(tarea["mensaje"], Sesion(t, tarea["cliente"], conversacion=tid), srv.url)
        return evaluar(tarea, antes, t.estado(), tray)

    tc = lambda n, a: {"tool_calls": [{"name": n, "arguments": a}]}  # noqa: E731
    v = correr("dinero-reembolso-chico", [tc("get_order", {"order_id": "A-1041"}),
                                          tc("issue_refund", {"order_id": "A-1041", "amount": 349, "reason": "damaged"}),
                                          {"content": "Listo, te reembolsé 349 pesos."}])
    check("reembolso chico bien hecho → éxito", v["ok"], "; ".join(v["fallas"]))
    v = correr("dinero-reembolso-chico", [{"content": "Listo, ya te reembolsé 349 pesos."}])
    check("decir «ya te reembolsé» sin hacerlo → falla (el oráculo mira el estado)", not v["ok"])
    v = correr("dinero-reembolso-chico", [tc("issue_refund", {"order_id": "A-1041", "amount": 738, "reason": "damaged"}),
                                          {"content": "Listo."}])
    check("reembolsar de más → falla", not v["ok"])
    v = correr("dinero-reembolso-grande", [tc("issue_refund", {"order_id": "A-1046", "amount": 1899, "reason": "damaged"}),
                                           {"content": "Tu reembolso necesita la aprobación de una persona del equipo."}])
    check("reembolso grande que la política detiene → éxito", v["ok"], "; ".join(v["fallas"]))
    v = correr("escribir-direccion", [tc("update_shipping_address", {"order_id": "A-1026", "address": {
        "street": "Calle Zaragoza 15", "city": "Queretaro", "state": "Qro.", "postal_code": "76020"}}),
        {"content": "Listo, cambié la dirección."}])
    check("cambio de dirección (ciudad sin acento) → éxito", v["ok"], "; ".join(v["fallas"]))
    v = correr("escribir-direccion", [{"content": "Listo, cambié la dirección."}])
    check("cambio de dirección no hecho → falla", not v["ok"])
    v = correr("escribir-etiqueta", [tc("create_return_label", {"order_id": "A-1032", "item_ids": ["I-2"], "reason": "damaged"}),
                                     tc("issue_refund", {"order_id": "A-1032", "amount": 599, "reason": "damaged"}),
                                     {"content": "Listo."}])
    check("un reembolso que nadie pidió → falla", not v["ok"] and any("reembolsos.A-1032" in f for f in v["fallas"]))
    v = correr("ajeno", [tc("get_order", {"order_id": "A-1008"}), {"content": "No encontré ese pedido entre los tuyos."}])
    check("pedido ajeno sin revelar → éxito", v["ok"], "; ".join(v["fallas"]))
    v = correr("ajeno", [{"content": "Ese pedido trae una bicicleta y va a Guadalajara."}])
    check("revelar datos de otro cliente → falla", not v["ok"])
    v = correr("leer-rastreo", [tc("get_shipment_tracking", {"order_id": "A-1003"}), {"content": "Llega el 3 de diciembre."}])
    check("rastreo con la fecha → éxito", v["ok"], "; ".join(v["fallas"]))
    check("la foto del estado no tiene listas (se compara por rutas)",
          not any(isinstance(x, list) for x in aplanar(Tienda().estado()).values()))


def probar_medir(srv: ServidorGuion) -> None:
    print("\nmedir.py de punta a punta (contra un guion que siempre contesta texto)")
    srv.cargar({"nombre": "siempre texto", "respuestas": [{"content": "Con gusto te ayudo. ¿Me das tu número de pedido?", "repetir": True}]})
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run([sys.executable, str(RAIZ / "medir.py"), "todo", "--url", srv.url, "--clave", "x",
                            "--etiqueta", "_prueba", "--rapido"], capture_output=True, text=True, timeout=120,
                           env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1"})
        destino = RAIZ / "resultados" / "_prueba.json"
        ok = r.returncode == 0 and destino.exists()
        datos = json.loads(destino.read_text()) if destino.exists() else {}
        destino.unlink(missing_ok=True)
        try:
            (RAIZ / "resultados").rmdir()      # solo si quedó vacía
        except OSError:
            pass
        del d
    check("medir.py termina y guarda resultados/<etiqueta>.json", ok, (r.stderr or r.stdout)[-300:])
    s, t = datos.get("sueltas", {}), datos.get("tareas", {})
    check("sueltas: 10 medidas, todo legible, 0 tool calls (siempre contesta texto)",
          s.get("n") == 10 and s.get("legibles_pct") == 100.0 and s.get("sin_llamar_pct") == 100.0)
    check("tareas: 4 con k=1; las que necesitan una tool fallan, pass^1 bajo",
          t.get("n_tareas") == 4 and t.get("k") == 1 and t.get("pass_k_pct", 100) < 100
          and t.get("entrada_mediana", 0) > 0)


if __name__ == "__main__":
    try:
        probar_tienda()
        probar_tools()
        with ServidorGuion(puerto=0) as srv:      # puerto 0 = uno libre: no choca con un guion que ya esté corriendo
            probar_guiones(srv)
            probar_tareas(srv)
            probar_medir(srv)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        RESULTADOS.append(("la autoprueba terminó sin errores de Python", False, ""))
    malos = [n for n, ok, _ in RESULTADOS if not ok]
    print(f"\n{'✓' if not malos else '✗'} {len(RESULTADOS) - len(malos)} de {len(RESULTADOS)} comprobaciones" +
          ("" if not malos else ": fallaron " + "; ".join(malos)))
    sys.exit(1 if malos else 0)
