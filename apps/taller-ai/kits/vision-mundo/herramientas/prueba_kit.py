"""Prueba un kit completo, como lo va a vivir la persona. Solo lo usa quien mantiene la rama.

    python3 herramientas/prueba_kit.py base-1                 # todo
    python3 herramientas/prueba_kit.py base-1 --sin-fallas    # sin romper.py, más rápido

1. Vacío: cada función se queja con palabras, y `mundo` pasa. 2. Resuelto: todo en verde. 3. Mutantes: el error típico de
cada función (kits/<slug>-solucion/mutantes.json, {id: [[texto, texto con el error], …]}) lo atrapa su prueba. 4. Cada falla
de mundo/fallas.py pone en rojo el check que dice, y al restaurar todo vuelve a verde. 5. Reiniciar vacía y respalda.
Además corre los comandos que la página le enseña a la persona (kits/<slug>-solucion/comandos.json, {"vacio": [["correr.py", "foto"],
…], "resuelto": [["correr.py", "medidor"], …]}): los de «vacio» se corren con el kit recién bajado. Ninguno puede tronar.
"""
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

VM = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VM / "herramientas"))
import arma_kit as K  # noqa: E402

MAL = []


def di(bien, que):
    print(("  ✓ " if bien else "  ✗ ") + que, flush=True)
    if not bien:
        MAL.append(que)


def uv(kit, *a):
    r = subprocess.run(["uv", "run", "--quiet", *a], cwd=kit, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout + r.stderr


def rojos(salida):
    return [x.split()[1] for x in salida.splitlines() if x.startswith("✗ ")]


def comandos(slug, kit, cuales):
    f = K.KITS / f"{slug}-solucion" / "comandos.json"
    lista = json.loads(f.read_text()).get(cuales, []) if f.exists() else []
    di(bool(lista), f"comandos.json dice qué se corre en el kit {cuales}")
    for a in lista:                                                  # ["$", "python3", …] se corre tal cual; lo demás, con uv run
        if a[0] == "$":
            r = subprocess.run(a[1:], cwd=kit, capture_output=True, text=True, timeout=600)
            c, s = r.returncode, r.stdout + r.stderr
        else:
            c, s = uv(kit, *a)
        bien = c == 0 and "Traceback" not in s
        di(bien, " ".join(a) + ("" if bien else f": salió con {c}. {s[-300:]}"))


def main(est, fallas=True):
    slug = K.SLUG.format(est)
    d = json.loads((K.KITS / slug / "taller" / "funciones.json").read_text())
    ids = [f["id"] for f in d["funciones"]]
    with tempfile.TemporaryDirectory() as t:
        vacio, lleno = Path(t) / "vacio", Path(t) / "lleno"
        K.armar(est, vacio, False)
        K.armar(est, lleno, True)
        prepara = K.KITS / f"{slug}-solucion" / "prepara.json"      # lo que se corre una vez antes: [["correr.py", "calibra"], …]
        for a in json.loads(prepara.read_text()) if prepara.exists() else []:
            c, s = uv(lleno, *a)
            di(c == 0, " ".join(a) + ("" if c == 0 else f": {s[-300:]}"))

        print("1. Vacío")
        _, s = uv(vacio, "verificar.py")
        callan = [i for i in ids if i not in rojos(s)]
        di(not callan, f"las {len(ids)} funciones se quejan" + (f"; no se quejan: {callan}" if callan else ""))
        di("Traceback" not in s, "ningún rastreo de Python en la pantalla")
        di("✓ mundo" in s, "mundo pasa sin haber escrito nada")
        cortas = [f["id"] for f in d["funciones"] if len(f["pistas"]) != 3 or not all(p.strip() for p in f["pistas"])]
        di(not cortas, "tres pistas por función" + (f"; faltan en: {cortas}" if cortas else ""))
        malas = [(i, n) for i in ids for n in "123" if uv(vacio, "pista.py", i, n)[0]] if not cortas else []
        di(not malas, "pista.py da las tres en orden")
        comandos(slug, vacio, "vacio")

        print("2. Resuelto")
        c, s = uv(lleno, "verificar.py")
        di(c == 0, s.strip().splitlines()[-1] if c == 0 else f"en rojo: {rojos(s) or s[-400:]}")

        comandos(slug, lleno, "resuelto")

        print("3. El error típico de cada función")
        m = K.KITS / f"{slug}-solucion" / "mutantes.json"
        mutantes = json.loads(m.read_text()) if m.exists() else {}
        for f in d["funciones"]:
            p = lleno / "pipeline" / f["archivo"]
            sano = p.read_text()
            for viejo, nuevo in mutantes.get(f["id"], []):
                if sano.count(viejo) != 1:
                    di(False, f"{f['id']}: «{viejo[:50]}» aparece {sano.count(viejo)} veces")
                    continue
                p.write_text(sano.replace(viejo, nuevo))
                c, s = uv(lleno, "verificar.py", f["id"])
                di(c == 1, f"{f['id']}: {s.splitlines()[0][:150]}" if c == 1 else f"{f['id']}: su prueba no nota «{nuevo[:60]}»")
                p.write_text(sano)
        sin = [i for i in ids if i not in mutantes]
        di(not sin, "todas tienen su error típico" + (f"; faltan: {sin}" if sin else ""))

        if fallas:
            print("4. Las fallas")
            sys.path.insert(0, str(lleno))
            catalogo = runpy.run_path(str(lleno / "mundo" / "fallas.py"))["FALLAS"]
            di(len(catalogo) == 6, f"{len(catalogo)} fallas")
            for nombre, f in catalogo.items():
                c, s = uv(lleno, "romper.py", "--mostrar", "--falla", nombre)
                _, v = uv(lleno, "verificar.py")
                di(c == 0 and f["check"] in rojos(v), f"{nombre}: en rojo {rojos(v)}" + ("" if f["check"] in rojos(v) else f" y debía estar {f['check']}. {s[-200:]}"))
                di(not set(rojos(v)) & set(ids), f"{nombre}: no acusa a ninguna función tuya")
                c, s = uv(lleno, "romper.py", "--restaurar")
                di(c == 0 and "listo para otra" in s, f"{nombre}: al restaurar, todo en verde")

        print("5. Reiniciar")
        c, s = uv(lleno, "mundo/reiniciar.py")
        _, v = uv(lleno, "verificar.py")
        di(c == 0 and all(i in rojos(v) for i in ids) and any((lleno / ".respaldo").iterdir()), "vacía las funciones y guarda lo tuyo")
    print(f"\n{'✓ ' + slug + ' listo' if not MAL else '✗ ' + str(len(MAL)) + ' problemas'}")
    return bool(MAL)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 1 or a[0] not in K.MAPA["estaciones"]:
        raise SystemExit(__doc__)
    raise SystemExit(main(a[0], "--sin-fallas" not in sys.argv))
