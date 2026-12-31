# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hoja rápida de Git y GitHub Actions.

Cada tarjeta corre de verdad sobre un repo chico de Alba (`gateway`) y un `origin` local (`origin.git`, un repo «bare»), que
este script arma con fechas y autores fijos: por eso los hashes salen iguales cada vez. No lee tu configuración de git ni
toca GitHub. Los workflows se revisan con actionlint (Docker, imagen rhysd/actionlint:1.7.12).

    uv run generar.py              # ver las opciones en tools/hoja_rapida.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import Hoja  # noqa: E402

ACTIONLINT = "rhysd/actionlint:1.7.12"
UMBRAL = "d0dcb17"      # el commit que dejó el umbral en 0.06: crear_mundo revisa que siga siendo este

ENTORNO = {
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true",
    "GIT_AUTHOR_NAME": "Ana", "GIT_AUTHOR_EMAIL": "ana@alba.test", "GIT_AUTHOR_DATE": "2026-11-20T10:00:00Z",
    "GIT_COMMITTER_NAME": "Ana", "GIT_COMMITTER_EMAIL": "ana@alba.test", "GIT_COMMITTER_DATE": "2026-11-20T10:00:00Z",
    "BASH_ENV": "./.entrar.sh",   # cada tarjeta empieza parada en gateway/
}

# Lo que se carga antes de cada tarjeta: entra al repo, pone actionlint en el PATH y define a Beto, que empuja a origin
ENTRAR = r"""
if [ -d gateway/.git ]; then
  export PATH="$PWD/.bin:$PATH"
  cd gateway
fi
beto() {   # beto <rama> <mensaje> <comando que cambia algo>: otra persona sube un commit a origin
  git clone -q -b "$1" ../origin.git ../.beto
  ( cd ../.beto; eval "$3"; git add -A
    GIT_AUTHOR_NAME=Beto GIT_AUTHOR_EMAIL=beto@alba.test GIT_COMMITTER_NAME=Beto GIT_COMMITTER_EMAIL=beto@alba.test \
      git commit -qm "$2"; git push -q origin "$1" )
  rm -rf ../.beto
}
cambia() { perl -pi -e "$1" "$2"; }   # cambia un archivo sin que se vea
"""

SHIM = f"""#!/bin/sh
exec docker run --rm -v "$PWD:/repo" -w /repo {ACTIONLINT} -no-color "$@"
"""

MUNDO = r"""
set -e
cambia() { perl -pi -e "$1" "$2"; }
commit() {   # commit <Autor> <día> <mensaje>
  correo="$(echo "$1" | tr 'AB' 'ab')@alba.test"
  git add -A
  GIT_AUTHOR_NAME=$1 GIT_AUTHOR_EMAIL=$correo GIT_AUTHOR_DATE="$2T10:00:00Z" \
  GIT_COMMITTER_NAME=$1 GIT_COMMITTER_EMAIL=$correo GIT_COMMITTER_DATE="$2T10:00:00Z" git commit -qm "$3"
}
git init -q --bare -b main origin.git
git init -q -b main gateway
cd gateway
git remote add origin ../origin.git
mkdir app tests
cat > README.md <<'FIN'
# gateway
Recibe la foto de una publicación y le pregunta al clasificador.
FIN
printf 'fastapi==0.120.0\npytest==9.0.0\n' > requirements.txt
printf '__pycache__/\n.venv/\n*.onnx\n' > .gitignore
cat > app/config.py <<'FIN'
CLASIFICADOR = "http://clasificador:9000"
MODELO = "v3"

# abajo de esto, la foto la revisa una persona
UMBRAL = 0.60

# segundos
TIMEOUT = 5.0
FIN
cat > app/decidir.py <<'FIN'
from app.config import UMBRAL


def decidir(etiqueta, prob):
    return etiqueta if prob >= UMBRAL else "revisar"
FIN
cat > app/main.py <<'FIN'
# gateway: recibe la foto
from fastapi import FastAPI

app = FastAPI(title="gateway")


@app.get("/")
def inicio():
    return {"servicio": "gateway"}


@app.get("/health")
def health():
    return {"ok": True}
FIN
commit Ana 2026-11-02 "gateway: primera versión"
cambia 's/5\.0/2.0/' app/config.py
commit Beto 2026-11-04 "config: timeout de 2 s"
cat > tests/test_umbral.py <<'FIN'
import sys

sys.path.insert(0, ".")
from app.decidir import decidir


def test_foto_dudosa():
    assert decidir("Guitarras", 0.30) == "revisar"


if __name__ == "__main__":
    if decidir("Guitarras", 0.30) != "revisar":
        sys.exit("FALLA: la foto dudosa pasó sin revisión")
    print("PASA")
FIN
commit Ana 2026-11-06 "tests: la foto dudosa se revisa"
GIT_COMMITTER_DATE=2026-11-06T12:00:00Z git tag -a v1.0.0 -m "primera versión en producción"
printf 'FROM python:3.13-slim\nCOPY . /app\n' > Dockerfile
commit Beto 2026-11-10 "docker: imagen del gateway"

git switch -q -c modelo-v4
cambia 's/"v3"/"v4"/' app/config.py
commit Ana 2026-11-11 "config: usa el modelo v4"
cambia 's/"gateway"\}/"gateway", "modelo": MODELO}/; s/^(from fastapi.*)$/$1\n\nfrom app.config import MODELO/' app/main.py
commit Ana 2026-11-12 "main: dice qué modelo usa"

git switch -q -c umbral-joyeria main
cambia 's/0\.60/0.75/' app/config.py
commit Ana 2026-11-12 "config: umbral más alto para joyería"

git switch -q main
cambia 's/0\.60/0.06/' app/config.py
commit Beto 2026-11-13 "config: ajusta el umbral"
printf '\n## Correr\nuvicorn app.main:app --port 8000\n' >> README.md
commit Ana 2026-11-16 "readme: cómo correrlo"
cambia 's/0\.120\.0/0.121.0/' requirements.txt
commit Beto 2026-11-18 "requirements: sube fastapi"

git push -q -u origin main v1.0.0
git push -q -u origin modelo-v4
git remote set-head origin main 2>/dev/null
# el PR 12 lo abrió Beto: GitHub lo guarda en refs/pull/12/head
git switch -q -c salud
cambia 's/"ok": True/"ok": True, "version": "1.1.0"/' app/main.py
commit Beto 2026-11-19 "health: agrega la versión"
git push -q origin salud:refs/pull/12/head
git switch -q main
git branch -q -D salud

"""


