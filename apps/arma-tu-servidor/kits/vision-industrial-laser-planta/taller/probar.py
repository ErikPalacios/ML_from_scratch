"""Las piezas con las que se escriben las pruebas de cada estación, y quien las corre. No lo escribes tú.

Una prueba se ve así, en `pruebas/prueba_<estación>.py`:

    from taller.probar import casi, igual, prueba

    @prueba("escala")                                  # el mismo id que en taller/funciones.json
    def _():
        from imagen import escala
        casi(escala(800, 40.0), 0.05, 1e-9, "un bloque de 40 mm que ocupa 800 píxeles", "mm por píxel", "divide mm entre píxeles, no al revés")

El módulo se importa DENTRO de la prueba: así un error de sintaxis en un archivo no tumba las demás.
"""
from __future__ import annotations

import importlib
import json
import logging
import math
import signal
import sys
import threading
import time
import tomllib
import traceback
import warnings
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
CARPETAS = [RAIZ / "pipeline", RAIZ / "mundo", RAIZ]
FUNCIONES = json.loads((RAIZ / "taller" / "funciones.json").read_text())
POR_ID = {f["id"]: f for f in FUNCIONES["funciones"]}
PRUEBAS: dict[str, dict] = {}
# La configuración de fábrica. Las pruebas de una función usan ésta; las del programa completo, pipeline/config.toml. Así, si
# alguien descompone la configuración, no se acusa a lo que tú escribiste.
CFG = tomllib.loads((RAIZ / "taller" / "config.toml").read_text())


class Falta(AssertionError):
    """La función corrió, pero no hace lo que debe. El mensaje va para la persona."""


class SinEquipo(Exception):
    """Esta revisión es opcional y aquí no se puede hacer (Docker no está abierto). No cuenta ni a favor ni en contra."""


# ---------------------------------------------------------------- lo que usan las pruebas
def prueba(id_, tope=20.0):
    """`id_`: el de funciones.json (una función) o el de sus `revisiones` (algo que se revisa con el programa completo)."""
    def anota(f):
        if id_ in PRUEBAS:
            raise RuntimeError(f"hay dos pruebas con el id «{id_}»")
        PRUEBAS[id_] = {"f": f, "tope": tope}
        return f
    return anota


def _corto(x):
    if isinstance(x, np.ndarray):
        return f"una tabla de {' × '.join(map(str, x.shape))}" if x.size > 8 else _corto(x.tolist())
    if isinstance(x, (float, np.floating)):
        return f"{x:.6g}"
    if isinstance(x, (np.integer, np.bool_)):                # sin esto sale «np.int64(3)»
        return str(x.item())
    if isinstance(x, (tuple, list)):
        dentro = ", ".join(map(_corto, x))
        return f"[{dentro}]" if isinstance(x, list) else f"({dentro})"
    return repr(x)


def _falta(caso, salio, debia, unidad="", pista=""):
    u = f" {unidad}" if unidad else ""
    raise Falta(f"{caso}: te dio {_corto(salio)}{u} y debe dar {_corto(debia)}{u}" + (f". {pista[0].upper()}{pista[1:]}" if pista else ""))


def cierto(condicion, mensaje):
    if not condicion:
        raise Falta(mensaje)


def algo(salio, que):
    """La función regresó algo. Olvidar el `return` es el error más común del mundo."""
    if salio is None:
        raise Falta(f"no regresa nada. ¿Se te olvidó el return? Debe regresar {que}")
    return salio


def igual(salio, debia, caso, pista=""):
    algo(salio, _corto(debia))
    if isinstance(debia, np.ndarray):
        return _igual_tabla(np.asarray(salio), debia, caso, pista)
    if not (np.array_equal(salio, debia) if isinstance(salio, np.ndarray) else salio == debia):
        _falta(caso, salio, debia, "", pista)


