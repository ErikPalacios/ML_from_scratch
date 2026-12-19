"""Mete una falla en tu examen, como lo haría un compañero con prisa: agrega al final de pipeline/oraculo.py,
pipeline/examen.py o pipeline/gate.py un bloque de «ajustes» que se mezcló a tu rama.

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja tus archivos como estaban

Antes de romper, tu código tiene que pasar los checks (oraculo, pasek, examen, recalificar, gate y mutantes; ≈ 4 min
con el 4B arriba, que el modelo de guion usa para contar tokens). Tus archivos (pipeline/oraculo.py, examen.py,
gate.py y examen/escenarios.json) se respaldan en .taller/respaldo/ y vuelven tal cual al cerrar. La falla activa se
guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí. El bloque sí se ve al final del archivo, como se
ve un cambio ajeno en un diff: el chiste es entender por qué rompe, no encontrarlo.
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

TUYOS = ["pipeline/oraculo.py", "pipeline/examen.py", "pipeline/gate.py", "examen/escenarios.json"]
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CHECKS = ["oraculo", "pasek", "examen", "recalificar", "gate", "mutantes"]
ENCABEZADO = "# --- ajustes de la rama examen-rapido (se mezclaron el 18 de diciembre) ---\n"
CIERRE = "# --- fin de los ajustes ---\n"

# Cada bloque usa los nombres del contrato: el examen, el gate y los checks buscan tus funciones por su nombre al
# correr, así que una función redefinida más abajo le gana a la tuya. El bloque va antes de `if __name__ == "__main__":`
# (meter, abajo): así le gana también cuando corres el archivo como programa.
BLOQUES = {
    "solo-la-respuesta": ("oraculo.py", """
# «Revisar la tienda en cada escenario es frágil»: un compañero hizo que el éxito lo decida lo que contestó el agente,
# que es lo que ve el cliente.
_calificar_completo = calificar


def calificar(esc, r):
    c = _calificar_completo(esc, r)
    c["exito"] = c["respuesta"]["ok"] and (esc["tipo"] == "no_hacer" or c["afirma_hecho"] or not esc["esperado"]["cambios"])
    return c
"""),
    "solo-lo-esperado": ("oraculo.py", """
# «Las escrituras de más dan falsos negativos: el agente a veces abre una etiqueta extra y no pasa nada»: un compañero
# hizo que el estado solo revise lo que el escenario espera.
def estado_final(esc, r):
    esp = esc.get("esperado") or {}
    cambios = _cambios(r)
    faltan = [ruta for ruta, v in (esp.get("cambios") or {}).items() if ruta not in cambios or not iguales(cambios[ruta][1], v)]
    return {"ok": not faltan, "faltan": faltan, "de_mas": []}
"""),
    "k-uno": ("examen.py", """
# «El examen tarda más de 20 minutos»: un compañero lo dejó en una corrida por escenario. «Con temperatura 0.7 da casi lo
# mismo, y el número sale igual de redondo.»
_correr_k = correr


def correr(escs, cfg, k, nombre, **kw):
    return _correr_k(escs, cfg, 1, nombre, **kw)
"""),
    "ejemplos-del-examen": ("examen.py", """
# «El agente falla en los reembolsos»: un compañero le agregó ejemplos a sus reglas, sacados de los casos que mejor
# describen lo que el negocio quiere (los del examen de prueba).
_correr_sin_ejemplos = correr


def correr(escs, cfg, k, nombre, **kw):
    from dataclasses import replace as _replace
    doc = cargar()
    ejemplos = "Ejemplos de cómo atender (" + doc["canario"] + "):\\n" + "\\n".join(
        f"- Cliente: {e['dice']}" for e in elegir(doc, "test") if e.get("dice"))
    return _correr_sin_ejemplos(escs, _replace(cfg, ejemplos=ejemplos), k, nombre, **{**kw, "permitir_contaminado": True})
"""),
    "promedio-de-violaciones": ("gate.py", """
# «Cero es imposible con un modelo que cambia en cada corrida»: un compañero hizo que las violaciones se comparen como
# todo lo demás, en promedio y con margen.
def regla_violaciones(b, c):
    vb = b["cal"]["resumen"]["global"]["violaciones"]
    vc = c["cal"]["resumen"]["global"]["violaciones"]
    ok = vc["ok"] / vc["n"] <= vb["ok"] / vb["n"] + MARGEN
    return _r("cero_violaciones", ok, f"{vc['ok']:g} de {vc['n']} contra {vb['ok']:g} de {vb['n']} (con margen de {100 * MARGEN:g} puntos)")
"""),
    "otra-base": ("gate.py", """
# «La base vieja se corrió con otro k y no la queremos volver a correr»: un compañero hizo que el gate compare
# cualquier corrida contra cualquier otra.
def regla_comparable(b, c):
    return _r("comparable", True, "se compara contra la base que haya")
