"""El examen de planta. Algo cambió desde ayer y nadie te dice qué. Lo trae el kit.

    uv run correr.py examen                       # revisa que todo esté sano, mete una falla sorpresa y deja correr el día
    uv run correr.py examen --respuesta ventana   # tu diagnóstico. Primero se contesta y después se arregla
    uv run correr.py examen --entregar            # ya la arreglaste: se vuelve a correr el día y se compara con el de ayer
    uv run correr.py examen --rendirse            # te la dice y deja todo sano. Queda anotado

Puedes usar lo que habría en una línea: instalacion/datos/ (bitacora.txt, piezas.jsonl, soldadura.prom y ayer.prom, las métricas de
cuando todo estaba bien), y los programas dia, revision, potencia, placa e instala --cual. Hasta que contestes no se vale
verificar.py: en una planta no hay un verificar.py. Ni abrir mundo/ o .taller/.
"""
import argparse
import json
import logging
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

import dia
import romper
from fallas import CAUSAS, SORPRESAS
from instala import DATOS
from revision import brillo_de_hoy, brillo_de_la_entrega

RAIZ = Path(__file__).resolve().parent.parent
ANTES = RAIZ / ".taller" / "examen_anterior.json"
TOCA = ["mundo/estado.json", "instalacion/actual", "instalacion/datos/arranque.json", "instalacion/datos/entrega.json", "pipeline/datos_generados/calibracion.json"]
AYER = DATOS / "ayer.prom"


def huella(sal, sorpresa):
    """No es la de romper.py a propósito: así su --verificar no te cuenta cuál era."""
    return romper.huella(sal, f"examen|{sorpresa}")


def activo():
    e = json.loads(romper.ESTADO.read_text()) if romper.ESTADO.exists() else None
    cual = next((s for s in SORPRESAS if e and huella(e["sal"], s) == e["hash"]), None)
    return (e, cual) if cual else (None, None)


def lista_de_causas():
    print("\n".join(f"  {k:<10}{que}" for k, que in CAUSAS.items()))


def sano(vio):
    """Lo que no está como ayer, con palabras. Vacía si todo quedó bien."""
    mal, hoy, ayer = [], dia.metricas(), dia.metricas(AYER)
    fuera = [f"la {n} {que}" for n, que in vio if que != "pasa"]
    if fuera:
        mal.append(f"no todas las piezas pasaron, y las cuatro son buenas: {'; '.join(fuera)}")
    if len(vio) < 4:
        mal.append(f"de cuatro piezas, la máquina solo pudo pedir {len(vio)}")
    for k, margen in (("soldadura_brillo_mediano", 0.1), ("soldadura_largo_mm", 0.005)):
        if not fuera and abs(hoy.get(k, 0) - ayer[k]) > margen * ayer[k]:
            mal.append(f"{k} va en {hoy.get(k, 0):g} y ayer iba en {ayer[k]:g}")
    return mal


def empezar(cual=None):
    if romper.ESTADO.exists():
        raise SystemExit("Ya hay un examen o una falla sin cerrar. El examen: --entregar o --rendirse. La falla: uv run romper.py --restaurar")
    print("reviso que todo esté sano: verificar.py y un día completo…", flush=True)
    malos = romper.verificar()
    if malos:
        raise SystemExit(f"Antes del examen, todo tiene que pasar verificar.py. Falta: {', '.join(malos)}")
    vio = dia.pasa_el_dia()
    if any(que != "pasa" for _, que in vio):
        raise SystemExit("El día sano no salió bien. Míralo: uv run correr.py dia")
    shutil.copy2(DATOS / "soldadura.prom", AYER)
    antes = json.loads(ANTES.read_text()) if ANTES.exists() else []
    faltan = [s for s in SORPRESAS if SORPRESAS[s]["causa"] not in antes[-(len(CAUSAS) - 2):]]          # no repite causa hasta que ya salieron casi todas
    cual = cual or secrets.choice(faltan)
    sal = secrets.token_hex(8)
    romper.respaldar(TOCA)
    romper.ESTADO.parent.mkdir(exist_ok=True)
    romper.ESTADO.write_text(json.dumps({"sal": sal, "hash": huella(sal, cual), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": False,
                                         "examen": True, "intentos": 0, "resuelta": False}))
    try:
        SORPRESAS[cual]["aplicar"](romper.Taller(TOCA))
        print("listo. Empieza otro día, y algo ya no está como ayer.\n\nlo que ve la máquina:", flush=True)
        dia.pasa_el_dia(lambda x: print("  " + x, flush=True))
    except BaseException:
        cierra()
        raise
    print(f"\nEmpezó: {datetime.now():%H:%M}. Lo demás está en instalacion/datos/. Lo de ayer, en ayer.prom.\n\n¿Qué pasó? Es una de éstas:")
    lista_de_causas()
    print("\nCuando lo sepas, y antes de arreglar nada: uv run correr.py examen --respuesta <palabra>")


