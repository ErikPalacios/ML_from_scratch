#!/usr/bin/env bash
# Construye el engine de TensorRT en la Jetson, a partir del ONNX: una precisión por corrida. Minutos (estimación del kit:
# de 3 a 10 según la precisión). Sin sudo. Deja ~/dojo/motores/resnet50-<p>.engine y ~/dojo/tensorrt/capturas/construir-<p>.txt.
#   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp32'     # fp32, fp16 o int8
# Antes de llamar a trtexec se detiene (sección «### alto») si:
#   - el ONNX dice un opset más nuevo que OPSET_MAX (TensorRT 8.2: «supports operators up to Opset 13»);
#   - la memoria disponible no alcanza para WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB (CPU y GPU comparten los mismos 4 GB).
# trtexec (TensorRT 8.2.1): --onnx, --saveEngine, --workspace (MiB), --shapes (la entrada de batch dinámico, fija en 1),
# --buildOnly (sin medir: eso es medir.sh) y --fp16 o --int8. Sin --calib, --int8 pone rangos inventados (±2, ±4): el engine
# sirve para ver qué dice TensorRT de INT8 en esta GPU, no para clasificar. tegrastats corre al lado (pico de memoria).
set -uo pipefail
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
P="${1:-}"
case "$P" in
  fp32) BANDERA="" ;;
  fp16) BANDERA="--fp16" ;;
  int8) BANDERA="--int8" ;;
  *) echo "uso: bash construir.sh <fp32|fp16|int8>"; exit 2 ;;
esac
DOJO="${DOJO:-$HOME/dojo}"
TRTEXEC="${TRTEXEC:-$(leer TRTEXEC)}"
OPSET_MAX="$(leer OPSET_MAX)"; W="$(leer WORKSPACE_MIB)"; R="$(leer RESERVA_CONSTRUIR_MIB)"
E="$(leer ENTRADA)"; LADO="$(leer LADO)"; MS="$(leer TEGRA_CONSTRUIR_MS)"
MODELO="$DOJO/modelo/model.onnx"
MOTOR="$DOJO/motores/resnet50-$P.engine"
SAL="$DOJO/tensorrt/capturas/construir-$P.txt"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"; [ -n "${TP:-}" ] && kill "$TP" 2>/dev/null' EXIT
mkdir -p "$DOJO/motores" "$(dirname "$SAL")"
disponible() { awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo; }

capturar() {
  echo "# construir | construir.sh v1 | $P | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### onnx"
  python3 "$AQUI/onnx_info.py" --max "$OPSET_MAX" "$MODELO"; OK_ONNX=$?
  echo "### memoria antes"
  grep -E "^(MemTotal|MemAvailable|SwapTotal|SwapFree):" /proc/meminfo
  echo "### nvpmodel"
  nvpmodel -q 2>&1 || echo "(nvpmodel -q no respondió)"
  if [ "$OK_ONNX" -ne 0 ]; then
    echo "### alto"
    echo "opset: el ONNX no pasa la revisión de arriba (opset > $OPSET_MAX o el archivo no se pudo leer). No se llama a trtexec."
    echo "### fin"; return 1
  fi
  if [ ! -x "$TRTEXEC" ]; then
    echo "### alto"
    echo "trtexec: no está en $TRTEXEC. En JetPack viene en el paquete libnvinfer-bin (ls /usr/src/tensorrt/bin/)."
    echo "### fin"; return 1
  fi
  if [ "$(disponible)" -lt $((W + R)) ]; then
    echo "### alto"
    echo "memoria: hay $(disponible) MiB disponibles y construir pide $((W + R)) (WORKSPACE_MIB $W + RESERVA_CONSTRUIR_MIB $R)."
    echo "¿Está el escritorio prendido (estación 1) u otro programa usando la GPU? No se llama a trtexec."
    echo "### fin"; return 1
  fi
  CMD=("$TRTEXEC" "--onnx=$MODELO" "--saveEngine=$MOTOR" "--workspace=$W" "--shapes=$E:1x3x${LADO}x${LADO}" --buildOnly)
  [ -n "$BANDERA" ] && CMD+=("$BANDERA")
  echo "### comando"
  echo "${CMD[*]}"
  rm -f "$MOTOR"
  tegrastats --interval "$MS" > "$TMP/tegra.txt" 2>&1 & TP=$!
  INICIO=$(date +%s)
  "${CMD[@]}" > "$TMP/trtexec.txt" 2>&1; RC=$?
  FIN=$(date +%s)
  kill "$TP" 2>/dev/null; wait "$TP" 2>/dev/null; TP=""
  echo "### trtexec"
  cat "$TMP/trtexec.txt"
  echo "### codigo"
  echo "$RC"
  echo "### segundos"
  echo $((FIN - INICIO))
  echo "### engine"
  if [ -f "$MOTOR" ]; then echo "bytes $(stat -c %s "$MOTOR")"; echo "sha256 $(sha256sum "$MOTOR" | cut -d' ' -f1)"; else echo "no se escribió $MOTOR"; fi
  echo "### memoria despues"
  grep -E "^(MemAvailable|SwapFree):" /proc/meminfo
  echo "### tegrastats"
  cat "$TMP/tegra.txt"
  echo "### fin"
  return "$RC"
}
capturar > "$SAL" 2>&1
RC_FINAL=$?
grep -E "Engine built in|&&&& (PASSED|FAILED)|\[W\]|\[E\]" "$SAL" | cut -c1-200 | head -20
sed -n '/^### alto/,/^### fin/p' "$SAL"
echo "→ $SAL"
exit "$RC_FINAL"
