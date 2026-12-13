# shellcheck shell=bash disable=SC2034
# Lo común de los scripts de jetson/ (se lee con «source», no se corre). Corre en la Jetson con el bash de Ubuntu 18.04 y también
# en tu Mac (bash 3.2) para las pruebas (mac/probar-rollback.sh): por eso las variables DOJO_* cambian lo que en la Jetson es fijo.
# La estación 7 vive en ~/dojo/ota/ y usa lo de la estación 6 en ~/dojo/offline/ (decision-b5.json, el token, receptor.url y su
# caso.env): no lo copia ni lo toca.
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OFF="${DOJO_OFFLINE_DIR:-$AQUI/../offline}"
CASO="$AQUI/caso.env"; [ -f "$CASO" ] || CASO="$AQUI/../caso.env"     # en la Jetson junto a los scripts; en el kit, uno arriba
val() { grep -E "^$1=" "$CASO" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//' | tr -d ' \r'; }
val6() { grep -E "^$1=" "$OFF/caso.env" 2>/dev/null | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//' | tr -d ' \r'; }
IMG="${DOJO_IMAGEN_COMPLETA:-$(cat "$AQUI/imagen.txt" 2>/dev/null)}"
CB="${DOJO_CONTENEDOR_BANDA:-$(val CONTENEDOR_BANDA)}"
CE="${DOJO_CONTENEDOR_ENVIADOR:-$(val CONTENEDOR_ENVIADOR)}"
VOL_MODELOS="${DOJO_VOLUMEN_MODELOS:-$(val VOLUMEN_MODELOS)}"
VOL_MOTORES="${DOJO_VOLUMEN_MOTORES:-$(val VOLUMEN_MOTORES)}"
VOL_DATOS="${DOJO_VOLUMEN_DATOS:-$(val VOLUMEN_DATOS)}"
ENTRANTE="${DOJO_ENTRANTE:-$AQUI/entrante}"
CAPT="${DOJO_CAPTURAS:-$AQUI/capturas}"; mkdir -p "$CAPT" "$ENTRANTE"
fecha() { date +%Y-%m-%dT%H:%M:%S%z; }
ahora() { python3 -c 'import time; print("%.2f" % time.time())'; }
resta() { python3 -c "print('%.1f' % ($1 - $2))"; }
cabecera() { echo "# $1 | $2 v1 | $(fecha) | host $(hostname)"; echo; }
salida() { local s="$CAPT/$1.txt" n=2; while [ -f "$s" ]; do s="$CAPT/$1-$n.txt"; n=$((n + 1)); done; echo "$s"; }
# Los comandos de la OTA corren en un contenedor de un solo uso de la MISMA imagen (Python 3.6, TensorRT y arranque.py de la
# imagen), con los tres volúmenes y la carpeta entrante/ de solo lectura. En la Jetson, con la GPU (adoptar y construir la
# necesitan: la llave del engine depende de la GPU y de TensorRT). DOJO_RUNTIME="" y DOJO_OTA_ENV="-e DOJO_OTA_FALSO=1" en la Mac.
gpu_args() {
  if [ -n "${DOJO_RUNTIME+x}" ] && [ -z "$DOJO_RUNTIME" ]; then return; fi
  printf '%s\n' --runtime "${DOJO_RUNTIME:-nvidia}"
  [ -f /etc/nv_tegra_release ] && printf '%s\n' -v /etc/nv_tegra_release:/etc/nv_tegra_release:ro
  [ -f /proc/device-tree/model ] && printf '%s\n' -e "DOJO_TARJETA=$(tr -d '\0' < /proc/device-tree/model)"
}
ota() {
  local G=() E=() a
  while IFS= read -r a; do [ -n "$a" ] && G+=("$a"); done < <(gpu_args)
  for a in ${DOJO_OTA_ENV:-}; do E+=("$a"); done
  docker run --rm --name "${DOJO_OTA_NOMBRE:-ota-$$}" ${G[@]+"${G[@]}"} ${E[@]+"${E[@]}"} -v "$VOL_MODELOS:/modelos" -v "$VOL_MOTORES:/motores" \
    -v "$VOL_DATOS:/datos" -v "$ENTRANTE:/entrante:ro" --entrypoint python3 "$IMG" /opt/dojo/ota/ranuras.py "$@"
}
# El estado como JSON (una línea) y una clave de él: estado_json | python3 -c …
estado_json() { ota estado 2>/dev/null | sed -n '/^### estado/{n;p;}'; }
clave() { python3 -c 'import json,sys; d=json.loads(sys.stdin.read() or "{}"); v=d
for k in sys.argv[1].split("."):
    v = (v or {}).get(k) if isinstance(v, dict) else None
print("" if v is None else v)' "$1"; }
