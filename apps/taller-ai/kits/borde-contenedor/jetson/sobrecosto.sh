#!/usr/bin/env bash
# ¿El contenedor le cuesta FPS o memoria a la banda? Los mismos N segundos de cámara FUERA del contenedor (la estación 3 tal cual,
# ~/dojo/camara/camara.py) y DENTRO (correr.sh, con el límite de memoria de prueba). ≈ 2 × N s + 1 min. En la Jetson.
#   bash ~/dojo/contenedor/sobrecosto.sh [--segundos 60] [--memoria 1536]
# Deja capturas/sobrecosto.txt (y sobrecosto-dentro.txt, la de correr.sh). Las dos corridas usan el lector «tubo» (el único que
# hay dentro: el cv2 de JetPack no entra al contenedor) y el mismo --pre y la misma orden, para comparar lo mismo.
# El engine de fuera es el de la estación 2 (~/dojo/motores); el de dentro, el del volumen: mismo ONNX y mismo TensorRT.
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
AQUI="$(cd "$(dirname "$0")" && pwd)"
val() { grep -E "^$1=" "$AQUI/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
SEG="$(val SEGUNDOS_BANDA)"; MEM="$(val MEMORIA_PRUEBA_MB)"; PRE="$(val PRE_BANDA)"; ORDEN="$(val ORDEN_BANDA)"
while [ $# -gt 0 ]; do case "$1" in --segundos) SEG="$2"; shift 2;; --memoria) MEM="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
mkdir -p "$AQUI/capturas"
SAL="$AQUI/capturas/sobrecosto.txt"; FUERA="$AQUI/capturas/correr-fuera.txt"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
docker rm -f "$(val CONTENEDOR)" > /dev/null 2>&1
echo "== 1/2 fuera del contenedor ($SEG s)"
rm -f "$FUERA"
python3 "$AQUI/muestrear.py" --salida "$T/fuera-mem.txt" & PM=$!
if [ -n "${DOJO_FUERA_CMD:-}" ]; then sh -c "$DOJO_FUERA_CMD" > "$T/fuera.log" 2>&1     # solo para probar en la Mac
else python3 "$HOME/dojo/camara/camara.py" --fuente camara --pre "$PRE" --orden "$ORDEN" --lector tubo --segundos "$SEG" --salida "$FUERA" > "$T/fuera.log" 2>&1; fi
RC_FUERA=$?
kill -TERM "$PM" 2>/dev/null; wait "$PM" 2>/dev/null
tail -2 "$T/fuera.log"
sleep 5
echo "== 2/2 dentro del contenedor ($SEG s, --memory ${MEM}m)"
bash "$AQUI/correr.sh" --nombre sobrecosto-dentro --segundos "$SEG" --memoria "$MEM" --medir
D="$AQUI/capturas/sobrecosto-dentro.txt"
{
  echo "# sobrecosto | sobrecosto.sh v1 | $(date -Iseconds 2>/dev/null) | host $(hostname)"
  echo
  echo "### config"
  echo "segundos $SEG"
  echo "pre $PRE"
  echo "orden $ORDEN"
  echo "lector tubo"
  echo "memoria_mb $MEM"
  echo "### fuera"
  echo "codigo $RC_FUERA"
  [ -f "$FUERA" ] && sed -n '/^### resumen/,/^### /p' "$FUERA" | grep -v "^### "
  echo "### fuera-memoria"
  cat "$T/fuera-mem.txt"
  echo "### dentro"
  sed -n '/^### docker/,/^### /p' "$D" | grep -E "^(codigo|oom|memoria) "
  sed -n '/^### camara/,/^### /p' "$D" | grep -v "^### "
  echo "### dentro-memoria"
  sed -n '/^### memoria/,/^### /p' "$D" | grep -v "^### "
  echo "### fin"
} > "$SAL"
grep -E "^(fps_punta|cgroup_pico_mb|nvmap_max_mb|oom)" "$SAL" | tr '\n' ' '; echo
echo "→ $SAL"
