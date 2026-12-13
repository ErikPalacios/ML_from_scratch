#!/usr/bin/env bash
# La prueba grande de la estación 8, en contenedores de TU MAC con la imagen de verdad (dojo/banda-vigila) y engines FALSOS.
# NO es la Jetson: sin GPU, sin cámara; /sys y /proc son un árbol falso (mac/raiz_falsa.py) y la banda reproduce la captura
# sintética 40× más rápido. Lo que prueba es el CAMINO: vigía → buffer.db → enviador → receptor → puente → Prometheus →
# reglas → Alertmanager → buzón, y tu pipeline/ (hora, referencia, drift, huecos) con datos que de verdad llegan tarde.
#   bash mac/probar-vigila.sh                     # ≈ 10–12 min; deja entrada/mac-vigila.txt (REAL de la Mac)
#   bash mac/probar-vigila.sh --imagen dojo/banda-vigila:XXXX --salida /tmp/x.txt
# Usa tus scripts y los de la estación 7 (mundo/de-otras/b7/jetson/, sin tocarlos) con DOJO_* apuntando a contenedores, volúmenes
# y puertos de prueba (dojo-prueba-*, 9992–9997): nunca toca banda, enviador, dojo-datos ni tu vigilancia de verdad (9982–9986).
# Relojes acelerados: una muestra por segundo, un registro cada 5 s, el drift en ventanas de 45 s, Silencio a los 20 s y los
# «for» de las reglas en segundos (una copia de TU pipeline/reglas.yml con sed: los umbrales que no son de tiempo, iguales).
#   (a) normal        las series llegan con su hora de origen; Grafana sirve el tablero; tu referencia de campo sale de aquí
#   (c) luz           la escena se oscurece → ImagenesCambiaron, no ModeloEmpeoro
#   (d) modelo peor   el falso de la ranura activa deja 30 % de dudosos con la escena normal → ModeloEmpeoro, no ImagenesCambiaron
#   (b) red caída     se desconecta el enviador → Silencio, ninguna de modelo (y la inhibición calla una de prueba); vuelve la
#                     red → lo atrasado queda en Prometheus CON SU HORA dentro del hueco; huecos.py dice «red»
#   (e) corte de luz  la banda se detiene, «la Jetson» vuelve con otro boot_id y el reloj 300 s atrás → huecos.py dice «luz» y
#                     la hora se reconstruye (dojo_reloj_desfase_seconds ≈ −300)
#   (f) disco lleno   lo prueba mac/probar-py36.sh (tmpfs chico): aquí solo se copia su resultado
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
leer() { grep -m1 "^$1=" "$KIT/caso.env" | cut -d= -f2 | cut -d'#' -f1 | tr -d ' \r'; }
IMG="${DOJO_IMAGEN:-$(cat "${DOJO_B8:-$HOME/dojo-b8}/imagen.txt" 2>/dev/null)}"
SAL="$KIT/entrada/mac-vigila.txt"
while [ $# -gt 0 ]; do
  case "$1" in
    --imagen) IMG="${2:?}"; shift ;;
    --salida) SAL="${2:?}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
[ -n "$IMG" ] && docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»: bash mac/contexto.sh && bash mac/construir.sh"; exit 1; }
python3 -c "import sys; sys.path.insert(0, '$KIT/pipeline'); sys.path.insert(0, '$KIT/mundo')
import hora, drift
try:
    hora.desfase_por_arranque([], 'boot_id'); drift.psi([1], [1], 1e-4)
except NotImplementedError:
    sys.exit(1)" 2> /dev/null || { echo "✗ tu pipeline/ todavía no está (hora.py y drift.py): esta prueba va al final (paso 8)"; exit 1; }
for puerto in 9992 9993 9994 9995 9996 9997; do
  if lsof -nP -iTCP:$puerto -sTCP:LISTEN > /dev/null 2>&1; then echo "✗ el puerto $puerto (de las pruebas) está ocupado: $(lsof -nP -iTCP:$puerto -sTCP:LISTEN | tail -1 | cut -c1-60)"; exit 1; fi
