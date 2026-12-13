#!/usr/bin/env bash
# Deja la Jetson lista para correr el preprocesado y el engine desde Python 3.6. Una vez. ≈ 2 min con internet (estimación).
#   ssh -t jetson-dojo 'bash ~/dojo/tensorrt/preparar.sh'      (sudo pide tu contraseña para apt)
# Qué hace, y por qué:
#   1. apt: python3-pip y python3-numpy de Ubuntu 18.04 (numpy 1.13.3). NO el numpy de pip: el 1.19.5 truena con
#      «Illegal instruction (core dumped)» en la Nano (numpy issue #18131; NVIDIA lo cita en su foro).
#   2. pip 21.3.1 en --user: el último que corre en Python 3.6 (pip 22.0 pide 3.7). El pip 9 de Ubuntu 18.04 no entiende las
#      ruedas manylinux2014 e intentaría compilar Pillow desde el código.
#   3. Pillow 8.4.0 en --user: el último con rueda cp36 (manylinux2014_aarch64 en PyPI). El python3-pil de Ubuntu 18.04 es la
#      5.1 y preprocess.py usa ImageOps.exif_transpose, que llegó en Pillow 6.0.
#   Siempre «python3 -m pip», nunca «pip3»: después de subir pip en --user, el pip3 de apt deja de servir.
# Nada más: ni apt upgrade, ni PyTorch, ni OpenCV. Deja ~/dojo/tensorrt/capturas/preparar.txt.
set -uo pipefail
# Python 3.6 toma la codificación del locale: por SSH puede quedar en ASCII y tronar con una «á». UTF-8 siempre.
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
PIP_V="$(leer PIP_VERSION)"; PILLOW_V="$(leer PILLOW_VERSION)"
[ -n "$PIP_V" ] && [ -n "$PILLOW_V" ] || { echo "✗ no encuentro PIP_VERSION o PILLOW_VERSION en $AQUI/caso.env"; exit 1; }
SAL="${SALIDA:-$HOME/dojo/tensorrt/capturas/preparar.txt}"
mkdir -p "$(dirname "$SAL")"
SUDO=sudo; [ "$(id -u)" = 0 ] && SUDO=""
FOTO="$(sed -n 2p "$HOME/dojo/fotos/indice.csv" 2>/dev/null | cut -d, -f1)"

versiones() {
  python3 - "$AQUI" <<'PY'
import platform, sys
print("python {} {}".format(platform.python_version(), platform.machine()))
try:
    import pip
    print("pip {} {}".format(pip.__version__, pip.__file__.rsplit("/", 2)[0]))
except ImportError:
    print("pip no está")
try:
    import numpy
    print("numpy {} {}".format(numpy.__version__, numpy.__file__.rsplit("/", 2)[0]))
except ImportError:
    print("numpy no está")
try:
    import PIL
    from PIL import ImageOps
    print("pillow {} {} exif_transpose={}".format(PIL.__version__, PIL.__file__.rsplit("/", 2)[0], "si" if hasattr(ImageOps, "exif_transpose") else "no"))
except ImportError:
    print("pillow no está")
try:
    import tensorrt
    print("tensorrt {}".format(tensorrt.__version__))
except ImportError:
    print("tensorrt no está")
PY
}

{
  echo "# preparar | preparar.sh v1 | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### antes"
  versiones
  echo "### apt"
  $SUDO apt-get update -qq 2>&1 | tail -3
  $SUDO apt-get install -y --no-install-recommends python3-pip python3-numpy 2>&1 | grep -vE "^(Reading|Building|Selecting|Preparing|Unpacking|Get:)" | tail -12
  echo "### pip"
  python3 -m pip install --user --upgrade "pip==$PIP_V" 2>&1 | tail -4
  echo "### pillow"
  python3 -m pip install --user "Pillow==$PILLOW_V" 2>&1 | tail -4
  echo "### despues"
  versiones
  echo "### prueba"
  if [ -n "$FOTO" ]; then
    python3 - "$AQUI" "$HOME/dojo/fotos/$FOTO" <<'PY'
import hashlib, sys
sys.path.insert(0, sys.argv[1])
from preprocess import preprocess
x = preprocess(open(sys.argv[2], "rb").read())
print("foto {}".format(sys.argv[2].split("/fotos/")[-1]))
print("tensor {} {} media {:.4f} min {:.4f} max {:.4f}".format("x".join(str(d) for d in x.shape), x.dtype, float(x.mean()), float(x.min()), float(x.max())))
print("preprocess_sha256 {}".format(hashlib.sha256(open(sys.argv[1] + "/preprocess.py", "rb").read()).hexdigest()))
PY
  else
    echo "(no hay ~/dojo/fotos/indice.csv: corre mac/llevar.sh antes para probar el preprocesado con una foto)"
  fi
  echo "### fin"
} 2>&1 | tee "$SAL"
echo "→ $SAL"
