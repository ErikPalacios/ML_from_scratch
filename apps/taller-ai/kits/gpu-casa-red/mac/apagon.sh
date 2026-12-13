#!/usr/bin/env bash
# shellcheck disable=SC2029  # $REMOTO se expande en tu Mac a propósito
# El simulacro del corte de luz (estación 8 de «Tu GPU en casa»), desde tu Mac. Dado: no se toca. ≈ 10 a 20 min, con la
# laptop a la vista y la mano en su cable.
#   bash mac/apagon.sh             # el simulacro: te dice qué hacer (cortar, esperar, conectar) y mide todo
#   bash mac/apagon.sh traer       # solo trae otra vez lo que anotó la laptop al arrancar (arranques/ultimo.txt)
# Antes: la casa arriba y contestando (mac/carga.sh salió bien), la tarea y Autologon puestos (windows/arranque.ps1, paso 6)
# y el Prometheus de tu Mac leyendo la laptop (bash mac/traer.sh vigilar). Corta la luz de VERDAD: el cable de la laptop
# fuera (sin batería se apaga en seco). Nada de «Apagar» en Windows: eso no es un corte.
# Deja entrada/apagon/mac.txt (lo que vio tu Mac) y entrada/apagon/laptop.txt (lo que anotó la laptop al arrancar). Lo
# anterior se mueve a entrada/anteriores/. Después: python3 pipeline/arranque.py
set -uo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${LAPTOP:-laptop-dojo}"
REMOTO="dojo/casa"
cd "$KIT" || exit 1
if [ -n "${LAPTOP_IP:-}" ]; then IP="$LAPTOP_IP"; else IP="$(ssh -G "$HOST" | awk '/^hostname /{print $2}')"; fi

traer() {
  mkdir -p entrada/apagon
  scp -q "$HOST:$REMOTO/arranques/ultimo.txt" entrada/apagon/laptop.txt && echo "→ entrada/apagon/laptop.txt:" && sed -n '/### eventos/,$p' entrada/apagon/laptop.txt
}
if [ "${1:-}" = traer ]; then traer; exit $?; fi

if [ -d entrada/apagon ] && [ -n "$(ls -A entrada/apagon 2>/dev/null)" ]; then
  mkdir -p entrada/anteriores && mv entrada/apagon "entrada/anteriores/apagon-$(date +%Y%m%d-%H%M%S)"
fi
mkdir -p entrada/apagon
curl -sf --max-time 3 "http://127.0.0.1:$(grep -m1 '^PROMETHEUS_PUERTO=' caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' ')/-/ready" >/dev/null \
  || { echo "✗ el Prometheus de tu Mac no contesta: bash mac/traer.sh vigilar (sin él, nadie vigila la caída)"; exit 1; }
python3 mundo/simulacro.py --ip "$IP" --host "$HOST" || exit 1
echo "== lo que anotó la laptop al arrancar"
traer || echo "✗ no pude traer arranques/ultimo.txt: cuando la laptop conteste por SSH, bash mac/apagon.sh traer"
echo "Ahora: python3 pipeline/arranque.py"
