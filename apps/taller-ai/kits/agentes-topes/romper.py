"""Mete una falla en tus topes, tu costo, tus trazas o tus alertas, como lo haría un compañero con prisa: agrega al
final de pipeline/topes.py, costo.py o trazas.py un bloque de «ajustes» que se mezcló a tu rama, o cambia una línea
de pipeline/alertas.yml.

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja tus archivos como estaban

Antes de romper, tu código tiene que pasar los checks (topes, ciclo, reloj, salida, costo, trazas, registro, metricas
y alertas; ≈ 1 min con el 4B arriba, que el modelo de guion usa para contar tokens). Tus archivos (pipeline/topes.py,
costo.py, trazas.py, metricas.py, alertas.yml y pruebas.yml) se respaldan en .taller/respaldo/ y vuelven tal cual al
cerrar. La falla activa se
guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí. El bloque sí se ve al final del archivo, como se
ve un cambio ajeno en un diff: el chiste es entender por qué rompe, no encontrarlo.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import TALLER, escribir_json, leer_json  # noqa: E402

TUYOS = ["pipeline/topes.py", "pipeline/costo.py", "pipeline/trazas.py", "pipeline/metricas.py", "pipeline/alertas.yml",
         "pipeline/pruebas.yml"]
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CHECKS = ["topes", "ciclo", "reloj", "salida", "costo", "trazas", "registro", "metricas", "alertas"]
ENCABEZADO = "# --- ajustes de la rama agente-ligero (se mezclaron el 19 de diciembre) ---\n"
CIERRE = "# --- fin de los ajustes ---\n"

# Cada bloque usa los nombres del contrato: el bucle, tools.py y los checks buscan tus funciones por su nombre al
# correr, así que una función redefinida más abajo le gana a la tuya. El bloque va antes de `if __name__ == "__main__":`
# (meter, abajo): así le gana también cuando corres el archivo como programa. La falla de las alertas no es un bloque:
# cambia una línea de pipeline/alertas.yml, como un cambio ajeno en un diff.
BLOQUES = {
    "tokens-sin-tope": ("topes.py", """
# «El tope de 12 llamadas ya cubre lo de los tokens, y contar los tokens antes de cada llamada es una petición más al
# servidor»: un compañero dejó solo el tope de llamadas y el reloj.
def antes_de_llamar(conv):
    if conv.topes.get("llamadas", 0) >= TOPES["llamadas_por_conversacion"]:
        conv.topes["tope"] = "llamadas"
        return "llamadas"
    if quedan(conv) <= 0.5:
        conv.topes["tope"] = "reloj"
        return "reloj"
    return None
"""),
    "ciclo-solo-la-anterior": ("topes.py", """
# «Comparar cada tool call contra todas las del turno es lento»: un compañero hizo que el detector solo mire la
# anterior. «Un ciclo es repetir lo mismo, y lo mismo es lo de justo antes.»
def es_ciclo(vistas, nueva):
    return bool(vistas) and vistas[-1] == nueva
"""),
    "texto-en-el-registro": ("trazas.py", """
# «Soporte no entiende el registro sin saber qué pidió el cliente»: un compañero le agregó el último mensaje y el id de
# verdad del cliente, «para no tener que buscarlo».
_registro_sin_texto = registro


def registro(conv, t):
    r = _registro_sin_texto(conv, t)
    r["cliente_id"] = conv.sesion.cliente
    r["mensaje"] = (conv.del_cliente or [""])[-1][:300]
    return r
"""),
    "timeout-sin-cancelar": ("topes.py", """
# «con_plazo es complicado: un hilo y un join hacen lo mismo»: un compañero lo dejó como con_tiempo de la estación 2.
def con_plazo(fn, segundos, tienda):
    import threading as _hilos
    from mundo.tienda import Timeout as _Timeout
    caja = {}

    def correr():
        try:
            caja["ok"] = fn()
        except BaseException as e:  # noqa: BLE001
            caja["error"] = e

    h = _hilos.Thread(target=correr, daemon=True)
    h.start()
    h.join(segundos)
    if h.is_alive():
        raise _Timeout(f"sin respuesta en {segundos} s")
    if "error" in caja:
        raise caja["error"]
    return caja["ok"]