def crear_mundo(raiz: Path) -> None:
    raiz.mkdir(parents=True)
    (raiz / ".entrar.sh").write_text(ENTRAR, encoding="utf-8")
    (raiz / ".bin").mkdir()
    shim = raiz / ".bin" / "actionlint"
    shim.write_text(SHIM, encoding="utf-8")
    shim.chmod(0o755)
    entorno = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin", "HOME": os.environ["HOME"], "LC_ALL": "en_US.UTF-8", "TZ": "UTC", **ENTORNO}
    subprocess.run(["/bin/bash", "-c", MUNDO], cwd=raiz, env=entorno, check=True)
    sha = subprocess.run(["git", "log", "--format=%h", "--grep=ajusta el umbral"], cwd=raiz / "gateway", env=entorno,
                         check=True, capture_output=True, text=True).stdout.strip()
    if sha != UMBRAL:
        raise SystemExit(f"cambió el hash del commit del umbral: ahora es {sha}; actualiza UMBRAL")


def versiones() -> list[str]:
    def linea(*orden: str) -> str:
        return subprocess.run(orden, capture_output=True, text=True).stdout.splitlines()[0].strip()
    return [f"{linea('git', '--version')}, sin configuración propia, en una Mac con Apple Silicon.",
            f"actionlint {linea('docker', 'run', '--rm', ACTIONLINT, '-version')} (Docker).",
            "Actions al 31 de diciembre de 2026: checkout v7, setup-python v7, cache v6, docker/login-action v4, docker/build-push-action v7, aws-actions/configure-aws-credentials v6."]


LINT = 'actionlint {} && echo "sin errores"'
TESTS_YML = ".github/workflows/tests.yml"
IMAGEN_YML = ".github/workflows/imagen.yml"

