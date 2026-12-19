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
6. `entreno ui` contesta por HTTP (página, revisar, inspeccionar, predecir, bitácora) y rechaza lo que no trae el
   token o llega con otro Host.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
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


def respuestas_exactas(copia: Path, nombre: str, semilla: int) -> dict:
    codigo = (f"import json; from entreno import catalogo; "
              f"ej = catalogo.buscar('{nombre}'); c = catalogo.preparar(ej, {semilla}); "
              f"r = catalogo.modulo_datos(ej).respuestas({semilla}, c); r.pop('_vars', None); "
              f"print(json.dumps(r, default=str))")
    return json.loads(subprocess.run(["uv", "run", "--quiet", "python", "-c", codigo], cwd=copia,
                                     capture_output=True, text=True, check=True).stdout)


def como_texto(valor) -> str:
    return ("sí" if valor else "no") if isinstance(valor, bool) else str(valor)


def cierto(nombre: str, condicion: bool, detalle="") -> None:
    print(f"  {'✓' if condicion else '✗'} {nombre}", flush=True)
    if not condicion:
        fallas.append(nombre)
        if detalle:
            print("      " + str(detalle)[:1500])


def probar_ui(copia: Path) -> None:
    """Arranca `entreno ui` en un puerto libre y le habla por HTTP como lo hace la página."""
    entorno = {**os.environ, "PYTHONUNBUFFERED": "1"}
    servidor = subprocess.Popen(["uv", "run", "--quiet", "entreno", "ui", "--sin-navegador", "--puerto", "0"], cwd=copia,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=entorno)
    try:
        url, limite = None, time.time() + 120
        while url is None and time.time() < limite:
            linea = servidor.stdout.readline()
            if not linea:
                break
            encontrada = re.search(r"http://127\.0\.0\.1:\d+/", linea)
            url = encontrada.group(0) if encontrada else None
        cierto("entreno ui arranca y dice su dirección", url is not None)
        if url is None:
            return

        def pedir(camino: str, cuerpo=None, token: str | None = None, host: str | None = None):
            cabeceras = {"Content-Type": "application/json"}
            if token:
                cabeceras["X-Entreno-Token"] = token
            if host:
                cabeceras["Host"] = host
            datos = None if cuerpo is None else json.dumps(cuerpo).encode()
            peticion = urllib.request.Request(url + camino.lstrip("/"), data=datos, headers=cabeceras)
            try:
                with urllib.request.urlopen(peticion, timeout=600) as respuesta:
                    crudo = respuesta.read().decode()
                    codigo = respuesta.status
            except urllib.error.HTTPError as error:
                crudo, codigo = error.read().decode(), error.code
            try:
                return codigo, json.loads(crudo)
            except json.JSONDecodeError:
                return codigo, crudo

        codigo, pagina = pedir("/")
        token = re.search(r'name="entreno-token" content="([^"]+)"', pagina or "")
        cierto("GET / da la página con su token", codigo == 200 and token is not None and "__TOKEN__" not in pagina)
        token = token.group(1) if token else ""
        cierto("GET /static/ui.js y dojo.css", pedir("/static/ui.js")[0] == 200 and pedir("/static/dojo.css")[0] == 200)
        cierto("/static/ no sirve archivos fuera de pagina/", pedir("/static/..%2Fui.py")[0] == 404 and pedir("/static/../ui.py")[0] == 404)
        cierto("la API sin token: 403", pedir("/api/semana")[0] == 403 and pedir("/api/revisar", {"id": "07"})[0] == 403)
        cierto("otro Host (DNS rebinding): 403", pedir("/", host="evil.example:80")[0] == 403
               and pedir("/api/semana", token=token, host="evil.example:80")[0] == 403)

        codigo, semana = pedir("/api/semana", token=token)
        cierto("GET /api/semana: 11 ejercicios con estado", codigo == 200 and len(semana["ejercicios"]) == 11
               and all(e["estado"] in ("paso", "fallo", "pendiente") for e in semana["ejercicios"]), semana)
        cierto("cada ejercicio dice su área (Terminal o Python) y su tema",
               all(e["area"] in ("Terminal", "Python") and e["tema"] for e in semana["ejercicios"]), semana)
        codigo, detalle = pedir("/api/ejercicio?id=07", token=token)
        cierto("GET /api/ejercicio: el enunciado sin encabezado y la ruta de solucion/",
               codigo == 200 and detalle["enunciado"].startswith("# 07") and detalle["solucion"].endswith("solucion"), detalle)

        codigo, revision = pedir("/api/revisar", {"id": "07", "semillas": [11, 12]}, token)
        cierto("POST /api/revisar con la referencia: pasa con 2 semillas", codigo == 200 and revision["ok"]
               and len(revision["semillas"]) == 2 and all(p["ok"] for s in revision["semillas"] for p in s["pruebas"]), revision)
        (copia / EJ / "05-grep-504" / "solucion" / "comando.sh").write_text("echo nada\n")
        codigo, revision = pedir("/api/revisar", {"id": "05", "semillas": [11]}, token)
        mal = [p for s in revision.get("semillas", []) for p in s["pruebas"] if not p["ok"]]
        cierto("POST /api/revisar con un comando malo: falla y dice qué check", codigo == 200 and not revision["ok"]
               and len(mal) == 1 and mal[0]["mensaje"], revision)

        codigo, vuelta = pedir("/api/inspeccionar/empezar", {"id": "03", "semilla": 5151}, token)
        cierto("POST /api/inspeccionar/empezar", codigo == 200 and vuelta["semilla"] == 5151 and vuelta["preguntas"], vuelta)
        exactas = respuestas_exactas(copia, "03-csv-a-ojo", 5151)
        primera = vuelta["preguntas"][0]["id"]
        _, respuesta = pedir("/api/inspeccionar/responder", {"clave": vuelta["clave"], "pregunta": primera, "respuesta": "no sé"}, token)
        cierto("una respuesta mala deja un segundo intento", not respuesta["acierto"] and not respuesta["cerrada"], respuesta)
        for pregunta in vuelta["preguntas"]:
            _, respuesta = pedir("/api/inspeccionar/responder", {"clave": vuelta["clave"], "pregunta": pregunta["id"],
                                                                 "respuesta": como_texto(exactas[pregunta["id"]])}, token)
        cierto("contestando bien todas: terminada y todas bien", respuesta.get("terminada") and respuesta.get("todas_bien"), respuesta)
        cierto("clave inventada: error claro", pedir("/api/inspeccionar/responder", {"clave": "x", "pregunta": primera,
                                                                                    "respuesta": "1"}, token)[0] == 400)

        codigo, item = pedir("/api/predecir/item", {"id": "06", "numero": 1}, token)
        cierto("POST /api/predecir/item da el comando", codigo == 200 and "wc -l" in item["codigo"], item)
        codigo, resultado = pedir("/api/predecir/responder", {"id": "06", "numero": 1, "prediccion": "2"}, token)
        cierto("POST /api/predecir/responder: acierto, salida y racha", codigo == 200 and resultado["acierto"]
               and resultado["salida"].strip() == "2" and resultado["racha"] >= 1, resultado)
        cierto("responder sin pedir el comando antes: 400",
               pedir("/api/predecir/responder", {"id": "06", "numero": 1, "prediccion": "2"}, token)[0] == 400)

        codigo, entrada = pedir("/api/bitacora", {"texto": "desde la página", "id": "07"}, token)
        _, recientes = pedir("/api/bitacora", token=token)
        cierto("bitácora desde la página: BITACORA.md y la lista", codigo == 200 and recientes["entradas"][0]["texto"] == "desde la página"
               and "desde la página" in (copia / "BITACORA.md").read_text())
        resumen = json.loads((copia / "taller" / "progreso.json").read_text())
        cierto("progreso.json suma lo de la página", resumen["predicciones"]["total"] == 10 and len(resumen["bitacora"]) == 2,
               resumen["predicciones"])
    finally:
        servidor.terminate()
        try:
            servidor.wait(timeout=10)
        except subprocess.TimeoutExpired:
            servidor.kill()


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

        codigo = ("import json; from entreno import acciones; "
                  "print(json.dumps([e['estado'] for e in acciones.estado_semana()['ejercicios']]))")
        estados = json.loads(subprocess.run(["uv", "run", "--quiet", "python", "-c", codigo], cwd=copia,
                                            capture_output=True, text=True, check=True).stdout)
        cierto("el tablero de la página los marca «fallo»", estados == ["fallo"] * len(ejercicios), estados)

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
            respuestas = respuestas_exactas(copia, nombre, int(semilla))
            preguntas = [l.split("id:")[1].strip() for l in (copia / EJ / nombre / "preguntas.yaml").read_text().splitlines()
                         if l.strip().startswith("- id:")]

            texto = como_texto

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

        print("\n7. la página local (entreno ui) por HTTP")
        probar_ui(copia)

    print("\n" + ("TODO BIEN" if not fallas else f"FALLAS ({len(fallas)}): " + "; ".join(fallas)))
    return 0 if not fallas else 1


if __name__ == "__main__":
    sys.exit(main())
