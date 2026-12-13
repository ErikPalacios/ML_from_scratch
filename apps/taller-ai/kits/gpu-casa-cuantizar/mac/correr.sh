#!/usr/bin/env bash
# shellcheck disable=SC2029  # $REMOTO y $C se expanden en tu Mac a propósito (nombres fijos, sin espacios)
# Mide UNA configuración en la laptop desde tu Mac, de punta a punta (estación 5 de «Tu GPU en casa»):
#   bash mac/correr.sh awq-vllm        # ≈ 6 min (la primera vez, más la imagen de vLLM ≈ 10 GB y el modelo ≈ 2.7 GB)
#   bash mac/correr.sh q4-llama        # ≈ 4 min (antes: ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh q4')
#   bash mac/correr.sh fp16-17b-vllm   # ≈ 5 min (más el modelo ≈ 4.1 GB)
#   bash mac/correr.sh fp16-4b-vllm    # ≈ 2 min: no arranca, a propósito; solo se trae su captura
# Hace: 1) arranca el motor en la laptop (laptop/motor.sh, por SSH); 2) abre un túnel de SSH 8500 → 8000; 3) corre TU
# pipeline/cliente.py (velocidad y examen) contra el túnel; 4) para el motor; 5) trae la captura a entrada/<config>/.
# Lo que había en entrada/<config>/ (las MUESTRAS, o una corrida anterior) se mueve a entrada/anteriores/, nunca se borra.
# Pide: la estación 2 (ssh laptop-dojo entra) y el kit copiado a la laptop (el paso «copiar» del README).
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
C="${1:-}"
HOST="${LAPTOP:-laptop-dojo}"            # el Host de ~/.ssh/config de la estación 2
REMOTO="dojo/cuantizar"                   # dónde vive el kit en la laptop (~/dojo/cuantizar)
PUERTO_MAC=8500
case "$C" in awq-vllm|q4-llama|fp16-17b-vllm|fp16-4b-vllm) ;; *) echo "uso: bash $0 awq-vllm | q4-llama | fp16-17b-vllm | fp16-4b-vllm"; exit 2 ;; esac
cd "$KIT" || exit 1
if lsof -nP -iTCP:$PUERTO_MAC -sTCP:LISTEN >/dev/null 2>&1; then
  echo "✗ el puerto $PUERTO_MAC de tu Mac ya está ocupado (¿un túnel viejo?): lsof -nP -iTCP:$PUERTO_MAC -sTCP:LISTEN"; exit 1
fi

# lo que había, a anteriores/
if [ -d "entrada/$C" ] && [ -n "$(ls -A "entrada/$C" 2>/dev/null)" ]; then
  VIEJO="entrada/anteriores/$C-$(date +%Y%m%d-%H%M%S)"
  mkdir -p entrada/anteriores && mv "entrada/$C" "$VIEJO" && echo "== lo anterior de $C quedó en $VIEJO"
fi
mkdir -p "entrada/$C"

echo "== 1) el motor en la laptop: $C"
ssh "$HOST" "bash ~/$REMOTO/laptop/motor.sh arrancar $C"
ARRANCO=$?
if [ $ARRANCO -eq 0 ]; then
  echo "== 2) el túnel: 127.0.0.1:$PUERTO_MAC de tu Mac → 127.0.0.1:8000 de la laptop"
  ssh -N -o ExitOnForwardFailure=yes -L "$PUERTO_MAC:127.0.0.1:8000" "$HOST" &
  TUNEL=$!
  trap 'kill $TUNEL 2>/dev/null' EXIT
  for _ in 1 2 3 4 5 6 7 8 9 10; do curl -sf --max-time 2 "http://127.0.0.1:$PUERTO_MAC/v1/models" >/dev/null && break; sleep 1; done
  echo "== 3) tu cliente: velocidad y examen (una persona; ≈ 2 a 4 min)"
  python3 pipeline/cliente.py todo --config "$C" --url "http://127.0.0.1:$PUERTO_MAC/v1"
  CLIENTE=$?
  kill $TUNEL 2>/dev/null; wait $TUNEL 2>/dev/null; trap - EXIT
  echo "== 4) parar el motor"
  ssh "$HOST" "bash ~/$REMOTO/laptop/motor.sh parar"
  [ $CLIENTE -eq 0 ] || echo "⚠ cliente.py terminó con código $CLIENTE: arriba está su error (la captura se trae igual)"
elif [ $ARRANCO -eq 3 ]; then
  echo "== $C no arrancó en la laptop (esperado si es fp16-4b-vllm): se trae su captura"
else
  echo "✗ motor.sh terminó con código $ARRANCO antes de arrancar (arriba dice por qué)"; exit $ARRANCO
fi
echo "== 5) la captura, a entrada/$C/captura.txt"
scp -q "$HOST:~/$REMOTO/capturas/$C.txt" "entrada/$C/captura.txt" && grep -c "^### fin" "entrada/$C/captura.txt" >/dev/null \
  && echo "✓ entrada/$C/: $(cd "entrada/$C" && echo *)"
