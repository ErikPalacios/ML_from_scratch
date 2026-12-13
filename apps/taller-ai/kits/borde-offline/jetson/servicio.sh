#!/usr/bin/env bash
# La banda como servicio: dos contenedores de la misma imagen que arrancan solos (con la Jetson, después de un corte de luz o
# si truenan) y comparten el volumen del buffer. En la Jetson.
#   bash ~/dojo/offline/servicio.sh instalar     # (re)crea banda y enviador; deja capturas/servicio.txt. ≈ 1 min (+ el engine
#                                                #  si el volumen dojo-motores no lo tiene: minutos, estación 5)
#   bash ~/dojo/offline/servicio.sh estado       # cómo van (estado.sh)
#   bash ~/dojo/offline/servicio.sh logs         # lo último de cada uno
#   bash ~/dojo/offline/servicio.sh quitar       # los quita (el volumen dojo-datos, con el buffer, se queda)
# banda:    el docker run de la estación 5 (decision-b5.json: --runtime nvidia, la cámara, --memory…) + --restart unless-stopped,
#           logs con tope (--log-opt) y -v dojo-datos:/datos. Un cambio a lo de la estación 5: el socket de la cámara se monta
#           con su carpeta (-v /tmp:/tmp) y no como archivo (-v /tmp/argus_socket:…): después de un corte, si Docker arranca la
#           banda antes que nvargus-daemon cree el socket, montar el archivo haría que Docker creara un DIRECTORIO con ese nombre.
#           servicio.py espera el socket y, si no aparece, sale ≠ 0 y Docker reintenta.
# enviador: sin GPU ni cámara; --network host, el token como ARCHIVO de solo lectura (--mount type=bind,…,readonly: si el
#           archivo no existe, docker run falla en vez de crear un directorio «token»; nunca -e: una variable de entorno sale en
#           docker inspect y en /proc/<pid>/environ) y --memory chico.
# --restart unless-stopped: Docker lo arranca otra vez si el proceso sale (con espera creciente) y cuando arranca dockerd
# (systemd lo arranca con la Jetson: docker.service «enabled»). docker stop lo deja parado hasta que tú lo arranques.
# Para las pruebas en la Mac (sin GPU): DOJO_B5_ARGS reemplaza el docker run de la estación 5, DOJO_BANDA_ARGS se agrega a la
# banda (p. ej. «--fuente sintetica --ritmo 10») y DOJO_RED_ENVIADOR cambia --network host.
set -uo pipefail
source "$(dirname "$0")/comun.sh"
ACCION="${1:-estado}"
LOGS=(--log-driver json-file --log-opt "max-size=$(val LOG_MAX)" --log-opt "max-file=$(val LOG_ARCHIVOS)")
args_b5() {
  # El docker run de la estación 5, sin el -v de sus capturas (esta estación no escribe ahí), uno por línea.
  if [ -n "${DOJO_B5_ARGS+x}" ]; then for a in $DOJO_B5_ARGS; do echo "$a"; done; return; fi
  python3 - "$AQUI/decision-b5.json" <<'PY'
import json, sys
a = json.load(open(sys.argv[1]))["docker_run"]
out, i = [], 0
while i < len(a):
    if a[i] == "-v" and a[i + 1].endswith(":/capturas"):
        i += 2
        continue
    if a[i] == "-v" and a[i + 1].startswith("/tmp/argus_socket:"):
        out += ["-v", "/tmp:/tmp"]                   # la carpeta, no el socket (ver arriba)
        i += 2
        continue
    out.append(a[i]); i += 1
print("\n".join(out))
PY
}
instalar() {
  [ -n "$IMG" ] && docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»: bash ~/dojo/offline/jalar.sh …"; exit 1; }
  [ -f "$TOKEN" ] || { echo "✗ no está el token en $TOKEN: en tu Mac, bash mac/token.sh --llevar"; exit 1; }
  [ "$(permisos "$TOKEN")" = 600 ] || { echo "✗ el token tiene permisos $(permisos "$TOKEN"): chmod 600 $TOKEN"; exit 1; }
  [ -n "$URL" ] || { echo "✗ falta receptor.url: en tu Mac, bash mac/llevar.sh"; exit 1; }
  B5=(); while IFS= read -r a; do [ -n "$a" ] && B5+=("$a"); done < <(args_b5)
  EXTRA=(); for a in ${DOJO_BANDA_ARGS:-}; do EXTRA+=("$a"); done
  RED="${DOJO_RED_ENVIADOR:-host}"
  CMD_B=(docker run -d --name "$CB" --restart unless-stopped "${LOGS[@]}" ${B5[@]+"${B5[@]}"} -v "$VOL_DATOS:/datos"
         -e "DOJO_BANDA=$BANDA" "$IMG" banda ${EXTRA[@]+"${EXTRA[@]}"})
  CMD_E=(docker run -d --name "$CE" --restart unless-stopped "${LOGS[@]}" --init --network "$RED" --memory "$(val ENVIADOR_MEMORIA)"
         -v "$VOL_DATOS:/datos" --mount "type=bind,src=$TOKEN,dst=/run/secretos/token,readonly" -e "DOJO_RECEPTOR=$URL" -e "DOJO_BANDA=$BANDA" "$IMG" enviador)
  SAL="$(salida servicio)"
  {
    cabecera servicio servicio.sh
    echo "### config"
    echo "imagen $IMG"
    echo "receptor $URL"
    echo "token $TOKEN permisos $(permisos "$TOKEN")"
    echo "volumen $VOL_DATOS"
    echo "### comandos"
    docker rm -f "$CB" "$CE" > /dev/null 2>&1
    docker volume create "$VOL_DATOS" > /dev/null
    echo "${CMD_B[*]}"
    "${CMD_B[@]}" > /dev/null || echo "✗ no arrancó $CB"
    echo "${CMD_E[*]}"
    "${CMD_E[@]}" > /dev/null || echo "✗ no arrancó $CE"
    echo "### systemd"
    if command -v systemctl > /dev/null; then
      for u in docker containerd; do echo "$u $(systemctl is-enabled $u 2>&1)"; done
    else echo "sin systemd (no es la Jetson): en la Jetson, docker.service «enabled» arranca dockerd con Linux"; fi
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
      docker inspect -f '{{.Name}} restart={{.HostConfig.RestartPolicy.Name}} log={{.HostConfig.LogConfig.Type}}{{range $k, $v := .HostConfig.LogConfig.Config}} {{$k}}={{$v}}{{end}} red={{.HostConfig.NetworkMode}} runtime={{.HostConfig.Runtime}} memoria={{.HostConfig.Memory}} reinicios={{.RestartCount}}' "$c" 2>&1
      docker inspect -f '{{range .Mounts}}  monta {{.Type}} {{if .Name}}{{.Name}}{{else}}{{.Source}}{{end}} → {{.Destination}} rw={{.RW}}{{"\n"}}{{end}}' "$c" 2>&1 | grep -v '^$'
      docker inspect -f '{{range .Config.Env}}  env {{.}}{{"\n"}}{{end}}' "$c" 2>&1 | grep -E "DOJO_"
    done
    echo "### linea"
    echo "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"
    svc linea
    echo "### logs_banda"
    docker logs "$CB" 2>&1 | head -40
    echo "### logs_enviador"
    docker logs "$CE" 2>&1 | head -20
    echo "### fin"
  } > "$SAL" 2>&1
  sed -n '/^### espera/,/^### linea/p' "$SAL" | grep -v "^### linea"
  echo "→ $SAL"
}
case "$ACCION" in
  instalar) instalar ;;
  quitar) docker rm -f "$CB" "$CE" && echo "✓ quité $CB y $CE (el volumen $VOL_DATOS se queda: docker volume ls)" ;;
  logs) for c in "$CB" "$CE"; do echo "== $c"; docker logs --tail 15 "$c" 2>&1; done ;;
  estado) bash "$AQUI/estado.sh" ;;
  *) echo "uso: bash servicio.sh instalar|estado|logs|quitar"; exit 2 ;;
esac