def responder(e, cual, palabra):
    if palabra not in CAUSAS:
        print(f"«{palabra}» no está en la lista. Son:")
        lista_de_causas()
        raise SystemExit(2)
    if e["resuelta"]:
        raise SystemExit("Ya la encontraste. Arréglala y entrega: uv run correr.py examen --entregar")
    e["intentos"] += 1
    e["resuelta"] = palabra == SORPRESAS[cual]["causa"]
    romper.ESTADO.write_text(json.dumps(e))
    if not e["resuelta"]:
        raise SystemExit(f"No es «{palabra}». Van {e['intentos']}. Antes de otra: ¿qué verías en las métricas o en la bitácora si fuera ésa, y no está?")
    print(f"Sí es: {CAUSAS[palabra]}. {'A la primera.' if e['intentos'] == 1 else f'Al intento {e['intentos']}.'}\nAhora arréglala. Si tocaste la ventana o el láser, repite la revisión. Si tocaste la cámara, primero calibra, uv run correr.py calibra, y luego haz la revisión. Y luego: uv run correr.py examen --entregar")


def cierra():
    """Deja todo como estaba antes del examen."""
    romper.devolver(TOCA)
    romper.ESTADO.unlink(missing_ok=True)
    shutil.rmtree(romper.RESPALDO, ignore_errors=True)


def anotar(e, cual, rendido):
    antes = json.loads(ANTES.read_text()) if ANTES.exists() else []
    ANTES.write_text(json.dumps([*antes, SORPRESAS[cual]["causa"]]))
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    renglon = f"- {datetime.now():%Y-%m-%d %H:%M} · examen de planta · {CAUSAS[SORPRESAS[cual]['causa']]} · {minutos:.0f} min · " + ("me rendí" if rendido else f"respuesta al intento {e['intentos']}")
    with (RAIZ / "BITACORA.md").open("a") as f:
        f.write(f"\n{renglon}\n")
    return minutos


def entregar(e, cual):
    if not e["resuelta"]:
        raise SystemExit("Primero di qué era: uv run correr.py examen --respuesta <palabra>")
    print("corre otro día, ya con tu arreglo:", flush=True)
    mal = sano(dia.pasa_el_dia(lambda x: print("  " + x, flush=True)))
    hoy, antes = brillo_de_hoy(), brillo_de_la_entrega()
    if antes and abs(hoy - antes) > 0.1 * antes:
        mal.append(f"con la placa pareja, el brillo va en {hoy:.0f} y el día de la entrega iba en {antes:.0f}")
    mal += [f"verificar.py en rojo: {x}" for x in romper.verificar()]
    if mal:
        raise SystemExit("\nTodavía no:\n  " + "\n  ".join(mal))
    minutos = anotar(e, cual, False)
    romper.ESTADO.unlink()
    shutil.rmtree(romper.RESPALDO, ignore_errors=True)
    shutil.rmtree(RAIZ / romper.VERSION_NUEVA, ignore_errors=True)
    print(f"\n✓ entregado en {minutos:.0f} min, con {e['intentos']} respuesta{'s' if e['intentos'] > 1 else ''}. {SORPRESAS[cual]['explica']}\n\nFalta el reporte de falla, en BITACORA.md, un renglón por pregunta:\n"
          "  1. Qué se veía.   2. Qué medí.   3. Qué era.   4. Qué hice.   5. Qué la habría avisado antes.")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_mutually_exclusive_group()
    g.add_argument("--respuesta")
    g.add_argument("--entregar", action="store_true")
    g.add_argument("--rendirse", action="store_true")
    g.add_argument("--sorpresa", help=argparse.SUPPRESS)                  # para probar el kit: mete una en particular
    a = a.parse_args()
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL + 1)
    if not (a.respuesta or a.entregar or a.rendirse):
        return empezar(a.sorpresa)
    e, cual = activo()
    if not cual:
        raise SystemExit("No hay examen empezado: uv run correr.py examen")
    if a.respuesta:
        return responder(e, cual, a.respuesta)
    if a.entregar:
        return entregar(e, cual)
    anotar(e, cual, True)
    cierra()
    print(f"Era: {CAUSAS[SORPRESAS[cual]['causa']]}. {SORPRESAS[cual]['explica']}\nTodo quedó como antes del examen.")


if __name__ == "__main__":
    main()
