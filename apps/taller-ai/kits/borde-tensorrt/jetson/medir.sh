#!/usr/bin/env bash
# Mide un engine ya construido con trtexec: throughput y latencias (media, mediana, p99), con tegrastats al lado.
# ≈ 1 min por engine (WARMUP_MS + DURACION_S de caso.env, más cargarlo). Sin sudo. Deja ~/dojo/tensorrt/capturas/medir-<p>.txt.
#   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp16'
# trtexec (TensorRT 8.2.1): --loadEngine, --shapes, --warmUp (ms), --duration (s), --avgRuns y --percentile. Mide solo el
# engine (copiar la entrada a la GPU, calcular, copiar la salida): sin leer fotos ni preprocesar. El modo de energía y la
# temperatura quedan en la captura: una medición en 5W no se compara con una en MAXN.
set -uo pipefail
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
leer() { grep -m1 "^$1=" "$AQUI/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
P="${1:-}"
case "$P" in fp32|fp16|int8) ;; *) echo "uso: bash medir.sh <fp32|fp16|int8>"; exit 2 ;; esac
DOJO="${DOJO:-$HOME/dojo}"
TRTEXEC="${TRTEXEC:-$(leer TRTEXEC)}"
E="$(leer ENTRADA)"; LADO="$(leer LADO)"; WU="$(leer WARMUP_MS)"; D="$(leer DURACION_S)"; MS="$(leer TEGRA_MEDIR_MS)"
MOTOR="$DOJO/motores/resnet50-$P.engine"
SAL="$DOJO/tensorrt/capturas/medir-$P.txt"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"; [ -n "${TP:-}" ] && kill "$TP" 2>/dev/null' EXIT
mkdir -p "$(dirname "$SAL")"
[ -f "$MOTOR" ] || { echo "✗ no existe $MOTOR: primero bash ~/dojo/tensorrt/construir.sh $P"; exit 1; }
[ -x "$TRTEXEC" ] || { echo "✗ trtexec no está en $TRTEXEC (paquete libnvinfer-bin de JetPack)"; exit 1; }

capturar() {
  echo "# medir | medir.sh v1 | $P | $(date -Iseconds) | host $(hostname)"
  echo
  echo "### engine"
  echo "bytes $(stat -c %s "$MOTOR")"
  echo "sha256 $(sha256sum "$MOTOR" | cut -d' ' -f1)"
  echo "### nvpmodel"
  nvpmodel -q 2>&1 || echo "(nvpmodel -q no respondió)"
  CMD=("$TRTEXEC" "--loadEngine=$MOTOR" "--shapes=$E:1x3x${LADO}x${LADO}" "--warmUp=$WU" "--duration=$D" --avgRuns=10 --percentile=99)
  echo "### comando"
  echo "${CMD[*]}"
  tegrastats --interval "$MS" > "$TMP/tegra.txt" 2>&1 & TP=$!
  "${CMD[@]}" > "$TMP/trtexec.txt" 2>&1; RC=$?
  kill "$TP" 2>/dev/null; wait "$TP" 2>/dev/null; TP=""
  echo "### trtexec"
  cat "$TMP/trtexec.txt"
  echo "### codigo"
  echo "$RC"
  echo "### tegrastats"
  cat "$TMP/tegra.txt"
  echo "### fin"
  return "$RC"
}
capturar > "$SAL" 2>&1
RC_FINAL=$?
sed -n '/=== Performance summary ===/,/Total GPU Compute Time/p' "$SAL" | cut -c1-200
grep -E "&&&& (PASSED|FAILED)" "$SAL" | cut -c1-120
echo "→ $SAL"
exit "$RC_FINAL"
