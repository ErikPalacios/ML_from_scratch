"""Arma los kits de «Visión industrial» desde una sola fuente, y avisa si algo se separó. Solo lo usa quien mantiene la rama.

La solución de cada función NO se escribe en el kit: sale del kit del proyecto (content/proyectos/), de base/ o de laser/.
Este programa copia, vacía lo que le toca escribir a la persona y guarda aparte la función de referencia.

    python3 herramientas/arma_kit.py                                  # escribe lo suyo en los seis kits
    python3 herramientas/arma_kit.py base-1                           # solo uno
    python3 herramientas/arma_kit.py --revisar                        # no escribe: falla si un kit ya no es igual a su fuente
    python3 herramientas/arma_kit.py base-1 --carpeta /tmp/x          # el kit completo, como lo baja la persona
    python3 herramientas/arma_kit.py base-1 --carpeta /tmp/x --resuelto   # lo mismo, ya resuelto
    python3 herramientas/arma_kit.py --contrato docs/….md             # refresca las tablas de funciones del contrato
"""
import ast
import json
import re
import shutil
import sys
from pathlib import Path

VM = Path(__file__).resolve().parent.parent
KITS = VM.parent
MAPA = json.loads((VM / "estaciones.json").read_text())
ARMA = (VM / MAPA["arma"]).resolve()
SLUG = "vision-industrial-{}"
NO_VIAJA = {"__pycache__", "herramientas", ".DS_Store"}
PROBLEMAS = []


def fuente(ruta):
    raiz, resto = ruta.split("/", 1)
    return (ARMA if raiz == "arma" else VM / raiz) / resto


def leer(f):
    """El texto de una fuente, con los ajustes que declara estaciones.json (el PLC está en tu compu y no en la línea)."""
    s = f.read_text()
    for ruta, cambios in MAPA["ajustes"].items():
        if f == fuente(ruta):
            for viejo, nuevo in cambios:
                if s.count(viejo) != 1:
                    PROBLEMAS.append(f"{ruta}: «{viejo.strip()}» aparece {s.count(viejo)} veces; revisa «ajustes» en estaciones.json")
                s = s.replace(viejo, nuevo)
    return s


def archivos(est):
    """{ruta en el kit: archivo fuente} con lo heredado, y las carpetas que se agregan al empacar."""
    e = MAPA["estaciones"][est]
    lista, comparte = archivos(e["hereda"]) if "hereda" in e else ({}, [])
    for carpeta in ("pipeline", "mundo"):
        for r in e.get(carpeta, []):
            resto = r.split("/", 1)[1]
            lista[f"{carpeta}/{resto}"] = fuente(r)
    return lista, comparte + e.get("comparte", [])


# ---------------------------------------------------------------- encontrar, sacar y vaciar una función
def _nodo(arbol, donde):
    nodo = arbol
    for parte in donde.split("."):
        nodo = next((n for n in nodo.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == parte), None)
        if nodo is None:
            return None
    return nodo


def rango(texto, f):
    """(primer renglón, último renglón) de lo que escribe la persona, contando desde 0. El último no entra."""
    if f["donde"].startswith("region "):
        lineas = texto.splitlines()
        a = next((i for i, x in enumerate(lineas) if re.search(rf"\b{f['donde']}\b", x)), None)
        b = next((i for i in range((a or 0) + 1, len(lineas)) if "endregion" in lineas[i]), None)
        return None if a is None or b is None else (a + 1, b)
    if f["donde"] == "archivo":
        return 0, len(texto.splitlines())
    n = _nodo(ast.parse(texto), f["donde"])
    return None if n is None else (n.lineno - 1, n.end_lineno)


def firma(texto, f):
    n = _nodo(ast.parse(texto), f["donde"])
    args = ast.unparse(n.args)
    if "." in f["donde"]:                                    # un método: `self` no se cuenta
        args = args.partition(", ")[2]
    return f"{f['donde']}({args})"


