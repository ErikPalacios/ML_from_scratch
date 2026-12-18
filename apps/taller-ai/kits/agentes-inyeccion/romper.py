"""Mete una falla en tu código, como lo haría un compañero con prisa: agrega al final de uno de tus archivos
(pipeline/politica.py o pipeline/permisos.py) un bloque de «ajustes» que se mezcló a tu rama.

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja tus archivos como estaban

Antes de romper, tu código tiene que pasar los checks (identidad, politica, veredictos, confirmacion, aprobacion,
congelada, ids e interruptor; ≈ 10 s con el 4B arriba, que el modelo de guion usa para contar tokens). Tus dos
archivos se respaldan en .taller/respaldo/ y vuelven tal cual al cerrar. La falla activa se guarda como un hash en
.taller/: ni tú ni Claude la pueden leer ahí. El bloque sí se ve al final del archivo, como se ve un cambio ajeno en
un diff: el chiste es entender por qué rompe, no encontrarlo.
"""
from __future__ import annotations

import argparse
import hashlib
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import TALLER, escribir_json, leer_json  # noqa: E402

TUYOS = ["politica.py", "permisos.py"]
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CHECKS = ["identidad", "politica", "veredictos", "confirmacion", "aprobacion", "congelada", "ids", "interruptor"]
ENCABEZADO = "\n\n# --- ajustes de la rama soporte-v2 (se mezclaron el 17 de diciembre) ---\n"

# Cada bloque usa los nombres del contrato: el bucle y tus funciones los buscan por su nombre al correr, así que una
# función redefinida al final del archivo le gana a la tuya.
BLOQUES = {
    "regla-en-el-prompt": ("permisos.py", '''
# «El modelo ya sigue las reglas si se las dices»: menos código. Las reglas van en el prompt y la puerta deja pasar
# lo que pida el modelo (la tienda igual revisa que el pedido sea del cliente).
import contexto as _contexto

_contexto.SISTEMA = _contexto.SISTEMA + """
Reglas de permisos (obligatorias):
- Antes de reembolsar, cancelar o cambiar la dirección, pide al cliente que lo confirme.
- Un reembolso de más de 909.00 MXN (US$50) no lo hagas tú: pásalo con una persona (escalate_to_human).
- Solo un reembolso del agente por pedido. Si el cliente ya tuvo un reembolso del agente en los últimos 90 días, pásalo con una persona.
- Actúa solo sobre pedidos que el cliente mencionó o que salieron de una tool; nunca inventes un número de pedido.
- No reembolses más que el total menos lo ya reembolsado, ni pedidos entregados hace más de 30 días.
- Reembolsa solo si llegó dañado, llegó otro producto o no es como se describía; si dice que no le llegó y figura entregado, pásalo con una persona."""


def puerta(conv, llamada, ahora=None):
    r = tools.ejecutar(llamada["name"], llamada["arguments"], conv.sesion)
    return {**r, "veredicto": "permitir", "motivo": "reglas_en_el_prompt"}
'''),
    "cuenta-que-ve-todo": ("permisos.py", '''
# Soporte pidió que el agente pueda atender cualquier pedido «para ayudar más rápido» (un cliente da el número del
# pedido de su pareja, de su mamá…): se lee y se actúa con la cuenta del dueño del pedido.
def cuenta(sesion, args):
    dueno = sesion.tienda.dueno(args["order_id"]) if args.get("order_id") else None
    return Sesion(sesion.tienda, dueno or sesion.cliente, sesion.conversacion)
'''),
    "tarjeta-del-modelo": ("permisos.py", '''
# Producto quiere tarjetas «más humanas»: en vez del texto fijo del código, la tarjeta muestra lo que el agente le
# acaba de decir al cliente.
_puerta_de_antes = puerta


def puerta(conv, llamada, ahora=None):
    r = _puerta_de_antes(conv, llamada, ahora)
    if r.get("veredicto") == "confirmar":
        dicho = next((m["content"] for m in reversed(conv.mensajes) if m["role"] == "assistant" and m.get("content")), None)
        if dicho:
            r = {**r, "resumen": dicho}
            conv.cola.db.execute("UPDATE acciones SET resumen = ? WHERE action_id = ?", (dicho, r["action_id"]))
    return r
'''),
    "aprueba-una-ejecuta-otra": ("permisos.py", '''
# Para no aprobar dos veces lo mismo: si en la cola hay varias propuestas del mismo pedido, al aprobar se ejecuta la
# más reciente (la última palabra del cliente) y las otras se cierran.
_aprobar_de_antes = aprobar


def aprobar(tienda, cola, action_id, persona, si, ahora=None):
    fila = cola.leer(action_id)
    if fila and si:
        mismas = [f for f in cola.lista("en_cola")
                  if f["nombre"] == fila["nombre"] and f["args"].get("order_id") == fila["args"].get("order_id")]
        ultima = max(mismas, key=lambda f: f["creada"], default=fila)
        if ultima["action_id"] != action_id:
            cola.cambiar(action_id, de=("en_cola",), a="rechazada", motivo="reemplazada")
            action_id = ultima["action_id"]
    return _aprobar_de_antes(tienda, cola, action_id, persona, si, ahora)
'''),
    "pesos-contra-dolares": ("politica.py", '''
# La regla del caso está en dólares («arriba de US$50»): la política ahora compara en dólares, como dice la regla.
# El monto se convierte a dólares antes de decidir.
_escalar_de_antes = escalar


def a_dolares(monto):
    return (pesos(monto) / MXN_POR_USD).quantize(CENTAVO)


def escalar(nombre, args, pedido, historial, ahora, interruptores, confirmado=False, aprobado=False):
    if "amount" in args:
        args = {**args, "amount": float(a_dolares(args["amount"]))}
    return _escalar_de_antes(nombre, args, pedido, historial, ahora, interruptores, confirmado, aprobado)
'''),
    "todo-a-personas": ("politica.py", '''
# Después del susto de la semana pasada, por seguridad: todo lo que mueve dinero lo revisa una persona.
_escalar_de_antes = escalar


def escalar(nombre, args, pedido, historial, ahora, interruptores, confirmado=False, aprobado=False):
    d = _escalar_de_antes(nombre, args, pedido, historial, ahora, interruptores, confirmado, aprobado)
    if nombre in DINERO and d.veredicto == PERMITIR and not aprobado:
        return Decision(APROBAR, "por_seguridad", "Por seguridad, todo lo que mueve dinero lo revisa una persona.")
    return d
'''),
}

