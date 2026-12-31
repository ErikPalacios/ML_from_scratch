# /// script
# requires-python = "==3.12.*"
# dependencies = [
#   "numpy==2.6.0", "pandas==3.1.2", "scikit-learn==1.10.0", "pillow==13.0.0",
#   "skl2onnx==1.21.0", "onnxruntime==1.32.0", "fastapi==0.170.8", "uvicorn==0.58.0",
# ]
# ///
"""Hoja rápida «Del dato a producción»: un solo proyecto chico de Alba que cruza todo el camino, de verdad y en CPU.

`crear_mundo` dibuja ~1,500 fotos sintéticas de 32×32 con semilla fija, entrena los tres modelos (v3, v4-rc1 y v4) con el
mismo código que se ve en las tarjetas, exporta a ONNX, deja dos repos de git y escribe los logs. Cada tarjeta parte de
una copia de esa carpeta. Hace falta Docker (tarjetas de Empacar y Desplegar); todo lo que se crea lleva el prefijo
`hoja-ruta-` y `versiones()` lo borra al final.

    uv run generar.py --mostrar
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import PATH_LIMPIO, Hoja  # noqa: E402

BIN = str(Path(sys.executable).parent)
ENTORNO = {
    "PATH": f"{BIN}:{PATH_LIMPIO}", "OPENBLAS_NUM_THREADS": "1", "PYTHONWARNINGS": "ignore", "PYTHONHASHSEED": "0",
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "Equipo Alba", "GIT_AUTHOR_EMAIL": "ml@alba.example",
    "GIT_COMMITTER_NAME": "Equipo Alba", "GIT_COMMITTER_EMAIL": "ml@alba.example", "DOCKER_CLI_HINTS": "false", "BUILDKIT_PROGRESS": "plain",
    "GIT_AUTHOR_DATE": "2026-11-02T18:00:00Z", "GIT_COMMITTER_DATE": "2026-11-02T18:00:00Z",
}
CLASES = ["Bicicletas", "Celulares", "Guitarras", "Joyería"]
COMMIT = "ed4f073"        # el commit que deja crear_mundo (revisado ahí): es el tag de la imagen
SEMILLA = 65

# ------------------------------------------------------------------------------ el código del proyecto (el de las tarjetas)

PREPROCESO = '''\
import numpy as np
from PIL import Image

CLASES = ["Bicicletas", "Celulares", "Guitarras", "Joyería"]

def preparar(archivo):
    foto = Image.open(archivo).convert("RGB")
    foto = foto.resize((8, 8), Image.Resampling.BILINEAR)
    return np.asarray(foto, dtype=np.float32).reshape(-1) / 255
'''

CONGELAR = '''\
import hashlib, json, sys
from pathlib import Path
import pandas as pd

nombre, corte = sys.argv[1:]
filas = pd.read_csv("partidas.csv").query("creada < @corte")
carpeta = Path("datasets") / nombre
carpeta.mkdir(parents=True)
filas.to_csv(carpeta / "manifest.csv", index=False)
manifest = (carpeta / "manifest.csv").read_bytes()
tarjeta = {"id": nombre,
           "filas": filas.parte.value_counts().to_dict(),
           "manifest_sha256": hashlib.sha256(manifest).hexdigest()}
(carpeta / "tarjeta.json").write_text(json.dumps(tarjeta, indent=1))
'''

DATOS = '''\
import json
from hashlib import sha256
from pathlib import Path
import numpy as np, pandas as pd
from preproceso import CLASES, preparar

def cargar(snapshot, parte):
    carpeta = Path("datasets") / snapshot
    tarjeta = json.loads((carpeta / "tarjeta.json").read_text())
    manifest = (carpeta / "manifest.csv").read_bytes()
    if sha256(manifest).hexdigest() != tarjeta["manifest_sha256"]:
        raise SystemExit(f"{snapshot}: alguien cambió el manifest")
    filas = pd.read_csv(carpeta / "manifest.csv")
    filas = filas[filas.parte == parte]
    X = np.stack([preparar(foto) for foto in filas.foto])
    return X, filas.categoria.map(CLASES.index).to_numpy()
'''

ENTRENAR = '''\
import sys, joblib
from sklearn.ensemble import ExtraTreesClassifier
from datos import cargar

snapshot, nombre, *pesos = sys.argv[1:]
X, y = cargar(snapshot, "train")
modelo = ExtraTreesClassifier(
    100, min_samples_leaf=5, random_state=7,
    class_weight=pesos[0] if pesos else None).fit(X, y)
joblib.dump(modelo, f"modelos/{nombre}.joblib")
acierto = modelo.score(*cargar(snapshot, "test"))
print(f"{nombre}: {len(y)} fotos, accuracy en test {acierto:.3f}")
'''

ANOTAR = '''\
import json, subprocess, sys, joblib, sklearn
from hashlib import sha256
from pathlib import Path

nombre, snapshot = sys.argv[1:]
commit = subprocess.getoutput("git rev-parse --short=7 HEAD")
pesos = Path(f"modelos/{nombre}.joblib")
receta = joblib.load(pesos).get_params()
corrida = {"modelo": nombre, "snapshot": snapshot,
           "commit": commit, "semilla": receta["random_state"],
           "class_weight": receta["class_weight"],
           "sklearn": sklearn.__version__,
           "pesos_sha256": sha256(pesos.read_bytes()).hexdigest()}
Path(f"modelos/{nombre}.json").write_text(json.dumps(corrida, indent=1))
'''

GATE = '''\
import sys, joblib
from sklearn.metrics import recall_score
from datos import cargar
from preproceso import CLASES

def medir(nombre):
    p = joblib.load(f"modelos/{nombre}.joblib").predict(X)
    return recall_score(y, p, average=None), (p == y).mean()

X, y = cargar("ds-2026-11-01", "test")
(viejo, total_v), (nuevo, total_n) = map(medir, sys.argv[1:])
quejas = [f"{c} baja de {a:.2f} a {b:.2f}"
          for c, a, b in zip(CLASES, viejo, nuevo) if b < a - 0.05]
if total_n < total_v - 0.01:
    quejas.append("baja el total")
print("NO PASA: " + "; ".join(quejas) if quejas else "PASA")
sys.exit(1 if quejas else 0)
'''

EXPORTAR = '''\
import json, sys, joblib, numpy as np
from pathlib import Path
from onnx.helper import set_model_props
from skl2onnx import to_onnx
from preproceso import CLASES

nombre, snapshot = sys.argv[1:]
modelo = joblib.load(f"modelos/{nombre}.joblib")
onx = to_onnx(modelo, np.zeros((1, 192), np.float32),
              options={"zipmap": False})
clases = json.dumps(CLASES, ensure_ascii=False)
set_model_props(onx, {"version": nombre, "snapshot": snapshot,
                      "clases": clases})
Path(f"modelos/{nombre}.onnx").write_bytes(onx.SerializeToString())
'''

CLASIFICADOR = '''\
import io, json, os
import onnxruntime as ort
from preproceso import preparar

archivo = os.environ.get("MODELO", "modelos/v4.onnx")
sesion = ort.InferenceSession(archivo)
META = sesion.get_modelmeta().custom_metadata_map
CLASES = json.loads(META["clases"])

def clasificar(foto: bytes) -> dict:
    x = preparar(io.BytesIO(foto))[None]
    prob = sesion.run(["probabilities"], {"X": x})[0][0]
    return {"categoria": CLASES[prob.argmax()],
            "prob": round(float(prob.max()), 2),
            "modelo": META["version"]}
'''

APP = '''\
from typing import Annotated
from fastapi import Body, FastAPI, HTTPException, Request
from clasificador import META, clasificar
from registro import registrar

app = FastAPI()
app.middleware("http")(registrar)

@app.get("/readyz")
def listo():
    return {"modelo": META["version"]}

@app.post("/v1/clasificar")
def ruta(foto: Annotated[bytes, Body()], request: Request):
    try:
        request.state.salida = clasificar(foto)
    except OSError:
        raise HTTPException(415, "manda una foto JPEG o PNG")
    return request.state.salida
'''

REGISTRO = '''\
import json, time, uuid

async def registrar(request, siguiente):
    inicio = time.perf_counter()
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex
    respuesta = await siguiente(request)
    respuesta.headers["X-Request-ID"] = rid
    linea = {"request_id": rid, "status": respuesta.status_code,
             **getattr(request.state, "salida", {}),
             "ms": round((time.perf_counter() - inicio) * 1000)}
    print(json.dumps(linea, ensure_ascii=False), flush=True)
    return respuesta
'''

REQUISITOS = "fastapi==0.170.8\nnumpy==2.6.0\nonnxruntime==1.32.0\npillow==13.0.0\nuvicorn==0.58.0\n"

DOCKERFILE = '''\
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY preproceso.py clasificador.py registro.py app.py modelo.sha256 ./
COPY modelos/v4.onnx modelos/
RUN sha256sum -c modelo.sha256
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
'''

CI = '''\
name: modelo
on: [pull_request]
permissions: {contents: read}
jobs:
  gate-e-imagen:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
      - run: ./bajar.sh ds-2026-11-01 v3 v4
      - run: uv run --locked gate.py v3 v4
      - run: docker build -t "clasificador:${GITHUB_SHA::7}" .
'''

DEPLOYMENT = f'''\
apiVersion: apps/v1
kind: Deployment
metadata: {{name: clasificador-v4}}
spec:
  replicas: 2
  selector: {{matchLabels: {{app: clasificador, modelo: v4}}}}
  template:
    metadata: {{labels: {{app: clasificador, modelo: v4}}}}
    spec:
      containers:
        - name: clasificador
          image: registro.alba.example/clasificador:{COMMIT}
          ports: [{{containerPort: 8000}}]
          readinessProbe: {{httpGet: {{path: /readyz, port: 8000}}}}
          resources: {{requests: {{cpu: 250m, memory: 512Mi}}}}
'''

RUTA = '''\
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: {name: clasificador}
spec:
  parentRefs: [{name: entrada}]
  rules:
    - backendRefs:
        - {name: clasificador-v3, port: 8000, weight: 90}
        - {name: clasificador-v4, port: 8000, weight: 10}
'''

DECIDIR = '''\
import sys, pandas as pd

d = pd.read_json(sys.argv[1], lines=True)
d["error"] = d.status >= 500
por = d.groupby("modelo")
r = pd.DataFrame({"n": por.size(), "errores": por.error.mean(),
                  "p99": por.ms.quantile(0.99)})
v3, v4 = r.loc["v3"], r.loc["v4"]
print(r.round(3))
falla = v4.errores > v3.errores + 0.01 and v4.n * v4.errores > 4
lento = v4.p99 > v3.p99 * 1.1 and v4.n >= 500
if falla or lento:
    print("REGRESAR a v3")
elif v4.n < 500:
    print("ESPERAR: faltan peticiones")
else:
    print("PROMOVER v4")
'''

PSI = '''\
import numpy as np

def psi(antes, ahora):         # dos repartos que suman 1
    a, b = antes + 1e-4, ahora + 1e-4   # nunca entre cero
    return float(((b - a) * np.log(b / a)).sum())
'''

ARCHIVOS = {
    "preproceso.py": PREPROCESO, "congelar.py": CONGELAR, "datos.py": DATOS, "entrenar.py": ENTRENAR, "anotar.py": ANOTAR, "gate.py": GATE,
    "exportar.py": EXPORTAR, "clasificador.py": CLASIFICADOR, "app.py": APP, "registro.py": REGISTRO, "requirements.txt": REQUISITOS,
    "Dockerfile": DOCKERFILE, ".github/workflows/modelo.yml": CI, "decidir.py": DECIDIR, "psi.py": PSI,
    ".gitignore": "fotos/\nmodelos/\nlogs/\nmanifiestos/\npublicaciones.csv\npartidas.csv\ndobles.csv\netiquetas_tarde.csv\n",
}

# ------------------------------------------------------------------------------------------------ el mundo (sintético)

COLOR = {"Bicicletas": [70, 75, 80], "Celulares": [45, 45, 60], "Guitarras": [155, 90, 45], "Joyería": [215, 185, 110]}


def dibujar(clase, fondo, rng, luz=1.0):
    """Una foto de 32×32: el fondo del vendedor, algo de estorbo y un objeto con la forma de su clase, a veces borroso."""
    import numpy as np
    from PIL import Image, ImageDraw
    base = Image.new("RGB", (32, 32), tuple(int(c) for c in fondo))
    d = ImageDraw.Draw(base)
    x, y = rng.integers(0, 28, 2)
    w, h = rng.integers(3, 12, 2)
    otro = tuple(int(v) for v in np.clip(fondo + rng.integers(-70, 70, 3), 0, 255))
    d.rectangle([int(x), int(y), int(x + w), int(y + h)], fill=otro)
    foto = base.copy()
    d = ImageDraw.Draw(foto)
    dx, dy = (int(v) for v in rng.integers(-3, 4, 2))
    c = tuple(int(v) for v in np.clip(np.array(COLOR[clase]) + rng.integers(-30, 31, 3), 0, 255))
    if clase == "Bicicletas":
        for x in (9, 23):
            d.ellipse([x - 5 + dx, 16 + dy, x + 5 + dx, 26 + dy], outline=c, width=2)
        d.line([9 + dx, 21 + dy, 15 + dx, 12 + dy, 23 + dx, 21 + dy], fill=c, width=2)
    elif clase == "Celulares":
        d.rounded_rectangle([10 + dx, 5 + dy, 21 + dx, 26 + dy], 2, fill=c)
    elif clase == "Guitarras":
        d.ellipse([10 + dx, 15 + dy, 22 + dx, 28 + dy], fill=c)
        d.line([16 + dx, 15 + dy, 16 + dx, 3 + dy], fill=c, width=3)
    else:
        d.ellipse([11 + dx, 12 + dy, 21 + dx, 22 + dy], outline=c, width=3)
        d.ellipse([14 + dx, 8 + dy, 18 + dx, 12 + dy], fill=(235, 240, 250))
    foto = Image.blend(base, foto, float(rng.uniform(0.45, 1.0)))
    a = np.asarray(foto, dtype=np.float32) * luz * rng.uniform(0.85, 1.1) + rng.normal(0, 20, (32, 32, 3))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def publicaciones(raiz: Path) -> None:
    """publicaciones.csv + fotos/: 120 vendedores (70 de septiembre, 50 de octubre) y la mugre de siempre en las etiquetas."""
    import numpy as np
    import pandas as pd
    from PIL import Image
    rng, filas, fotos = np.random.default_rng(SEMILLA), [], []
    for i in range(120):
        nuevo = i >= 70
        p = [.46, .46, .06, .02] if nuevo else [.25] * 4
        principal, fondo = CLASES[rng.choice(4, p=p)], rng.integers(60, 215, 3)
        for k in range(int(rng.integers(12, 24)) if nuevo else int(rng.integers(5, 12))):
            clase = principal if rng.random() < .8 else CLASES[rng.choice(4, p=p)]
            if k and rng.random() < .4:      # el vendedor vuelve a subir casi la misma foto
                clase = filas[-1][2]
                a = np.asarray(fotos[-1], dtype=np.float32) * rng.uniform(.93, 1.07) + rng.normal(0, 10, (32, 32, 3))
                foto = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
            else:
                foto = dibujar(clase, fondo, rng)
            dia = f"2026-{'10' if nuevo else '09'}-{1 + (len(filas) * 7) % 30:02d}"
            filas.append([f"P-{1001 + len(filas)}", f"V-{201 + i}", clase, dia])
            fotos.append(foto)
    otro = np.random.default_rng(3)
    for n in otro.choice(len(filas), 6, replace=False):      # otro vendedor sube la foto de alguien más
        filas.append([f"P-{1001 + len(filas)}", f"V-{321 + int(n) % 9}", CLASES[int(otro.integers(4))], "2026-10-30"])
        fotos.append(fotos[n])
    for _ in range(2):
        filas.append([f"P-{1001 + len(filas)}", "V-330", "Otros", "2026-10-31"])
        fotos.append(dibujar("Celulares", otro.integers(60, 215, 3), otro))
    for bien, mal, cuantas in (("Joyería", "joyeria", 9), ("Celulares", "Celular", 5)):
        for n in otro.choice([i for i, f in enumerate(filas) if f[2] == bien], cuantas, replace=False):
            filas[n][2] = mal
    (raiz / "fotos").mkdir()
    for f, foto in zip(filas, fotos):
        foto.save(raiz / "fotos" / f"{f[0]}.png")
    df = pd.DataFrame(filas, columns=["publicacion_id", "vendedor_id", "categoria", "creada"])
    df["foto"] = "fotos/" + df.publicacion_id + ".png"
    df.to_csv(raiz / "publicaciones.csv", index=False)
    # 150 fotos que etiquetaron dos personas; no se ponen de acuerdo en los relojes inteligentes (¿Celulares o Joyería?)
    limpias = df[df.categoria.isin(CLASES)].sample(150, random_state=5)
    a, b = limpias.categoria.to_numpy().copy(), limpias.categoria.to_numpy().copy()
    for i in range(len(a)):
        if otro.random() < .03:
            a[i] = CLASES[int(otro.integers(4))]
        if (b[i] == "Joyería" and otro.random() < .4) or (b[i] == "Celulares" and otro.random() < .06):
            b[i] = "Celulares" if b[i] == "Joyería" else "Joyería"
    pd.DataFrame({"publicacion_id": limpias.publicacion_id, "ana": a, "luis": b}).to_csv(raiz / "dobles.csv", index=False)


LIMPIAR = '''\
from hashlib import sha256
import pandas as pd
from preproceso import CLASES

df = pd.read_csv("publicaciones.csv")
buenos = {"joyeria": "Joyería", "Celular": "Celulares"}
df["categoria"] = df.categoria.replace(buenos)
df["sha256"] = [sha256(open(foto, "rb").read()).hexdigest()
                for foto in df.foto]
limpias = df[df.categoria.isin(CLASES)]
limpias = limpias.drop_duplicates("sha256")
limpias.to_csv("limpias.csv", index=False)
print(len(df), "publicaciones →", len(limpias), "limpias")
'''

PARTIR = '''\
from hashlib import sha256
import pandas as pd

def lado(vendedor):          # un número de 0 a 99
    huella = sha256(vendedor.encode()).hexdigest()
    return int(huella, 16) % 100

df = pd.read_csv("limpias.csv")
df["parte"] = ["test" if lado(v) < 30 else "train"
               for v in df.vendedor_id]
df.to_csv("partidas.csv", index=False)
print(pd.crosstab(df.categoria, df.parte))
'''


def registros(raiz: Path) -> None:
    """logs/: los dos canary, diez días de predicciones del v4 (desde el 10 de noviembre las fotos llegan oscuras) y las etiquetas tarde."""
    import joblib
    import numpy as np
    import pandas as pd
    sys.path.insert(0, str(raiz))
    from preproceso import preparar
    from psi import psi
    (raiz / "logs").mkdir()
    for nombre, falla, semilla in (("canary", 0.002, 1), ("canary-malo", 0.035, 3)):
        rng, lineas = np.random.default_rng(semilla), []
        for i in range(8000):
            modelo = "v4" if rng.random() < .10 else "v3"
            roto = rng.random() < (falla if modelo == "v4" else 0.002)
            lineas.append({"request_id": f"r-{i:05d}", "modelo": modelo, "status": 503 if roto else 200, "ms": int(rng.gamma(16, 3)) + 20})
        (raiz / "logs" / f"{nombre}.jsonl").write_text("\n".join(map(json.dumps, lineas)) + "\n", encoding="utf-8")
    rng = np.random.default_rng(11)
    modelo, lineas, tarde, n = joblib.load(raiz / "modelos/v4.joblib"), [], [], 0
    for d in range(10):
        dia = datetime(2026, 11, 3, tzinfo=timezone.utc) + timedelta(days=d)
        reales = [CLASES[k] for k in rng.choice(4, 250, p=[.33, .31, .18, .18])]
        X, brillos = [], []
        for clase in reales:
            foto, memoria = dibujar(clase, rng.integers(60, 215, 3), rng, luz=0.75 if d >= 7 else 1.0), io.BytesIO()
            foto.save(memoria, "PNG")
            X.append(preparar(memoria))
            brillos.append(round(float(X[-1].mean()), 2))
        prob = modelo.predict_proba(np.stack(X))
        for i, (clase, p, brillo) in enumerate(zip(reales, prob, brillos)):
            hora = dia + timedelta(seconds=int(300 * i + rng.integers(0, 299)))
            lineas.append({"ts": hora.strftime("%Y-%m-%dT%H:%M:%SZ"), "request_id": f"r-{n:05d}", "publicacion_id": f"P-{4001 + n}", "modelo": "v4",
                           "categoria": CLASES[p.argmax()], "prob": round(float(p.max()), 2), "brillo": brillo, "ms": int(rng.gamma(16, 3)) + 20,
                           "status": 200})
            if rng.random() < .35:           # moderación o el vendedor confirman la categoría días después
                tarde.append([f"P-{4001 + n}", clase, (dia + timedelta(days=int(rng.integers(1, 9)))).strftime("%Y-%m-%d")])
            n += 1
    (raiz / "logs/predicciones.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lineas) + "\n", encoding="utf-8")
    hoy = "2026-11-13"
    final = pd.DataFrame([t for t in tarde if t[2] <= hoy], columns=["publicacion_id", "categoria_final", "llego"])
    final.to_csv(raiz / "etiquetas_tarde.csv", index=False)
    # el resumen diario: las mismas cuentas de las tarjetas de Vigilar
    p = pd.DataFrame(lineas)
    p["dia"] = p.ts.str[:10]
    partes = pd.crosstab(p.dia, p.categoria, normalize="index")
    j = p.merge(final, on="publicacion_id")
    aciertos = (j.categoria == j.categoria_final).groupby(j.dia).mean()
    pd.DataFrame({"psi": [round(psi(partes.loc[:"2026-11-06"].mean(), partes.loc[x]), 3) for x in partes.index],
                  "aciertos": aciertos.reindex(partes.index).round(3).to_numpy()}, index=partes.index).to_csv(raiz / "logs/diario.csv")
    sys.path.remove(str(raiz))


def crear_mundo(raiz: Path) -> None:
    raiz.mkdir(parents=True)
    env = {**os.environ, **ENTORNO, "PYTHONDONTWRITEBYTECODE": "1"}

    def correr(*orden: str, en: Path = raiz) -> str:
        r = subprocess.run(orden, cwd=en, env=env, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"crear_mundo: {' '.join(orden)}\n{r.stdout}{r.stderr}")
        return r.stdout.strip()

    publicaciones(raiz)
    for nombre, texto in ARCHIVOS.items():
        (raiz / nombre).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nombre).write_text(texto, encoding="utf-8")
    correr(sys.executable, "-c", LIMPIAR)
    correr(sys.executable, "-c", PARTIR)
    (raiz / "limpias.csv").unlink()
    (raiz / "modelos").mkdir()
    for corte in ("2026-10-01", "2026-11-01"):
        correr(sys.executable, "congelar.py", f"ds-{corte}", corte)
        correr("/bin/bash", "-c", "shasum -a 256 manifest.csv tarjeta.json > SHA256SUMS", en=raiz / f"datasets/ds-{corte}")
    correr("git", "init", "-q", "-b", "main")
    correr("git", "add", ".")
    correr("git", "commit", "-qm", "entrenamiento del v4")
    for nombre, snapshot, pesos in (("v3", "ds-2026-10-01", []), ("v4-rc1", "ds-2026-11-01", []), ("v4", "ds-2026-11-01", ["balanced"])):
        correr(sys.executable, "entrenar.py", snapshot, nombre, *pesos)
        correr(sys.executable, "anotar.py", nombre, snapshot)
        correr(sys.executable, "exportar.py", nombre, snapshot)
    correr("/bin/bash", "-c", "shasum -a 256 modelos/v4.onnx > modelo.sha256")
    correr("git", "add", ".")
    correr("git", "commit", "-qm", "sale el v4")
    real = correr("git", "rev-parse", "--short=7", "HEAD")
    if real != COMMIT:
        raise SystemExit(f"crear_mundo: el commit es {real}: ponlo en COMMIT")
    k8s = raiz / "manifiestos"               # otro repo: lo que corre en el clúster
    k8s.mkdir()
    (k8s / "deployment.yaml").write_text(DEPLOYMENT, encoding="utf-8")
    correr("git", "init", "-q", "-b", "main", en=k8s)
    for v3, v4, mensaje in ((100, 0, "v4 listo, sin tráfico"), (90, 10, "canary: v4 al 10 %")):
        (k8s / "ruta.yaml").write_text(RUTA.replace("weight: 90", f"weight: {v3}").replace("weight: 10}", f"weight: {v4}}}"), encoding="utf-8")
        correr("git", "add", ".", en=k8s)
        correr("git", "commit", "-qm", mensaje, en=k8s)
    registros(raiz)


# ------------------------------------------------------------------------------------------------ preparación de tarjetas

IMAGEN = "hoja-ruta-clasificador"
CONSTRUIR = f'docker build -q -t {IMAGEN}:$(git rev-parse --short=7 HEAD) . > /dev/null'


def servir(puerto: int) -> dict:
    """Levanta app.py antes de la tarjeta y lo apaga al final."""
    return {"antes": f"uvicorn app:app --port {puerto} --no-access-log > servidor.log 2>&1 &\necho $! > servidor.pid\n"
                     f"for i in $(seq 200); do curl -sf localhost:{puerto}/readyz > /dev/null && break; sleep 0.1; done",
            "despues": "kill $(cat servidor.pid)"}


def versiones() -> list[str]:
    def salida(*orden: str) -> str:
        return subprocess.run(orden, capture_output=True, text=True).stdout.strip()
    docker = salida("docker", "version", "--format", "{{.Server.Version}}")
    # se borra todo lo que creó esta hoja, y nada más
    subprocess.run(["docker", "rm", "-f", "hoja-ruta-api", "hoja-ruta-registro"], capture_output=True)
    propias = [x for x in salida("docker", "images", "--format", "{{.Repository}}:{{.Tag}}").split("\n") if "hoja-ruta-" in x]
    if propias:
        subprocess.run(["docker", "rmi", *propias], capture_output=True)
    import warnings
    warnings.simplefilter("ignore")
    import fastapi, onnxruntime, pandas, skl2onnx, sklearn
    return [f"Con Python {sys.version.split()[0]}, scikit-learn {sklearn.__version__}, pandas {pandas.__version__}, skl2onnx {skl2onnx.__version__}, "
            f"ONNX Runtime {onnxruntime.__version__}, FastAPI {fastapi.__version__} y Docker {docker}, en una Mac con Apple Silicon y solo CPU.",
            "Los YAML se revisaron con kubeconform 0.8.0 (esquemas de Kubernetes 1.37 y Gateway API v1) y actionlint 1.7.12, sin clúster.",
            "Las fotos, los vendedores y los logs son sintéticos. La semilla y la dificultad se escogieron para que la historia se viera clara; las métricas son las que dieron los modelos con esos datos, no un resultado general."]


SNAP = "ds-2026-11-01"
FOTO = "-H 'Content-Type: image/png' --data-binary @fotos/P-1001.png"

SECCIONES = [
    {
        "id": "datos", "titulo": "De la publicación a la etiqueta revisada", "corto": "Datos", "color": "#1F5FAE",
        "que": "Entran las publicaciones, cada una con su foto y su categoría. Sale una tabla limpia, partida en train (con lo que estudia el modelo) y test (con lo que se califica), sin fugas: nada de test se cuela en train. Esta parte se programa.",
        "tarjetas": [
            {
                "titulo": "¿Cuántas fotos hay de cada clase?",
                "fn": "value_counts",
                "py": 'import pandas as pd\n\ndf = pd.read_csv("publicaciones.csv")\ndf.categoria.value_counts()',
                "params": [("value_counts", "cuenta cada valor distinto, el más común primero"), ("categoria", "la etiqueta (label): lo que el modelo tiene que aprender a contestar")],
                "ojo": "Son 4 clases y salen 7 nombres: joyeria, Celular y Otros no están en la lista. También mira el tamaño: de las clases chicas el modelo aprende menos.",
            },
            {
                "titulo": "Corregir etiquetas y quitar fotos repetidas",
                "fn": "drop_duplicates",
                "py": LIMPIAR,
                "params": [("replace", "cambia los nombres mal escritos por el bueno"), ("isin(CLASES)", "deja fuera lo que no está en la lista (Otros)"),
                           ("sha256", "la huella del archivo: dos fotos con la misma huella son la misma foto"), ("drop_duplicates", "deja la primera de cada huella, aunque la otra copia traiga otra etiqueta")],
                "ojo": "sha256 solo encuentra copias exactas. Una foto recortada o comprimida otra vez tiene otra huella: para esas se usa un hash perceptual, que compara cómo se ven.",
            },
            {
                "titulo": "¿Dos personas ponen la misma etiqueta?",
                "fn": "cohen_kappa_score",
                "py": 'import pandas as pd\nfrom sklearn.metrics import cohen_kappa_score\n\nd = pd.read_csv("dobles.csv")\n'
                      'print("acuerdo:", round((d.ana == d.luis).mean(), 2))\nfor clase in sorted(d.ana.unique()):\n    k = cohen_kappa_score(d.ana == clase, d.luis == clase)\n    print(clase, round(k, 2))',
                "params": [("acuerdo", "de 150 fotos que etiquetaron Ana y Luis, en qué parte dijeron lo mismo"), ("cohen_kappa_score", "el acuerdo sin contar el que sale por suerte: 1 es total, 0 es puro azar"),
                           ("== clase", "una kappa por clase, para ver cuál confunde a la gente")],
                "ojo": "El acuerdo total esconde el problema: Joyería sale muy abajo (los relojes inteligentes, ¿son Celulares o Joyería?). Se arregla en la guía de etiquetado, no en el modelo.",
            },
            {
                "titulo": "Partir train y test por vendedor",
                "fn": "lado",
                "antes": "python - > /dev/null <<'_L'\n" + LIMPIAR + "_L",
                "py": PARTIR,
                "params": [("lado", "convierte el id del vendedor en un número de 0 a 99, siempre el mismo"), ("< 30", "cerca del 30 % de los vendedores va a test"),
                           ("sha256", "da el mismo número hoy y el mes que entra (hash() de Python cambia en cada corrida)")],
                "ojo": "Se parten vendedores, no fotos: quien vende sube varias fotos casi iguales con el mismo fondo. Y como el lado no cambia, un vendedor de test nunca pasa a train el mes siguiente.",
            },
            {
                "titulo": "Comprobar que nada está en los dos lados",
                "fn": "assert",
                "py": 'import pandas as pd\n\ndf = pd.read_csv("partidas.csv")\ntrain = df[df.parte == "train"]\ntest = df[df.parte == "test"]\n'
                      'for columna in ("vendedor_id", "sha256"):\n    comunes = set(train[columna]) & set(test[columna])\n    print(columna, "en los dos lados:", len(comunes))\n    assert not comunes',
                "params": [("&", "lo que está en los dos conjuntos"), ("assert", "si la condición no se cumple, el script truena y el camino se detiene aquí")],
                "ojo": "Pasa al siguiente paso solo con 0 y 0. python -O se salta los assert: en un script serio usa if y sys.exit(1).",
            },
        ],
    },
    {
        "id": "congelar", "titulo": "Congelar el dataset", "corto": "Congelar", "color": "#3D5AFE",
        "que": "Entra la tabla partida. Sale un snapshot: la lista de fotos y etiquetas de ese día, con nombre, que ya no cambia, y sus huellas para demostrarlo. Se programa una vez y corre igual cada mes.",
        "tarjetas": [
            {
                "titulo": "Escribir el snapshot",
                "fn": "manifest.csv",
                "py": CONGELAR, "archivo": "congelar.py", "antes": f"rm -r datasets/{SNAP}",
                "correr": f"python congelar.py {SNAP} 2026-11-01\ncat datasets/{SNAP}/tarjeta.json",
                "params": [("manifest.csv", "una fila por foto: id, vendedor, etiqueta, lado, ruta y sha256"), ("tarjeta.json", "el resumen: cuántas filas y la huella del manifest"),
                           ("mkdir", "falla si el snapshot ya existe: así nadie lo reescribe"), ("creada < @corte", "solo lo publicado antes de la fecha de corte")],
                "ojo": "El manifest pesa poco y va en git. Las fotos se quedan en el bucket (el almacén de archivos): el manifest solo apunta a ellas, así que no las borres ni las cambies.",
            },
            {
                "titulo": "Comprobar que nadie lo tocó",
                "fn": "-c",
                "cmd": f"cd datasets/{SNAP}\ncat SHA256SUMS\nshasum -a 256 -c SHA256SUMS",
                "params": [("shasum -a 256", "la huella de un archivo (en Linux, sha256sum)"), ("SHA256SUMS", "las huellas del día en que se congeló"),
                           ("-c", "vuelve a calcularlas y las compara")],
                "ojo": "Esto cuida la lista, no las fotos: para ellas, compara la columna sha256. Se hizo con shasum -a 256 manifest.csv tarjeta.json > SHA256SUMS; guarda otra copia fuera de la carpeta.",
            },
            {
                "titulo": "Así se ve si alguien corrigió una etiqueta",
                "fn": "-c",
                "cmd": f"cd datasets/{SNAP}\nsed -i.bak '2s/Bicicletas/Guitarras/' manifest.csv\nshasum -a 256 -c SHA256SUMS",
                "params": [("2s/…/…/", "cambia la línea 2 del archivo, la primera foto"), ("FAILED", "ese archivo ya no es el que se congeló")],
                "ojo": "Una etiqueta de 1,384 basta. Sale con código 1, así que un pipeline (los pasos en cadena) se detiene. Una corrección es un snapshot nuevo, nunca una edición del viejo.",
            },
            {
                "titulo": "¿Qué cambió contra el snapshot anterior?",
                "fn": "crosstab",
                "py": 'import pandas as pd\n\npartes = []\nfor mes in ("2026-10-01", "2026-11-01"):\n    filas = pd.read_csv(f"datasets/ds-{mes}/manifest.csv")\n    filas = filas[filas.parte == "train"]\n'
                      '    partes.append(filas.assign(snapshot=mes))\ntodo = pd.concat(partes)\npd.crosstab(todo.categoria, todo.snapshot)',
                "params": [("crosstab", "tabla de cuentas: una fila por clase y una columna por snapshot"), ('parte == "train"', "solo lo que el modelo va a estudiar")],
                "ojo": "Octubre trajo cientos de Bicicletas y Celulares, y casi nada de Guitarras y Joyería. Guarda este dato: explica lo que pasa en la pestaña Gate.",
            },
            {
                "titulo": "Leer siempre por nombre, nunca «lo último»",
                "fn": "cargar",
                "py": DATOS, "archivo": "datos.py",
                "correr": f"python -c \"from datos import cargar; X, y = cargar('{SNAP}', 'train'); print(X.shape, y[:5])\"",
                "params": [("cargar", "la única puerta a los datos: la usan entrenar.py y gate.py"), ("manifest_sha256", "revisa la huella antes de leer; si no cuadra, no entrega nada"),
                           ("X", "una fila por foto, 192 números"), ("y", "la clase en número, su lugar en CLASES: 1 es Celulares")],
                "ojo": "Si el entrenamiento lee una carpeta «latest», nadie puede decir después con qué datos se hizo el modelo.",
            },
        ],
    },
    {
        "id": "entrenar", "titulo": "Entrenar y anotar de dónde salió", "corto": "Entrenar", "color": "#8E5BE6",
        "que": "Entra el nombre de un snapshot. Sale un modelo candidato, con sus métricas y la nota de con qué se hizo. Se programa.",
        "tarjetas": [
            {
                "titulo": "Preparar la foto, en un solo archivo",
                "fn": "preparar",
                "py": PREPROCESO, "archivo": "preproceso.py",
                "correr": "python -c \"from preproceso import preparar; x = preparar('fotos/P-1001.png'); print(x.shape, x.dtype, x.min(), x.max())\"",
                "params": [('convert("RGB")', "tres canales siempre, aunque la foto venga en gris o con transparencia"), ("resize", "8×8 pixeles, con el filtro escrito: cada biblioteca trae otro por defecto"),
                           ("/ 255", "de 0–255 a 0–1"), ("192", "8 × 8 pixeles × 3 colores")],
                "ojo": "Este archivo lo importan el entrenamiento y el servicio. Si cada uno prepara la foto a su manera, el modelo falla sin dar error (ver Trampas).",
            },
            {
                "titulo": "Entrenar con semilla fija",
                "fn": "random_state",
                "py": ENTRENAR, "archivo": "entrenar.py",
                "correr": f"python entrenar.py {SNAP} v4-rc1\npython entrenar.py {SNAP} v4 balanced",
                "params": [("random_state", "la semilla: el mismo azar en cada corrida"), ("class_weight", "balanced hace que las clases con pocas fotos pesen más"),
                           ("v4-rc1", "release candidate: el primer intento del v4"), ("test", "fotos de vendedores que el modelo nunca vio")],
                "ojo": "La semilla repite el resultado con las mismas versiones de las bibliotecas. Con otra versión puede cambiar: por eso también se anotan.",
            },
            {
                "titulo": "¿Le gana a contestar siempre lo mismo?",
                "fn": "DummyClassifier",
                "py": f'from sklearn.dummy import DummyClassifier\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "train")\nXt, yt = cargar("{SNAP}", "test")\n'
                      'tonto = DummyClassifier(strategy="most_frequent").fit(X, y)\nround(tonto.score(Xt, yt), 3)',
                "params": [("DummyClassifier", "un modelo que no mira la foto"), ("most_frequent", "contesta siempre la clase más común de train")],
                "ojo": "Es el piso (baseline). Un 0.90 de accuracy no vale nada si el 90 % de tus fotos son de una sola clase.",
            },
            {
                "titulo": "¿Cuánto se mueve solo por la semilla?",
                "fn": "random_state",
                "py": f'from sklearn.ensemble import ExtraTreesClassifier\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "train")\nXt, yt = cargar("{SNAP}", "test")\n'
                      'for semilla in (7, 8, 9, 10):\n    m = ExtraTreesClassifier(\n        100, min_samples_leaf=5, class_weight="balanced",\n        random_state=semilla)\n    print(semilla, round(m.fit(X, y).score(Xt, yt), 3))',
                "params": [("random_state", "lo único que cambia entre las cuatro corridas")],
                "ojo": "Una receta que mejora menos que esa diferencia no ha demostrado nada. El v4 usa la 7, la más alta: su 0.935 es optimista. Escoge semilla y receta con un tercer lado (validation) y deja test para el final.",
            },
            {
                "titulo": "Anotar de dónde salió el modelo",
                "fn": "corrida",
                "py": ANOTAR, "archivo": "anotar.py", "antes": "git checkout -q HEAD~1",
                "correr": f"python anotar.py v4 {SNAP}\ncat modelos/v4.json",
                "params": [("snapshot", "con qué datos"), ("commit", "con qué código: el SHA corto de git"), ("class_weight", "con qué receta: es lo único que separa al v4 del v4-rc1"), ("sklearn", "con qué versión de la biblioteca"),
                           ("pesos_sha256", "la huella del archivo del modelo")],
                "ojo": "Con cambios sin commit, el SHA miente: apunta a otro código. Revisa git status antes de entrenar. En equipo, esto lo guarda un registro como MLflow.",
            },
        ],
    },
    {
        "id": "gate", "titulo": "El gate: ¿pasa o no pasa?", "corto": "Gate", "color": "#0C7A5B",
        "que": "Entran el candidato, el modelo que ya está en producción (v3) y el mismo test. Sale un sí o un no, como código de salida. Se programa, y las reglas se escriben antes de ver los números.",
        "tarjetas": [
            {
                "titulo": "Comparar clase por clase",
                "fn": "recall_score",
                "py": f'import joblib, pandas as pd\nfrom sklearn.metrics import recall_score\nfrom datos import cargar\nfrom preproceso import CLASES\n\nX, y = cargar("{SNAP}", "test")\n'
                      'tabla = pd.DataFrame(index=CLASES + ["total"])\nfor nombre in ("v3", "v4-rc1", "v4"):\n    p = joblib.load(f"modelos/{nombre}.joblib").predict(X)\n'
                      '    clases = recall_score(y, p, average=None)\n    tabla[nombre] = [*clases, (p == y).mean()]\ntabla.round(2)',
                "params": [("recall_score", "de las fotos que sí son de esa clase, qué parte acertó"), ("average=None", "un número por clase, sin promediar"),
                           ("total", "accuracy: aciertos entre todas las fotos")],
                "ojo": "El v4-rc1 sube el total y tira Guitarras a la mitad. Si solo miras la última fila, lo publicas.",
            },
            {
                "titulo": "¿Con qué confunde las Guitarras?",
                "fn": "confusion_matrix",
                "py": f'import joblib, pandas as pd\nfrom sklearn.metrics import confusion_matrix\nfrom datos import cargar\nfrom preproceso import CLASES\n\nX, y = cargar("{SNAP}", "test")\n'
                      'p = joblib.load("modelos/v4-rc1.joblib").predict(X)\npd.DataFrame(confusion_matrix(y, p), CLASES, CLASES)',
                "params": [("fila", "lo que era la foto"), ("columna", "lo que contestó el modelo"), ("diagonal", "los aciertos")],
                "ojo": "Se van a Bicicletas y a Celulares, las clases con más fotos en el snapshot nuevo. No son fotos malas: el v3 acertaba 0.86 con las mismas. Apunta a desbalance, y por eso el siguiente intento lleva balanced.",
            },
            {
                "titulo": "¿La mejora es real o fue suerte?",
                "fn": "choice",
                "py": f'import joblib, numpy as np\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "test")\n\ndef aciertos(nombre):\n    m = joblib.load("modelos/" + nombre + ".joblib")\n    return (m.predict(X) == y).astype(float)\n\nfor nombre in ("v4-rc1", "v4"):\n'
                      '    dif = aciertos(nombre) - aciertos("v3")\n    azar = np.random.default_rng(7)\n    medias = azar.choice(dif, (5000, len(dif))).mean(axis=1)\n'
                      '    print(nombre, round(dif.mean(), 3),\n          np.percentile(medias, [2.5, 97.5]).round(3))',
                "params": [("dif", "foto por foto: 1 si solo acertó el nuevo, −1 si solo acertó el v3, 0 si empatan"), ("choice", "bootstrap: vuelve a sortear las fotos 5,000 veces"),
                           ("percentile", "el rango donde cae el 95 % de los sorteos")],
                "ojo": "Si el rango incluye el 0, no puedes decir que mejoró. Y es optimista: las fotos de un mismo vendedor se parecen. Lo estricto es sortear vendedores (aquí son 40): el rango se abre, y el del v4 sigue arriba de 0.",
            },
            {
                "titulo": "El gate detiene al candidato malo",
                "fn": "sys.exit",
                "py": GATE, "archivo": "gate.py",
                "correr": "python gate.py v3 v4-rc1",
                "params": [("- 0.01", "el total puede bajar hasta 1 punto: se toma como empate"), ("- 0.05", "ninguna clase puede bajar más de 5 puntos; con 71 guitarras, eso son 4 fotos"),
                           ("sys.exit", "1 detiene el pipeline; 0 lo deja seguir")],
                "ojo": "Un gate que solo imprime «no pasa» no detiene nada: lo que mira el CI es el código de salida. Con pocas fotos por clase, un límite tan justo también frena a buenos por azar: junta más test.",
            },
            {
                "titulo": "Y deja pasar al bueno",
                "fn": "&&",
                "cmd": "python gate.py v3 v4 && echo 'sigue: exportar el v4'",
                "params": [("v3 v4", "primero el que está en producción, después el candidato"), ("&&", "corre lo segundo solo si lo primero salió con 0")],
                "ojo": "Compara también contra el modelo de hace unos meses: perder un punto cada mes pasa el gate doce veces seguidas.",
            },
        ],
    },
    {
        "id": "exportar", "titulo": "Exportar a un formato para servir", "corto": "Exportar", "color": "#B4237A",
        "que": "Entra el modelo aprobado. Sale un archivo ONNX, que corre sin scikit-learn, con la prueba de que contesta lo mismo. Se programa.",
        "tarjetas": [
            {
                "titulo": "Pasar el modelo a ONNX",
                "fn": "to_onnx",
                "py": EXPORTAR, "archivo": "exportar.py",
                "correr": f"python exportar.py v4 {SNAP}\nwc -c modelos/v4.joblib modelos/v4.onnx",
                "params": [("to_onnx", "ONNX: un formato abierto que corre en muchos motores"), ("np.zeros((1, 192), np.float32)", "una entrada de ejemplo, para que sepa el tipo y el tamaño"),
                           ("zipmap: False", "probabilidades como matriz, no como lista de diccionarios"), ("set_model_props", "guarda adentro del archivo la versión, el snapshot y las clases")],
                "ojo": "Un .joblib puede ejecutar código al abrirse y pide la misma versión de scikit-learn: no lo pongas en producción ni abras uno de un desconocido.",
            },
            {
                "titulo": "Ver qué entra y qué sale",
                "fn": "get_inputs",
                "py": 'import onnxruntime as ort\n\ns = ort.InferenceSession("modelos/v4.onnx")\nfor x in s.get_inputs() + s.get_outputs():\n    print(x.name, x.type, x.shape)',
                "params": [("get_inputs", "nombre, tipo y forma de cada entrada"), ("None", "tamaño libre: acepta 1 foto o 32"), ("probabilities", "una columna por clase, en el orden de CLASES")],
                "ojo": "Estos nombres son el contrato con el servicio: si el siguiente modelo los cambia, el servicio truena al arrancar o en la primera petición.",
            },
            {
                "titulo": "Paridad: ¿contesta lo mismo que el original?",
                "fn": "abs",
                "py": f'import joblib, onnxruntime as ort\nfrom datos import cargar\n\nX, _ = cargar("{SNAP}", "test")\nantes = joblib.load("modelos/v4.joblib").predict_proba(X)\n'
                      's = ort.InferenceSession("modelos/v4.onnx")\nahora = s.run(["probabilities"], {"X": X})[0]\nprint("misma clase:", (antes.argmax(1) == ahora.argmax(1)).mean())\n'
                      'print("todas a menos de 1e-5:", abs(antes - ahora).max() < 1e-5)',
                "params": [("misma clase", "en qué parte de las fotos ganan los dos la misma clase: aquí se pide todo"), ("abs", "la diferencia más grande entre las probabilidades"),
                           ("1e-5", "el redondeo de float32 mueve los últimos decimales; más que eso es un error")],
                "ojo": "Hazla con fotos reales del test, no con ceros: con ceros, un export roto puede verse bien.",
            },
            {
                "titulo": "Probar con 1 foto y con 32",
                "fn": "run",
                "py": f'import numpy as np, onnxruntime as ort\nfrom datos import cargar\n\nX, _ = cargar("{SNAP}", "test")\ns = ort.InferenceSession("modelos/v4.onnx")\n'
                      'juntas = s.run(["probabilities"], {"X": X[:32]})[0]\nsueltas = np.vstack([s.run(["probabilities"], {"X": x[None]})[0]\n                     for x in X[:32]])\nprint(juntas.shape, np.allclose(juntas, sueltas))',
                "params": [("X[:32]", "un lote (batch) de 32 fotos en una sola llamada"), ("x[None]", "una foto como lote de 1: de (192,) a (1, 192)"), ("allclose", "iguales, salvo redondeo")],
                "ojo": "Si exportas con el tamaño de lote fijo, pruebas con 1 y todo va bien; falla cuando el servicio junta varias.",
            },
            {
                "titulo": "¿Qué versión es este archivo?",
                "fn": "custom_metadata_map",
                "py": 'import onnxruntime as ort\n\ns = ort.InferenceSession("modelos/v4.onnx")\nnotas = s.get_modelmeta().custom_metadata_map\nfor llave, valor in sorted(notas.items()):\n    print(llave, "=", valor)',
                "params": [("custom_metadata_map", "las notas que guardó set_model_props"), ("clases", "los nombres, en el orden en que salen las probabilidades"), ("snapshot", "los datos con que se entrenó")],
                "ojo": "El nombre del archivo se cambia con un mv; lo de adentro viaja con los pesos. El servicio lee las clases de aquí, no de una lista aparte.",
            },
        ],
    },
    {
        "id": "servir", "titulo": "Servir: de la foto a la respuesta", "corto": "Servir", "color": "#8F6210",
        "que": "Entra el archivo ONNX. Sale un servicio que recibe una foto por HTTP y contesta con categoría, probabilidad y versión. Se programa.",
        "tarjetas": [
            {
                "titulo": "Primero la función, sin servidor",
                "fn": "clasificar",
                "py": CLASIFICADOR, "archivo": "clasificador.py",
                "correr": "python -c \"from clasificador import clasificar; print(clasificar(open('fotos/P-1001.png', 'rb').read()))\"",
                "params": [("InferenceSession", "carga el modelo una vez, al arrancar, no en cada petición"), ("preparar", "la misma función que usó el entrenamiento"),
                           ("[None]", "la vuelve un lote de 1 foto"), ("MODELO", "variable de entorno: qué archivo cargar")],
                "ojo": "Si falla aquí, el problema es el modelo o la foto; si falla solo por HTTP, es el servidor. Separarlos te ahorra la mitad de la búsqueda.",
            },
            {
                "titulo": "Ponerle HTTP",
                "fn": "@app.post",
                "py": APP, "archivo": "app.py", **servir(18120),
                "correr": f"curl -s localhost:18120/readyz; echo\ncurl -s {FOTO} localhost:18120/v1/clasificar",
                "params": [("@app.post", "FastAPI: esta función atiende POST /v1/clasificar"), ("Body()", "la foto llega como bytes, tal cual"),
                           ("/readyz", "¿ya puede atender? Kubernetes la llama antes de mandarle tráfico"), ("def", "sin async: el trabajo de CPU va en un hilo y no frena a los demás")],
                "ojo": "Aquí corre con uvicorn app:app --port 18120. La v1 de la ruta es la versión del contrato; la del modelo va en la respuesta.",
            },
            {
                "titulo": "La respuesta dice quién contestó",
                "fn": "X-Request-ID",
                "cmd": f"curl -si -H 'X-Request-ID: alba-77' \\\n  {FOTO} \\\n  localhost:18120/v1/clasificar",
                **servir(18120),
                "params": [("-i", "enseña también los encabezados"), ("X-Request-ID", "el número de folio de esta petición: el servicio lo devuelve igual"), ("modelo", "la versión que contestó")],
                "ojo": "Sin la versión en la respuesta, durante un canary no puedes saber cuál de los dos modelos se equivocó.",
            },
            {
                "titulo": "Si no es una foto, un 415 y no un 500",
                "fn": "%{http_code}",
                "cmd": "curl -s -w ' → %{http_code}\\n' \\\n  -H 'Content-Type: image/png' --data-binary @publicaciones.csv \\\n  localhost:18120/v1/clasificar",
                **servir(18120),
                "params": [("4xx", "el error es de quien llama: aquí mandó un CSV"), ("5xx", "el error es tuyo, y despierta a alguien"), ("%{http_code}", "curl escribe el código al final")],
                "ojo": "El Content-Type lo escribe el cliente y puede mentir: aquí dice image/png. Lo que vale es intentar abrir la foto.",
            },
            {
                "titulo": "Seguir una petición por su folio",
                "fn": "request_id",
                "py": REGISTRO, "archivo": "registro.py", **servir(18120),
                "correr": f"curl -s -o /dev/null -H 'X-Request-ID: alba-77' {FOTO} localhost:18120/v1/clasificar\ngrep alba-77 servidor.log | jq .",
                "params": [("registrar", "middleware: corre alrededor de cada petición"), ("request_id", "el mismo folio en la respuesta y en el log"), ("ms", "cuánto tardó"),
                           ("print", "una línea JSON a la salida estándar; de ahí la recoge la plataforma")],
                "ojo": "La pestaña Vigilar parte de este log con tres campos más: ts (la hora), publicacion_id (lo manda quien llama) y brillo (x.mean() en clasificar). No guardes la foto ni datos de la persona.",
            },
        ],
    },
    {
        "id": "empacar", "titulo": "Empacar, probar y publicar la imagen", "corto": "Empacar", "color": "#0E7490",
        "que": "Entran el código, el modelo y el commit. Sale una imagen de contenedor probada, con el commit como nombre. Se configura: un Dockerfile y un YAML de CI.",
        "tarjetas": [
            {
                "titulo": "La imagen lleva el commit como tag",
                "fn": "sha256sum -c",
                "dockerfile": DOCKERFILE, "archivo": "Dockerfile",
                "correr": f"docker build -q -t {IMAGEN}:$(git rev-parse --short=7 HEAD) .\ndocker images {IMAGEN} --format '{{{{.Tag}}}} {{{{.Size}}}}'",
                "params": [("sha256sum -c", "modelo.sha256 está en git: si el ONNX no es el de ese commit, el build se cae"), ("--short=7 HEAD", "los primeros 7 caracteres del commit"),
                           ("USER 10001", "corre sin permisos de administrador"), ("requirements.txt", "lo que pide el servicio, con versión fija; scikit-learn ya no hace falta")],
                "ojo": "El tag dice de qué commit salió solo si no había cambios sin guardar. Los nombres de esta hoja llevan hoja-ruta-; el tuyo sería clasificador.",
            },
            {
                "titulo": "Prueba de humo: arranca y contesta",
                "fn": "docker run",
                "antes": CONSTRUIR, "despues": "docker rm -f hoja-ruta-api",
                "cmd": f"IMG={IMAGEN}:$(git rev-parse --short=7 HEAD)\ndocker run -d --name hoja-ruta-api -p 18121:8000 $IMG > /dev/null\n"
                       f"curl -s --retry 30 --retry-delay 1 --retry-all-errors localhost:18121/readyz; echo\ncurl -s {FOTO} \\\n  localhost:18121/v1/clasificar",
                "params": [("-p 18121:8000", "puerto de tu máquina : puerto del contenedor"), ("--retry-all-errors", "insiste mientras arranca, en vez de un sleep a ciegas"),
                           ("readyz", "contesta la versión del modelo que trae adentro")],
                "ojo": "La respuesta debe ser igual a la de la pestaña Servir, con la misma foto. «El contenedor está arriba» no es prueba: pide una clasificación.",
            },
            {
                "titulo": "Revisar lo que quedó adentro",
                "fn": "docker image inspect",
                "antes": CONSTRUIR,
                "cmd": f"IMG={IMAGEN}:$(git rev-parse --short=7 HEAD)\ndocker run --rm $IMG sh -c 'id -u; ls . modelos'\ndocker image inspect $IMG --format '{{{{.Os}}}}/{{{{.Architecture}}}}'",
                "params": [("id -u", "con qué usuario corre: 0 sería root"), ("ls", "ni fotos, ni CSV, ni el .joblib"), ("Architecture", "tiene que ser la de los nodos del clúster")],
                "ojo": "En una Mac con Apple Silicon sale arm64. Si tus nodos son x86, construye con --platform linux/amd64 o el pod muere con «exec format error».",
            },
            {
                "titulo": "Publicarla y anotar su digest",
                "fn": "digest",
                "antes": CONSTRUIR + "\ndocker run -d --name hoja-ruta-registro -p 18125:5000 registry:2 > /dev/null\nfor i in $(seq 50); do curl -sf localhost:18125/v2/ > /dev/null && break; sleep 0.2; done",
                "despues": "docker rm -f -v hoja-ruta-registro",
                "cmd": f"SHA=$(git rev-parse --short=7 HEAD)\nREMOTA=localhost:18125/{IMAGEN}:$SHA\ndocker tag {IMAGEN}:$SHA $REMOTA\ndocker push -q $REMOTA\n"
                       "docker buildx imagetools inspect $REMOTA --format '{{json .Manifest.Digest}}'",
                "params": [("push", "sube la imagen al registro (aquí, uno local de prueba)"), ("digest", "la huella de la imagen: cambia un byte y cambia el digest"),
                           ("tag", "un nombre que alguien puede mover a otra imagen")],
                "ojo": "Se construye una vez. A staging (el ensayo) y a producción va el mismo digest; si la reconstruyes para producción, ya es otra imagen sin probar.",
            },
            {
                "titulo": "El CI corre el gate antes de construir",
                "fn": "gate.py",
                "yaml": CI, "archivo": ".github/workflows/modelo.yml",
                "antes": "docker image inspect rhysd/actionlint:1.7.12 > /dev/null 2>&1 || docker pull -q rhysd/actionlint:1.7.12 > /dev/null",
                "correr": 'docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12 .github/workflows/modelo.yml && echo "sin errores"',
                "params": [("pull_request", "corre en cada PR, antes de juntar el cambio"), ("bajar.sh", "tu script: trae del bucket los datos y los modelos, que no están en git"),
                           ("--locked", "las versiones exactas de uv.lock, que haces con uv lock y va en git"), ("gate.py", "si sale con 1, el paso siguiente ya no corre"), ("${GITHUB_SHA::7}", "el commit, a 7 caracteres")],
                "ojo": "actionlint revisa cómo está escrito el YAML; no corre los pasos. En pull_request, GITHUB_SHA es un merge de prueba: la imagen que publicas se hace en el push a main.",
            },
        ],
    },
    {
        "id": "desplegar", "titulo": "Desplegar poco a poco", "corto": "Desplegar", "color": "#6150D9",
        "que": "Entra una imagen publicada. Sale el v4 atendiendo a todos, o el v3 de regreso. El clúster y el reparto se configuran con YAML; avanzar o regresar se opera.",
        "tarjetas": [
            {
                "titulo": "Pedir dos copias del v4 y revisar el YAML",
                "fn": "readinessProbe",
                "yaml": DEPLOYMENT, "archivo": "manifiestos/deployment.yaml",
                "correr": "docker run --rm -i ghcr.io/yannh/kubeconform:v0.8.0 -strict -verbose -kubernetes-version 1.37.0 - < manifiestos/deployment.yaml",
                "params": [("replicas", "cuántos pods (copias del contenedor) quieres vivos"), ("image", "la imagen de Empacar, por su commit"),
                           ("readinessProbe", "sin un 200 en /readyz, el pod no recibe tráfico"), ("-strict", "kubeconform también se queja de campos que no existen")],
                "ojo": "kubeconform revisa la forma sin necesitar un clúster. No sabe si la imagen existe ni si cabe en los nodos. Falta el Service de cada versión.",
            },
            {
                "titulo": "Aplicarlo y esperar a que esté listo",
                "fn": "rollout status",
                "cmd": "kubectl apply -f manifiestos/deployment.yaml\nkubectl rollout status deployment/clasificador-v4 --timeout=5m\nkubectl get pods -l modelo=v4 -o wide",
                "sin_correr": "pide un clúster de Kubernetes.",
                "params": [("apply", "guarda lo que quieres; el clúster trabaja solo hasta lograrlo"), ("rollout status", "espera y sale con error si no queda listo a tiempo"),
                           ("--timeout=5m", "cuánto esperar"), ("-l modelo=v4", "solo los pods con esa etiqueta")],
                "ojo": "apply contesta «created» o «configured» aunque la imagen no exista. La comprobación es rollout status, no apply. Y no regresa solo a la versión anterior.",
            },
            {
                "titulo": "Mandarle el 10 % del tráfico",
                "fn": "weight",
                "yaml": RUTA, "archivo": "manifiestos/ruta.yaml",
                "correr": "docker run --rm -i ghcr.io/yannh/kubeconform:v0.8.0 -strict -verbose -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' - < manifiestos/ruta.yaml",
                "params": [("canary", "la versión nueva atiende a unos pocos antes que a todos"), ("HTTPRoute", "la regla de reparto de Gateway API, la entrada al clúster"),
                           ("weight", "la proporción: 90 y 10 de 100"), ("parentRefs", "a qué Gateway (la puerta) se conecta")],
                "ojo": "El peso reparte peticiones, no personas: la misma persona puede ver v3 y luego v4. Gateway API se instala aparte, no viene en Kubernetes.",
            },
            {
                "titulo": "¿De verdad está llegando el 10 %?",
                "fn": "uniq -c",
                "cmd": "jq -r .modelo logs/canary.jsonl | sort | uniq -c",
                "params": [("jq -r .modelo", "la versión que contestó cada petición"), ("sort | uniq -c", "cuenta cuántas de cada una")],
                "ojo": "Cuenta lo que contestó, no lo que dice el YAML. El v4 debe salir cerca de 1 de cada 10; si sale 0, o los pesos no se aplicaron o el v4 no está contestando.",
            },
            {
                "titulo": "Decidir: promover, esperar o regresar",
                "fn": "decidir.py",
                "py": DECIDIR, "archivo": "decidir.py",
                "correr": "python decidir.py logs/canary.jsonl\npython decidir.py logs/canary-malo.jsonl",
                "params": [("errores", "parte de las peticiones con 5xx"), ("p99", "99 de cada 100 peticiones tardaron eso o menos, en ms"), ("> 4", "con 5 fallas o más y peor que el v3, se regresa sin esperar a las 500"), ("n < 500", "sin fallas, con pocas peticiones todavía no se promueve"),
                           ("* 1.1", "se acepta hasta 10 % más lento; con 820 peticiones, el p99 depende de las 8 peores")],
                "ojo": "El segundo log es otro canary, con un v4 que falla. Los límites se escriben antes. Promover es subir el peso por pasos (10, 50, 100). Si el v4 acierta más se ve días después, con las etiquetas.",
            },
            {
                "titulo": "Regresar al v3 es un revert",
                "fn": "git revert",
                "cmd": "cd manifiestos\ngit revert --no-edit HEAD > /dev/null\ngrep weight ruta.yaml\ngit log --oneline",
                "params": [("git revert", "un commit nuevo que deshace el último; no borra historia"), ("weight: 100", "todo el tráfico vuelve al v3"), ("manifiestos", "el repo que dice qué corre en el clúster")],
                "ojo": "Funciona rápido porque el v3 sigue encendido: no lo apagues hasta uno o dos días después de promover. Si el clúster no sigue a git (GitOps), falta kubectl apply.",
            },
        ],
    },
    {
        "id": "vigilar", "titulo": "Vigilar y decidir cuándo reentrenar", "corto": "Vigilar", "color": "#C9461C",
        "que": "Entran el log de predicciones y las etiquetas que llegan días después. Salen dos cosas: si toca reentrenar y qué fotos etiquetar. Se programa un job diario y se opera cuando avisa.",
        "tarjetas": [
            {
                "titulo": "¿Cambió lo que contesta el modelo?",
                "fn": "psi",
                "py": PSI.replace("import numpy as np", "import numpy as np, pandas as pd") + '''
d = pd.read_json("logs/predicciones.jsonl", lines=True)
partes = pd.crosstab(d.ts.str[5:10], d.categoria,
                     normalize="index")
normal = partes.loc[:"11-06"].mean()
hoy = partes.loc["11-07":].copy()
hoy["psi"] = [psi(normal, fila) for _, fila in hoy.iterrows()]
hoy.round(2)''',
                "params": [("psi", "population stability index: cuánto cambió un reparto; 0 es igual"), ("normalize", "qué parte de las respuestas del día fue de cada clase"),
                           ("normal", "la referencia: los primeros cuatro días"), ("0.1 y 0.2", "costumbre, no ley: menos de 0.1 es normal; más de 0.2 (otros usan 0.25), investiga")],
                "ojo": "No usa etiquetas, así que avisa el mismo día. Desde el 10 casi no contesta Guitarras ni Joyería. El PSI dice que algo cambió, no por qué; y con pocas respuestas al día sube solo.",
            },
            {
                "titulo": "¿Cambiaron las fotos que llegan?",
                "fn": "pd.cut",
                "py": 'import pandas as pd\nfrom psi import psi            # la función de la tarjeta 1\n\nd = pd.read_json("logs/predicciones.jsonl", lines=True)\n'
                      'rango = pd.cut(d.brillo, [0, .3, .4, .5, .6, .7, 1])\npartes = pd.crosstab(d.ts.str[5:10], rango, normalize="index")\n'
                      'normal = partes.loc[:"11-06"].mean()\nfor dia in ("11-08", "11-09", "11-10", "11-11"):\n    print(dia, round(psi(normal, partes.loc[dia]), 2))',
                "params": [("brillo", "el promedio de los pixeles de cada foto, guardado en el log"), ("pd.cut", "mete cada número en un rango, para poder comparar repartos")],
                "ojo": "Se llama data drift: las fotos llegan más oscuras desde el día 10, y el 2.27 es tan alto porque dos rangos se quedaron vacíos. Primero busca un cambio propio (la app, el gateway): eso se corrige, no se reentrena.",
            },
            {
                "titulo": "Aciertos, con las etiquetas que llegan tarde",
                "fn": "merge",
                "py": 'import pandas as pd\n\nd = pd.read_json("logs/predicciones.jsonl", lines=True)\nfinales = pd.read_csv("etiquetas_tarde.csv")\n'
                      'd = d.merge(finales, on="publicacion_id")\nd["acierto"] = d.categoria == d.categoria_final\n'
                      'por_dia = d.groupby(d.ts.str[5:10]).acierto\npor_dia.agg(["count", "mean"]).round(2)',
                "params": [("merge", "junta cada predicción con su etiqueta final, por publicación"), ("etiquetas_tarde.csv", "lo que confirmó moderación hasta el día 13"), ("count", "cuántas de las 250 del día ya tienen etiqueta"), ("mean", "de esas, qué parte acertó")],
                "ojo": "En días normales acierta cerca de 0.85. El 0.93 del test era optimista: son solo 40 vendedores, y la receta se escogió viéndolo. Con 60 etiquetas, un día se mueve ±9 puntos por azar.",
            },
            {
                "titulo": "¿Ya toca reentrenar?",
                "fn": "rolling",
                "py": 'import pandas as pd\n\ndiario = pd.read_csv("logs/diario.csv", index_col="dia")\ndiario["psi_alto"] = diario.psi > 0.2\n'
                      'diario["bajan"] = diario.aciertos < 0.85 - 0.03\ntres = diario[["psi_alto", "bajan"]].rolling(3).sum() == 3\n'
                      'diario["aviso"] = tres.any(axis=1)\ndiario.tail(5)',
                "params": [("diario.csv", "una fila por día con el PSI y los aciertos de las tarjetas 1 y 3"), ("0.85 - 0.03", "lo que acierta en días normales, menos 3 puntos"),
                           ("rolling", "mira ventanas de 3 días: tienen que salir mal los tres, un día raro no avisa"), ("any", "basta una de las dos señales")],
                "ojo": "El aviso abre un ticket, no publica un modelo. Aquí primero se busca por qué llegan oscuras. Si toca reentrenar, se empieza desde Datos y se pasa por el mismo gate. Aparte, hazlo cada mes aunque nada avise.",
            },
            {
                "titulo": "Escoger qué fotos mandar a etiquetar",
                "fn": "nsmallest",
                "py": 'import pandas as pd\n\nd = pd.read_json("logs/predicciones.jsonl", lines=True)\nd = d[d.ts >= "2026-11-10"]\nazar = d.sample(25, random_state=7)\n'
                      'dudosas = d.drop(azar.index).nsmallest(75, "prob")\ncola = pd.concat([dudosas.assign(motivo="duda"),\n                  azar.assign(motivo="azar")])\ncola.to_csv("por_etiquetar.csv", index=False)\n'
                      'cola.groupby("motivo").prob.agg(["count", "mean"]).round(2)',
                "params": [("nsmallest", "las 75 donde el modelo estuvo menos seguro: de ahí suele aprender más"), ("sample", "25 al azar, sacadas primero y de todas, para medir cómo va de verdad"), ("motivo", "por qué entró cada una; se guarda con la etiqueta")],
                "ojo": "Solo con las dudosas nunca ves los errores donde el modelo estaba seguro. Para medir aciertos usa solo las de azar, y junta varias tandas: 25 dan un margen de ±20 puntos.",
            },
            {
                "titulo": "De una respuesta hasta los datos que la hicieron",
                "fn": "request_id",
                "cmd": "FILA=$(grep '\"r-01234\"' logs/predicciones.jsonl)\nMODELO=$(echo \"$FILA\" | jq -r .modelo)\nSNAP=$(jq -r .snapshot modelos/$MODELO.json)\necho \"$FILA\" | jq -c '{request_id, categoria, prob, modelo}'\n"
                       "jq -c '{snapshot, commit, semilla, class_weight}' modelos/$MODELO.json\njq -c .filas datasets/$SNAP/tarjeta.json",
                "params": [("request_id", "el folio que te pasa soporte: «esta foto salió mal»"), ("modelos/v4.json", "la nota de Entrenar; su commit es el del entrenamiento, no el de la imagen"), ("tarjeta.json", "la nota de Congelar")],
                "ojo": "Si esta cadena se corta en algún paso, no puedes explicar una respuesta ni repetir el modelo. Pruébala antes de necesitarla.",
            },
        ],
    },
    {
        "id": "trampas", "titulo": "Trampas que no truenan", "corto": "Trampas", "color": "#C2441D",
        "que": "Todo corre, nada da error y el resultado está mal. En cada una: ✖ así se ve el error, ✔ así sí se arregla.",
        "tarjetas": [
            {
                "titulo": "Partir fotos al azar: el mismo vendedor en los dos lados",
                "fn": "train_test_split",
                "py": f'import numpy as np\nfrom sklearn.ensemble import ExtraTreesClassifier\nfrom sklearn.model_selection import train_test_split\nfrom datos import cargar\n\nmodelo = ExtraTreesClassifier(100, random_state=7)\n'
                      f'Xa, ya = cargar("{SNAP}", "train")\nXb, yb = cargar("{SNAP}", "test")\nX, Xt, y, yt = train_test_split(\n    np.vstack([Xa, Xb]), np.hstack([ya, yb]), random_state=7)\nround(modelo.fit(X, y).score(Xt, yt), 3)',
                "bien": f'from sklearn.ensemble import ExtraTreesClassifier\nfrom datos import cargar\n\nmodelo = ExtraTreesClassifier(100, random_state=7)\nX, y = cargar("{SNAP}", "train")\n# test: otros vendedores\nXt, yt = cargar("{SNAP}", "test")\nround(modelo.fit(X, y).score(Xt, yt), 3)',
                "ojo": "El modelo reconoce el fondo del vendedor y sus fotos casi repetidas, no el objeto. El número alto es el falso: en producción llegan vendedores nuevos.",
            },
            {
                "titulo": "Un total que sube y esconde una clase",
                "fn": "accuracy_score",
                "py": f'import joblib\nfrom sklearn.metrics import accuracy_score\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "test")\nfor nombre in ("v3", "v4-rc1"):\n    p = joblib.load(f"modelos/{{nombre}}.joblib").predict(X)\n    print(nombre, round(accuracy_score(y, p), 2))',
                "bien": f'import joblib\nfrom sklearn.metrics import recall_score\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "test")\nfor nombre in ("v3", "v4-rc1"):\n    p = joblib.load(f"modelos/{{nombre}}.joblib").predict(X)\n    peor = recall_score(y, p, average=None).min()\n    print(nombre, "la peor clase:", round(peor, 2))',
                "ojo": "Las clases con más fotos mandan en el total. Pon en el gate la peor clase, no solo el promedio.",
            },
            {
                "titulo": "Pesos del v4 con la lista de clases del v3",
                "fn": "CLASES",
                "py": 'from clasificador import sesion\nfrom preproceso import preparar\n\n# el orden que usaba el código viejo\nCLASES = ["Celulares", "Bicicletas", "Guitarras", "Joyería"]\n'
                      'x = preparar("fotos/P-1001.png")[None]\nprob = sesion.run(["probabilities"], {"X": x})[0][0]\nprint(CLASES[prob.argmax()], prob.max().round(2))',
                "bien": 'import json\nfrom clasificador import META, sesion\nfrom preproceso import preparar\n\n# el orden que viaja con los pesos\nCLASES = json.loads(META["clases"])\n'
                        'x = preparar("fotos/P-1001.png")[None]\nprob = sesion.run(["probabilities"], {"X": x})[0][0]\nprint(CLASES[prob.argmax()], prob.max().round(2))',
                "ojo": "P-1001 es una bicicleta. Responde 200, rápido y con la misma seguridad, pero con otro nombre. Pesos, clases y código salen juntos o no salen.",
            },
            {
                "titulo": "El servicio prepara la foto distinto",
                "fn": "[:, :, ::-1]",
                "py": f'import joblib\nfrom datos import cargar\n\nX, y = cargar("{SNAP}", "test")\n# azul, verde, rojo: así abre las fotos OpenCV\nbgr = X.reshape(-1, 64, 3)[:, :, ::-1].reshape(-1, 192)\nmodelo = joblib.load("modelos/v4.joblib")\nround(modelo.score(bgr, y), 3)',
                "bien": f'import joblib\nfrom datos import cargar\n\n# rojo, verde, azul: lo que hace preparar()\nX, y = cargar("{SNAP}", "test")\nmodelo = joblib.load("modelos/v4.joblib")\nround(modelo.score(X, y), 3)',
                "ojo": "Se llama training-serving skew. Mismos pesos y mismas fotos, solo cambió el orden de los colores. Compruébalo mandando el test por el servicio real, no solo por Python.",
            },
            {
                "titulo": "Desplegar latest",
                "fn": "latest",
                "antes": "for v in v3 v4; do printf \"FROM scratch\\nLABEL modelo=$v\\n\" | docker build -q -t hoja-ruta-app:$v - > /dev/null; done\ndocker tag hoja-ruta-app:v3 hoja-ruta-app:latest",
                "despues": "docker rmi hoja-ruta-app:v3 hoja-ruta-app:v4 hoja-ruta-app:latest",
                "cmd": "docker image inspect hoja-ruta-app:latest --format '{{.Config.Labels.modelo}}'\n# alguien publica otra con el mismo nombre\ndocker tag hoja-ruta-app:v4 hoja-ruta-app:latest\ndocker image inspect hoja-ruta-app:latest --format '{{.Config.Labels.modelo}}'",
                "bien": "docker image inspect hoja-ruta-app:v3 --format '{{.Config.Labels.modelo}}'\n# alguien publica otra con el mismo nombre\ndocker tag hoja-ruta-app:v4 hoja-ruta-app:latest\ndocker image inspect hoja-ruta-app:v3 --format '{{.Config.Labels.modelo}}'",
                "ojo": "Con latest, dos pods del mismo Deployment pueden correr modelos distintos y no hay «versión anterior» a la cual volver. Un tag por commit, o mejor el digest.",
            },
            {
                "titulo": "Vigilar solo el servidor",
                "fn": "status",
                "py": 'import pandas as pd\n\nd = pd.read_json("logs/predicciones.jsonl", lines=True)\nd = d[d.ts >= "2026-11-08"]\nd["error"] = d.status >= 500\n'
                      'por_dia = d.groupby(d.ts.str[5:10])\npd.DataFrame({"errores": por_dia.error.mean(),\n              "p99": por_dia.ms.quantile(0.99),\n              "prob": por_dia.prob.mean()}).round(2)',
                "bien": 'import pandas as pd\n\nd = pd.read_json("logs/predicciones.jsonl", lines=True)\nd = d[d.ts >= "2026-11-08"]\nd["guitarras_y_joyería"] = d.categoria.isin(\n    ["Guitarras", "Joyería"])\n'
                        'por_dia = d.groupby(d.ts.str[5:10])\npor_dia[["brillo", "guitarras_y_joyería"]].mean().round(2)',
                "ojo": "Cero errores, rápido y casi con la misma seguridad, mientras dos clases casi desaparecen. Vigila también lo que entra (brillo) y lo que contesta (reparto de clases).",
            },
            {
                "titulo": "| tee se come el «no pasa» del gate",
                "fn": "pipefail",
                "cmd": "bash -e -c 'python gate.py v3 v4-rc1 | tee reporte.txt; echo \"sigue: publicar\"'",
                "bien": "bash -eo pipefail -c 'python gate.py v3 v4-rc1 | tee reporte.txt; echo \"sigue: publicar\"'",
                "ojo": "El código de una tubería es el de su último comando, tee, que sale bien. En GitHub Actions, un run sin shell corre con bash -e, sin pipefail: escribe shell: bash y lo trae.",
            },
            {
                "titulo": "«Cero errores» con 40 peticiones",
                "fn": "head(40)",
                "py": 'import pandas as pd\n\nd = pd.read_json("logs/canary-malo.jsonl", lines=True)\npocas = d[d.modelo == "v4"].head(40)\nerrores = (pocas.status >= 500).sum()\nprint(len(pocas), "peticiones,", errores, "errores: promover")',
                "bien": 'import pandas as pd\n\nd = pd.read_json("logs/canary-malo.jsonl", lines=True)\nerror = d[d.modelo == "v4"].status >= 500\nprint(f"0 errores en 40: puede fallar hasta {3 / 40:.1%}")\n'
                        'print(f"{len(error)} peticiones: falla {error.mean():.1%}, regresar")',
                "ojo": "Regla del 3: si viste 0 errores en n peticiones, la falla real puede ser de hasta 3/n (con 95 % de confianza). Decide antes cuántas peticiones vas a esperar.",
            },
        ],
    },
]

DATOS_PARTIDA = [
    ("alba/", """publicaciones.csv  1,392, con etiquetas sucias