SECCIONES = [
    {
        "id": "diario",
        "titulo": "El día a día",
        "corto": "Diario",
        "que": "Un cambio pasa por tres lugares: tus archivos en disco, el staging (lo que entra al próximo commit) y el commit (la foto guardada).",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "¿Qué cambié desde el último commit?",
                "fn": "git status",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; echo 'Puerto 8000.' >> README.md; git add README.md; echo 'P-1001' > pruebas.txt",
                "cmd": "git status -sb",
                "params": [("-s", "corto: una línea por archivo"), ("-b", "agrega tu rama y contra cuál se compara"),
                           ("M a la izquierda", "ya está en staging: entra al próximo commit"),
                           ("M a la derecha", "cambió en disco, pero el commit no lo lleva"), ("??", "archivo nuevo que git todavía no sigue")],
                "ojo": "No le pregunta nada a GitHub: compara con lo que bajaste en tu último git fetch.",
            },
            {
                "titulo": "Ver las líneas que cambiaste",
                "fn": "git diff",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py",
                "cmd": "git diff",
                "params": [("-", "la línea como estaba"), ("+", "la línea como quedó"), ("@@ -5,4 +5,4 @@", "en qué parte del archivo: desde la línea 5, 4 líneas"),
                           ("git diff main modelo-v4", "compara dos ramas")],
                "ojo": "Solo enseña lo que NO está en staging, y nunca los archivos nuevos: después de un git add parece que no cambiaste nada.",
            },
            {
                "titulo": "Escoger qué entra al commit y revisarlo",
                "fn": "git add",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; echo 'Puerto 8000.' >> README.md",
                "cmd": "git add app/config.py\ngit diff --staged --stat\ngit status -s",
                "params": [("git add archivo", "copia al staging el archivo como está ahora"), ("--staged", "el staging contra el último commit: lo que vas a guardar"),
                           ("--stat", "un renglón por archivo, no línea por línea"), ("git add .", "todo lo de esta carpeta, también lo nuevo")],
                "ojo": "Si editas el archivo después del add, el commit lleva la versión vieja (sale MM en status).",
            },
            {
                "titulo": "Meter solo un pedazo de un archivo",
                "fn": "-p",
                "antes": "cambia 's/recibe la foto/recibe una foto/; s/\"ok\": True/\"ok\": 1/' app/main.py",
                "cmd": "printf 'y\\nn\\n' | git add -p",
                "lineas": 11,
                "params": [("-p", "enseña cada pedazo (hunk) y pregunta si entra"), ("y / n", "sí / no"), ("s", "lo parte en pedazos más chicos (sale solo si se puede)"), ("q", "salir"),
                           ("printf 'y\\nn\\n' |", "contesta por ti para esta hoja: tú corre git add -p solo")],
                "ojo": "Después, git status marca el archivo como MM: un pedazo en staging y el otro solo en disco. No pregunta por los archivos nuevos.",
            },
            {
                "titulo": "Guardar la foto: el commit",
                "fn": "git commit",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; git add app/config.py",
                "cmd": "git commit -m \"config: timeout de 3 s\"\ngit log --oneline -2",
                "params": [("-m", "el mensaje: qué cambia y dónde"), ("-am", "agrega antes lo que cambió, pero no los archivos nuevos"),
                           ("[main …]", "la rama y el hash: el nombre único del commit, abreviado a 7 letras y números")],
                "ojo": "Un commit solo existe en tu máquina hasta el git push.",
            },
            {
                "titulo": "La historia y las ramas, dibujadas",
                "fn": "git log",
                "cmd": "git log --oneline --graph --all --decorate",
                "params": [("--oneline", "un renglón por commit"), ("--graph", "dibuja por dónde se separan las ramas"), ("--all", "todas las ramas, no solo la tuya"),
                           ("--decorate", "nombres de ramas y tags (en la terminal ya sale solo)"), ("HEAD", "donde estás ahora")],
                "ojo": "origin/main es tu última copia de la rama de GitHub, no la rama en vivo. Se sale de una lista larga con q.",
            },
        ],
    },
    {
        "id": "ramas",
        "titulo": "Ramas: separar, juntar y resolver conflictos",
        "corto": "Ramas",
        "que": "Una rama es una etiqueta que avanza con cada commit, no una copia del proyecto. Se trabaja en una rama y se junta con main.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "Crear una rama y pasarte a ella",
                "fn": "git switch",
                "cmd": "git switch -c timeout-3s\ngit branch -vv",
                "params": [("-c", "la crea desde donde estás y te pasa"), ("git switch main", "cambia a una que ya existe"), ("git switch -", "regresa a la anterior"),
                           ("branch -vv", "todas, con su rama remota entre corchetes"), ("*", "en la que estás")],
                "ojo": "Lo que no has guardado en un commit viaja contigo; si choca con la otra rama, git no te deja pasar. git checkout -b es la forma vieja.",
            },
            {
                "titulo": "Juntar una rama con main",
                "fn": "git merge",
                "cmd": "git merge modelo-v4\ngit log --oneline --graph -4",
                "params": [("git merge rama", "trae esa rama a la rama donde estás"), ("ort", "el método que usa git; no hay que escogerlo"),
                           ("--no-ff", "crea el commit de merge aunque no haga falta"), ("git branch -d modelo-v4", "borra la rama ya juntada")],
                "ojo": "Primero ponte en la rama que recibe (git switch main). Al revés, main no se entera.",
            },
            {
                "titulo": "Un conflicto: las dos ramas cambiaron la misma línea",
                "fn": "git merge",
                "cmd": "git merge umbral-joyeria\nsed -n '5,9p' app/config.py",
                "params": [("<<<<<<< HEAD", "desde aquí, lo que dice tu rama"), ("=======", "la división"), (">>>>>>> umbral-joyeria", "hasta aquí, lo que dice la que entra"),
                           ("git status", "qué archivos faltan de resolver (both modified)"), ("git merge --abort", "cancela y deja todo como antes")],
                "ojo": "No es una falla: git no adivina cuál va. Pregúntale a quien escribió la otra línea.",
            },
            {
                "titulo": "Resolver el conflicto y terminar",
                "fn": "--theirs",
                "antes": "git merge umbral-joyeria > /dev/null || true",
                "cmd": "git restore --theirs app/config.py\ngrep UMBRAL app/config.py\ngit add app/config.py\ngit commit --no-edit",
                "params": [("--theirs", "el archivo como viene en la rama que entra"), ("--ours", "como está en la tuya"),
                           ("a mano", "lo normal: editas el archivo y borras las tres marcas"), ("git add", "le dice a git que ya quedó"), ("--no-edit", "acepta el mensaje que propone git")],
                "ojo": "--theirs toma el archivo completo, no solo la línea en conflicto. En un rebase se voltean: theirs es lo tuyo.",
            },
            {
                "titulo": "Poner tu rama encima de lo último de main",
                "fn": "git rebase",
                "antes": "git switch -q modelo-v4",
                "cmd": "git log --oneline -2\ngit rebase main\ngit log --oneline -3",
                "params": [("git rebase main", "rehace tus commits, uno por uno, después del último de main"), ("--continue", "sigue después de resolver un conflicto"),
                           ("--abort", "cancela y te deja como estabas"), ("git fetch y git rebase origin/main", "si tu main está atrasado: contra lo último de GitHub")],
                "ojo": "Son commits nuevos: fíjate que el hash cambió. Solo en una rama tuya; si ya la habías subido, súbela como en Remotos 6.",
            },
            {
                "titulo": "Guardar a medias para atender otra cosa",
                "fn": "git stash",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py",
                "cmd": "git stash push -m \"timeout a medias\"\ngit stash list\ngit stash pop",
                "params": [("push -m", "guarda tus cambios aparte, con un nombre, y limpia la carpeta"), ("list", "lo que tienes guardado"), ("pop", "lo regresa y lo quita de la lista"),
                           ("-u", "incluye los archivos nuevos")],
                "ojo": "Sin -u, los archivos nuevos se quedan en la carpeta. El stash vive solo en tu máquina: push no lo sube.",
            },
            {
                "titulo": "Dos ramas abiertas al mismo tiempo",
                "fn": "git worktree",
                "cmd": "git worktree add ../gateway-urgente -b urgente\ngit worktree list",
                "params": [("add carpeta", "otra carpeta de trabajo del mismo repo"), ("-b urgente", "con una rama nueva"), ("remove carpeta", "la quita; los commits se quedan")],
                "ojo": "Una rama no puede estar abierta en dos carpetas. Lo que está en .gitignore (.venv, .env, pesos) no aparece en la nueva.",
            },
        ],
    },
    {
        "id": "remotos",
        "titulo": "Remotos: bajar y subir",
        "corto": "Remotos",
        "que": "origin es la copia del equipo en GitHub (aquí, una carpeta ../origin.git). Nada llega ni se va hasta que lo pides.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "¿Qué hay de nuevo en el remoto?",
                "fn": "git fetch",
                "antes": "beto main 'docker: sin caché de pip' 'echo ENV PIP_NO_CACHE_DIR=1 >> Dockerfile'",
                "cmd": "git status -sb\ngit fetch\ngit status -sb\ngit log --oneline main..origin/main",
                "params": [("git fetch", "baja los commits y mueve origin/main; no toca tus archivos"), ("behind 1", "te falta un commit"),
                           ("main..origin/main", "lo que tiene origin/main y main no"), ("--prune", "olvida las ramas que ya borraron allá")],
                "ojo": "Antes del fetch, status no decía nada del commit nuevo: compara con la última copia.",
            },
            {
                "titulo": "Traer lo nuevo y dejar tu commit encima",
                "fn": "--rebase",
                "antes": "beto main 'docker: sin caché de pip' 'echo ENV PIP_NO_CACHE_DIR=1 >> Dockerfile'; cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'",
                "cmd": "git pull --rebase\ngit log --oneline -3",
                "params": [("git pull", "fetch y luego juntar, en un paso"), ("--rebase", "pone tus commits después de los que llegaron"),
                           ("--ff-only", "solo avanza; si hay que mezclar, se detiene"), ("git config pull.rebase true", "para no escribir --rebase cada vez en este repo")],
                "ojo": "Con commits de los dos lados, git pull sin nada se detiene: «Need to specify how to reconcile divergent branches».",
            },
            {
                "titulo": "Subir una rama por primera vez",
                "fn": "-u",
                "antes": "git switch -q -c timeout-3s; cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'",
                "cmd": "git push -u origin timeout-3s\ngit status -sb",
                "params": [("origin", "a qué remoto"), ("timeout-3s", "qué rama"), ("-u", "la conecta (su upstream): después basta git push y git pull")],
                "ojo": "Sin -u la primera vez: «The current branch timeout-3s has no upstream branch».",
            },
            {
                "titulo": "El push rechazado",
                "fn": "git push",
                "antes": "beto main 'docker: sin caché de pip' 'echo ENV PIP_NO_CACHE_DIR=1 >> Dockerfile'; cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'",
                "cmd": "git push",
                "params": [("fetch first", "alguien subió antes que tú y todavía no lo bajas"), ("non-fast-forward", "ya lo bajaste, pero tu rama no lo incluye"),
                           ("git pull --rebase", "la salida normal; corre los tests y otra vez push")],
                "ojo": "No lo arregles con --force: borrarías el commit de la otra persona. Si lo que pasó es que reescribiste tu rama, ve la tarjeta 6.",
            },
            {
                "titulo": "Marcar una versión y subirla",
                "fn": "git tag",
                "cmd": "git tag -a v1.1.0 -m \"modelo v3, fastapi nuevo\"\ngit push origin v1.1.0\ngit tag -n",
                "params": [("tag", "una etiqueta fija sobre un commit: no avanza como la rama"), ("-a -m", "anotado: guarda autor, fecha y mensaje"), ("-n", "la lista, con su mensaje"),
                           ("git describe --tags", "qué tan lejos estás del último tag")],
                "ojo": "git push solo no sube los tags: hay que nombrarlos. No muevas uno que ya subiste.",
            },
            {
                "titulo": "Subir tu rama después de un rebase o un amend",
                "fn": "--force-with-lease",
                "antes": "git switch -q modelo-v4; git rebase -q main",
                "cmd": "git status -sb\ngit push --force-with-lease\ngit status -sb",
                "params": [("ahead 5, behind 2", "tus commits rehechos y los de main; los 2 que «faltan» son los tuyos de antes"),
                           ("--force-with-lease", "reemplaza la rama en GitHub, solo si sigue como en tu último fetch"), ("(forced update)", "la rama vieja se reemplazó")],
                "ojo": "Aquí no hagas git pull: trae de regreso los commits viejos. Solo en una rama tuya, nunca en main. Si acabas de hacer fetch, mira antes qué llegó: ya no te protege.",
            },
        ],
    },
    {
        "id": "deshacer",
        "titulo": "Deshacer sin perder trabajo",
        "corto": "Deshacer",
        "que": "La pregunta que decide todo: ¿ya lo subiste? Si no, puedes reescribir. Si ya, se corrige con un commit nuevo.",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "Tirar los cambios de un archivo",
                "fn": "git restore",
                "antes": "cambia 's/2\\.0/30.0/' app/config.py",
                "cmd": "git status -s\ngit restore app/config.py\ngrep TIMEOUT app/config.py",
                "params": [("git restore archivo", "lo deja como está en staging o en el último commit"), ("--source=v1.0.0", "como estaba en otro commit o tag"), (".", "todo lo de esta carpeta")],
                "ojo": "No hay vuelta: lo que nunca estuvo en un commit ni en el stash no se recupera.",
            },
            {
                "titulo": "Sacar un archivo del staging",
                "fn": "--staged",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; echo 'P-1001' > pruebas.txt; git add .",
                "cmd": "git status -s\ngit restore --staged pruebas.txt\ngit status -s",
                "params": [("--staged", "solo toca el staging; el archivo en disco queda igual"), ("A", "archivo nuevo, ya en staging")],
                "ojo": "Sin --staged hace otra cosa: borra tus cambios en disco.",
            },
            {
                "titulo": "Agregar algo que faltó en el último commit",
                "fn": "--amend",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'; echo 'Espera hasta 3 s.' >> README.md",
                "cmd": "git log --oneline -1\ngit add README.md\ngit commit --amend --no-edit\ngit log --oneline -2",
                "params": [("--amend", "reemplaza el último commit por uno nuevo"), ("--no-edit", "con el mismo mensaje"), ("-m \"…\"", "para cambiar solo el mensaje")],
                "ojo": "Cambia el hash. Si ya lo habías subido, el push normal se rechaza: ve Remotos 6.",
            },
            {
                "titulo": "Volver al commit anterior sin perder cambios",
                "fn": "--soft",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'",
                "cmd": "git reset --soft HEAD~1\ngit status -sb\ngit log --oneline -1",
                "params": [("HEAD~1", "el commit de antes; HEAD~2, dos atrás"), ("--soft", "quita el commit; el cambio queda en staging"),
                           ("(sin nada)", "quita el commit y el staging; el cambio queda en disco"), ("--hard", "quita el commit y borra también el cambio")],
                "ojo": "Solo con commits que no has subido. Con --hard, lo que no estaba en un commit se pierde.",
            },
            {
                "titulo": "Deshacer un commit que ya subiste",
                "fn": "git revert",
                "cmd": f"git revert --no-edit {UMBRAL}\ngrep UMBRAL app/config.py\ngit log --oneline -2",
                "params": [("git revert hash", "un commit nuevo con el cambio al revés; el original sigue en la historia"), ("--no-edit", "acepta el mensaje «Revert …»"),
                           ("-m 1 hash", "si es un commit de merge: conserva el lado de main")],
                "ojo": "Es la forma segura en main, porque nadie pierde historia. Si el CI publica al llegar a main, el revert también regresa producción a como estaba (rollback).",
            },
            {
                "titulo": "Rescatar commits que «desaparecieron»",
                "fn": "git reflog",
                "antes": "cambia 's/2\\.0/3.0/' app/config.py; git commit -qam 'config: timeout de 3 s'; echo 'Espera hasta 3 s.' >> README.md; git commit -qam 'readme: explica el timeout'",
                "cmd": "git reset -q --hard HEAD~2\ngit log --oneline -1\ngit reflog -2\ngit reset --hard HEAD@{1}",
                "params": [("git reflog", "cada lugar donde estuvo HEAD en tu máquina"), ("HEAD@{1}", "donde estabas un movimiento antes"), ("reset --hard", "te lleva a ese commit y borra lo que no esté en uno"), ("git branch rescate hash", "le pone una rama a un commit suelto")],
                "ojo": "Solo rescata commits, y solo en la máquina donde se hicieron. Los que ninguna rama alcanza duran unos 30 días.",
            },
        ],
    },
    {
        "id": "buscar",
        "titulo": "Buscar en la historia",
        "corto": "Buscar",
        "que": "Un test falla y nadie sabe desde cuándo: quién cambió esa línea, en qué commit y cómo estaba antes.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "¿En qué commit entró (o salió) este texto?",
                "fn": "-S",
                "cmd": "git log -S 'UMBRAL = 0.60' --oneline\ngit log -S 'UMBRAL = 0.60' --oneline --all",
                "params": [("-S 'texto'", "commits donde cambió cuántas veces aparece ese texto"), ("--all", "en todas las ramas"), ("-p", "con las líneas que cambiaron"), ("-- app/config.py", "solo en ese archivo")],
                "ojo": "También encuentra un secreto que ya «borraste»: sigue en la historia. Primero cancela esa llave, después limpia.",
            },
            {
                "titulo": "¿Quién cambió esta línea y cuándo?",
                "fn": "git blame",
                "cmd": "git blame -s -L 4,8 app/config.py\ngit log -1 --format='%h %an, %as: %s' d0dcb17",
                "params": [("-L 4,8", "solo de la línea 4 a la 8"), ("-s", "sin autor ni fecha (sin -s salen en cada línea)"), ("^", "la línea viene desde el primer commit"),
                           ("-w", "no cuenta los cambios de puros espacios"), ("git log -1 hash", "el commit de esa línea: hash, autor, fecha y mensaje")],
                "ojo": "Dice quién la tocó al último, que pudo solo darle formato: abre el commit antes de preguntar.",
            },
            {
                "titulo": "Un commit por dentro, o un archivo como estaba",
                "fn": "git show",
                "cmd": f"git show --stat {UMBRAL}\ngit show v1.0.0:app/config.py | grep UMBRAL",
                "params": [("git show hash", "autor, fecha, mensaje y líneas que cambiaron"), ("--stat", "solo los archivos"), ("v1.0.0:ruta", "ese archivo en ese commit, rama o tag")],
                "ojo": "La ruta después de los dos puntos se cuenta desde la raíz del repo, no desde tu carpeta.",
            },
            {
                "titulo": "Encontrar el commit que rompió el test",
                "fn": "git bisect",
                "cmd": "git bisect start HEAD v1.0.0\ngit bisect run python3 tests/test_umbral.py > pasos.txt\ngrep 'first bad' pasos.txt\ngit bisect reset",
                "params": [("start HEAD v1.0.0", "primero uno malo, luego uno bueno"), ("run comando", "prueba solo los de en medio: si sale con 0 es bueno; con 1, malo"),
                           ("reset", "te regresa a donde estabas; sin él te quedas en un commit viejo"), ("125", "el código para decir «este no se puede probar»")],
                "ojo": "El test debe existir en todos esos commits: donde falte, git lo cuenta como malo y señala a otro. Con 1,000 commits son unos 10 intentos.",
            },
        ],
    },
    {
        "id": "github",
        "titulo": "GitHub: el pull request",
        "corto": "PR",
        "que": "Un pull request (PR) propone juntar tu rama con main: ahí viven el cambio, la revisión y los checks, las pruebas que el CI corre solo en cada subida. gh es el programa de GitHub para la terminal.",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "¿Qué va a llevar mi PR?",
                "fn": "origin/main...HEAD",
                "antes": "git switch -q modelo-v4",
                "cmd": "git log --oneline origin/main..HEAD\ngit diff --stat origin/main...HEAD",
                "params": [("origin/main..HEAD", "dos puntos en log: los commits que tienes tú y main no"), ("origin/main...HEAD", "tres puntos en diff: tus cambios desde que te separaste; así lo enseña el PR")],
                "ojo": "Con dos puntos, diff compara las dos puntas: lo nuevo de main sale como si tú lo hubieras borrado.",
            },
            {
                "titulo": "Abrir el PR desde la terminal",
                "fn": "gh pr create",
                "cmd": "git push -u origin timeout-3s\ngh pr create --base main --fill --draft\ngh pr view --web",
                "sin_correr": "crea un PR de verdad en GitHub.",
                "params": [("--fill", "título y descripción, de tus commits"), ("--base main", "contra qué rama"), ("--draft", "borrador: se ve y corre el CI, pero no se puede integrar"),
                           ("--reviewer beto", "pide la revisión"), ("gh pr ready", "le quita lo de borrador")],
                "ojo": "Con conflictos contra main, el CI del PR no corre: resuélvelos primero.",
            },
            {
                "titulo": "Probar el PR de otra persona en tu máquina",
                "fn": "pull/12/head",
                "cmd": "git fetch origin pull/12/head:pr-12\ngit switch pr-12\ngit log --oneline -2",
                "params": [("pull/12/head", "donde GitHub guarda la rama del PR número 12, aunque venga de un fork (una copia del repo)"), (":pr-12", "el nombre de tu rama local"),
                           ("gh pr checkout 12", "lo mismo con gh, y deja la rama conectada")],
                "ojo": "Correrlo es ejecutar código ajeno en tu máquina: léelo antes si no conoces a quien lo mandó.",
            },
            {
                "titulo": "Esperar los checks e integrar",
                "fn": "gh pr merge",
                "cmd": "gh pr checks 12 --watch && gh pr merge 12 --squash --delete-branch",
                "sin_correr": "pide un PR abierto en GitHub.",
                "params": [("checks --watch", "espera a que terminen; si uno falla, sale con error y no integra"), ("--squash", "junta todo el PR en un solo commit de main"),
                           ("--merge / --rebase", "las otras dos formas"), ("--auto", "lo integra solo cuando se cumplan las reglas de main"), ("--delete-branch", "borra la rama, allá y aquí")],
                "ojo": "Si borras la rama a mano después de un squash, git branch -d puede decir «not fully merged»: main tiene un commit nuevo, no los tuyos. Ya integrado, usa -D.",
            },
        ],
    },
    {
        "id": "workflow",
        "titulo": "Un workflow de GitHub Actions",
        "corto": "Workflow",
        "que": "Un YAML en .github/workflows/ dice qué correr y cuándo. Cada job usa una máquina limpia (runner); adentro, los pasos van en orden.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Correr los tests en cada PR",
                "fn": "jobs",
                "archivo": TESTS_YML,
                "yaml": """
                    on:
                      pull_request:
                      push: { branches: [main] }
                    permissions: { contents: read }
                    jobs:
                      tests:
                        runs-on: ubuntu-24.04
                        timeout-minutes: 10
                        steps:
                          - uses: actions/checkout@v7
                          - uses: actions/setup-python@v7
                            with: { python-version: "3.13", cache: pip }
                          - run: pip install -r requirements.txt
                          - run: python -m pytest -q
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("uses", "una action: un paso ya hecho por alguien más"), ("run", "un comando de terminal"), ("permissions", "lo que puede hacer la llave temporal que GitHub le da al job (GITHUB_TOKEN): aquí, solo leer"),
                           ("cache: pip", "guarda lo que baja pip; la llave sale de requirements.txt"), ("timeout-minutes", "sin esto, un job colgado corre hasta 6 horas")],
                "ojo": "Sin el checkout, la máquina está vacía: tu código no aparece solo. actionlint revisa el YAML en tu máquina; no lo corre.",
            },
            {
                "titulo": "Decidir cuándo corre",
                "fn": "pull_request",
                "archivo": TESTS_YML,
                "yaml": """
                    on:
                      pull_request:
                        paths: ["app/**", "tests/**"]
                      push:
                        branches: [main]
                        tags: ["v*"]
                      schedule:
                        - cron: "0 9 * * 1"
                          timezone: "America/Mexico_City"
                      workflow_dispatch:
                    jobs:
                      quien:
                        runs-on: ubuntu-24.04
                        steps:
                          - run: echo "me disparó ${{ github.event_name }}"
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("paths", "solo si el PR toca esos archivos"), ("tags: [\"v*\"]", "también al subir un tag como v1.1.0"), ("cron", "minuto, hora, día, mes y día de la semana: lunes a las 9:00"), ("timezone", "sin esto, la hora es UTC"),
                           ("workflow_dispatch", "un botón para correrlo a mano")],
                "ojo": "schedule solo corre desde la rama principal y puede salir tarde. Un check obligatorio con paths deja el PR esperando si no toca esos archivos.",
            },
            {
                "titulo": "Un job que espera a otro",
                "fn": "needs",
                "archivo": TESTS_YML,
                "yaml": """
                    on: push
                    jobs:
                      tests:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - run: python3 tests/test_umbral.py
                      imagen:
                        needs: tests
                        if: github.ref == 'refs/heads/main'
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - run: docker build -t gateway .
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("needs: tests", "empieza cuando tests termina bien"), ("if", "la condición; aquí, solo en main"), ("needs: [a, b]", "espera a varios")],
                "ojo": "Sin needs, los jobs corren a la vez. Cada uno es otra máquina: los archivos no pasan de uno a otro (para eso, upload-artifact).",
            },
            {
                "titulo": "Probar varias versiones a la vez",
                "fn": "matrix",
                "archivo": TESTS_YML,
                "yaml": """
                    on: pull_request
                    jobs:
                      tests:
                        strategy:
                          fail-fast: false
                          matrix:
                            python: ["3.12", "3.13"]
                            modelo: [v3, v4]
                        runs-on: ubuntu-24.04
                        env: { MODELO: "${{ matrix.modelo }}" }
                        steps:
                          - uses: actions/checkout@v7
                          - uses: actions/setup-python@v7
                            with: { python-version: "${{ matrix.python }}" }
                          - run: python tests/test_umbral.py
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("matrix", "un job por combinación: 2 × 2 = 4"), ("${{ matrix.python }}", "el valor que le tocó a este job"), ("\"3.12\"", "la versión va entre comillas: 3.10 sin ellas es el número 3.1"), ("fail-fast: false", "si uno falla, los demás terminan")],
                "ojo": "Con fail-fast (así viene), el primer rojo cancela a los demás y no sabes si fallaban todos.",
            },
            {
                "titulo": "No bajar el modelo en cada corrida",
                "fn": "actions/cache",
                "archivo": TESTS_YML,
                "yaml": """
                    on: push
                    jobs:
                      tests:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - uses: actions/cache@v6
                            with:
                              path: ~/.cache/huggingface
                              key: modelo-${{ hashFiles('app/config.py') }}
                              restore-keys: modelo-
                          - run: python3 tests/test_umbral.py
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("path", "la carpeta que guarda y regresa"), ("key", "si es igual, la usa; si cambia, guarda una nueva al terminar bien"),
                           ("hashFiles(…)", "una huella del archivo: cambia el archivo, cambia la llave"), ("restore-keys", "si no hay una igual, la más nueva que empiece así")],
                "ojo": "Se borra a los 7 días sin uso, y el límite normal es 10 GB por repo. Un PR ve la caché de main; main no ve la de un PR.",
            },
            {
                "titulo": "Cancelar la corrida vieja cuando subes otro commit",
                "fn": "concurrency",
                "archivo": TESTS_YML,
                "yaml": """
                    on: pull_request
                    concurrency:
                      group: tests-${{ github.ref }}
                      cancel-in-progress: true
                    jobs:
                      tests:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - run: python3 tests/test_umbral.py
                    """,
                "correr": LINT.format(TESTS_YML),
                "params": [("group", "solo corre uno por grupo; aquí, uno por PR"), ("cancel-in-progress: true", "el nuevo cancela al que va corriendo"), ("github.ref", "la rama o el PR que lo disparó")],
                "ojo": "En un job que despliega va en false: cancelarlo a la mitad deja producción sin confirmar.",
            },
        ],
    },
    {
        "id": "secretos",
        "titulo": "Secretos, OIDC y publicar la imagen",
        "corto": "Publicar",
        "que": "Al llegar a main se construye la imagen del gateway y se sube con el hash del commit. Las llaves nunca van en el YAML.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "Usar un secreto en un paso",
                "fn": "secrets.HF_TOKEN",
                "archivo": IMAGEN_YML,
                "yaml": """
                    on: push
                    jobs:
                      modelo:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - name: Bajar el modelo
                            env:
                              HF_TOKEN: ${{ secrets.HF_TOKEN }}
                            run: ./bajar-modelo.sh
                    """,
                "correr": LINT.format(IMAGEN_YML),
                "params": [("gh secret set HF_TOKEN", "lo guarda en el repo; te pide el valor sin enseñarlo"), ("env", "solo este paso lo recibe"), ("vars.NOMBRE", "para lo que no es secreto: región, URL"),
                           ("***", "así sale en el log si algo lo imprime tal cual")],
                "ojo": "Si el nombre está mal o el PR viene de un fork, llega vacío y sin aviso: el error sale después, como un 401.",
            },
            {
                "titulo": "Un tag corto con el hash del commit",
                "fn": "${GITHUB_SHA::7}",
                "cmd": "GITHUB_SHA=$(git rev-parse HEAD)\nGITHUB_OUTPUT=salidas.txt  # en Actions ya vienen los dos\necho $GITHUB_SHA\necho \"tag=${GITHUB_SHA::7}\" >> \"$GITHUB_OUTPUT\"\ncat \"$GITHUB_OUTPUT\"",
                "params": [("GITHUB_SHA", "el hash completo del commit que disparó la corrida"), ("::7", "los primeros 7 caracteres (bash)"), ("$GITHUB_OUTPUT", "archivo donde un paso deja valores para los siguientes"),
                           ("steps.ID.outputs.tag", "así lo lee otro paso; ID es el id: que le pusiste al primero")],
                "ojo": "En un pull_request, GITHUB_SHA es un merge de prueba que no está en tu rama: publica la imagen solo desde main.",
            },
            {
                "titulo": "Construir la imagen y subirla a GitHub",
                "fn": "docker/build-push-action",
                "archivo": IMAGEN_YML,
                "yaml": """
                    on: { push: { branches: [main] } }
                    permissions: { contents: read, packages: write }
                    jobs:
                      imagen:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - id: corto
                            run: echo "tag=${GITHUB_SHA::7}" >> "$GITHUB_OUTPUT"
                          - uses: docker/login-action@8aa5831fb8d48d8f76594c7ddde61ae58019f550 # v4.8.0
                            with: { registry: ghcr.io, username: "${{ github.actor }}", password: "${{ secrets.GITHUB_TOKEN }}" }
                          - uses: docker/build-push-action@c3c9e263c25d99ce0380d002d59b67737d91b0dc # v7.4.0
                            with:
                              context: .
                              push: true
                              tags: "ghcr.io/alba/gateway:${{ steps.corto.outputs.tag }}"
                    """,
                "correr": LINT.format(IMAGEN_YML),
                "params": [("ghcr.io", "el registro de imágenes de GitHub"), ("packages: write", "sin este permiso, el push se rechaza"), ("secrets.GITHUB_TOKEN", "lo crea GitHub en cada job; no lo guardas tú"),
                           ("@8aa5831…", "una action de terceros va con el hash completo: un tag se puede mover")],
                "ojo": "No publiques solo latest: con el hash sabes qué código corre y a cuál regresar.",
            },
            {
                "titulo": "Entrar a AWS sin guardar llaves (OIDC)",
                "fn": "id-token",
                "archivo": IMAGEN_YML,
                "yaml": """
                    on: { push: { branches: [main] } }
                    permissions:
                      contents: read
                      id-token: write
                    jobs:
                      aws:
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: aws-actions/configure-aws-credentials@789683517d297d8e6dae7a179e3ab5483a61a739 # v6.3.3
                            with:
                              role-to-assume: arn:aws:iam::123456789012:role/gateway-ci
                              aws-region: us-east-1
                          - run: aws sts get-caller-identity
                    """,
                "correr": LINT.format(IMAGEN_YML),
                "params": [("OIDC", "GitHub firma un texto que dice qué repo y rama es; AWS lo cambia por credenciales"), ("id-token: write", "permiso para pedir ese texto firmado; no da acceso a nada más"),
                           ("role-to-assume", "el rol de AWS que toma prestado el job"), ("1 hora", "lo que duran esas credenciales si no pides otra cosa")],
                "ojo": "Al escribir permissions, lo que no nombras queda en nada: sin contents: read, el checkout de un repo privado falla.",
            },
            {
                "titulo": "Quién puede tomar ese rol en AWS",
                "fn": "sub",
                "archivo": "confianza.json",
                "json": """
                    {
                      "Effect": "Allow",
                      "Principal": { "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" },
                      "Action": "sts:AssumeRoleWithWebIdentity",
                      "Condition": { "StringEquals": {
                        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                        "token.actions.githubusercontent.com:sub": "repo:alba@1234567/gateway@7654321:ref:refs/heads/main"
                      } }
                    }
                    """,
                "correr": "jq -r '.Condition.StringEquals[]' confianza.json",
                "params": [("aud", "para quién es el texto firmado: AWS"), ("sub", "quién lo pide: repo y rama"), ("@1234567", "los números del dueño y del repo: los llevan los repos creados, renombrados o transferidos después del 15 de julio de 2026"),
                           ("gh api repos/alba/gateway --jq '.owner.id, .id'", "te da esos dos números"),
                           ("repo:alba/gateway:ref:…", "el formato de los repos de antes")],
                "ojo": "Si el job usa environment: produccion, el sub termina en :environment:produccion y no en la rama. Si no coincide: «Not authorized to perform sts:AssumeRoleWithWebIdentity».",
            },
        ],
    },
    {
        "id": "diagnostico",
        "titulo": "El CI está en rojo",
        "corto": "CI en rojo",
        "que": "Primero el log del paso que falló, luego repetirlo en tu máquina. «Process completed with exit code 1» es la consecuencia: la causa está arriba.",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "Ver solo el log de lo que falló",
                "fn": "gh run view",
                "cmd": "gh run list --branch modelo-v4 --limit 3\ngh run view 16012345678 --log-failed\ngh run rerun 16012345678 --failed --debug",
                "sin_correr": "pide un repo con corridas en GitHub.",
                "params": [("run list", "las últimas corridas, con su número"), ("--log-failed", "solo los pasos que fallaron"), ("rerun --failed", "repite los jobs que fallaron, con el mismo commit"),
                           ("--debug", "con más detalle en el log")],
                "ojo": "Si al repetirlo pasa sin cambiar nada, el test es inestable (flaky): repetir lo tapa, no lo arregla.",
            },
            {
                "titulo": "«En mi máquina sí corre»: prueba en un clon limpio",
                "fn": "git clone",
                "antes": "cambia 's/^from app.config.*$/from app.config import UMBRAL\\nfrom app.precios import valida/' app/decidir.py; git commit -qam 'decidir: valida el precio'; printf 'def valida(precio):\\n    return precio > 0\\n' > app/precios.py",
                "cmd": "python3 -c 'import app.decidir' && echo \"aquí sí\"\ngit clone -q . ../limpio && cd ../limpio\npython3 -c 'import app.decidir'",
                "params": [("git clone . ../limpio", "copia solo lo que está en commits, igual que el checkout del CI"), ("git status -s", "en tu carpeta: el archivo que falta sale con ??")],
                "ojo": "Casi siempre es un archivo sin git add, o uno que está en .gitignore.",
            },
            {
                "titulo": "Revisar el YAML antes de subirlo",
                "fn": "actionlint",
                "archivo": TESTS_YML,
                "yaml": """
                    on: push
                    jobs:
                      tests:
                        runs-on: ubuntu-24.04
                        steps:
                          - run: python3 tests/test_umbral.py
                      imagen:
                        needs: test
                        runs-on: ubuntu-24.04
                        steps:
                          - run: docker build -t gateway .
                    """,
                "correr": f"actionlint {TESTS_YML}",
                "params": [("7:3", "línea y columna del error"), ("needs: test", "el job se llama tests"), ("brew install actionlint", "para tenerlo en la Mac")],
                "ojo": "Con un error así, GitHub no corre ningún job: el PR se queda sin checks o con un fallo sin log.",
            },
            {
                "titulo": "¿Qué dice el código de salida?",
                "fn": "$?",
                "cmd": "bash -c 'pyest -q'; echo \"código $?\"\nbash -c 'kill -9 $$'; echo \"código $?\"\npython3 tests/test_umbral.py; echo \"código $?\"",
                "params": [("1", "el programa corrió y falló: un test, un error de Python"), ("127", "no existe ese comando: mal escrito o sin instalar"), ("137", "lo mataron (128 + 9): casi siempre, falta de memoria"),
                           ("5", "en pytest: no encontró ningún test")],
                "ojo": "0 es que salió bien; cualquier otro número pone el paso en rojo.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Comandos y workflows que corren sin error y dejan algo mal. En cada una: ✖ así se ve el problema, ✔ así sí.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "push --force borra el commit de otra persona",
                "fn": "--force",
                "antes": "git switch -q modelo-v4; beto modelo-v4 'readme: explica el modelo v4' 'echo \"Usa el modelo v4.\" >> README.md'; git commit -q --amend -m 'main: dice el modelo'",
                "cmd": "git push --force\ngit log --oneline -3 origin/modelo-v4",
                "bien": "git push --force-with-lease",
                "ojo": "Beto acababa de subir un commit a esa rama: con --force desapareció. --force-with-lease se niega si la rama cambió desde tu último fetch. Haz fetch, mira qué llegó y decide.",
            },
            {
                "titulo": ".gitignore no saca lo que ya está en el repo",
                "fn": ".gitignore",
                "antes": "echo 'CLAVE=una' > .env; git add .env; git commit -qm 'agrega .env'; echo 'CLAVE=otra' > .env",
                "cmd": "echo '.env' >> .gitignore\ngit status -s",
                "bien": "echo '.env' >> .gitignore\ngit rm --cached .env\ngit status -s\nls .env",
                "ojo": "Git sigue los archivos que ya conocía. rm --cached lo saca del repo y lo deja en tu disco. En la historia sigue: si traía una llave, cámbiala.",
            },
            {
                "titulo": "Un commit sin rama se queda suelto",
                "fn": "git switch",
                "cmd": "git switch -q --detach v1.0.0\necho 'Parche.' >> README.md\ngit commit -qam \"readme: parche\"\ngit switch -q main\necho \"en ramas: $(git log --all --oneline --grep 'parche' | wc -l)\"",
                "bien": "git switch -q -c parche v1.0.0\necho 'Parche.' >> README.md\ngit commit -qam \"readme: parche\"\ngit switch -q main\necho \"en ramas: $(git log --all --oneline --grep 'parche' | wc -l)\"",
                "ojo": "Pararte en un tag o en un hash es «detached HEAD»: ninguna rama guarda lo que hagas ahí. Git avisa al salir (aquí -q lo calla). Si ya pasó, búscalo con git reflog y ponle una rama.",
            },
            {
                "titulo": "commit -am deja fuera los archivos nuevos",
                "fn": "-am",
                "antes": "printf 'def valida(precio):\\n    return precio > 0\\n' > app/precios.py; cambia 's/^from app.config.*$/from app.config import UMBRAL\\nfrom app.precios import valida/' app/decidir.py",
                "cmd": "git commit -am \"decidir: valida el precio\"\ngit status -s",
                "bien": "git add app\ngit commit -m \"decidir: valida el precio\"\ngit status -sb",
                "ojo": "El commit usa app/precios.py, pero no lo trae: en tu máquina corre y en el CI truena con ModuleNotFoundError.",
            },
            {
                "titulo": "El checkout del CI trae un solo commit",
                "fn": "--depth",
                "cmd": "git clone -q --depth 1 \"file://$PWD/../origin.git\" ci\ngit -C ci rev-list --count HEAD\ngit -C ci tag",
                "bien": "git clone -q \"file://$PWD/../origin.git\" ci\ngit -C ci rev-list --count HEAD\ngit -C ci tag",
                "params": [("rev-list --count HEAD", "cuántos commits hay"), ("file://", "sin esto, git ignora --depth cuando clonas una carpeta de tu disco")],
                "ojo": "actions/checkout hace lo primero: contar commits, leer tags o comparar con main da un resultado falso. Se arregla con fetch-depth: 0 en su with.",
            },
            {
                "titulo": "Una tubería esconde el test que falló",
                "fn": "pipefail",
                "cmd": "bash -e -c 'python3 tests/test_umbral.py | tee reporte.txt'\necho \"código $?\"",
                "bien": "bash -eo pipefail -c 'python3 tests/test_umbral.py | tee reporte.txt'\necho \"código $?\"",
                "ojo": "Si el paso no dice shell, Actions usa bash -e: solo cuenta el código de tee, que salió bien, y queda en verde. Con shell: bash en el paso, agrega pipefail.",
            },
            {
                "titulo": "Un if que siempre se cumple",
                "fn": "if",
                "archivo": TESTS_YML,
                "yaml": """
                    on: push
                    jobs:
                      deploy:
                        if: ${{ github.ref }} == 'refs/heads/main'
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - run: ./desplegar.sh
                    """,
                "correr": f"actionlint {TESTS_YML}",
                "bien": """
                    on: push
                    jobs:
                      deploy:
                        if: github.ref == 'refs/heads/main'
                        runs-on: ubuntu-24.04
                        steps:
                          - uses: actions/checkout@v7
                          - run: ./desplegar.sh
                    """,
                "bien_correr": LINT.format(TESTS_YML),
                "ojo": "Con ${{ }} en solo una parte, Actions ve un texto que no está vacío, y eso cuenta como verdadero: despliega desde cualquier rama. Escribe la condición sin ${{ }}.",
            },
            {
                "titulo": "El título de un PR puede traer comandos",
                "fn": "github.event.pull_request.title",
                "archivo": TESTS_YML,
                "yaml": """
                    on: pull_request
                    jobs:
                      titulo:
                        runs-on: ubuntu-24.04
                        steps:
                          - run: echo "${{ github.event.pull_request.title }}"
                    """,
                "correr": f"actionlint {TESTS_YML}",
                "bien": """
                    on: pull_request
                    jobs:
                      titulo:
                        runs-on: ubuntu-24.04
                        steps:
                          - run: echo "$TITULO"
                            env:
                              TITULO: ${{ github.event.pull_request.title }}
                    """,
                "bien_correr": LINT.format(TESTS_YML),
                "ojo": "Actions pega el texto dentro del comando antes de correrlo: un título como «$(curl …)» se ejecuta. En una variable de entorno es solo texto.",
            },
        ],
    },
]


Hoja(
    id="git",
    titulo="Git y GitHub Actions: del commit al CI en verde",
    h1="Git y GitHub Actions",
    kicker="Hoja rápida · CI/CD",
    descripcion="Hoja rápida de Git y GitHub Actions: ramas, remotos, deshacer, buscar en la historia, pull requests, workflows, OIDC y un CI en rojo, con salidas reales.",
    lead="%%N%% tarjetas en %%S%% pestañas, en el orden en que se usan: guardar un cambio, juntarlo con el del equipo, arreglar lo que salió mal y dejar que el CI (las pruebas automáticas de GitHub) lo revise y publique la imagen de Docker.",
    datos_titulo="<b>De partida:</b> todas las tarjetas corren en el repo <code>gateway</code> de Alba, recién clonado",
    datos=[
        ("El repo, con sus ramas", """\
gateway/
├── app/config.py   umbral y timeout
├── app/decidir.py  ¿pasa o a revisión?
├── app/main.py     FastAPI
├── tests/test_umbral.py
├── Dockerfile
└── requirements.txt
ramas: main · modelo-v4 · umbral-joyeria"""),
        ("Lo que hay que saber", """\
Ana eres tú; Beto también sube cambios.
origin es ../origin.git: una carpeta que hace de GitHub.
Cada tarjeta empieza de cero: lo que hizo otra no cuenta.
Tus hashes van a ser otros."""),
    ],
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    entorno=ENTORNO,
).main()
