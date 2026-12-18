"""Prueba el kit de Entreno de punta a punta, en una copia limpia, como lo usaría la persona.

    python3 kits/entreno-solucion/probar.py            # desde apps/taller-ai
    python3 kits/entreno-solucion/probar.py --rapido   # una semilla en vez de tres

1. Con solucion/ vacía, `entreno revisar` falla en todos los ejercicios.
2. Con el código de con_bug.* copiado tal cual, falla en los de «Encuentra el bug».
3. Con la referencia de esta carpeta, pasa con 3 semillas.
4. `inspeccionar` (con las respuestas exactas por stdin) y `predecir` funcionan de punta a punta, y entonces
   `revisar` pasa los ejercicios Inspecciona y Predice.
5. Las pruebas de datos de esos ejercicios (que las respuestas exactas sean las que dan wc, grep y ffprobe en esta
   máquina) pasan con varias semillas.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT = AQUI.parent / "entreno"
EJ = "ejercicios/00-arranque"
FUERA = shutil.ignore_patterns(".venv", "datos", "progreso.sqlite", "__pycache__", "*.pyc", ".DS_Store")

fallas: list[str] = []


def correr(copia: Path, *argumentos: str, entrada: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["uv", "run", "--quiet", "entreno", *argumentos], cwd=copia, input=entrada,
                          capture_output=True, text=True, timeout=900)


def esperar(nombre: str, proceso: subprocess.CompletedProcess, codigo: int) -> None:
    ok = proceso.returncode == codigo
    print(f"  {'✓' if ok else '✗'} {nombre} (código {proceso.returncode}, se esperaba {codigo})", flush=True)
    if not ok:
        fallas.append(nombre)
        print("\n".join("      " + l for l in (proceso.stdout + proceso.stderr).splitlines()[-25:]))


def main() -> int:
    rapido = "--rapido" in sys.argv
    semillas = "101" if rapido else "101,202,303"
    with tempfile.TemporaryDirectory(prefix="entreno-") as temporal:
        copia = Path(temporal) / "entreno"
        shutil.copytree(KIT, copia, ignore=FUERA)
        for ruta in (copia / "mundo").iterdir():
            if ruta.name != "LEEME.md":
                shutil.rmtree(ruta) if ruta.is_dir() else ruta.unlink()
        print(f"copia limpia en {copia}")

        print("\n0. hoy (instala, genera el mundo)")
        esperar("entreno hoy", correr(copia, "hoy"), 0)

        ejercicios = sorted(p.name for p in (copia / EJ).iterdir() if p.is_dir())
        print("\n1. solucion/ vacía: todo falla")
        for nombre in ejercicios:
            esperar(f"revisar {nombre} vacío", correr(copia, "revisar", nombre, "--semillas", semillas), 1)

        print("\n2. con_bug tal cual: falla")
        for nombre, archivo, destino in [("08-bug-por-publicacion", "con_bug.py", "por_publicacion.py"),
                                         ("09-bug-xargs", "con_bug.sh", "comando.sh")]:
            shutil.copy(copia / EJ / nombre / archivo, copia / EJ / nombre / "solucion" / destino)
            esperar(f"revisar {nombre} con el bug", correr(copia, "revisar", nombre, "--semillas", semillas), 1)

        print("\n2b. nombres malos: se rechazan")
        (copia / EJ / "02-pathlib-videos" / "solucion" / "videos.py").write_text(
            "from pathlib import Path\n\ndef listar_videos(carpeta):\n    d = Path(carpeta)\n    return []\n")
        proceso = correr(copia, "revisar", "02", "--semillas", semillas)
        esperar("revisar 02 con `d`", proceso, 1)
        if "`d`" not in proceso.stdout:
            fallas.append("el mensaje de nombres no menciona `d`")

        print("\n3. la referencia: pasa")
        for origen in sorted((AQUI / EJ).glob("*/solucion/*")):
            destino = copia / origen.relative_to(AQUI)
            shutil.copy(origen, destino)
        shutil.copy(AQUI / "ver" / "ver.py", copia / "ver" / "ver.py")
        for nombre in ejercicios:
            if nombre in ("01-uv-lock", "03-csv-a-ojo", "06-predice-terminal"):
                continue
            esperar(f"revisar {nombre}", correr(copia, "revisar", nombre, "--semillas", semillas), 0)

        print("\n4. inspeccionar y predecir de punta a punta")
        for nombre in ("01-uv-lock", "03-csv-a-ojo", "sab-ver", "05-grep-504"):
            semilla = "4242"
            correr(copia, "datos", nombre, "--semilla", semilla)
            numero = nombre.split("-")[0]
            codigo = (f"import json, sys; from pathlib import Path; from entreno import catalogo; "
                      f"ej = catalogo.buscar('{nombre}'); c = catalogo.preparar(ej, {semilla}); "
                      f"r = catalogo.modulo_datos(ej).respuestas({semilla}, c); r.pop('_vars', None); "
                      f"print(json.dumps(r, default=str))")
            respuestas = json.loads(subprocess.run(["uv", "run", "--quiet", "python", "-c", codigo], cwd=copia,
                                                   capture_output=True, text=True, check=True).stdout)
            preguntas = [l.split("id:")[1].strip() for l in (copia / EJ / nombre / "preguntas.yaml").read_text().splitlines()
                         if l.strip().startswith("- id:")]

            def texto(valor):
                return ("sí" if valor else "no") if isinstance(valor, bool) else str(valor)

            if nombre == "01-uv-lock":  # una mal al primer intento, para probar el segundo intento
                entrada = "\n".join(["no sé", texto(respuestas[preguntas[0]])] + [texto(respuestas[p]) for p in preguntas[1:]]) + "\n"
            else:
                entrada = "\n".join(texto(respuestas[p]) for p in preguntas) + "\n"
            proceso = correr(copia, "inspeccionar", numero if numero != "sab" else "ver", "--semilla", semilla, entrada=entrada)
            esperar(f"inspeccionar {nombre}", proceso, 0)
            if "Todas bien" not in proceso.stdout:
                fallas.append(f"inspeccionar {nombre} no dijo «Todas bien»")
                print(proceso.stdout[-1500:])
        proceso = correr(copia, "inspeccionar", "02", "--semilla", "7", entrada="0\n0\n0\n0\n")
        esperar("inspeccionar 02 con respuestas malas (termina, no pasa)", proceso, 0)
        if "era:" not in proceso.stdout:
            fallas.append("inspeccionar con respuestas malas no enseñó la respuesta")
        proceso = correr(copia, "predecir", "06", entrada="2\n" + "\n" * 60)
        esperar("predecir 06", proceso, 0)
        if "✓ exacto" not in proceso.stdout or "Racha" not in proceso.stdout:
            fallas.append("predecir 06 no reconoció el acierto o no dio la racha")
            print(proceso.stdout[-2000:])
        for nombre in ("01-uv-lock", "03-csv-a-ojo", "06-predice-terminal"):
            esperar(f"revisar {nombre}", correr(copia, "revisar", nombre), 0)
        esperar("bitacora", correr(copia, "bitacora", "me costó -print0", "-e", "09"), 0)
        resumen = json.loads((copia / "taller" / "progreso.json").read_text())
        if resumen["predicciones"]["total"] != 9 or len(resumen["bitacora"]) != 1:
            fallas.append("progreso.json no refleja las predicciones o la bitácora")

        print("\n5. las pruebas de datos de Inspecciona y Predice")
        for nombre in ("01-uv-lock", "03-csv-a-ojo", "06-predice-terminal"):
            for semilla in (1, 2, 3, 77):
                codigo = (f"from entreno import catalogo; ej = catalogo.buscar('{nombre}'); "
                          f"print(catalogo.preparar(ej, {semilla}))")
                datos = subprocess.run(["uv", "run", "--quiet", "python", "-c", codigo], cwd=copia, capture_output=True,
                                       text=True, check=True).stdout.strip()
                proceso = subprocess.run(["uv", "run", "--quiet", "python", "-m", "entreno.correr", str(copia / EJ / nombre),
                                          str(semilla), datos, str(copia / EJ / nombre / "solucion")], cwd=copia,
                                         capture_output=True, text=True)
                resultados = [json.loads(l) for l in proceso.stdout.splitlines() if l.startswith("{")]
                ok = bool(resultados) and all(r["ok"] for r in resultados)
                print(f"  {'✓' if ok else '✗'} datos de {nombre}, semilla {semilla}")
                if not ok:
                    fallas.append(f"datos de {nombre} {semilla}")
                    print(proceso.stdout[-1500:], proceso.stderr[-1500:])

        print("\n6. todo junto")
        esperar("revisar --todos", correr(copia, "revisar", "--todos", "--semillas", "909"), 0)
        esperar("hoy al final", correr(copia, "hoy"), 0)

    print("\n" + ("TODO BIEN" if not fallas else f"FALLAS ({len(fallas)}): " + "; ".join(fallas)))
    return 0 if not fallas else 1


if __name__ == "__main__":
    sys.exit(main())