fotos/             una de 32×32 por publicación
partidas.csv       limpias, en train y test
datasets/          dos snapshots congelados
*.py               el código de las tarjetas
modelos/           v3, v4-rc1 y v4
Dockerfile, .github/workflows/modelo.yml
manifiestos/       otro repo: el clúster
logs/              dos canary y diez días"""),
    ("publicaciones.csv", """publicacion_id,vendedor_id,categoria,
creada,foto

P-1001,V-201,Bicicletas,
2026-09-01,fotos/P-1001.png"""),
    ("lo que viaja de un paso al otro", """Datos      partidas.csv
Congelar   ds-2026-11-01, con sus huellas
Entrenar   v4.joblib + v4.json
Gate       código de salida 0
Exportar   v4.onnx
Servir     app.py, probado con curl
Empacar    imagen con su commit y digest
Desplegar  90/10 → 100 %, o regreso al v3
Vigilar    por_etiquetar.csv → otra vez Datos"""),
]

HOJA = Hoja(
    id="recorrido",
    titulo="Del dato a producción: el camino completo de un modelo",
    h1="Del dato a producción",
    kicker="MLOps de punta a punta · hoja rápida",
    descripcion="El camino completo de un modelo en un solo proyecto chico: datos, snapshot, entrenamiento, gate, ONNX, API, imagen, CI, canary y monitoreo, con salidas reales.",
    lead="¿En qué paso voy, qué entra, qué sale y con qué línea compruebo que quedó bien? Un solo proyecto chico cruza las %%S%% pestañas: "
         "%%N%% tarjetas con su código y, salvo una que pide clúster, lo que imprimió de verdad. Las otras hojas enseñan cada herramienta; esta, el camino.",
    datos_titulo="<b>El proyecto de partida</b> · Alba, un marketplace de cosas usadas: el <b>v3</b> está en producción y vas a llevar el <b>v4</b>. Las fotos y los logs son inventados, y se escogieron para que la historia se vea clara: con tus datos saldrán otros números.",
    datos=DATOS_PARTIDA, secciones=SECCIONES, fuentes=AQUI, crear_mundo=crear_mundo, versiones=versiones, entorno=ENTORNO,
)

if __name__ == "__main__":
    HOJA.main()