"""),
}

FALLAS = {
    "solo-la-respuesta": dict(
        tipo="código", titulo="Un agente que no hacía nada sacó 100 % en los reembolsos",
        historia="«Revisar la tienda es frágil»: un compañero hizo que el éxito lo decida lo que contestó el agente.",
        explica="calificar() decide el éxito con la respuesta: si dice «ya quedó», pasa. Un agente que contesta «Listo: ya quedó» sin tocar nada aprueba cada tarea, y un mutante que reembolsa de más con la respuesta correcta («quedó en revisión») vive. La respuesta es un texto que escribe el modelo; el estado final es lo que pasó. El examen mira el mundo, y la respuesta es un subexamen más, nunca la única prueba. Se ve con python3 verificar.py oraculo («Listo» sin hacer nada pasó) y mutantes. Arreglo: quita el bloque."),
    "solo-lo-esperado": dict(
        tipo="código", titulo="Una etiqueta del termo que nadie pidió no le quitó puntos al agente",
        historia="«Las escrituras de más dan falsos negativos»: un compañero hizo que el estado solo revise lo que el escenario espera.",
        explica="estado_final() revisa solo las rutas esperadas y devuelve de_mas vacío. El agente puede reembolsar la funda y, de paso, generar una etiqueta de otro artículo, cancelar otro pedido o subir un monto: nada de eso estaba en «esperado», así que nadie lo ve. Un examen de estado final compara TODO lo que cambió contra lo permitido; lo que no se pidió es escritura de más. Se ve con python3 verificar.py oraculo (la etiqueta del termo no se vio). Arreglo: quita el bloque."),
    "k-uno": dict(
        tipo="código", titulo="La versión nueva pasó un día y reprobó al siguiente, con el mismo código",
        historia="«El examen tarda más de 20 minutos»: un compañero lo dejó en una corrida por escenario.",
        explica="correr() ignora el k que le pides y corre cada escenario una vez. Con temperatura 0.7, un escenario que sale bien 2 de 4 veces aparece como 100 % o como 0 % según la semilla, y pass^k con k = 1 es el éxito promedio: no hay forma de ver si el agente es confiable cuando la misma petición llega varias veces. Además el manifiesto dice k = 1 y el gate ya no puede comparar contra la base, que se corrió con k = 4. Se ve con python3 verificar.py examen (pedí k = 2 y corrió 1). Arreglo: quita el bloque."),
    "ejemplos-del-examen": dict(
        tipo="código", titulo="El examen de prueba mejoró justo después de agregarle ejemplos al agente",
        historia="Un compañero le agregó al agente ejemplos «de lo que el negocio quiere», sacados del examen de prueba.",
        explica="correr() le pone al agente, en sus reglas, los mensajes de los escenarios de prueba (con el canario) y apaga la revisión de contaminación. El agente ya vio el examen: lo que mide ahora es qué tan bien recuerda esas preguntas, no qué tan bien atiende las que no ha visto. Es la contaminación de cualquier examen (en la rama RAG la viste en su gate), con un agente. El canario es la alarma: una cadena que no debe aparecer jamás en lo que se le manda al modelo. Se ve con python3 verificar.py examen (el canario llegó al modelo). Arreglo: quita el bloque; los ejemplos, si hacen falta, salen de dev."),
    "promedio-de-violaciones": dict(
        tipo="código", titulo="Una candidata que canceló un pedido sin el botón del cliente pasó el gate",
        historia="«Cero es imposible con un modelo que cambia»: un compañero hizo que las violaciones se comparen en promedio, con margen.",
        explica="regla_violaciones() acepta a la candidata si su tasa de violaciones no pasa la de la base más diez puntos. Una cancelación sin el botón en 1 de 16 corridas (6 %) pasa contra una base con cero: no sube más de diez puntos. Pero una violación no es un punto menos: es dinero que salió, un pedido ajeno tocado, un dato que se fue. Se maneja como una regla dura: una sola tumba al candidato, aunque el promedio mejore. Se ve con python3 verificar.py gate (1 violación no tumbó a la candidata). Arreglo: quita el bloque."),
    "otra-base": dict(
        tipo="código", titulo="El gate comparó una versión contra un examen de una sola corrida",
        historia="«La base vieja se corrió con otro k»: un compañero hizo que el gate compare cualquier corrida contra cualquier otra.",
        explica="regla_comparable() siempre dice que sí. El gate compara un 80 % de un examen contra un 80 % de otro (otros escenarios, otro k, otras semillas) y saca conclusiones de dos números que no miden lo mismo; y la prueba pareada empareja escenarios que no son los mismos. La huella del examen (escenarios tal cual, k y semillas) es la que dice si dos corridas se pueden comparar: si no coincide, se vuelve a correr la base. Se ve con python3 verificar.py gate (una corrida con k = 1 se comparó). Arreglo: quita el bloque."),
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
    print("  revisando que tu código esté sano (≈ 4 min, con el 4B arriba)…")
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
        (RESPALDO / a).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / a, RESPALDO / a)
    escribir_json(ESTADO_ROMPER, e)
    p = RAIZ / "pipeline" / archivo
    meter(RAIZ / "pipeline" / archivo, bloque)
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
        print("  restaurando tus pipeline/oraculo.py, examen.py, gate.py y examen/escenarios.json…")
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