def _igual_tabla(a, b, caso, pista):
    """Primero la forma y luego los números: «te dio una tabla de 3 × 5 y debe dar una tabla de 3 × 5» no ayuda a nadie."""
    if a.shape != b.shape:
        forma = lambda t: " × ".join(map(str, t.shape)) if t.ndim else "un solo número"
        raise Falta(f"{caso}: te dio {'una tabla de ' if a.ndim else ''}{forma(a)} y debe ser de {forma(b)}" + (f". {pista[0].upper()}{pista[1:]}" if pista else ""))
    if not np.array_equal(a, b):
        i = tuple(int(x) for x in np.argwhere(a != b)[0])
        donde = f"fila {i[0]}, columna {i[1]}" if len(i) == 2 else f"lugar {', '.join(map(str, i))}"
        _falta(f"{caso}: la forma está bien, los números no. En {donde}", a[i], b[i], "", pista)


def casi(salio, debia, margen, caso, unidad="", pista=""):
    """Números con decimales, uno o varios. `margen` va en la misma unidad."""
    a, b = np.asarray(algo(salio, _corto(debia)), float), np.asarray(debia, float)
    if a.shape != b.shape:
        raise Falta(f"{caso}: regresaste {_corto(salio)} y se esperaba {_corto(debia)}: no son la misma cantidad de números")
    if not np.allclose(a, b, rtol=0, atol=margen, equal_nan=True):
        lejos = np.nanmax(np.abs(a - b)) if np.isfinite(a - b).any() else 0
        if margen > 1e-6 and margen < lejos < 10 * margen:               # sin esto, 49.7225 contra 49.7 parece estar bien
            caso += f" (se acepta ± {margen:g}; te pasaste por {lejos - margen:.2g})"
        _falta(caso, salio, debia, unidad, pista)


def truena(tipo, f, caso, pista=""):
    """La función debe avisar con ese error."""
    try:
        r = f()
    except NotImplementedError:
        raise
    except tipo:
        return
    except Exception as e:  # noqa: BLE001
        raise Falta(f"{caso}: debe avisar con {tipo.__name__} y avisó con {type(e).__name__}") from e
    raise Falta(f"{caso}: debe avisar con {tipo.__name__} y siguió como si nada (regresó {_corto(r)})" + (f". {pista[0].upper()}{pista[1:]}" if pista else ""))


# ---------------------------------------------------------------- quien corre
class _Tarde(BaseException):
    pass


def _donde(e):
    """El último renglón tuyo por el que pasó el error."""
    mios = [t for t in traceback.extract_tb(e.__traceback__) if Path(t.filename).parent == RAIZ / "pipeline"]
    return f" (pipeline/{Path(mios[-1].filename).name}, renglón {mios[-1].lineno}: {mios[-1].line})" if mios else ""


def _vacia(e, id_):
    """De quién es la función vacía: la que se está probando, o una de la que depende."""
    for t in reversed(traceback.extract_tb(e.__traceback__)):
        if Path(t.filename).parent == RAIZ / "pipeline":
            for f in FUNCIONES["funciones"]:
                if f["id"] != id_ and Path(f["archivo"]).name == Path(t.filename).name and f["donde"].split(".")[-1] == t.name:
                    return "espera", f"espera a {f['id']}, que todavía está vacía: termina ésa primero"
            break
    return "vacía", "todavía está vacía" if "todavía está vacía" in str(e) else str(e) or "todavía está vacía"


_HECHAS: dict[str, tuple] = {}


def correr_una(id_):
    """(estado, mensaje): bien, vacía, espera, falta, truena, sin equipo. Si usa otra función que todavía no pasa, lo dice y
    no la acusa: el error está en la otra."""
    if id_ not in _HECHAS:
        for otra in (POR_ID.get(id_) or _revision(id_)).get("usa", []):
            if correr_una(otra)[0] != "bien":
                _HECHAS[id_] = "espera", f"espera a {otra}, que todavía no pasa: termina ésa primero"
                break
        else:
            _HECHAS[id_] = _correr(id_)
    return _HECHAS[id_]