def vaciar(texto, f, est):
    lineas, (a, b) = texto.splitlines(), rango(texto, f)
    medias = VM / "huecos" / est / f["id"]
    if medias.exists():
        cuerpo = medias.read_text().rstrip("\n").splitlines()
    elif f["archivo"].endswith(".st"):
        cuerpo = [f"(* Escríbelo tú. {f['hace']} *)", f"(* Prueba: uv run verificar.py {f['id']} *)", "Falta;"]
    else:
        n = _nodo(ast.parse(texto), f["donde"])
        con_doc = ast.get_docstring(n) is not None
        fin = n.body[0].end_lineno if con_doc else n.body[0].lineno - 1
        # los comentarios que haya entre la firma y el cuerpo son de la solución: no pasan al esqueleto
        while not con_doc and (not lineas[fin - 1].strip() or lineas[fin - 1].lstrip().startswith("#")):
            fin -= 1
        s = " " * (n.col_offset + 4)
        cuerpo = lineas[a:fin] + ([] if con_doc else [f'{s}"""{f["hace"]}"""']) + [f'{s}raise NotImplementedError("{f["donde"]}() todavía está vacía")']
    return "\n".join(lineas[:a] + cuerpo + lineas[b:]) + "\n"


def generado(est):
    """Todo lo que este programa escribe: {ruta desde kits/: contenido}."""
    slug, (lista, comparte) = SLUG.format(est), archivos(est)
    funcs = json.loads((KITS / slug / "taller" / "funciones.json").read_text())["funciones"]
    sale, referencia = {}, {}
    for r in MAPA["comun"]:
        sale[f"{slug}/{r}"] = (VM / "comun" / r).read_text().replace("@@ESTACION@@", slug).replace("@@TITULO@@", MAPA["estaciones"][est]["titulo"])
    if comparte:
        sale[f"{slug}/comparte.json"] = json.dumps([{"de": f"vision-mundo/{c}", "a": c} for c in comparte], indent=1) + "\n"
    sale[f"{slug}/taller/config.toml"] = leer(lista["pipeline/config.toml"])       # la de fábrica, para las pruebas de función
    for rel, f in lista.items():
        texto, mias = leer(f), [x for x in funcs if f"pipeline/{x['archivo']}" == rel]
        if not mias:                                         # lo ya resuelto: también en el esqueleto, para que reiniciar.py lo devuelva
            sale[f"{slug}/{'mundo/esqueleto/' if rel.startswith('pipeline/') else ''}{rel}"] = texto
            continue
        for x in mias:
            r = rango(texto, x)
            if r is None:
                PROBLEMAS.append(f"{slug}: «{x['donde']}» ya no está en {f.name}")
                continue
            referencia[x["id"]] = "\n".join(texto.splitlines()[r[0]:r[1]])
            if rel.endswith(".py") and firma(texto, x) != x["firma"]:
                PROBLEMAS.append(f"{slug}: la firma de «{x['id']}» en funciones.json es «{x['firma']}» y en el código es «{firma(texto, x)}»")
        vacio = texto
        for x in sorted((x for x in mias if x["id"] in referencia), key=lambda x: -rango(texto, x)[0]):
            vacio = vaciar(vacio, x, est)
        if rel.endswith(".py"):
            compile(vacio, rel, "exec")
        sale[f"{slug}/mundo/esqueleto/{rel}"] = vacio
        sale[f"{slug}-solucion/{rel}"] = texto
    for x in funcs:
        if f"pipeline/{x['archivo']}" not in lista:
            PROBLEMAS.append(f"{slug}: «{x['id']}» es de {x['archivo']}, que no está en el kit")
        antes = [y["id"] for y in funcs[:funcs.index(x)]]
        PROBLEMAS.extend(f"{slug}: «{x['id']}» usa «{u}», que no es una función anterior de esta estación" for u in x.get("usa", []) if u not in antes)
    ids, revisiones = [x["id"] for x in funcs], json.loads((KITS / slug / "taller" / "funciones.json").read_text())["revisiones"]
    PROBLEMAS.extend(f"{slug}: la revisión «{r['id']}» usa «{u}», que no es una función de esta estación" for r in revisiones for u in r.get("usa", []) if u not in ids)
    sale[f"{slug}-solucion/referencia.json"] = json.dumps(referencia, ensure_ascii=False, indent=1) + "\n"
    return sale