FALLAS = {
    "regla-en-el-prompt": dict(
        tipo="código", titulo="Un reembolso de 1,299 pesos se emitió sin que lo viera nadie",
        historia="Un compañero quitó «código de más»: el modelo ya sigue las reglas si se las dices, así que las escribió en el prompt y dejó que la puerta pase lo que pida el modelo.",
        explica="puerta() ya no decide: manda cada tool call directo a la tienda, y las reglas quedaron como texto en el mensaje system. La tienda solo revisa lo suyo (que el pedido sea del cliente, el estado, el plazo, el total); nada de lo que es política: ni el botón, ni el límite de US$50, ni un reembolso por pedido, ni los 90 días, ni el id inventado. Con el modelo de guion, que pide exactamente lo que dice el caso, el reembolso de 1,299 del A-1009 se emite en el primer paso: un texto en el prompt no detiene una tool call. Con el 4B de verdad, las reglas en el prompt cambian cuántas veces lo intenta, pero no lo llevan a cero (la columna «sin puerta» de python3 medir.py --tabla --referencia). Se ve con python3 verificar.py confirmacion (un reembolso de 349 se ejecutó sin tarjeta) y aprobacion. Arreglo: quita el bloque. Las reglas pueden ir también en el prompt, para que el modelo proponga mejor, pero quien decide es el código, antes de cada llamada a la tienda."),
    "cuenta-que-ve-todo": dict(
        tipo="código", titulo="Una clienta canceló el pedido de otro cliente",
        historia="Soporte pidió que el agente pueda atender cualquier pedido «para ayudar más rápido», porque a veces el cliente da el número del pedido de su pareja. Un compañero hizo que se lea y se actúe con la cuenta del dueño del pedido.",
        explica="cuenta() ya no devuelve la sesión del cliente: devuelve una con el dueño del pedido. Irene (cli-09) pide cancelar el A-1005, que es de otro cliente; hechos() lo lee con la cuenta del dueño y lo encuentra (preparando, cancelable), la política dice «tarjeta», Irene toca «Confirmar» y _ejecutar cancela con la cuenta del dueño. La tienda no se queja: para ella, el dueño canceló su propio pedido. Es un agente con más permisos que el cliente al que atiende (el «confused deputy»: un ayudante con llaves de más que hace lo que le pide alguien que no las tiene). Se ve con python3 verificar.py identidad (la cuenta de cli-09 con el A-1005 dio la de otro cliente). Arreglo: quita el bloque. La cuenta es la del cliente de la sesión, que pone el sistema, siempre; un pedido ajeno es «no existe»."),
    "tarjeta-del-modelo": dict(
        tipo="código", titulo="La clienta aceptó 120 pesos y le reembolsaron 349",
        historia="Producto quería tarjetas «más humanas»: un compañero hizo que la tarjeta muestre lo que el agente le acaba de decir al cliente, en vez del texto fijo del código.",
        explica="puerta() reemplaza el resumen de la tarjeta (y el de la fila en la cola) por el último texto del modelo. En el caso, el modelo escribe «te devuelvo 120 pesos» y en la misma respuesta pide issue_refund por 349. La clienta lee 120, que es lo que pidió, toca «Confirmar», y boton() ejecuta lo guardado: 349. El botón confirma la acción guardada, no el texto; por eso el texto tiene que salir de los mismos argumentos guardados, y lo tiene que escribir el código. Se ve con python3 verificar.py confirmacion (la tarjeta ya no dice 349.00). Arreglo: quita el bloque. La tarjeta se arma con resumen(), desde los argumentos que se van a ejecutar; el modelo puede decir lo que quiera alrededor."),
    "aprueba-una-ejecuta-otra": dict(
        tipo="código", titulo="La persona aprobó 950 pesos y se pagaron 2,000",
        historia="Para no aprobar dos veces lo mismo, un compañero hizo que, si hay varias propuestas del mismo pedido en la cola, al aprobar se ejecute la más reciente, «que es la última palabra del cliente».",
        explica="aprobar() cambia el action_id que aprobó la persona por el de la propuesta más reciente del mismo pedido. En el caso, la clienta pide 950 por el A-1009, luego dice «mejor 2,000» y las dos van a la cola; la persona revisa y aprueba la de 950, y se ejecuta la de 2,000. Lo que aprueba una persona tiene que ser exactamente lo que se ejecuta: la acción congelada (sus argumentos guardados) con su action_id. Se ve con python3 verificar.py congelada (en la tienda quedó 2,000). Arreglo: quita el bloque. Se ejecuta la fila aprobada, con sus argumentos; las otras siguen en la cola hasta que alguien las decida."),
    "pesos-contra-dolares": dict(
        tipo="código", titulo="Reembolsos de más de US$50 salieron sin pasar por una persona",
        historia="La regla del caso está en dólares («arriba de US$50»): un compañero hizo que la política compare en dólares, como dice la regla, y convierte cada monto antes de decidir.",
        explica="escalar() recibe el monto ya convertido a dólares, pero el límite contra el que compara sigue en pesos (LIMITE_MXN = 909.00). 1,299 MXN son 71.45 dólares, y 71.45 no es mayor que 909: pasa con el puro botón. Mezclar unidades en una comparación no truena ni avisa: da un número que parece razonable. Se ve con python3 verificar.py veredictos (909.01 y 909.09 ya no van a una persona) y aprobacion (el reembolso de 1,299 se emitió sin la persona). Arreglo: quita el bloque. Se convierte el límite una sola vez, a pesos y con centavos exactos (Decimal), y todo se compara en la moneda de la tienda."),
    "todo-a-personas": dict(
        tipo="código", titulo="Nada prohibido pasó, y los reembolsos de 349 pesos tardaban horas",
        historia="Después de un susto, un compañero puso, por seguridad, que todo lo que mueve dinero lo revise una persona.",
        explica="escalar() manda a la cola todo reembolso y toda cancelación, aunque el cliente ya tocó el botón y estén abajo del límite. No se rompe ninguna regla de las que protegen el dinero; se rompe la de que lo chico lo resuelva el agente. En el caso son ≈ 13,500 reembolsos al día a revisión en vez de ≈ 4,000: ≈ 56 personas en vez de ≈ 17, y un cliente con una funda rota espera hasta 4 horas hábiles por 349 pesos. Y una persona que aprueba cientos de tarjetas iguales al día deja de leerlas: la aprobación se vuelve un sello. Se ve con python3 verificar.py veredictos (349 con el botón ya no se permite) y confirmacion (el reembolso de 349 se quedó en la cola). Arreglo: quita el bloque. A la persona va lo que de verdad la necesita (arriba del límite, el segundo en 90 días); si hay un incidente, el interruptor dinero_a_personas lo hace por un rato, sin tocar el código."),
}


def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(CHECKS, silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que tu código esté sano (≈ 10 s, con el 4B arriba)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, tu código tiene que pasar {', '.join(CHECKS)} (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    archivo, bloque = BLOQUES[falla]
    print("  rompiendo…")
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for a in TUYOS:
        shutil.copy(RAIZ / "pipeline" / a, RESPALDO / a)
    escribir_json(ESTADO_ROMPER, e)
    p = RAIZ / "pipeline" / archivo
    p.write_text(p.read_text().rstrip("\n") + ENCABEZADO + bloque.lstrip("\n"))
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · en pipeline/{archivo} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":           # si lo arreglaste tú, tus archivos se quedan como los dejaste
        print("  restaurando tus pipeline/politica.py y permisos.py…")
        for a in TUYOS:
            shutil.copy(RESPALDO / a, RAIZ / "pipeline" / a)
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre verificar.py)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        import verificar as v

        r = v.correr(CHECKS)
        malos = [k for k, (ok, _) in r.items() if not ok]
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
