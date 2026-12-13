#!/usr/bin/env bash
# La casa en la laptop: estación 8 de «Tu GPU en casa». Dado: no se toca. Corre en Ubuntu (WSL2) de la laptop, en ~/dojo/casa;
# se lanza desde tu Mac por SSH (como en las estaciones 5 a 7):
#   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh secretos'   # una vez: la maestra, las contraseñas y el token (secretos/)
#   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh subir'      # docker compose up -d con casa/casa.env; espera motor y gateway
#   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh llaves'     # una vez, con el gateway arriba: aula, profe y prometheus
#   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh estado'     # quién escucha y los contenedores → estado/red-wsl.txt
#   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh bajar'      # docker compose down: apaga todo (y NO vuelve solo al prender)
# Pide la estación 2 (Docker Engine con el NVIDIA Container Toolkit dentro de WSL, systemd prendido) y casa/casa.env, que escribe
# pipeline/plan.py en tu Mac (mac/traer.sh plan lo copia). Los secretos nunca salen de aquí salvo los tres que copia mac/traer.sh.
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
ACCION="${1:-}"
cd "$KIT"
leer() { grep -m1 "^$1=" caso.env | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
COMPOSE=(docker compose --env-file casa/casa.env -f casa/compose.yaml)
SEC="${DOJO_SECRETOS:-$KIT/secretos}"          # DOJO_SECRETOS: solo para el ensayo en tu Mac (mac/ensayo.sh)
ESPERA_S=600                                     # vLLM puede tardar minutos la primera vez (compila y perfila); llama.cpp, segundos

[ -f caso.env ] || { echo "✗ no encuentro $KIT/caso.env: copia el kit desde la Mac (el README)"; exit 1; }
command -v docker >/dev/null || { echo "✗ no hay docker en WSL: es la estación 2 (wsl/instalar.sh)"; exit 1; }

esperar() {   # esperar <nombre> <url> [cabecera]: hasta ESPERA_S segundos a que la url conteste 200
  local nombre="$1" url="$2" t0; t0=$(date +%s)
  while [ $(( $(date +%s) - t0 )) -lt "$ESPERA_S" ]; do
    if curl -sf --max-time 3 "$url" >/dev/null 2>&1; then echo "✓ $nombre listo ($(( $(date +%s) - t0 )) s)"; return 0; fi
    sleep 3
  done
  echo "✗ $nombre no contestó en $ESPERA_S s ($url): ${COMPOSE[*]} logs --tail 40"; return 1
}

case "$ACCION" in
  secretos)
    mkdir -p "$SEC" && chmod 700 "$SEC"
    command -v openssl >/dev/null || { echo "✗ falta openssl (viene en Ubuntu: sudo apt install openssl)"; exit 1; }
    if [ -f "$SEC/maestra" ]; then echo "✓ los secretos ya existen ($SEC/maestra): no se tocan"; exit 0; fi
    umask 077
    MAESTRA="sk-$(openssl rand -hex 24)"         # LiteLLM pide que la maestra empiece con «sk-»
    PG="$(openssl rand -hex 16)"                 # solo letras y números: va dentro de una URL sin escaparla
    printf '%s\n' "$MAESTRA" > "$SEC/maestra"
    printf 'LITELLM_MASTER_KEY=%s\nDATABASE_URL=postgresql://litellm:%s@postgres:5432/litellm\n' "$MAESTRA" "$PG" > "$SEC/gateway.env"
    printf 'POSTGRES_USER=litellm\nPOSTGRES_PASSWORD=%s\nPOSTGRES_DB=litellm\n' "$PG" > "$SEC/postgres.env"
    openssl rand -hex 24 > "$SEC/metricas.token"
    echo "✓ secretos/: maestra, gateway.env, postgres.env, metricas.token (permisos 600; la carpeta, 700)"
    echo "  La maestra NO se copia a tu Mac. Siguiente: bash ~/dojo/casa/laptop/casa.sh subir"
    ;;

  subir)
    [ -f casa/casa.env ] || { echo "✗ falta casa/casa.env: en tu Mac, python3 pipeline/plan.py y bash mac/traer.sh plan"; exit 1; }
    [ -f "$SEC/gateway.env" ] || { echo "✗ faltan los secretos: bash ~/dojo/casa/laptop/casa.sh secretos"; exit 1; }
    PERFIL="$(grep -m1 '^COMPOSE_PROFILES=' casa/casa.env | cut -d= -f2)"
    GGUF="$(leer GGUF_Q4)"
    if [ "$PERFIL" = llama ] && [ ! -f "modelos/$GGUF" ]; then
      echo "✗ falta modelos/$GGUF: cp ~/dojo/calor/modelos/$GGUF ~/dojo/casa/modelos/ (o bash ~/dojo/casa/laptop/bajar.sh q4)"; exit 1
    fi
    mkdir -p modelos cache/hf cache/nv
    chmod o+r casa/gateway.yaml                  # LiteLLM corre como el usuario 65532 dentro del contenedor
    "${COMPOSE[@]}" up -d
    esperar "motor ($(grep -m1 '^MOTOR_CONFIG=' casa/casa.env | cut -d= -f2))" "http://127.0.0.1:$(leer MOTOR_PUERTO)/v1/models"
    esperar "gateway" "http://127.0.0.1:$(leer GATEWAY_PUERTO)/health/liveliness"
    "${COMPOSE[@]}" ps --format 'table {{.Service}}\t{{.Status}}\t{{.Ports}}'
    ;;

  llaves)
    python3 laptop/llaves.py "${@:2}"
    ;;

  estado)
    mkdir -p estado
    SALIDA="estado/red-wsl.txt"
    { echo "# estado | casa.sh v1 | $(date -Iseconds) | $(hostname)"
      echo
      echo "### escuchas"                        # quién escucha en TCP dentro de WSL (y dónde): 0.0.0.0 = todas, 127.0.0.1 = solo aquí
      ss -ltnH
      echo "### contenedores"
      "${COMPOSE[@]}" ps --format '{{.Service}} {{.State}} {{.Ports}}' 2>&1 || echo "(compose no contestó)"
      echo "### fin"; } > "$SALIDA"
    cat "$SALIDA"
    echo "→ $KIT/$SALIDA (en tu Mac: bash mac/traer.sh estado)" >&2
    ;;

  bajar)
    "${COMPOSE[@]}" down                         # quita los contenedores; la base (volumen pg-datos) y las llaves se quedan
    echo "■ la casa está abajo (para volver a subirla: bash ~/dojo/casa/laptop/casa.sh subir)."
    echo "  Ojo: si la tarea Dojo-Casa-Arranque sigue instalada, al-arrancar.sh la vuelve a subir en el siguiente inicio de sesión."
    echo "  Para que se quede abajo (p. ej., antes de usar el 4000 para otra cosa): en Windows, como administrador,"
    printf '%s\n' '  powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion quitar'
    ;;

  *)
    echo "uso: bash $0 secretos | subir | llaves [--listar] | estado | bajar"; exit 2 ;;
esac