done
T="$(mktemp -d)"
P=dojo-prueba
PROM=http://127.0.0.1:9992; AM=http://127.0.0.1:9993; GRAF=http://127.0.0.1:9994
mkdir -p "$T/offline/secretos" "$T/entrante" "$T/capturas" "$T/recibido" "$T/salidas" "$T/b8" "$T/conf" "$T/reglas"
python3 -c "import secrets; print(secrets.token_urlsafe(32))" > "$T/offline/secretos/token"; chmod 600 "$T/offline/secretos/token"
cp "$KIT/mundo/de-otras/b6/offline/caso.env" "$T/offline/caso.env"
# lo de la estación 7 (sus scripts, sin tocar) y lo de la estación 8 (jetson/), con todo de prueba
export DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CONTENEDOR_BANDA=$P-banda DOJO_CONTENEDOR_ENVIADOR=$P-enviador DOJO_VOLUMEN_MODELOS=$P-modelos \
  DOJO_VOLUMEN_MOTORES=$P-motores DOJO_VOLUMEN_DATOS=$P-datos DOJO_ENTRANTE="$T/entrante" DOJO_CAPTURAS="$T/capturas" DOJO_RUNTIME="" \
  DOJO_OTA_ENV="-e DOJO_OTA_FALSO=1 -e DOJO_OTA_S_CONSTRUIR=1" DOJO_ESPERA_PASO_S=1 DOJO_ESPERA_S=3 DOJO_OFFLINE_DIR="$T/offline" \
  DOJO_TOKEN="$T/offline/secretos/token" DOJO_RECEPTOR="http://host.docker.internal:9997" DOJO_RED_ENVIADOR=bridge DOJO_BANDA=b1 \
  DOJO_BANDA_ARGS="--fuente sintetica --ritmo 40" DOJO_OTA_DIR="$KIT/mundo/de-otras/b7/jetson" DOJO_ESPERA_VIGIA_S=30
export DOJO_B5_ARGS="--init --memory 1152m -v $P-motores:/motores -e DOJO_OTA_FALSO=1 -e DOJO_OTA_VIGILAR_CADA_S=1 -e DOJO_OTA_ARRANQUE_MAX_S=20 -e DOJO_OTA_S_CONSTRUIR=1 -v $T/raiz:/vigia-raiz -e DOJO_VIGIA_RAIZ=/vigia-raiz -e DOJO_VIGIA_MUESTRA_S=1 -e DOJO_VIGIA_VENTANA_S=5 -e DOJO_VIGIA_IMAGEN_CADA=1 -e DOJO_VIGIA_IMAGEN_FLUSH_S=1"
# la vigilancia de prueba: tu stack con puertos 9992–9996, una copia acelerada de tus reglas y de la configuración del kit
export DOJO_B8="$T/b8" DOJO_PROYECTO=dojo-prueba-vigila DOJO_PUERTO_PROMETHEUS=9992 DOJO_PUERTO_ALERTMANAGER=9993 DOJO_PUERTO_GRAFANA=9994 \
  DOJO_PUENTE_ESCUCHAR=127.0.0.1:9995 DOJO_BUZON_ESCUCHAR=127.0.0.1:9996 DOJO_BUZON="$T/b8/buzon.jsonl" DOJO_RECIBIDO_DIR="$T/recibido" \
  DOJO_PUENTE_ESTADO="$T/b8/puente.json" DOJO_REFERENCIA="$T/salidas/referencia.json" DOJO_VIGILANCIA_CONF="$T/conf" \
  DOJO_REGLAS_DIR="$T/reglas" DOJO_VIGIA_PUENTE_CADA_S=2 DOJO_VIGIA_DRIFT_VENTANA_MIN=0.75 DOJO_VIGIA_DRIFT_PASO_S=5
cp -R "$KIT/mac/vigilancia/." "$T/conf/"
sed -i.bak -e 's/scrape_interval: 15s/scrape_interval: 3s/; s/evaluation_interval: 15s/evaluation_interval: 3s/; s/host.docker.internal:9985/host.docker.internal:9995/' "$T/conf/prometheus.yml"
sed -i.bak -e 's/:9986\//:9996\//; s/group_wait: 10s/group_wait: 2s/; s/group_interval: 1m/group_interval: 5s/' "$T/conf/alertmanager.yml"
sed -e 's/> 180/> 20/g; s/for: 1m/for: 5s/; s/for: 2m/for: 10s/; s/for: 5m/for: 10s/g; s/for: 10m/for: 10s/g; s/query_offset: 2m/query_offset: 5s/g; s/interval: 15s/interval: 3s/g' \
  "$KIT/pipeline/reglas.yml" > "$T/reglas/reglas.yml"
