#!/usr/bin/env bash
# La hoja de corrida de la Jetson, de punta a punta, en contenedores de TU Mac con engines falsos (sin GPU ni TensorRT) y con
# el paquete de verdad (el ONNX que salió del reentreno). Sirve para dos cosas: probar que los scripts de jetson/ encadenan
# (servicio → adoptar → instalar → construir → sombra → evaluar → promover → vigilancia → historial) y dejar las capturas
# con la forma exacta de las reales: hacer_muestras.py las convierte en las MUESTRAS del kit. ≈ 3 min.
#   bash probar-jetson.sh --paquete ~/dojo-b7/paquete/m2-… [--salida DIR]
# Nombres dojo-prueba-j-*: no toca la banda de verdad ni las otras pruebas. Los borra al final.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-ota"
PAQ=""; SALIDA="${DOJO_B7:-$HOME/dojo-b7}/corrida-jetson"
while [ $# -gt 0 ]; do
  case "$1" in
    --paquete) PAQ="${2:?}"; shift 2 ;;
    --salida) SALIDA="${2:?}"; shift 2 ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
done
[ -f "$PAQ/manifiesto.json" ] || { echo "✗ --paquete <carpeta con manifiesto.json> (pipeline/paquete.py)"; exit 1; }
IMG="${DOJO_IMAGEN:-$(cat "${DOJO_B7:-$HOME/dojo-b7}/imagen.txt" 2>/dev/null)}"
docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»"; exit 1; }
T="$(mktemp -d)"; P=dojo-prueba-j
V="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$PAQ/manifiesto.json")"
mkdir -p "$T/offline/secretos" "$T/entrante" "$T/capturas"; echo prueba > "$T/offline/secretos/token"; chmod 600 "$T/offline/secretos/token"
cp -R "$PAQ" "$T/entrante/$V"
export DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CONTENEDOR_BANDA=$P-banda DOJO_CONTENEDOR_ENVIADOR=$P-enviador DOJO_VOLUMEN_MODELOS=$P-modelos \
  DOJO_VOLUMEN_MOTORES=$P-motores DOJO_VOLUMEN_DATOS=$P-datos DOJO_ENTRANTE="$T/entrante" DOJO_CAPTURAS="$T/capturas" DOJO_RUNTIME="" \
  DOJO_OTA_ENV="-e DOJO_OTA_FALSO=1 -e DOJO_OTA_S_CONSTRUIR=3" DOJO_ESPERA_PASO_S=1 DOJO_ESPERA_S=5 DOJO_OFFLINE_DIR="$T/offline" \
  DOJO_TOKEN="$T/offline/secretos/token" DOJO_RECEPTOR="http://127.0.0.1:9" DOJO_RED_ENVIADOR=bridge DOJO_BANDA=b1 \
  DOJO_BANDA_ARGS="--fuente sintetica --ritmo 40" DOJO_VIGILAR_PASO_S=2 DOJO_VIGILAR_MAX_S=120
export DOJO_B5_ARGS="--init --memory 1152m -v $P-motores:/motores -e DOJO_OTA_FALSO=1 -e DOJO_OTA_VIGILAR_CADA_S=1 -e DOJO_OTA_ARRANQUE_MAX_S=30 -e DOJO_OTA_S_CONSTRUIR=3"
limpiar() { docker rm -fv $P-banda $P-enviador > /dev/null 2>&1; for v in modelos motores datos; do docker volume rm $P-$v > /dev/null 2>&1; done; }
trap 'limpiar; rm -rf "$T"' EXIT
limpiar
J="$KIT/jetson"
paso() { echo "== $*"; }
paso preparar; bash "$J/preparar.sh" > /dev/null
paso servicio; bash "$J/servicio.sh" instalar > /dev/null
paso adoptar; bash "$J/ota.sh" adoptar | tail -2
# En la Jetson, adoptar reusa el engine de la estación 5 (la misma llave en /motores): la ranura a queda lista. Aquí /motores
# está vacío: se construye el falso en caliente, con memoria fingida, y esa captura no se guarda (no existe en la Jetson).
DOJO_OTA_ENV="$DOJO_OTA_ENV -e DOJO_OTA_MEMAVAILABLE_MB=3300" bash "$J/ota.sh" construir a > /dev/null; rm -f "$T/capturas/construir.txt"
paso "instalar $V"; bash "$J/ota.sh" instalar "$V" | tail -3
paso "construir b (ventana)"; bash "$J/construir.sh" b | tail -2
paso "sombra iniciar b"; bash "$J/ota.sh" sombra iniciar b | tail -2
source "$J/comun.sh"
for _ in $(seq 1 120); do
  N="$(docker exec $P-banda cat /dev/shm/dojo-ota.json 2>/dev/null | clave pares)"; [ "${N:-0}" -ge 1000 ] 2>/dev/null && break; sleep 2
done
echo "   pares ${N:-?}"
paso evaluar; bash "$J/ota.sh" evaluar | grep -E "^(decision|razon) "
paso promover; bash "$J/ota.sh" promover | tail -2
paso vigilancia; bash "$J/vigilar.sh" | tail -3
paso historial; bash "$J/ota.sh" historial > /dev/null
paso estado; bash "$J/estado.sh" > /dev/null 2>&1
mkdir -p "$SALIDA"; cp "$T"/capturas/*.txt "$SALIDA/"
echo "✓ capturas en $SALIDA: $(ls "$SALIDA" | tr '\n' ' ')"