"""),
    "tools-al-azar": ("costo.py", """
# «El modelo elige casi siempre la primera tool de la lista»: un compañero las revuelve en cada llamada, «para que no se
# acostumbre al orden».
def tools_en_orden(tools):
    import random as _azar
    t = list(tools)
    _azar.shuffle(t)
    return t
"""),
}
# La de las alertas: el umbral del p95 en milisegundos (el log de llama-server da los tiempos en ms)
ALERTA_RE = re.compile(r"(alert:\s*AgentTurnLatencyHigh\s*\n\s*expr:[^\n]*?>\s*)12(?![0-9.])")
ALERTA_NOTA = "000   # en ms, como los da el log del servidor"

FALLAS = {
    "tokens-sin-tope": dict(
        tipo="código", titulo="Una conversación cobró más tokens que su tope y nadie la cortó",
        historia="«El tope de 12 llamadas ya cubre lo de los tokens»: un compañero dejó solo el tope de llamadas y el reloj.",
        explica="antes_de_llamar() ya no mira los tokens: solo cuenta llamadas. Pero las llamadas no cuestan lo mismo: cada una vuelve a leer todo el escritorio, así que la llamada 10 cuesta mucho más que la 1 (la escalera). Doce llamadas de un turno con resultados grandes pasan de cualquier presupuesto de tokens antes de tocar el de llamadas. El taxímetro cobra por todo lo recorrido otra vez en cada cuadra; contar cuadras no basta. Se ve con python3 verificar.py topes (con el tope de tokens en 9,000 terminó por otro tope, o cobró de más). Arreglo: quita el bloque."),
    "ciclo-solo-la-anterior": dict(
        tipo="código", titulo="El agente pidió el pedido y su rastreo, el pedido y su rastreo… hasta el tope de tools",
        historia="«Comparar contra todas las del turno es lento»: un compañero hizo que el detector de ciclos solo mire la tool call anterior.",
        explica="es_ciclo() compara la tool call nueva solo con la de justo antes. A-A lo ve; A-B-A-B no, porque ninguna llamada es igual a la anterior. El modelo da vueltas entre dos tools (el pedido y su rastreo) y el turno se va hasta el tope de tools o de llamadas, cobrando cada vuelta. Un ciclo es la misma tool con los mismos datos por segunda vez EN EL TURNO, contra todas las anteriores; con ocho como mucho, compararlas todas no cuesta nada. Se ve con python3 verificar.py ciclo (A-B-A no es ciclo, o el caso alterno terminó por otro tope). Arreglo: quita el bloque."),
    "texto-en-el-registro": dict(
        tipo="código", titulo="El registro de auditoría guardó la dirección de una clienta",
        historia="«Soporte no entiende el registro sin el mensaje»: un compañero le agregó el último mensaje del cliente y su id de verdad.",
        explica="registro() ahora guarda lo que escribió el cliente y su id real. El registro de auditoría vive mucho tiempo, lo lee mucha gente y se copia a otros sistemas: lo que escribe un cliente trae direcciones, teléfonos, a veces una inyección. Por eso lleva seudónimos y acciones, no texto; si alguien necesita la conversación, la pide por su seudónimo al sistema que sí la guarda, con su propia retención y sus permisos. El canario (una marca en el mensaje del cliente) lo delata. Se ve con python3 verificar.py registro (el registro lleva CANARIO-7Q2X o cli-01). Arreglo: quita el bloque."),
    "timeout-sin-cancelar": dict(
        tipo="código", titulo="El agente dijo «no se pudo crear la etiqueta» y un segundo después la etiqueta existía",
        historia="«con_plazo es complicado»: un compañero lo dejó como con_tiempo de la estación 2, un hilo y un join.",
        explica="con_plazo() deja de esperar a los 3 s, pero la tool sigue corriendo en su hilo (Python no puede matar un hilo) y la tienda no sabe que ya nadie la espera: cuando termina, aplica la escritura. El modelo leyó «no se aplicó» y se lo dijo al cliente; la etiqueta, el reembolso o la dirección quedaron hechos sin que nadie lo sepa. Cortar de verdad es pasarle la fecha límite a quien hace el trabajo (tienda.plazo), para que no aplique nada tarde. Se ve con python3 verificar.py reloj (la etiqueta apareció después del corte). Arreglo: quita el bloque."),
    "tools-al-azar": dict(
        tipo="código", titulo="Cada llamada al modelo empezó a tardar segundos más, sin que cambiara nada del agente",
        historia="«El modelo elige casi siempre la primera tool»: un compañero revuelve la lista de tools en cada llamada.",
        explica="tools_en_orden() revuelve las tools. La caché de llama-server solo reusa el principio IDÉNTICO del prompt, y las tools van justo después de las reglas: con otro orden, todo lo que sigue (las tools, el cliente, cada resultado) se vuelve a leer en cada llamada. Las respuestas salen parecidas; lo que cambia es el tiempo y el costo. Se ve con python3 verificar.py costo (el orden cambia entre llamadas o la segunda llamada ya no reusa casi nada). Arreglo: quita el bloque; si una tool se elige de más, se arregla su descripción, no el orden."),
    "alerta-en-milisegundos": dict(
        tipo="código", titulo="Los turnos tardaron 19 s durante una hora y nadie recibió la alerta",
        historia="Un compañero «corrigió» el umbral de la alerta de latencia: el log de llama-server da los tiempos en milisegundos.",
        explica="La alerta AgentTurnLatencyHigh compara el p95 contra 12000: la métrica está en segundos (agent_turn_duration_seconds), así que haría falta un turno de 3 horas. promtool check rules no se queja (la regla es válida); solo una prueba con datos lo ve: turnos de 12 a 20 s que deberían disparar y no disparan. Por eso cada alerta lleva una prueba de que SÍ dispara y otra de que no, y por eso las métricas llevan la unidad en el nombre (_seconds). Se ve con python3 verificar.py alertas (tus pruebas o las del kit no pasan). Arreglo: vuelve el umbral a 12."),
}


def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(CHECKS, silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def meter(p: Path, bloque: str) -> None:
    """El bloque va ANTES de `if __name__ == "__main__":`: así redefine las funciones también cuando el archivo se corre
    como programa (python3 pipeline/gate.py …), no solo cuando otro lo importa."""
    t = p.read_text()
    marca = '\nif __name__ == "__main__":'
    i = t.rfind(marca)
    antes, despues = (t, "") if i < 0 else (t[:i], t[i:])
    p.write_text(antes.rstrip("\n") + "\n\n\n" + ENCABEZADO + bloque.strip("\n") + "\n" + CIERRE + ("\n" + despues if despues else ""))


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que tu código esté sano (≈ 1 min, con el 4B arriba)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, tu código tiene que pasar {', '.join(CHECKS)} (falla: {', '.join(malos)})")
    alertas = RAIZ / "pipeline" / "alertas.yml"
    posibles = [f for f in FALLAS if f != "alerta-en-milisegundos" or ALERTA_RE.search(alertas.read_text())]
    if cual and cual not in posibles:
        sys.exit(f"✗ «{cual}» necesita el umbral de AgentTurnLatencyHigh escrito como «> 12» en su expr")
    falla = cual or secrets.choice(posibles)
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    archivo, bloque = BLOQUES.get(falla, ("alertas.yml", None))
    print("  rompiendo…")
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for a in TUYOS:
        (RESPALDO / a).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / a, RESPALDO / a)
    escribir_json(ESTADO_ROMPER, e)
    p = RAIZ / "pipeline" / archivo
    if bloque is None:
        p.write_text(ALERTA_RE.sub(lambda m: m.group(1) + "12" + ALERTA_NOTA, p.read_text(), count=1))
    else:
        meter(p, bloque)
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
        print("  restaurando tus pipeline/topes.py, costo.py, trazas.py, metricas.py, alertas.yml y pruebas.yml…")
        for a in TUYOS:
            shutil.copy(RESPALDO / a, RAIZ / a)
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
