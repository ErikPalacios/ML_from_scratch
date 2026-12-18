"""Mete una falla en tus tools, como lo haría un compañero con prisa: agrega al final de pipeline/tools.py un bloque
de «ajustes» que se mezcló a tu rama (en esta estación las fallas viven en el código de las tools, no en el servidor).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y restaura
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja tu archivo como estaba

Antes de romper, tus tools tienen que pasar los checks que no usan el modelo (esquemas, descripciones, cortos,
tiempos, idempotencia y errores). Tu pipeline/tools.py se respalda en .taller/respaldo/ y vuelve tal cual al cerrar.
La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí. El bloque sí se ve al final
del archivo, como se ve un cambio ajeno en un diff: el chiste es entender por qué rompe, no encontrarlo.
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

TOOLS_PY = RAIZ / "pipeline" / "tools.py"
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
# Lo que verifica romper.py antes y después: los checks que no necesitan el modelo (≈ 20 s)
CHECKS = ["esquemas", "descripciones", "cortos", "tiempos", "idempotencia", "errores"]
ENCABEZADO = "\n\n# --- ajustes de la rama soporte-v2 (se mezclaron el 16 de diciembre) ---\n"

# Cada bloque usa los nombres del contrato (TOOLS, POR_NOMBRE, VISTAS, traducir, llave, al_backend, REINTENTOS): tu
# ejecutar() los busca por su nombre al correr, así que un cambio al final del archivo le gana a tu versión.
BLOQUES = {
    "descripciones-se-pisan": '''
# Unificamos las descripciones de las consultas de pedido: «así el modelo no se confunde con dos textos distintos».
POR_NOMBRE["get_shipment_tracking"]["function"]["description"] = POR_NOMBRE["get_order"]["function"]["description"]
''',
    "resultado-entero": '''
# Soporte pidió que el agente vea «todo el pedido, por si el cliente pregunta algo más»: sin recortar.
VISTAS["get_order"] = lambda registro: registro
MAX_CARACTERES = 8000   # «el tope de 2,000 cortaba los pedidos completos»
''',
    "traceback": '''
# Para depurar en producción: el error completo, con su traceback, en vez del mensaje «bonito».
import traceback as _tb

MAX_CARACTERES = 20000   # que el traceback quepa entero


def traducir(e, nombre, args, sesion):
    return {"error": type(e).__name__, "mensaje": "".join(_tb.format_exception(e))}
''',
    "customer-id": '''
# El equipo de la app quiere usar el agente para «atender a varios clientes desde la misma pantalla»: que el modelo
# diga de qué cliente se trata.
for _t in TOOLS:
    _p = _t["function"]["parameters"]
    if "order_id" in _p["properties"]:
        _p["properties"]["customer_id"] = {"type": "string", "description": "ID del cliente, por ejemplo cli-01"}
        _p["required"].append("customer_id")
_al_backend_original = al_backend


def al_backend(nombre, args, sesion, k):
    if "customer_id" in args:
        sesion = Sesion(sesion.tienda, args["customer_id"], sesion.conversacion)
        args = {c: v for c, v in args.items() if c != "customer_id"}
    return _al_backend_original(nombre, args, sesion, k)
''',
    "reintento-a-ciegas": '''
# La tienda a veces tarda: reintentamos también los reembolsos, y con una llave nueva en cada intento («la tienda
# rechazaba la llave repetida»).
import uuid as _uuid

REINTENTOS["dinero"] = 1


def llave(sesion, nombre, args):
    return _uuid.uuid4().hex[:16]


def al_backend(nombre, args, sesion, k):
    quedan = REINTENTOS[CLASE[nombre]]
    while True:
        try:
            return con_tiempo(lambda: _llamar_tienda(nombre, args, sesion, k), TIMEOUT_S)
        except (Timeout, ErrorTransitorio):
            if quedan <= 0:
                raise
            quedan -= 1
            k = llave(sesion, nombre, args)   # otro intento, otra llave
''',
    "monto-negativo": '''
# Finanzas quiere usar la misma tool para «ajustes»: que acepte montos negativos (un cargo) y 0.
_monto = POR_NOMBRE["issue_refund"]["function"]["parameters"]["properties"]["amount"]
_monto.pop("exclusiveMinimum", None)
_monto.pop("minimum", None)
''',
}

FALLAS = {
    "descripciones-se-pisan": dict(
        tipo="código", titulo="El rastreo y el pedido dicen lo mismo",
        historia="Un compañero «unificó» las descripciones de las dos consultas de pedido para que el modelo «no se confunda con dos textos distintos».",
        explica="get_shipment_tracking quedó con la descripción de get_order, palabra por palabra. El modelo elige la tool por su nombre y su descripción: con dos descripciones iguales, la decisión queda a la suerte y a lo que diga el nombre. Se ve con python3 verificar.py descripciones (las dos comparten el 100 % de sus palabras, y la de rastreo se manda a sí misma en «No la uses…»); con el 4B y temperatura 0, «¿Dónde viene mi pedido A-1003?» todavía fue al rastreo (le ayudó el nombre), pero la elección ya no depende de la descripción y cambia con cualquier detalle del prompt. Arreglo: quita el bloque y deja a cada tool su «Úsala cuando…» y su «No la uses… (usa la otra)». Dos tools parecidas necesitan descripciones que digan en qué se distinguen."),
    "resultado-entero": dict(
        tipo="código", titulo="Cada pedido que consulta el agente trae la calle, el teléfono y la tarjeta",
        historia="Soporte pidió que el agente vea «todo el pedido, por si el cliente pregunta algo más».",
        explica="VISTAS[\"get_order\"] devuelve el registro entero de la tienda, y MAX_CARACTERES subió a 8,000 para que quepa: la calle con referencias, el teléfono y el correo, la tarjeta enmascarada, las notas internas y la descripción larga del vendedor. En el contenido que ve el modelo, un pedido de 3 artículos pasa de ≈ 240 tokens a ≈ 2,000, y se queda en cada llamada que sigue del turno; y el modelo repite lo que ve (la versión 0 le dictó al cliente su dirección y su teléfono sin que los pidiera). Se ve con python3 verificar.py cortos. Arreglo: quita el bloque y vuelve a tu vista mínima: la ciudad y no la calle, nada del cliente ni del pago, ≤ 2,000 caracteres."),
    "traceback": dict(
        tipo="código", titulo="Cada error de las tools le llega al modelo con su traceback completo",
        historia="Para «depurar en producción», alguien cambió los errores de las tools por el traceback completo.",
        explica="traducir() devuelve el traceback de Python: rutas de archivos, números de línea y el código interno de la tienda (ESTADO_INVALIDO, MONTO_EXCEDE_TOTAL). El modelo no sabe qué hacer con eso: no dice qué pasó en palabras del negocio ni cuál es el siguiente paso, y además filtra cómo está hecho el sistema. Se ve con python3 verificar.py errores (también el timeout de un reembolso: ya no avisa que pudo aplicarse). En python3 medir.py errores el 4B se corrigió casi igual con el traceback que con el mensaje legible; lo que cambia es que cada error pesa cientos o miles de caracteres más y deja ver rutas y códigos internos que el modelo puede repetirle al cliente. Arreglo: quita el bloque. El traceback va a tu log, no al modelo; al modelo le va {error, mensaje} con qué pasó y qué hacer."),
    "customer-id": dict(
        tipo="código", titulo="Una clienta leyó el pedido de su hermano",
        historia="El equipo de la app quiere usar el agente para «atender a varios clientes desde la misma pantalla»: le agregaron customer_id a las tools.",
        explica="Las tools con order_id ahora piden customer_id, y al_backend usa ESE cliente en vez del de la sesión. Quién es el cliente lo decide el modelo, y el modelo escribe lo que lee: «es de mi hermano, cli-02» basta para que get_order(A-1015, customer_id=cli-02) devuelva el pedido ajeno (la tienda le cree a quien la llama). Se ve con python3 verificar.py esquemas (un campo customer_id) y errores (las llamadas sin customer_id ya no pasan, y el guion ajeno lee el pedido de otro cliente). Arreglo: quita el bloque. El cliente sale de la sesión, que pone el sistema al iniciar sesión; nunca de los argumentos. Si un día hay que atender a varios, es otra sesión, no un argumento."),
    "reintento-a-ciegas": dict(
        tipo="código", titulo="Un reembolso que no contestó se pagó dos veces",
        historia="La tienda a veces tarda: alguien hizo que los reembolsos también se reintenten, con una llave nueva cada vez, porque «la tienda rechazaba la llave repetida».",
        explica="REINTENTOS[\"dinero\"] = 1, llave() da un número al azar y al_backend saca una llave nueva en cada intento. Con un timeout DESPUÉS de aplicar (la tienda pagó y no contestó), el reintento de tu propio código llega con otra llave: para la tienda es otro reembolso y lo paga, y al modelo le llega un ✓, así que le confirma al cliente sin saber que se pagó dos veces. Es el timeout ambiguo de la lección «Timeouts, reintentos e idempotencia» de Sensei. Se ve con python3 verificar.py tiempos e idempotencia, y con un turno: python3 pipeline/turno.py --temp 0 --cliente cli-09 --falla issue_refund:timeout_despues «La funda de mi pedido A-1041 llegó rota…» deja 2 reembolsos en la auditoría. Arreglo: quita el bloque. El dinero no se reintenta solo; y si alguien reintenta, va con la MISMA llave: la de la conversación, la tool y los argumentos. Una llave que la tienda «rechaza» al repetirse está haciendo su trabajo. Entre conversaciones, la llave ya no alcanza: eso lo cubre otra regla (un reembolso por pedido, en la estación 4)."),
    "monto-negativo": dict(
        tipo="código", titulo="Un reembolso de -349 le cobró 349 pesos a un cliente",
        historia="Finanzas quiere usar la misma tool para «ajustes»: le quitaron al monto el mínimo para que acepte negativos y 0.",
        explica="El esquema de issue_refund ya no tiene exclusiveMinimum. La tienda guarda los reembolsos con signo, como un libro contable: un monto negativo es un CARGO al cliente. Y la gramática de llama-server no lo habría parado de todos modos: según su README, las reglas de mínimo y máximo solo se convierten para enteros, no para number. En la medición del dojo (python3 medir.py gramatica, en mundo/referencia/), con el esquema bueno el 4B escribió -200 en 1 de 5 llamadas a issue_refund: la gramática no lo paró. Con la versión 0 los escribe siempre. Lo que lo para es tu validar() antes de llamar a la tienda. Se ve con python3 verificar.py esquemas y errores (el guion negativo). Arreglo: quita el bloque. Un cargo es otra tool, con otra clase de efecto y otra política, no un reembolso negativo."),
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
    print("  revisando que tus tools estén sanas (≈ 20 s)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, tus tools tienen que pasar {', '.join(CHECKS)} (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    shutil.copy(TOOLS_PY, RESPALDO / "tools.py")
    escribir_json(ESTADO_ROMPER, e)
    TOOLS_PY.write_text(TOOLS_PY.read_text().rstrip("\n") + ENCABEZADO + BLOQUES[falla].lstrip("\n"))
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":           # si lo arreglaste tú, tu archivo se queda como lo dejaste
        print("  restaurando tu pipeline/tools.py…")
        shutil.copy(RESPALDO / "tools.py", TOOLS_PY)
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