rm -f "$T"/conf/*.bak
J="$KIT/jetson"; J7="$KIT/mundo/de-otras/b7/jetson"
source "$J7/comun.sh"
anon() { sed -e "s|$T|\$TMPDIR/tmp.XXXXXXXXXX|g" -e "s|$KIT|<kit>|g" -e "s|$HOME|~|g" -e "s|$(whoami)|tu-usuario|g"; }
limpiar() {
  [ -f "$T/receptor.pid" ] && kill "$(cat "$T/receptor.pid")" 2> /dev/null
  bash "$KIT/mac/vigilancia.sh" parar > /dev/null 2>&1
  docker compose -p dojo-prueba-vigila -f "$KIT/mac/vigilancia/compose.yaml" down -v > /dev/null 2>&1
  docker rm -fv $P-banda $P-enviador > /dev/null 2>&1
  for v in modelos motores datos; do docker volume rm $P-$v > /dev/null 2>&1; done
}
trap 'limpiar; rm -rf "$T"' EXIT
trap 'exit 1' INT TERM
fallas=0
ok() { echo "✓ $*"; }
mal() { echo "✗ $*"; fallas=$((fallas + 1)); }
q() {   # valor escalar de una consulta PromQL ('' si no hay resultado)
  curl -fsS "$PROM/api/v1/query" --data-urlencode "query=$1" 2> /dev/null | python3 -c '
import json, sys
r = json.load(sys.stdin)["data"]["result"]
print(r[0]["value"][1] if r else "")' 2> /dev/null
}
prendida() {   # la consulta en una variable: el bash 3.2 de macOS expande {a,b} aunque vaya entre comillas dobles dentro de "$(…)"
  # (fuera de una asignación simple, y también en `local v="$(…)"`): '…{alertstate="firing",alertname=…}' se partía en dos
  local consulta='ALERTS{alertstate="firing",alertname="'"$1"'"}' v
  v="$(q "$consulta")"; [ -n "$v" ]
}
hay() { local v; v="$(q "$1")"; [ -n "$v" ]; }
reloj_atras() { local v; v="$(q dojo_reloj_desfase_seconds)"; python3 -c 'import sys; sys.exit(0 if abs(float(sys.argv[1] or 0) + 300) < 30 else 1)' "$v"; }
esperar() {   # esperar "<comando>" <segundos> → imprime los segundos que tardó
  local t0; t0=$(ahora)
  while :; do
    eval "$1" > /dev/null 2>&1 && { echo "  (en $(resta "$(ahora)" "$t0") s)"; return 0; }
    [ "$(python3 -c "print(int($(ahora) - $t0 > $2))")" = 1 ] && { echo "  (no pasó en $2 s: $1)"; return 1; }
    sleep 2
  done
}
alertas() { curl -fsS "$AM/api/v2/alerts" 2> /dev/null | python3 -c '
import json, sys
for a in sorted(json.load(sys.stdin), key=lambda a: a["labels"]["alertname"]):
    l = a["labels"]
    if l["alertname"] != "Watchdog":
        print("  alerta {} banda={} familia={} {}{}".format(l["alertname"], l.get("banda", "-"), l.get("familia"), a["status"]["state"],
              " (la calla " + ",".join(a["status"]["inhibitedBy"]) + ")" if a["status"]["inhibitedBy"] else ""))'; }
pipeline() {   # corre un paso de TU pipeline sobre lo recibido en la prueba
  DOJO_RECIBIDO="$T/recibido/recibido.db" DOJO_SALIDAS="$T/salidas" DOJO_VIGIA_SILENCIO_S=12 DOJO_VIGIA_REF_CAMPO_H=0.012 \
    DOJO_VIGIA_DRIFT_VENTANA_MIN=0.75 python3 "$KIT/pipeline/$1.py" "${@:2}" 2>&1
}
falso_activo() {   # el «modelo» de la banda con otros dudosos: con la banda parada, cambia falso.json de la ranura activa,
  # borra su engine y lo construye otra vez (el falso guarda su comportamiento DENTRO del engine, como un engine de verdad
  # guarda sus pesos: cambiar falso.json solo no cambia nada); luego la banda arranca con él
  docker stop $P-banda > /dev/null
  docker run --rm -v $P-modelos:/modelos -v $P-motores:/motores --entrypoint python3 "$IMG" -c "
import json, os
e = json.load(open('/modelos/estado.json'))
r = json.load(open('/modelos/ranuras/%s/ranura.json' % e['activa']))
for raiz, _, archivos in os.walk('/modelos/ranuras/' + e['activa']):
    if 'falso.json' in archivos:
        p = os.path.join(raiz, 'falso.json'); d = json.load(open(p)); d['dudosos'] = $1; d.pop('dudosos_activo', None)
        json.dump(d, open(p, 'w')); print('falso', p, 'dudosos', d['dudosos'])
if r.get('engine_ruta') and os.path.exists(r['engine_ruta']):
    os.remove(r['engine_ruta']); print('engine borrado', r['engine_ruta'])"
  DOJO_OTA_ENV="$DOJO_OTA_ENV -e DOJO_OTA_MEMAVAILABLE_MB=3300" ota construir a 2>&1 | grep -E "^(✗|estado|resultado|codigo)" | head -3
  docker start $P-banda > /dev/null
}
{
echo "# mac-vigila | probar-vigila.sh v1 | $(fecha) | host $(hostname -s)"
echo "# en contenedores de la Mac, con /sys falso y engines falsos: no es la Jetson (la banda reproduce la captura sintética 40× más rápido)"
echo
echo "### config"
echo "imagen $IMG"
echo "docker $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)"
echo "python_mac $(python3 -c 'import sys; print(sys.version.split()[0])')"
echo "relojes MUESTRA_S=1 VENTANA_S=5 IMAGEN_CADA=1 · puente cada 2 s · drift 45 s, paso 5 s · Silencio 20 s · for 5–10 s · query_offset 5s"
echo "pipeline hora.py $(shasum -a 256 "$KIT/pipeline/hora.py" | cut -c1-12) · drift.py $(shasum -a 256 "$KIT/pipeline/drift.py" | cut -c1-12) · reglas.yml $(shasum -a 256 "$KIT/pipeline/reglas.yml" | cut -c1-12)"
python3 "$KIT/mac/raiz_falsa.py" "$T/raiz" --modo 5W --escena normal | anon | sed 's/^/  /'
docker run --rm -v "$T/entrante:/entrante" -v "$KIT/mundo/de-otras/b7/entrada/criterio.json:/criterio.json:ro" --entrypoint python3 "$IMG" \
  /opt/dojo/ota/falso.py paquete /entrante/m1 --comportamiento igual --n 1 --padre m0 --criterio /criterio.json 2>&1 | sed 's/^/  /'
[ -f "$T/entrante/m1/manifiesto.json" ] || { echo "✗ no se armó el paquete falso m1"; exit 1; }
T00=$(ahora)

echo "### arranque"
python3 "$KIT/mac/receptor_vigila.py" --escuchar 127.0.0.1:9997 --red 127.0.0.0/8 --token-archivo "$T/offline/secretos/token" \
  --datos "$T/recibido" > "$T/receptor.log" 2>&1 &
echo $! > "$T/receptor.pid"   # el bloque corre en un subshell (| tee): el pid va a un archivo para limpiar()
bash "$KIT/mac/vigilancia.sh" arrancar 2>&1 | grep -E "^(✓|✗|==)" | anon | sed 's/^/  /'
ota adoptar --desde /entrante/m1 2>&1 | grep -E "^(✗|activa|ranura|version|codigo)" | head -3 | sed 's/^/  adoptar /'
DOJO_OTA_ENV="$DOJO_OTA_ENV -e DOJO_OTA_MEMAVAILABLE_MB=3300" ota construir a 2>&1 | grep -E "^(✗|estado|resultado|codigo)" | head -3 | sed 's/^/  construir /'
[ -n "$(estado_json | clave activa)" ] || { echo "✗ la estación 7 no adoptó el modelo m1 (sin estado.json, la banda corre sin gancho)"; exit 1; }
bash "$J/servicio.sh" instalar 2>&1 | grep -vE "^→" | anon | sed 's/^/  /'
docker exec $P-banda ps -eo args 2>/dev/null | grep -E "vigia|servicio_vigila" | grep -v grep | cut -c1-110 | sed 's/^/  proceso /'

echo "### a-normal"
esperar "hay 'dojo_productos_por_ventana{banda=\"b1\"}'" 120 && ok "las métricas llegan a Prometheus (vigía → enviador → receptor → puente → remote write)" || mal "no llegaron métricas a Prometheus"
TS="$(q 'timestamp(dojo_productos_por_ventana{banda="b1"})')"
echo "  la última muestra tiene la hora de origen $(python3 -c "import time; print(time.strftime('%H:%M:%S', time.localtime($TS)))" 2>/dev/null) · ahora $(date +%H:%M:%S)"
echo "  series $(curl -fsS "$PROM/api/v1/label/__name__/values" | python3 -c 'import json,sys; print(" ".join(n for n in json.load(sys.stdin)["data"] if n.startswith("dojo_") and not n.startswith("dojo_puente")))')"
[ "$(curl -fsS -o /dev/null -w '%{http_code}' "$GRAF/api/health")" = 200 ] && \
  curl -fsS "$GRAF/api/search?query=Banda" | grep -q '"uid":"dojo-banda"' && ok "Grafana responde y aprovisionó el tablero «Banda vigilada»" || mal "Grafana no tiene el tablero"
sleep 45
pipeline hora | grep -E "^(boot|arranque|→)" | head -4 | sed 's/^/  /'
pipeline referencia | grep -E "^(campo|→|✗)" | sed 's/^/  /'
[ -f "$T/salidas/referencia.json" ] && ok "tu referencia de campo salió de los primeros $(python3 -c "import json; print(json.load(open('$T/salidas/referencia.json'))['campo']['n_productos'])") productos" || mal "no salió la referencia de campo"
esperar "hay 'dojo_drift_psi{banda=\"b1\",medida=\"brillo\"}'" 150 && ok "el puente ya manda el drift contra tu referencia" || mal "no hay dojo_drift_psi"
echo "  psi brillo $(q 'dojo_drift_psi{medida="brillo"}') · nitidez $(q 'dojo_drift_psi{medida="nitidez"}') · productos $(q dojo_drift_productos) · z $(q dojo_dudosos_z)"
prendida ImagenesCambiaron || prendida ModeloEmpeoro && mal "con todo normal hay una alerta de modelo" || ok "con todo normal, ninguna alerta de modelo"

echo "### c-luz"
python3 "$KIT/mac/raiz_falsa.py" "$T/raiz" --escena oscura > /dev/null
echo "  escena oscura desde $(date +%H:%M:%S)"
esperar 'prendida ImagenesCambiaron' 150 && ok "ImagenesCambiaron disparó" || mal "ImagenesCambiaron no disparó"
echo "  psi brillo $(q 'dojo_drift_psi{medida="brillo"}') · z $(q dojo_dudosos_z)"
prendida ModeloEmpeoro && mal "también disparó ModeloEmpeoro (es la luz, no el modelo)" || ok "ModeloEmpeoro NO (es la luz, no el modelo)"
alertas
python3 "$KIT/mac/raiz_falsa.py" "$T/raiz" --escena normal > /dev/null
esperar '! prendida ImagenesCambiaron' 150 && ok "con la luz de vuelta, se apaga" || mal "ImagenesCambiaron no se apagó"

echo "### d-modelo-peor"
falso_activo 0.30 | anon | sed 's/^/  /'
echo "  la banda arrancó con el falso peor $(date +%H:%M:%S)"
esperar 'prendida ModeloEmpeoro' 180 && ok "ModeloEmpeoro disparó" || mal "ModeloEmpeoro no disparó"
echo "  psi brillo $(q 'dojo_drift_psi{medida="brillo"}') · z $(q dojo_dudosos_z)"
prendida ImagenesCambiaron && mal "también disparó ImagenesCambiaron (las imágenes no cambiaron)" || ok "ImagenesCambiaron NO (las imágenes no cambiaron)"
falso_activo 0.08 > /dev/null
esperar '! prendida ModeloEmpeoro' 180 > /dev/null && ok "con el modelo de antes, se apaga" || mal "ModeloEmpeoro no se apagó"

echo "### b-red-caida"
sleep 10
R0=$(ahora)
docker network disconnect bridge $P-enviador
echo "  red cortada $(date +%H:%M:%S)"
esperar 'prendida Silencio' 90 && ok "Silencio disparó" || mal "Silencio no disparó"
prendida ImagenesCambiaron || prendida ModeloEmpeoro && mal "con la red caída hay alertas de modelo" || ok "ninguna alerta de modelo con la red caída (la compuerta de tus reglas)"
curl -fsS -XPOST "$AM/api/v2/alerts" -H 'Content-Type: application/json' -d '[{"labels":{"alertname":"PruebaModelo","banda":"b1","familia":"modelo"}},{"labels":{"alertname":"PruebaModelo","banda":"b2","familia":"modelo"}}]' > /dev/null
sleep 3
alertas
curl -fsS "$AM/api/v2/alerts?inhibited=true" | python3 -c '
import json, sys
a = {x["labels"].get("banda"): x["status"]["inhibitedBy"] for x in json.load(sys.stdin) if x["labels"]["alertname"] == "PruebaModelo"}
sys.exit(0 if a.get("b1") and not a.get("b2") else 1)' && ok "la inhibición (segunda capa) calla una de modelo de b1 y no la de b2" || mal "la inhibición no calló a la de b1"
sleep 20
docker network connect bridge $P-enviador
R1=$(ahora)
echo "  red de vuelta $(date +%H:%M:%S) · $(resta "$R1" "$R0") s sin red"
esperar '! prendida Silencio' 120 && ok "llegó el atraso y Silencio se apagó" || mal "Silencio no se apagó"
# las muestras CRUDAS con hora dentro del hueco (count_over_time cuenta muestras guardadas; contar valores distintos de
# query_range fallaba cuando dos ventanas seguidas traían el mismo número de productos)
DH=$(python3 -c "print(int(($R1 - 3) - ($R0 + 8)))")
N="$(curl -fsS "$PROM/api/v1/query" --data-urlencode "query=count_over_time(dojo_productos_por_ventana{banda=\"b1\"}[${DH}s])" \
  --data-urlencode "time=$(python3 -c "print($R1 - 3)")" | python3 -c '
import json, sys
r = json.load(sys.stdin)["data"]["result"]
print(int(float(r[0]["value"][1])) if r else 0)')"
echo "  muestras de dojo_productos_por_ventana con hora DENTRO del hueco (${DH} s): $N"
[ "${N:-0}" -ge 3 ] && ok "lo atrasado quedó en Prometheus con su hora de origen (dentro del hueco, no amontonado al volver)" || mal "no hay muestras dentro del hueco"
pipeline huecos | grep -E "^(metricas|eventos) " | sed 's/^/  /'
python3 -c "
import json, sys
from datetime import datetime
h = json.load(open('$T/salidas/huecos.json'))
s = [x for x in h['huecos'] if x['causa'] == 'red' and abs(datetime.fromisoformat(x['desde']).timestamp() - $R0) < 40]
sys.exit(0 if s else 1)" && ok "huecos.py dice «red» para ese rato" || mal "huecos.py no dijo «red»"

echo "### e-corte-de-luz"
sleep 10
docker stop $P-banda > /dev/null
L0=$(ahora)
python3 "$KIT/mac/raiz_falsa.py" "$T/raiz" --reiniciar --reloj -300 | anon | sed 's/^/  /'
sleep 25
docker start $P-banda > /dev/null
echo "  «se fue la luz» $(resta "$(ahora)" "$L0") s: otro boot_id y el reloj 300 s atrás"
esperar reloj_atras 120 && ok "dojo_reloj_desfase_seconds ≈ −300: la hora se reconstruye con el desfase de ESE arranque" || mal "el desfase del reloj no se vio"
echo "  dojo_reloj_desfase_seconds $(q dojo_reloj_desfase_seconds)"
sleep 15
pipeline hora | grep -E "^(boot|→)" | sed 's/^/  /'
pipeline huecos | grep -E "^(metricas|eventos) " | tail -3 | sed 's/^/  /'
python3 -c "
import json, sys
from datetime import datetime
h = json.load(open('$T/salidas/huecos.json'))
s = [x for x in h['huecos'] if x['causa'] == 'luz' and abs(datetime.fromisoformat(x['desde']).timestamp() - $L0) < 40]
sys.exit(0 if s else 1)" && ok "huecos.py dice «luz» (otro boot_id)" || mal "huecos.py no dijo «luz»"

echo "### f-disco-lleno"
if [ -f "$KIT/entrada/mac-py36.txt" ]; then sed -n '/^### disco-lleno/,/^### /p' "$KIT/entrada/mac-py36.txt" | grep -v "^### resultado" | sed 's/^/  /'
else echo "  (corre bash mac/probar-py36.sh: ahí se llena el disco)"; fi

echo "### buzon"
python3 "$KIT/mac/buzon.py" leer 30 2>/dev/null | anon | sed 's/^/  /'
echo "### puente"
curl -fsS http://127.0.0.1:9995/metrics | grep -E "^dojo_puente_(muestras|peticiones|rechazadas|apartadas)" | sed 's/^/  /'
echo "### resultado"
echo "segundos $(resta "$(ahora)" "$T00")"
echo "fallas $fallas"
echo "### fin"
} 2>&1 | tee "$SAL.tmp"
mv "$SAL.tmp" "$SAL"
grep -q "^fallas 0$" "$SAL"
