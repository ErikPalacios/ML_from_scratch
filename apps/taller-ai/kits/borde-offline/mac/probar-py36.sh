#!/usr/bin/env bash
# Las pruebas de la estación 6 en tu Mac, con Python 3.6 en Docker: la banda y el enviador en la imagen de verdad
# (dojo/banda-offline: Ubuntu 18.04, Python 3.6.9, SQLite 3.22.0, como la Jetson; la banda con la fuente sintética, sin GPU)
# y el receptor en python:3.6-slim. Corre los MISMOS scripts de jetson/ con variables DOJO_* (la red es una red de Docker y
# «cortar la red» es docker network disconnect). ≈ 10 min. Deja en entrada/ (REAL, de tu Mac):
#   mac-py36.txt        las versiones de cada lado y mac/pruebas_py36.py en dojo-camara-py36:jp46 (SQLite 3.22)
#   mac-arranque.txt    servicio.py banda sin socket de cámara (código 8) y con uno falso (arranque.py: sin GPU, código 3)
#   mac-servicio.txt    jetson/servicio.sh instalar (banda + enviador, --restart, logs con tope, token de solo lectura)
#   mac-red.txt         jetson/sin-red.sh 60 (con docker network disconnect/connect)
#   mac-kill.txt        el enviador muere (SIGKILL) entre «la Mac guardó» y «marqué enviado» → reenvío → duplicados ignorados;
#                       kill -9 de banda.py → Docker la reinicia; docker kill NO reinicia; 5 docker kill a media escritura
#   mac-corte.txt       jetson/despues-del-corte.sh después de docker kill + docker start (no es un corte de luz: el caché
#                       de páginas de la VM sobrevive)
#   mac-disco.txt       jetson/disco-lleno.sh en un volumen tmpfs de 16 MB
#   mac-seguridad.txt   401, 403 (desde otra red), 413, 400, salud y resumen, el token que no se ve en docker inspect
#   mac-resumen.json    el resumen del receptor al final
#   bash mac/probar-py36.sh                  # → entrada/
#   bash mac/probar-py36.sh --salida DIR
# Todo lo que crea se llama dojo-b6-* (contenedores, redes, volúmenes) y se borra al terminar (DOJO_DEJAR=1 lo deja).
# Pide: Docker Desktop prendido, la imagen (mac/construir.sh), dojo-camara-py36:jp46 (estación 2) y python:3.6-slim.
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
SAL="$KIT/entrada"
while [ $# -gt 0 ]; do case "$1" in --salida) SAL="${2:?--salida pide una carpeta}"; shift 2;; *) echo "no entiendo «$1»"; exit 2;; esac; done
B6="${DOJO_B6:-$HOME/dojo-b6}"; W="$B6/prueba-py36"
IMG="${DOJO_IMAGEN_COMPLETA:-$(cat "$B6/imagen.txt" 2>/dev/null)}"
PYJ=dojo-camara-py36:jp46; PYM=python:3.6-slim; P=dojo-b6
RED=$P-red; OTRA=$P-otra; REC=$P-receptor; URL="http://$REC:8765"
for i in "$IMG" "$PYJ" "$PYM"; do
  [ -n "$i" ] && docker image inspect "$i" > /dev/null 2>&1 || { echo "✗ falta la imagen «$i» (la de la estación: bash mac/construir.sh)"; exit 1; }
done
fecha() { date +%Y-%m-%dT%H:%M:%S%z; }
cab() { echo "# $1 | probar-py36.sh v1 | $(fecha) | host $(hostname -s)"; echo; }
limpiar() {
  docker rm -f $REC $P-banda $P-enviador $P-intruso $P-kill dojo-lleno-banda dojo-lleno-enviador > /dev/null 2>&1
  docker network rm $RED $OTRA > /dev/null 2>&1
  docker volume rm $P-datos $P-recibido $P-prueba $P-kill dojo-lleno > /dev/null 2>&1
}
[ "${DOJO_DEJAR:-}" = 1 ] || trap limpiar EXIT
limpiar
rm -rf "$W"; mkdir -p "$W/home" "$SAL"
echo "== la red, el token y el receptor (python:3.6-slim)"
docker network create $RED > /dev/null && docker network create $OTRA > /dev/null
SUBNET="$(docker network inspect -f '{{(index .IPAM.Config 0).Subnet}}' $RED)"
echo "$URL" > "$W/home/receptor.url"; echo "$IMG" > "$W/home/imagen.txt"
DOJO_B6="$W/home" bash "$KIT/mac/llevar.sh" --local "$W/jetson" | tail -1
J="$W/jetson/offline"; mkdir -p "$J/secretos"; chmod 700 "$J/secretos"
(umask 077; python3 -c 'import secrets, sys; sys.stdout.write(secrets.token_urlsafe(32) + "\n")' > "$J/secretos/token")
TOK=(--mount "type=bind,src=$J/secretos/token,dst=/run/secretos/token,readonly")
docker run -d --name $REC --network $RED -v "$KIT:/kit:ro" -v $P-recibido:/recibido "${TOK[@]}" $PYM \
  python3 /kit/mac/receptor.py --escuchar 0.0.0.0:8765 --todas-las-interfaces --red "$SUBNET" --token-archivo /run/secretos/token --datos /recibido > /dev/null
docker network connect $OTRA $REC
cliente() { docker run --rm --network "${2:-$RED}" "${TOK[@]}" -v "$KIT:/kit:ro" $PYJ python3 -c "$1" 2>&1; }
for i in 1 2 3 4 5 6 7 8 9 10; do cliente "import urllib.request; urllib.request.urlopen('$URL/salud', timeout=2)" > /dev/null && break; sleep 1; done
echo "   receptor en $URL (red $SUBNET)"
export DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CONTENEDOR_BANDA=$P-banda DOJO_CONTENEDOR_ENVIADOR=$P-enviador DOJO_VOLUMEN_DATOS=$P-datos \
       DOJO_RECEPTOR="$URL" DOJO_B5_ARGS="--init --network $RED --memory 1152m" DOJO_RED_ENVIADOR=$RED \
       DOJO_BANDA_ARGS="--fuente sintetica --ritmo 10" DOJO_ESPERA_S=90
svc() { docker exec $P-enviador python3 /opt/dojo/offline/servicio.py "$@" 2>&1; }
resumen() { svc resumen | python3 -c '
import json, sys
r = json.loads(sys.stdin.read())
print("eventos {} aceptados {} duplicados_ignorados {} rechazados {} fotos {}/{}".format(r["eventos"], r["aceptados"],
      r["duplicados_ignorados"], r["rechazados"], r["fotos_recibidas"], r["fotos_anunciadas"]))
for a in r["arranques"]:
    print("arranque {} {} recibidos {} seq {}..{} huecos {}".format(a["banda"], a["arranque"][:8], a["recibidos"], a["seq_min"], a["seq_max"], a["n_huecos"]))'; }
esperar_reinicio() {   # contenedor, RestartCount esperado
  for i in $(seq 1 60); do
    [ "$(docker inspect -f '{{.RestartCount}} {{.State.Running}}' "$1")" = "$2 true" ] && return 0; sleep 1
  done; return 1
}

echo "== 1/8 las versiones y pruebas_py36.py (≈ 1 min)"
{
  cab mac-py36
  echo "### lados"
  echo "jetson_imagen $(docker run --rm --entrypoint python3 "$IMG" -c 'import sys, sqlite3; print("python", sys.version.split()[0], "sqlite", sqlite3.sqlite_version)')"
  echo "jetson_py36 $(docker run --rm $PYJ python3 -c 'import sys, sqlite3; print("python", sys.version.split()[0], "sqlite", sqlite3.sqlite_version)')"
  echo "receptor $(docker run --rm $PYM python3 -c 'import sys, sqlite3; print("python", sys.version.split()[0], "sqlite", sqlite3.sqlite_version)')"
  echo "### pruebas"
  docker run --rm --network $RED -v "$KIT:/kit:ro" -v $P-prueba:/datos --tmpfs /chico:size=8m "${TOK[@]}" $PYJ \
    python3 /kit/mac/pruebas_py36.py --receptor "$URL"
  echo "codigo $?"
  echo "### fin"
} > "$SAL/mac-py36.txt" 2>&1
grep -E "^(ok [0-9]|codigo)" "$SAL/mac-py36.txt" | tr '\n' ' '; echo

echo "== 2/8 servicio.py banda sin GPU ni cámara (≈ 20 s)"
{
  cab mac-arranque
  echo "### info"
  docker run --rm "$IMG" info 2>&1 | head -12
  echo "### sin_socket"
  echo "docker run --rm -e DOJO_ARGUS_ESPERA_S=3 $IMG banda"
  docker run --rm -e DOJO_ARGUS_ESPERA_S=3 "$IMG" banda 2>&1; echo "codigo $?"
  echo "### socket_falso"
  echo "(un socket de mentira en /tmp/argus_socket; luego servicio.py banda: arranque.py de la estación 5 busca la GPU)"
  docker run --rm --entrypoint sh "$IMG" -c 'python3 -c "import socket; socket.socket(socket.AF_UNIX).bind(\"/tmp/argus_socket\")" && python3 /opt/dojo/offline/servicio.py banda' 2>&1 | grep -vE "^  - " | head -30
  echo "codigo ${PIPESTATUS[0]}"
  echo "### fin"
} > "$SAL/mac-arranque.txt" 2>&1
grep -E "^codigo" "$SAL/mac-arranque.txt" | tr '\n' ' '; echo

echo "== 3/8 jetson/servicio.sh instalar (≈ 40 s: el HEALTHCHECK corre cada 30 s)"
bash "$J/servicio.sh" instalar | tail -3
cp "$J/capturas/servicio.txt" "$SAL/mac-servicio.txt"
sleep 15

echo "== 4/8 jetson/sin-red.sh 60 (≈ 2 min)"
DOJO_CORTAR="docker network disconnect $RED $P-enviador" DOJO_RECONECTAR="docker network connect $RED $P-enviador" bash "$J/sin-red.sh" 60 | tail -2
cp "$J/capturas/sin-red.txt" "$SAL/mac-red.txt"

echo "== 5/8 matar procesos (≈ 2 min)"
{
  cab mac-kill
  echo "### antes"
  resumen
  echo "### morir"
  echo "(marca /datos/.morir-antes-de-confirmar: el enviador manda un lote, la Mac lo guarda, y el enviador se mata con SIGKILL"
  echo " ANTES de marcarlo como enviado; Docker lo reinicia (--restart unless-stopped) y el lote sale otra vez)"
  docker stop -t 5 $P-banda > /dev/null           # sin banda nueva un momento: que el lote sea el único pendiente
  docker start $P-banda > /dev/null; sleep 3
  R0="$(docker inspect -f '{{.RestartCount}}' $P-enviador)"
  docker exec $P-enviador touch /datos/.morir-antes-de-confirmar
  esperar_reinicio $P-enviador $((R0 + 1)) && echo "reinicio_enviador si (RestartCount $R0 → $((R0 + 1)))" || echo "reinicio_enviador no"
  echo "estado $(docker inspect -f '{{.State.Status}} exit={{.State.ExitCode}} reinicios={{.RestartCount}}' $P-enviador)"
  sleep 8
  docker logs $P-enviador 2>&1 | grep -E "\(prueba\)|duplicados ignorados" | tail -4
  resumen | head -1
  echo "### kill9_banda"
  echo "(kill -9 al proceso de banda.py DENTRO del contenedor: docker-init sale con 137 y Docker la reinicia)"
  R0="$(docker inspect -f '{{.RestartCount}}' $P-banda)"
  PID="$(docker exec $P-banda pgrep -f banda.py | head -1)"
  echo "docker exec $P-banda kill -9 $PID"
  docker exec $P-banda kill -9 "$PID"
  esperar_reinicio $P-banda $((R0 + 1)) && echo "reinicio_banda si (RestartCount $R0 → $((R0 + 1)))" || echo "reinicio_banda no"
  sleep 5
  svc revisar | python3 -c 'import json,sys; c=json.loads(sys.stdin.read())["contar"]; [print("arranque {arranque} eventos {eventos} seq {seq_min}..{seq_max} huecos {huecos}".format(**a)) for a in c["ultimos_arranques"]]'
  echo "### docker_kill"
  echo "(docker kill marca el contenedor como «parado a mano»: con unless-stopped NO vuelve solo)"
  docker kill -s KILL $P-banda > /dev/null; sleep 4
  echo "despues_de_docker_kill $(docker inspect -f '{{.State.Status}} exit={{.State.ExitCode}} reinicios={{.RestartCount}}' $P-banda)"
  docker start $P-banda > /dev/null; sleep 2
  echo "despues_de_docker_start $(docker inspect -f '{{.State.Status}} reinicios={{.RestartCount}}' $P-banda)"
  echo "### kill_escrituras"
  echo "(una banda --rapido en su propio volumen; 5 veces: docker kill -s KILL a media escritura, integrity_check, docker start)"
  docker run -d --name $P-kill -v $P-kill:/datos "$IMG" banda --fuente sintetica --rapido --banda kill > /dev/null
  for r in 1 2 3 4 5; do
    sleep "$(python3 -c 'import random; print(round(random.uniform(1.5, 4), 1))')"
    docker kill -s KILL $P-kill > /dev/null
    REV="$(docker run --rm -v $P-kill:/datos "$IMG" revisar 2>&1)"
    echo "ronda $r $(echo "$REV" | python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print("integrity_check", d["revisar"]["integrity_check"], "guardados", d["contar"]["guardados"], "arranques", d["contar"]["arranques"], "temporales", d["revisar"]["temporales"])')"
    docker start $P-kill > /dev/null
  done
  docker rm -f $P-kill > /dev/null
  echo "### despues"
  resumen
  echo "### fin"
} > "$SAL/mac-kill.txt" 2>&1
grep -E "^(reinicio_|despues_de_docker_kill|ronda)" "$SAL/mac-kill.txt" | cut -c1-110

echo "== 6/8 jetson/despues-del-corte.sh (docker kill + docker start; ≈ 1 min)"
bash "$J/despues-del-corte.sh" --antes | tail -1
docker kill -s KILL $P-banda $P-enviador > /dev/null; sleep 3
docker start $P-banda $P-enviador > /dev/null; sleep 20
bash "$J/despues-del-corte.sh" | tail -3
cp "$J/capturas/despues-del-corte.txt" "$SAL/mac-corte.txt"

echo "== 7/8 jetson/disco-lleno.sh en un tmpfs de 16 MB (≈ 2–4 min)"
DOJO_LLENO_TMPFS=1 DOJO_LLENO_MB=16 DOJO_LLENAR_MAX_S=240 DOJO_VACIAR_S=45 bash "$J/disco-lleno.sh" | tail -4
cp "$J/capturas/disco-lleno.txt" "$SAL/mac-disco.txt"

echo "== 8/8 seguridad (≈ 20 s)"
PRUEBA='
import json, sys, urllib.request, urllib.error
url, token = sys.argv[1], open("/run/secretos/token").read().strip()
def pedir(nombre, ruta, cuerpo=None, token_=None, metodo=None, extra=None):
    h = dict(extra or {})
    if token_ is not None:
        h["Authorization"] = "Bearer " + token_
    if cuerpo is not None:
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(url + ruta, data=cuerpo, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(r, timeout=10) as x:
            codigo, texto = x.status, x.read().decode()[:90]
    except urllib.error.HTTPError as e:
        codigo, texto = e.code, e.read().decode()[:90]
    except Exception as e:
        codigo, texto = "-", "{}: {}".format(type(e).__name__, e)[:90]
    print("{} {} {}".format(nombre, codigo, texto.strip().replace("\n", " ")))
modo = sys.argv[2]
if modo == "red":
    pedir("salud_sin_token", "/salud")
    pedir("resumen_sin_token", "/resumen")
    pedir("token_equivocado", "/resumen", token_="x" * 43)
    pedir("token_no_ascii", "/resumen", token_="ñ" * 10)
    # 2 MB anunciados (Content-Length) y no mandados: el receptor dice 413 sin leer el cuerpo (con urllib, el 413 llega
    # mientras el cliente sigue escribiendo y se ve como «Broken pipe»)
    import http.client
    h, p = url.split("//")[1].split(":")
    c = http.client.HTTPConnection(h, int(p), timeout=10)
    c.putrequest("POST", "/eventos")
    c.putheader("Authorization", "Bearer " + token)
    c.putheader("Content-Length", "2000000")
    c.endheaders()
    r = c.getresponse()
    print("cuerpo_enorme {} {}".format(r.status, r.read().decode()[:90].strip()))
    pedir("json_roto", "/eventos", b"{esto no es json", token)
    pedir("forma_mala", "/eventos", json.dumps({"eventos": 3}).encode(), token)
    pedir("evento_malo", "/eventos", json.dumps({"banda": "b1", "eventos": [{"id": "b1-x-1"}]}).encode(), token)
    pedir("foto_sha_mala", "/fotos/b1-0123abcd-1.jpg", b"\xff\xd8x", token, "PUT", {"X-Sha256": "0" * 64})
    pedir("ruta_rara", "/../../etc/passwd", None, token)
else:
    pedir("otra_red_salud", "/salud")
    pedir("otra_red_con_token", "/resumen", token_=token)
'
{
  cab mac-seguridad
  echo "### red_permitida"
  echo "(desde un contenedor en $RED, la red permitida: --red $SUBNET)"
  docker run --rm --network $RED "${TOK[@]}" $PYJ python3 -c "$PRUEBA" "$URL" red 2>&1
  echo "### otra_red"
  echo "(desde un contenedor en $OTRA: otra red privada que NO está en --red)"
  docker run --rm --network $OTRA "${TOK[@]}" $PYJ python3 -c "$PRUEBA" "$URL" otra 2>&1
  echo "### token"
  echo "env_enviador $(docker inspect -f '{{range .Config.Env}}{{.}} {{end}}' $P-enviador | tr ' ' '\n' | grep -E '^DOJO_' | tr '\n' ' ')"
  echo "token_en_env $(docker inspect -f '{{range .Config.Env}}{{.}}{{"\n"}}{{end}}' $P-enviador | grep -c "$(cat "$J/secretos/token")")"
  echo "montaje $(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/run/secretos/token"}}{{.Type}} → {{.Destination}} rw={{.RW}}{{end}}{{end}}' $P-enviador)"
  echo "escribir $(docker exec $P-enviador sh -c 'echo x > /run/secretos/token' 2>&1)"
  echo "permisos_host $(stat -f %Lp "$J/secretos/token")"
  echo "### escuchar_todo"
  echo "(receptor.py --escuchar 0.0.0.0:8765 sin --todas-las-interfaces)"
  docker run --rm -v "$KIT:/kit:ro" "${TOK[@]}" $PYM python3 /kit/mac/receptor.py --escuchar 0.0.0.0:8765 --token-archivo /run/secretos/token 2>&1 | tail -2
  echo "### log_receptor"
  docker logs $REC 2>&1 | grep -E '" (401|403|413|400|411|404) ' | tail -12
  echo "### fin"
} > "$SAL/mac-seguridad.txt" 2>&1
grep -E "^[a-z_]+ [0-9-]+ " "$SAL/mac-seguridad.txt" | awk '{print $1, $2}' | tr '\n' ' '; echo

svc resumen | python3 -m json.tool > "$SAL/mac-resumen.json"
echo "✓ las capturas en $SAL: $(cd "$SAL" && ls mac-* | tr '\n' ' ')"