def _correr(id_):
    p, tarde = PRUEBAS[id_], threading.current_thread() is threading.main_thread()

    def suena(*_):
        raise _Tarde
    antes = signal.signal(signal.SIGALRM, suena) if tarde else None
    if tarde:
        signal.setitimer(signal.ITIMER_REAL, p["tope"])
    try:
        p["f"]()
        return "bien", ""
    except NotImplementedError as e:
        return _vacia(e, id_)
    except SinEquipo as e:
        return "sin equipo", str(e)
    except Falta as e:
        return "falta", str(e)
    except _Tarde as e:
        return "truena", f"no terminó en {p['tope']:.0f} segundos{_donde(e)}. O un while no acaba, o hay un for sobre cada píxel, o tu compu está muy ocupada"
    except SyntaxError as e:
        return "truena", f"Python no entiende {Path(e.filename or '?').name}, renglón {e.lineno}: {e.msg}"
    except AssertionError as e:
        return "truena", f"la prueba se detuvo: {e}{_donde(e)}"
    except Exception as e:  # noqa: BLE001 — cualquier error se cuenta con palabras, no con veinte renglones de rastreo
        return "truena", f"tronó con {type(e).__name__}: {e}{_donde(e)}"
    finally:
        if tarde:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, antes)


def cargar():
    sys.path[:0] = [str(c) for c in CARPETAS if str(c) not in sys.path]
    warnings.simplefilter("ignore")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL + 1)
    for a in sorted((RAIZ / "pruebas").glob("prueba_*.py")):
        importlib.import_module(f"pruebas.{a.stem}")
    orden = [f["id"] for f in FUNCIONES["funciones"]] + [r["id"] for r in FUNCIONES["revisiones"]]
    sin = [i for i in orden if i not in PRUEBAS]
    sobran = [i for i in PRUEBAS if i not in orden]
    if sin or sobran:
        raise SystemExit(f"El kit está mal armado. Sin prueba: {sin}. Prueba sin función: {sobran}")
    return orden


def main(args):
    orden, elegidas = cargar(), None
    if args[:1] == ["--paso"]:
        if len(args) < 2 or not args[1].isdigit():
            raise SystemExit("Se usa así: uv run verificar.py --paso 4")
        elegidas = [x["id"] for x in FUNCIONES["funciones"] + FUNCIONES["revisiones"] if x["paso"] == int(args[1])]
        if not elegidas:
            raise SystemExit(f"El paso {args[1]} no tiene nada que verificar.")
    elif args:
        otros = {f.get("donde", f["id"]).split(".")[-1]: f["id"] for f in FUNCIONES["funciones"]}     # buscar_poros también vale por poros
        args = [a if a in orden else otros.get(a, a) for a in args]
        malas = [a for a in args if a not in orden]
        if malas:
            raise SystemExit(f"No conozco: {', '.join(malas)}. Hay: {', '.join(orden)}")
        elegidas = args
    hechas, t, vacias = {}, time.monotonic(), 0
    for id_ in elegidas or orden:
        estado, msj = correr_una(id_)
        if estado == "sin equipo":
            print(f"– {id_} no se revisó: {msj}")
            continue
        hechas[id_] = estado == "bien"
        f = POR_ID.get(id_)
        lugar = f"pipeline/{f['archivo']}" if f else "el programa completo"
        if estado == "bien":
            print(f"✓ {id_} {(f or _revision(id_))['prueba']}")
            continue
        print(f"✗ {id_} {msj}")
        if estado == "vacía":
            vacias += 1
            if vacias > 1 and not elegidas:               # con una explicada basta: las demás esperan su turno
                continue
            if f:
                print(f"    escríbela en {lugar}: {f['hace']}")
        if f and estado != "espera":
            print(f"    pista: uv run pista.py {id_}")
    n, sin = sum(hechas.values()), len(elegidas or orden) - len(hechas)
    print(f"\n{n}/{len(hechas)} en verde · {time.monotonic() - t:.1f} s" + (f" · {sin} opcional sin revisar" if sin else ""))
    if not elegidas:
        from taller.registro import anotar_verificacion
        anotar_verificacion(hechas)
        if n < len(hechas):
            print(f"Sigue con: {next(i for i, ok in hechas.items() if not ok)}")
    return 0 if n == len(hechas) else 1


def _revision(id_):
    return next(r for r in FUNCIONES["revisiones"] if r["id"] == id_)


def rms(x):
    return math.sqrt(float(np.nanmean(np.square(np.asarray(x, float)))))
