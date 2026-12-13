#!/usr/bin/env bash
# Arma el contexto de construcción de la imagen (lo que docker buildx manda al constructor) en ~/dojo-b5/contexto/. En tu Mac.
#   bash mac/contexto.sh                          # con el modelo de ~/dojo-a4/modelo/ (la estación 4 de «Tu GPU en casa»)
#   bash mac/contexto.sh ~/otra-a4                # con el modelo de otra carpeta de la estación 4
#   bash mac/contexto.sh ~/dojo-a4 --salida DIR   # en otra carpeta (para una prueba)
# Copia byte por byte: imagen/Dockerfile, .dockerignore y arranque.py; imagen/camara/ (las copias de las estaciones 2, 3 y 4,
# revisadas contra los sha256 de caso.env); caso.env; y el contrato del modelo (model.onnx, labels.json, preprocesado.json,
# export.json) desde la estación 4, revisado contra export.json. Escribe contrato.json (lo que arranque.py exige) y HUELLA: los
# 12 primeros del sha256 de todo el contexto, que será la etiqueta de la imagen (dojo/banda:<HUELLA>). Mismo contenido → misma
# huella → misma etiqueta. La fecha de cada archivo sale de su contenido (2026-01-01 + unos segundos que dependen de su sha256):
# la capa no cambia por la hora, y si el contenido cambia, cambia la fecha. Con UNA fecha fija para todo, BuildKit (que manda el
# contexto comparando fecha y tamaño) puede creer que un archivo del mismo tamaño no cambió y meter el viejo (pasa con HUELLA,
# que siempre mide 13 bytes): la imagen se etiqueta con la huella nueva y lleva adentro la vieja.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
sha256() { if command -v sha256sum > /dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
A4="$HOME/dojo-a4"; SAL="$HOME/dojo-b5/contexto"
[ $# -gt 0 ] && [ "${1:0:2}" != "--" ] && { A4="$1"; shift; }
while [ $# -gt 0 ]; do
  case "$1" in
    --salida) SAL="${2:?--salida pide una carpeta}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
M="$A4/modelo"
for f in model.onnx labels.json preprocesado.json export.json; do
  [ -f "$M/$f" ] || { echo "✗ falta $M/$f: la estación 4 de «Tu GPU en casa» deja el modelo ahí (o el plan B de la estación 2: mac/resnet50-imagenet.py)"; exit 1; }
done

echo "== las copias de las estaciones 2, 3 y 4 (imagen/camara/) contra caso.env"
for par in camara.py:CAMARA_SHA256 gst.py:GST_SHA256 captura.py:CAPTURA_SHA256 caso.env:CASO_CAMARA_SHA256 motor.py:MOTOR_SHA256 preprocess.py:PREPROCESS_SHA256; do
  f="${par%%:*}"; k="${par##*:}"
  [ "$(sha256 "$KIT/imagen/camara/$f")" = "$(leer "$k")" ] || { echo "✗ imagen/camara/$f no es la copia de su estación ($k en caso.env): no se arma"; exit 1; }
  echo "   ✓ $f  $(leer "$k" | cut -c1-16)…"
done

echo "== el modelo: $M"
read -r ONNX_DICE OPSET <<< "$(python3 -c 'import json,sys; e=json.load(open(sys.argv[1])); print(e["onnx_sha256"], e.get("opset", "?"))' "$M/export.json")"
ONNX_SHA="$(sha256 "$M/model.onnx")"
[ "$ONNX_DICE" = "$ONNX_SHA" ] || { echo "✗ export.json habla de otro ONNX (onnx_sha256 ${ONNX_DICE:0:16}…, el archivo es ${ONNX_SHA:0:16}…): exporta otra vez"; exit 1; }
[ "$OPSET" != "?" ] && [ "$OPSET" -le "$(leer OPSET_MAX)" ] || { echo "✗ opset $OPSET: TensorRT 8.2 entiende hasta el $(leer OPSET_MAX)"; exit 1; }
echo "   ✓ model.onnx ${ONNX_SHA:0:16}… ($(($(wc -c < "$M/model.onnx") / 1000000)) MB) · opset $OPSET · es el de export.json"

rm -rf "$SAL"; mkdir -p "$SAL/camara" "$SAL/modelo"
cp "$KIT/imagen/Dockerfile" "$KIT/imagen/.dockerignore" "$KIT/imagen/arranque.py" "$SAL/"
cp "$KIT/caso.env" "$SAL/caso.env"
cp "$KIT"/imagen/camara/{camara.py,gst.py,captura.py,motor.py,preprocess.py,caso.env} "$SAL/camara/"
cp "$M"/{model.onnx,labels.json,preprocesado.json,export.json} "$SAL/modelo/"
python3 - "$SAL" "$ONNX_SHA" "$OPSET" <<'PY'
import hashlib, json, sys
from pathlib import Path
sal, onnx, opset = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
caso = {}
for l in (sal / "caso.env").read_text().splitlines():
    l = l.split("#", 1)[0].strip()
    if "=" in l:
        k, v = l.split("=", 1); caso[k.strip()] = v.strip()
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
contrato = {"esquema": "borde/contrato v1", "onnx_sha256": onnx, "opset": opset, "labels_sha256": h(sal / "modelo/labels.json"),
            "preprocesado_sha256": h(sal / "modelo/preprocesado.json"), "entrada": caso["ENTRADA"], "lado": int(caso["LADO"]),
            "precision": caso["PRECISION"], "tensorrt": caso["TRT_VERSION_ESPERADA"], "workspace_mib": int(caso["WORKSPACE_MIB"]),
            "base": caso["BASE_IMAGEN"] + "@" + caso["BASE_DIGEST"]}
(sal / "contrato.json").write_text(json.dumps(contrato, ensure_ascii=False, indent=2) + "\n")
PY
HUELLA="$(cd "$SAL" && find . -type f ! -name HUELLA | LC_ALL=C sort | while read -r f; do echo "$(sha256 "$f")  $f"; done | shasum -a 256 | cut -c1-12)"
python3 - "$SAL/contrato.json" "$HUELLA" <<'PY'
import json, sys
p, h = sys.argv[1], sys.argv[2]
c = json.load(open(p)); c["huella"] = h
open(p, "w").write(json.dumps(c, ensure_ascii=False, indent=2) + "\n")
PY
echo "$HUELLA" > "$SAL/HUELLA"
python3 - "$SAL" <<'PY'
import hashlib, os, sys
base = 1767225600                                    # 2026-01-01 00:00 UTC
for raiz, dirs, archivos in os.walk(sys.argv[1]):
    for a in archivos:
        p = os.path.join(raiz, a)
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for trozo in iter(lambda: f.read(1 << 20), b""):
                h.update(trozo)
        t = base + int(h.hexdigest()[:8], 16) % 31536000   # la fecha sale del contenido: otro contenido, otra fecha
        os.utime(p, (t, t))
    os.utime(raiz, (base, base))
PY
echo "== el contexto: $SAL ($(du -sh "$SAL" | cut -f1), $(find "$SAL" -type f | wc -l | tr -d ' ') archivos)"
(cd "$SAL" && find . -type f | LC_ALL=C sort | while read -r f; do printf '   %-26s %12s\n' "${f#./}" "$(wc -c < "$f" | tr -d ' ')"; done)
echo "✓ huella $HUELLA → la imagen será $(leer IMAGEN):$HUELLA (DOJO_IMAGEN la cambia)"
