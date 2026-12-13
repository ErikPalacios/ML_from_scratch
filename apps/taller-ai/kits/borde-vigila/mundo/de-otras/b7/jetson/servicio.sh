#!/usr/bin/env bash
# La banda y el enviador de la estación 6, otra vez, con la imagen de la estación 7 y el volumen de las ranuras. En la Jetson.
#   bash ~/dojo/ota/servicio.sh instalar     # (re)crea banda y enviador; deja capturas/servicio.txt. ≈ 1 min
#   bash ~/dojo/ota/servicio.sh estado       # cómo van (estado.sh)
#   bash ~/dojo/ota/servicio.sh logs         # lo último de cada uno
#   bash ~/dojo/ota/servicio.sh quitar       # los quita (los volúmenes se quedan: ranuras, engines, buffer)
# Es el docker run de la estación 6 (su servicio.sh: el de la estación 5 de decision-b5.json, --restart unless-stopped, logs con
# tope, -v /tmp:/tmp, el token como archivo de solo lectura) con DOS cambios: la imagen dojo/banda-ota y, en la banda,
# -v dojo-modelos:/modelos (las dos ranuras y estado.json; sin un volumen con nombre, cada contenedor tendría uno anónimo y el
# estado se perdería al recrearlo). --restart unless-stopped levanta la banda salga como salga (con 0 también), con esperas de
# 0.1, 0.2, 0.4 s… hasta 1 min; si alguien la para con docker stop o docker kill, NO vuelve (ni después de un corte de luz).
# Para las pruebas en la Mac: DOJO_B5_ARGS reemplaza el docker run de la estación 5 y DOJO_BANDA_ARGS se agrega a la banda.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
ACCION="${1:-estado}"
TOKEN="${DOJO_TOKEN:-$OFF/secretos/token}"
URL="${DOJO_RECEPTOR:-$(cat "$OFF/receptor.url" 2>/dev/null)}"
BANDA="${DOJO_BANDA:-$(val6 BANDA)}"; BANDA="${BANDA:-b1}"
LOGS=(--log-driver json-file --log-opt "max-size=$(val6 LOG_MAX || true)" --log-opt "max-file=$(val6 LOG_ARCHIVOS || true)")
[ -n "$(val6 LOG_MAX)" ] || LOGS=(--log-driver json-file --log-opt max-size=10m --log-opt max-file=3)
args_b5() {
  if [ -n "${DOJO_B5_ARGS+x}" ]; then for a in $DOJO_B5_ARGS; do printf '%s\n' "$a"; done; return; fi
  python3 - "$OFF/decision-b5.json" <<'PY'
import json, sys
a = json.load(open(sys.argv[1]))["docker_run"]
out, i = [], 0
while i < len(a):
    if a[i] == "-v" and a[i + 1].endswith(":/capturas"):
        i += 2
        continue
    if a[i] == "-v" and a[i + 1].startswith("/tmp/argus_socket:"):
        out += ["-v", "/tmp:/tmp"]
        i += 2
        continue
    out.append(a[i]); i += 1
print("\n".join(out))
PY
}
instalar() {
  [ -n "$IMG" ] && docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»: bash ~/dojo/ota/jalar.sh …"; exit 1; }
  [ -f "$TOKEN" ] || { echo "✗ no está el token de la estación 6 en $TOKEN"; exit 1; }
  [ -n "$URL" ] || { echo "✗ falta $OFF/receptor.url (la estación 6)"; exit 1; }
  B5=(); while IFS= read -r a; do [ -n "$a" ] && B5+=("$a"); done < <(args_b5)
  EXTRA=(); for a in ${DOJO_BANDA_ARGS:-}; do EXTRA+=("$a"); done
  RED="${DOJO_RED_ENVIADOR:-host}"
  CMD_B=(docker run -d --name "$CB" --restart unless-stopped "${LOGS[@]}" ${B5[@]+"${B5[@]}"} -v "$VOL_DATOS:/datos"
         -v "$VOL_MODELOS:/modelos" -e "DOJO_BANDA=$BANDA" "$IMG" banda ${EXTRA[@]+"${EXTRA[@]}"})
  CMD_E=(docker run -d --name "$CE" --restart unless-stopped "${LOGS[@]}" --init --network "$RED" --memory "$(val6 ENVIADOR_MEMORIA || echo 128m)"
         -v "$VOL_DATOS:/datos" --mount "type=bind,src=$TOKEN,dst=/run/secretos/token,readonly" -e "DOJO_RECEPTOR=$URL" -e "DOJO_BANDA=$BANDA" "$IMG" enviador)
  SAL="$(salida servicio)"
  {
    cabecera servicio servicio.sh
    echo "### config"
    echo "imagen $IMG"
    echo "volumenes $VOL_MODELOS $VOL_MOTORES $VOL_DATOS"
    echo "### comandos"
    docker rm -fv "$CB" "$CE" > /dev/null 2>&1
    for v in "$VOL_MODELOS" "$VOL_DATOS"; do docker volume create "$v" > /dev/null; done
    echo "${CMD_B[*]}"
    "${CMD_B[@]}" > /dev/null || echo "✗ no arrancó $CB"
    echo "${CMD_E[*]}"
    "${CMD_E[@]}" > /dev/null || echo "✗ no arrancó $CE"
    echo "### espera"
    echo "t,banda,salud_banda,enviador,salud_enviador"
    T0=$(ahora); ANT=""; MAXS="${DOJO_ESPERA_S:-$(val ARRANQUE_MAX_S)}"
    while :; do
      L="$(docker inspect -f '{{.State.Status}},{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CB" 2>&1),$(docker inspect -f '{{.State.Status}},{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CE" 2>&1)"
      [ "$L" != "$ANT" ] && echo "$(resta "$(ahora)" "$T0"),$L" && ANT="$L"
      case "$L" in running,healthy,running,healthy) break ;; esac
      [ "$(python3 -c "print(int($(ahora) - $T0 > $MAXS))")" = 1 ] && { echo "$(resta "$(ahora)" "$T0"),$L,se acabó la espera"; break; }
      sleep 2
    done
    echo "### inspect"
    for c in "$CB" "$CE"; do
      docker inspect -f '{{.Name}} restart={{.HostConfig.RestartPolicy.Name}} runtime={{.HostConfig.Runtime}} memoria={{.HostConfig.Memory}} reinicios={{.RestartCount}}' "$c" 2>&1
      docker inspect -f '{{range .Mounts}}  monta {{.Type}} {{if .Name}}{{.Name}}{{else}}{{.Source}}{{end}} → {{.Destination}} rw={{.RW}}{{"\n"}}{{end}}' "$c" 2>&1 | grep -v '^$'
    done
    echo "### logs_banda"
    docker logs "$CB" 2>&1 | head -30
    echo "### fin"
  } > "$SAL" 2>&1
  sed -n '/^### espera/,/^### inspect/p' "$SAL" | grep -v "^### inspect"
  echo "→ $SAL"
}
case "$ACCION" in
  instalar) instalar ;;
  quitar) docker rm -fv "$CB" "$CE" > /dev/null && echo "✓ quité $CB y $CE (los volúmenes se quedan: docker volume ls)" ;;
  logs) for c in "$CB" "$CE"; do echo "== $c"; docker logs --tail 15 "$c" 2>&1; done ;;
  estado) bash "$AQUI/estado.sh" ;;
  *) echo "uso: bash servicio.sh instalar|estado|logs|quitar"; exit 2 ;;
esac