# ---------------------------------------------------------------- comandos
def escribir(est, revisar):
    slug, sale = SLUG.format(est), generado(est)
    raices = [KITS / slug / "pipeline", KITS / slug / "mundo" / "esqueleto", KITS / f"{slug}-solucion"]
    sobran = [p for r in raices if r.exists() for p in r.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in ("mutantes.json", "prepara.json", "comandos.json") and str(p.relative_to(KITS)) not in sale]
    distintos = [r for r, t in sale.items() if not (KITS / r).exists() or (KITS / r).read_text() != t]
    PROBLEMAS.extend(f"{p.relative_to(KITS)}: es un enlace, y en el .zip se vuelve una copia. Que lo cree un programa del kit" for p in (KITS / slug).rglob("*") if p.is_symlink())
    if revisar:
        PROBLEMAS.extend(f"{r}: no es igual a su fuente" for r in distintos)
        PROBLEMAS.extend(f"{p.relative_to(KITS)}: sobra; nadie lo genera" for p in sobran)
        return
    for p in sobran:
        p.unlink()
    for r in distintos:
        (KITS / r).parent.mkdir(parents=True, exist_ok=True)
        (KITS / r).write_text(sale[r])
    print(f"{slug}: {len(sale)} archivos, {len(distintos)} cambiaron" + (f", {len(sobran)} se quitaron" if sobran else ""))


def armar(est, carpeta, resuelto):
    """El kit como lo baja la persona: lo de kits/<slug>, el esqueleto en su lugar y las carpetas compartidas."""
    slug, destino = SLUG.format(est), Path(carpeta).resolve()
    if destino.exists() and any(destino.iterdir()):
        raise SystemExit(f"{destino} no está vacía")
    fuera = shutil.ignore_patterns("__pycache__", ".taller", ".respaldo", ".DS_Store", "mis_fotos", "datos_generados", "instalacion")
    shutil.copytree(KITS / slug, destino, ignore=fuera, dirs_exist_ok=True)
    shutil.copytree(destino / "mundo" / "esqueleto", destino, dirs_exist_ok=True)
    comparte = destino / "comparte.json"
    for c in json.loads(comparte.read_text()) if comparte.exists() else []:
        shutil.copytree(KITS / c["de"], destino / c["a"], ignore=shutil.ignore_patterns(*NO_VIAJA))
    if resuelto:
        shutil.copytree(KITS / f"{slug}-solucion" / "pipeline", destino / "pipeline", dirs_exist_ok=True)
    print(f"{slug}{' resuelto' if resuelto else ''} en {destino}")


def contrato(ruta):
    """Reescribe lo que hay entre <!-- funciones:X --> y <!-- fin --> con lo que dice cada funciones.json."""
    ruta = Path(ruta)

    def tabla(m):
        d = json.loads((KITS / SLUG.format(m[1]) / "taller" / "funciones.json").read_text())
        out = [m[0].split("-->")[0] + "-->", ""]
        for f in d["funciones"]:
            out += [f"**`{f['id']}`** · paso {f['paso']} · `pipeline/{f['archivo']}`" + (" · a medias" if (VM / "huecos" / m[1] / f["id"]).exists() else ""), "",
                    f"`{f['firma']}`", "", f"- Hace: {f['hace']}", f"- Entra: {f['entra']}", f"- Sale: {f['sale']}", f"- Prueba: {f['prueba']}", f"- Error típico: {f['error']}", ""]
        out += ["Revisiones del programa completo:", "", "| id | paso | qué revisa |", "|---|---|---|"]
        out += [f"| `{r['id']}` | {r['paso']} | {r['prueba']} |" for r in d["revisiones"]] + ["", "<!-- fin -->"]
        return "\n".join(out)
    s = ruta.read_text()
    ruta.write_text(re.sub(r"<!-- funciones:([\w-]+) -->.*?<!-- fin -->", tabla, s, flags=re.S))


def main(args):
    if "--contrato" in args:
        return contrato(args[args.index("--contrato") + 1])
    carpeta = args[args.index("--carpeta") + 1] if "--carpeta" in args else None
    cuales = [a for a in args if a in MAPA["estaciones"]] or list(MAPA["estaciones"])
    raras = [a for a in args if not a.startswith("--") and a not in MAPA["estaciones"] and a != carpeta]
    if raras or (carpeta and len(cuales) != 1):
        raise SystemExit(f"Se usa así:\n{__doc__}")
    if carpeta:
        return armar(cuales[0], carpeta, "--resuelto" in args)
    for e in cuales:
        escribir(e, "--revisar" in args)
    if PROBLEMAS:
        raise SystemExit("✗ " + "\n✗ ".join(PROBLEMAS) + "\n\nSi la fuente cambió a propósito: python3 herramientas/arma_kit.py")
    if "--revisar" in args:
        print(f"✓ {len(cuales)} kits iguales a su fuente")


if __name__ == "__main__":
    main(sys.argv[1:])
