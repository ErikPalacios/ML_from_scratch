"""Prueba el kit de Entreno de punta a punta, en una copia limpia, como lo usaría la persona.

    python3 kits/entreno-solucion/probar.py            # desde apps/taller-ai
    python3 kits/entreno-solucion/probar.py --rapido   # una semilla en vez de tres

La semana abierta (la 0, «Terminal I»), tal como la ve la persona:

1. Con solucion/ vacía, `entreno revisar` falla en todos los ejercicios, y los de semanas cerradas no se dejan abrir.
2. Con con_bug.* o roto.* copiado tal cual, fallan «Encuentra el bug» y «Repara».
3. Con la referencia de esta carpeta, pasa con 3 semillas.
4. `inspeccionar` (con las respuestas exactas por stdin) y `predecir` funcionan de punta a punta, y entonces
   `revisar` pasa los ejercicios Inspecciona y Predice.
5. Las pruebas de datos de esos ejercicios (que las respuestas exactas sean las que dan ls, wc y du en esta máquina)
   pasan con varias semillas.
6. Todo junto: `revisar --todos` y `hoy`.
7. `entreno ui` contesta por HTTP (página, revisar, inspeccionar, predecir, bitácora) y rechaza lo que no trae el
   token o llega con otro Host.

Y lo que ya está escrito de las semanas que siguen (con todas abiertas, ENTRENO_SEMANA_ABIERTA=99):

8. Los ejercicios movidos a la semana 1 (Terminal II) y a la semana 5 (Python) siguen pasando con su referencia.
9. Un historial con los ids de antes del reorden se pasa solo a los ids nuevos.
10. El README no trae comandos con comentario al final de la línea (en zsh interactivo eso rompe el comando).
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
EJ = "ejercicios/00-terminal-1"      # la semana abierta
EJ_TODO = "ejercicios"
TODO_ABIERTO = {"ENTRENO_SEMANA_ABIERTA": "99"}
FUERA = shutil.ignore_patterns(".venv", "datos", "progreso.sqlite", "__pycache__", "*.pyc", ".DS_Store")

fallas: list[str] = []


def correr(copia: Path, *argumentos: str, entrada: str | None = None, entorno: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["uv", "run", "--quiet", "entreno", *argumentos], cwd=copia, input=entrada,
                          capture_output=True, text=True, timeout=900, env={**os.environ, **(entorno or {})})


def python(copia: Path, codigo: str, entorno: dict | None = None) -> str:
    return subprocess.run(["uv", "run", "--quiet", "python", "-c", codigo], cwd=copia, capture_output=True, text=True,
                          check=True, env={**os.environ, **(entorno or {})}).stdout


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
    return json.loads(python(copia, codigo))


def ids_de_preguntas(carpeta: Path) -> list[str]:
    return [l.split("id:")[1].strip() for l in (carpeta / "preguntas.yaml").read_text(encoding="utf-8").splitlines()
            if l.strip().startswith("- id:")]


def inspeccionar_bien(copia: Path, modulo: str, nombre: str, como: str | None = None, una_mal: bool = False,
                      entorno: dict | None = None) -> None:
    """Contesta `entreno inspeccionar` con las respuestas exactas por stdin (y, si una_mal, falla una al primer intento)."""
    semilla = 4242
    correr(copia, "datos", como or nombre, "--semilla", str(semilla), entorno=entorno)
    respuestas = respuestas_exactas(copia, nombre, semilla)
    textos = [como_texto(respuestas[p]) for p in ids_de_preguntas(copia / EJ_TODO / modulo / nombre)]
    entrada = "\n".join((["no sé"] if una_mal else []) + textos) + "\n"
    proceso = correr(copia, "inspeccionar", como or nombre, "--semilla", str(semilla), entrada=entrada, entorno=entorno)
    esperar(f"inspeccionar {nombre}", proceso, 0)
    if "Todas bien" not in proceso.stdout:
        fallas.append(f"inspeccionar {nombre} no dijo «Todas bien»")
        print(proceso.stdout[-1500:])


def datos_cuadran(copia: Path, modulo: str, nombre: str, entorno: dict | None = None) -> None:
    """Las pruebas de datos de un ejercicio Inspecciona o Predice, con varias semillas."""
    for semilla in (1, 2, 3, 77):
        codigo = (f"from entreno import catalogo; ej = catalogo.buscar('{nombre}'); "
                  f"print(catalogo.preparar(ej, {semilla}))")
        datos = python(copia, codigo, entorno).strip()
        carpeta = copia / EJ_TODO / modulo / nombre
        proceso = subprocess.run(["uv", "run", "--quiet", "python", "-m", "entreno.correr", str(carpeta), str(semilla), datos,
                                  str(carpeta / "solucion")], cwd=copia, capture_output=True, text=True)
        resultados = [json.loads(l) for l in proceso.stdout.splitlines() if l.startswith("{")]
        ok = bool(resultados) and all(r["ok"] for r in resultados)
        print(f"  {'✓' if ok else '✗'} datos de {nombre}, semilla {semilla}", flush=True)
        if not ok:
            fallas.append(f"datos de {nombre} {semilla}")
            print(proceso.stdout[-1500:], proceso.stderr[-1500:])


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
    antes = json.loads((copia / "taller" / "progreso.json").read_text())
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
        cierto("la API sin token: 403", pedir("/api/semana")[0] == 403 and pedir("/api/revisar", {"id": "06"})[0] == 403)
        cierto("otro Host (DNS rebinding): 403", pedir("/", host="evil.example:80")[0] == 403
               and pedir("/api/semana", token=token, host="evil.example:80")[0] == 403)

        codigo, semana = pedir("/api/semana", token=token)
        cierto("GET /api/semana: 11 ejercicios con estado", codigo == 200 and len(semana["ejercicios"]) == 11
               and all(e["estado"] in ("paso", "fallo", "pendiente") for e in semana["ejercicios"]), semana)
        cierto("la semana 0 es solo de terminal: cada ejercicio dice su área y su tema",
               semana["semana"] == 0 and "Terminal I" in semana["titulo"]
               and all(e["area"] == "Terminal" and e["tema"] and e["semana"] == 0 for e in semana["ejercicios"]), semana)
        cierto("están los tipos nuevos: Repara y De memoria",
               {"Repara", "De memoria"} <= {e["tipo_nombre"] for e in semana["ejercicios"]}, semana)
        codigo, detalle = pedir("/api/ejercicio?id=06", token=token)
        cierto("GET /api/ejercicio: el enunciado sin encabezado y la ruta de solucion/",
               codigo == 200 and detalle["enunciado"].startswith("# 06") and detalle["solucion"].endswith("solucion"), detalle)
        codigo, detalle = pedir("/api/ejercicio?id=09", token=token)
        cierto("un Repara dice cuál es su archivo de partida (roto.sh)", codigo == 200 and detalle["con_bug"] == ["roto.sh"], detalle)
        cierto("un ejercicio de una semana cerrada no se abre", pedir("/api/ejercicio?id=02-grep-504", token=token)[0] == 400)

        codigo, revision = pedir("/api/revisar", {"id": "06", "semillas": [11, 12]}, token)
        cierto("POST /api/revisar con la referencia: pasa con 2 semillas", codigo == 200 and revision["ok"]
               and len(revision["semillas"]) == 2 and all(p["ok"] for s in revision["semillas"] for p in s["pruebas"]), revision)
        (copia / EJ / "05-comodines" / "solucion" / "comando.sh").write_text("echo nada\n")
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

        codigo, item = pedir("/api/predecir/item", {"id": "02", "numero": 1}, token)
        cierto("POST /api/predecir/item da el comando", codigo == 200 and "cd .." in item["codigo"], item)
        dias = "2026-11-02\n2026-11-03"
        codigo, resultado = pedir("/api/predecir/responder", {"id": "02", "numero": 1, "prediccion": dias}, token)
        cierto("POST /api/predecir/responder: acierto, salida y racha", codigo == 200 and resultado["acierto"]
               and resultado["salida"].strip() == dias and resultado["racha"] >= 1, resultado)
        cierto("responder sin pedir el comando antes: 400",
               pedir("/api/predecir/responder", {"id": "02", "numero": 1, "prediccion": dias}, token)[0] == 400)

        codigo, entrada = pedir("/api/bitacora", {"texto": "desde la página", "id": "06"}, token)
        _, recientes = pedir("/api/bitacora", token=token)
        cierto("bitácora desde la página: BITACORA.md y la lista", codigo == 200 and recientes["entradas"][0]["texto"] == "desde la página"
               and "desde la página" in (copia / "BITACORA.md").read_text())
        resumen = json.loads((copia / "taller" / "progreso.json").read_text())
        cierto("progreso.json suma lo de la página", resumen["predicciones"]["total"] == antes["predicciones"]["total"] + 1
               and len(resumen["bitacora"]) == len(antes["bitacora"]) + 1,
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
        todos = sorted(p for p in (copia / EJ_TODO).glob("*/*") if p.is_dir())
        cierto("la semana 0 trae 10 ejercicios y el reto del sábado", len(ejercicios) == 11, ejercicios)
        cierto("ningún nombre de ejercicio se repite entre semanas (datos/ va por nombre)",
               len({p.name for p in todos}) == len(todos), [p.name for p in todos])

        print("\n1. solucion/ vacía: todo falla, y las semanas que siguen están cerradas")
        for nombre in ejercicios:
            esperar(f"revisar {nombre} vacío", correr(copia, "revisar", nombre, "--semillas", semillas), 1)
        codigo = ("import json; from entreno import acciones; "
                  "print(json.dumps([e['estado'] for e in acciones.estado_semana()['ejercicios']]))")
        estados = json.loads(python(copia, codigo))
        cierto("el tablero de la página los marca «fallo»", estados == ["fallo"] * len(ejercicios), estados)
        for nombre in ("02-grep-504", "01-uv-lock", "ver"):
            proceso = correr(copia, "revisar", nombre)
            esperar(f"revisar {nombre}: semana cerrada", proceso, 2)
            cierto(f"… y dice que {nombre} todavía no está abierta", "no está abierta" in " ".join(proceso.stdout.split()), proceso.stdout[-400:])
        proceso = correr(copia, "hoy")
        cierto("hoy no enseña ejercicios de Python ni de la semana 1",
               "uv-lock" not in proceso.stdout and "grep-504" not in proceso.stdout and "Terminal I" in proceso.stdout,
               proceso.stdout[-1500:])

        print("\n2. con_bug y roto tal cual: fallan")
        for nombre, archivo, destino in [("07-bug-conteo", "con_bug.sh", "comando.sh"), ("09-repara-ordenar", "roto.sh", "ordenar.sh")]:
            shutil.copy(copia / EJ / nombre / archivo, copia / EJ / nombre / "solucion" / destino)
            esperar(f"revisar {nombre} con {archivo}", correr(copia, "revisar", nombre, "--semillas", semillas), 1)
        (copia / EJ / "07-bug-conteo" / "solucion" / "comando.sh").write_text("find subidas -type f -name '*.mp4' | wc -l\n")
        proceso = correr(copia, "revisar", "07", "--semillas", semillas)
        esperar("revisar 07 con solo las comillas arregladas", proceso, 1)
        cierto("… y avisa que faltan los .MP4", ".MP4" in proceso.stdout, proceso.stdout[-600:])
        (copia / EJ / "10-de-memoria" / "solucion" / "comandos.sh").write_text("head -n 4 publicaciones.csv\necho pendiente\n")
        proceso = correr(copia, "revisar", "10", "--semillas", semillas)
        esperar("revisar 10 con 2 líneas en vez de 6", proceso, 1)

        print("\n3. la referencia: pasa")
        interactivos = ("01-mapa-subidas", "02-predice-rutas", "03-csv-a-ojo")
        for origen in sorted((AQUI / EJ).glob("*/solucion/*")):
            shutil.copy(origen, copia / origen.relative_to(AQUI))
        for nombre in ejercicios:
            if nombre not in interactivos:
                esperar(f"revisar {nombre}", correr(copia, "revisar", nombre, "--semillas", semillas), 0)
        antes = sorted(p.name for p in (copia / "datos" / "09-repara-ordenar" / "semilla-101").iterdir())
        cierto("revisar 09 no revuelve la carpeta de datos (corre sobre una copia)", antes == ["recibido"], antes)

        print("\n4. inspeccionar y predecir de punta a punta")
        for nombre in ejercicios:
            if (copia / EJ / nombre / "preguntas.yaml").exists() and ids_de_preguntas(copia / EJ / nombre):
                inspeccionar_bien(copia, "00-terminal-1", nombre, como="entrega" if nombre == "sab-entrega" else None,
                                  una_mal=nombre == "01-mapa-subidas")
        proceso = correr(copia, "inspeccionar", "04", "--semilla", "7", entrada="0\n0\n0\n0\n0\n0\n")
        esperar("inspeccionar 04 con respuestas malas (termina, no pasa)", proceso, 0)
        if "era:" not in proceso.stdout:
            fallas.append("inspeccionar con respuestas malas no enseñó la respuesta")
        proceso = correr(copia, "predecir", "02", entrada="2026-11-02\n2026-11-03\n" + "\n" * 60)
        esperar("predecir 02", proceso, 0)
        if "✓ exacto" not in proceso.stdout or "Racha" not in proceso.stdout:
            fallas.append("predecir 02 no reconoció el acierto o no dio la racha")
            print(proceso.stdout[-2000:])
        for nombre in interactivos:
            esperar(f"revisar {nombre}", correr(copia, "revisar", nombre), 0)
        esperar("bitacora", correr(copia, "bitacora", "me costó el orden de -delete", "-e", "entrega"), 0)
        resumen = json.loads((copia / "taller" / "progreso.json").read_text())
        if resumen["predicciones"]["total"] != 8 or len(resumen["bitacora"]) != 1:
            fallas.append("progreso.json no refleja las predicciones o la bitácora")
        for nombre in ("03-csv-a-ojo", "04-muestra-log", "05-comodines", "06-find-pesados", "08-du-por-dia", "09-repara-ordenar"):
            proceso = correr(copia, "predecir", nombre, entrada="\n" * 60)
            esperar(f"predecir {nombre} (corre de punta a punta)", proceso, 0)

        print("\n5. las pruebas de datos de Inspecciona y Predice")
        for nombre in interactivos:
            datos_cuadran(copia, "00-terminal-1", nombre)

        print("\n6. todo junto")
        esperar("revisar --todos", correr(copia, "revisar", "--todos", "--semillas", "909"), 0)
        proceso = correr(copia, "hoy")
        esperar("hoy al final", proceso, 0)
        cierto("hoy dice que sigue Terminal II", "Terminal II" in proceso.stdout, proceso.stdout[-600:])
        proceso = correr(copia, "datos", "09", "--rehacer")
        esperar("datos 09 --rehacer", proceso, 0)

        print("\n7. la página local (entreno ui) por HTTP")
        probar_ui(copia)

        print("\n8. lo movido a las semanas 1 y 5, con todas las semanas abiertas")
        abierto = TODO_ABIERTO
        for nombre, archivo, destino in [("05-python/04-bug-por-publicacion", "con_bug.py", "por_publicacion.py"),
                                         ("01-terminal-2/09-bug-xargs", "con_bug.sh", "comando.sh")]:
            shutil.copy(copia / EJ_TODO / nombre / archivo, copia / EJ_TODO / nombre / "solucion" / destino)
            esperar(f"revisar {nombre} con el bug", correr(copia, "revisar", nombre.split("/")[1], "--semillas", semillas, entorno=abierto), 1)
        (copia / EJ_TODO / "05-python" / "02-pathlib-videos" / "solucion" / "videos.py").write_text(
            "from pathlib import Path\n\ndef listar_videos(carpeta):\n    d = Path(carpeta)\n    return []\n")
        proceso = correr(copia, "revisar", "02-pathlib-videos", "--semillas", semillas, entorno=abierto)
        esperar("revisar 02-pathlib-videos con `d` (nombres malos)", proceso, 1)
        if "`d`" not in proceso.stdout:
            fallas.append("el mensaje de nombres no menciona `d`")
        for modulo in ("01-terminal-2", "05-python"):
            for origen in sorted((AQUI / EJ_TODO / modulo).glob("*/solucion/*")):
                shutil.copy(origen, copia / origen.relative_to(AQUI))
        shutil.copy(AQUI / "ver" / "ver.py", copia / "ver" / "ver.py")
        for nombre in ("02-grep-504", "07-jq-baja-confianza", "09-bug-xargs", "02-pathlib-videos", "04-bug-por-publicacion",
                       "06-resumen-subidas", "sab-ver"):
            esperar(f"revisar {nombre}", correr(copia, "revisar", nombre, "--semillas", semillas, entorno=abierto), 0)
        inspeccionar_bien(copia, "05-python", "01-uv-lock", una_mal=True, entorno=abierto)
        inspeccionar_bien(copia, "05-python", "sab-ver", como="ver", entorno=abierto)
        inspeccionar_bien(copia, "01-terminal-2", "02-grep-504", entorno=abierto)
        proceso = correr(copia, "predecir", "05-predice-tuberias", entrada="2\n" + "\n" * 60, entorno=abierto)
        esperar("predecir 05-predice-tuberias", proceso, 0)
        if "✓ exacto" not in proceso.stdout:
            fallas.append("predecir 05-predice-tuberias no reconoció el acierto")
        proceso = correr(copia, "predecir", "01-uv-lock", entrada="\n" * 60, entorno=abierto)
        esperar("predecir 01-uv-lock", proceso, 0)
        for nombre in ("01-uv-lock", "05-predice-tuberias"):
            esperar(f"revisar {nombre}", correr(copia, "revisar", nombre, entorno=abierto), 0)
        datos_cuadran(copia, "05-python", "01-uv-lock", abierto)
        datos_cuadran(copia, "01-terminal-2", "05-predice-tuberias", abierto)
        esperar("hoy con la semana 1 abierta", correr(copia, "hoy", entorno={"ENTRENO_SEMANA_ABIERTA": "1"}), 0)

        print("\n9. un historial de antes del reorden se pasa a los ids nuevos")
        codigo = (
            "import json, sqlite3; from entreno import historial\n"
            "c = sqlite3.connect(historial.BASE)\n"
            "c.execute(\"DELETE FROM estado WHERE clave='orden'\")\n"
            "c.execute(\"DELETE FROM intentos WHERE ejercicio LIKE '%uv-lock'\")\n"
            "c.execute(\"INSERT INTO intentos (fecha, ejercicio, accion, semillas, ok, detalle) VALUES ('2026-12-19T01:31:32-06:00', '00-arranque/01-uv-lock', 'revisar', '', 1, '')\")\n"
            "c.execute(\"INSERT INTO respuestas (fecha, ejercicio, semilla, pregunta, respuesta, correcta, acierto) VALUES ('2026-12-19T00:24:51-06:00', '00-arranque/01-uv-lock', 416, 'directas', '5', '3', 0)\")\n"
            "c.execute(\"INSERT INTO predicciones (fecha, ejercicio, item, prediccion, salida, acierto) VALUES ('2026-12-19T01:40:00-06:00', '00-arranque/06-predice-terminal', 1, '3', '2', 0)\")\n"
            "c.execute(\"INSERT INTO bitacora (fecha, ejercicio, texto) VALUES ('2026-12-19T01:45:00-06:00', '00-arranque/04-find-pesados', 'vieja')\")\n"
            "c.commit(); c.close()\n"
            "pasados = historial.pasados()\n"
            "with historial.conectar() as c:\n"
            "    viejos = sum(c.execute(f\"SELECT COUNT(*) FROM {t} WHERE ejercicio LIKE '00-arranque/%'\").fetchone()[0] for t in historial.TABLAS_CON_EJERCICIO)\n"
            "    resp = c.execute(\"SELECT COUNT(*) FROM respuestas WHERE ejercicio='05-python/01-uv-lock' AND semilla=416\").fetchone()[0]\n"
            "    pred = c.execute(\"SELECT COUNT(*) FROM predicciones WHERE ejercicio='01-terminal-2/05-predice-tuberias' AND prediccion='3'\").fetchone()[0]\n"
            "    bit = c.execute(\"SELECT COUNT(*) FROM bitacora WHERE ejercicio='00-terminal-1/06-find-pesados' AND texto='vieja'\").fetchone()[0]\n"
            "print(json.dumps({'viejos': viejos, 'pasado': '05-python/01-uv-lock' in pasados, 'resp': resp, 'pred': pred, 'bit': bit}))\n")
        migrado = json.loads(python(copia, codigo))
        cierto("no queda ninguna fila con el id viejo y cada una cuenta bajo su id nuevo",
               migrado == {"viejos": 0, "pasado": True, "resp": 1, "pred": 1, "bit": 1}, migrado)

        print("\n10. el README no trae comandos con comentario al final")
        dentro, malos = False, []
        for linea in (copia / "README.md").read_text(encoding="utf-8").splitlines():
            if linea.strip().startswith("```"):
                dentro = not dentro
            elif dentro and re.search(r"\S\s+#\s", linea):
                malos.append(linea.strip())
        cierto("ningún bloque de comandos trae «comando   # comentario»", not malos, malos)

    print("\n" + ("TODO BIEN" if not fallas else f"FALLAS ({len(fallas)}): " + "; ".join(fallas)))
    return 0 if not fallas else 1


if __name__ == "__main__":
    sys.exit(main())
