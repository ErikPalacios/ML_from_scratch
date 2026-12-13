#!/usr/bin/env bash
# Los cinco escenarios de la vuelta atrás, en contenedores de TU MAC con la imagen de verdad (dojo/banda-ota) y engines FALSOS.
# NO es la Jetson: sin GPU, sin TensorRT, sin cámara (la banda reproduce la captura sintética de la estación 6, 40× más rápido).
# Lo que prueba es el ORQUESTADOR: las ranuras, la ventana, la sombra, el criterio, el contador de arranques y regresar.
#   bash mac/probar-rollback.sh                 # ≈ 8–10 min; deja entrada/mac-rollback.txt (REAL de la Mac)
#   bash mac/probar-rollback.sh --imagen dojo/banda-ota:XXXX --salida /tmp/x.txt
# Usa los scripts de jetson/ (servicio.sh, ota.sh, construir.sh) tal cual, con DOJO_* apuntando a contenedores y volúmenes
# dojo-prueba-* (los borra al terminar; nunca toca banda, enviador ni dojo-modelos de verdad).
#   (a) bueno            instalar → construir (ventana) → sombra → evaluar = promover → promover → vigilancia confirma
#   (b) cae en la banda  la sombra lo rechaza (caídas); forzado: 3 arranques sin llegar a sana → regresa solo
#   (c) peor             la sombra lo rechaza (dudosos); «peor en campo»: pasa la sombra, la vigilancia lo regresa sola
#   (d) engine corrupto  un byte cambiado en el engine ya verificado: sombra, promover y verificar se niegan (código 10)
#   (e) docker kill      a media ventana: la banda NO vuelve sola (unless-stopped); docker start a mano → sigue construyendo.
#                        A media copia de instalar: el estado queda igual y reparar borra el temporal
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
IMG="${DOJO_IMAGEN:-$(cat "${DOJO_B7:-$HOME/dojo-b7}/imagen.txt" 2>/dev/null)}"
SAL="$KIT/entrada/mac-rollback.txt"
while [ $# -gt 0 ]; do
  case "$1" in
    --imagen) IMG="${2:?}"; shift ;;
    --salida) SAL="${2:?}"; shift ;;
    *) echo "no entiendo «$1»"; exit 2 ;;
  esac
  shift
done
[ -n "$IMG" ] && docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no está la imagen «$IMG»: bash mac/contexto.sh && bash mac/construir.sh"; exit 1; }
T="$(mktemp -d)"
P=dojo-prueba
export DOJO_IMAGEN_COMPLETA="$IMG" DOJO_CONTENEDOR_BANDA=$P-banda DOJO_CONTENEDOR_ENVIADOR=$P-enviador DOJO_VOLUMEN_MODELOS=$P-modelos \
  DOJO_VOLUMEN_MOTORES=$P-motores DOJO_VOLUMEN_DATOS=$P-datos DOJO_ENTRANTE="$T/entrante" DOJO_CAPTURAS="$T/capturas" DOJO_RUNTIME="" \
  DOJO_OTA_ENV="-e DOJO_OTA_FALSO=1 -e DOJO_OTA_S_CONSTRUIR=1" DOJO_ESPERA_PASO_S=1 DOJO_ESPERA_S=3 DOJO_OFFLINE_DIR="$T/offline" \
  DOJO_TOKEN="$T/offline/secretos/token" DOJO_RECEPTOR="http://127.0.0.1:9" DOJO_RED_ENVIADOR=bridge DOJO_BANDA=b1 \
  DOJO_BANDA_ARGS="--fuente sintetica --ritmo 40" DOJO_ARRANQUE_DIR="$KIT/mundo/de-otras/b5"
B5="--init --memory 1152m -v $P-motores:/motores -e DOJO_OTA_FALSO=1 -e DOJO_OTA_VIGILAR_CADA_S=1 -e DOJO_OTA_ARRANQUE_MAX_S=20 -e DOJO_OTA_S_CONSTRUIR=1"
export DOJO_B5_ARGS="$B5"
mkdir -p "$T/offline/secretos" "$T/entrante"; echo prueba > "$T/offline/secretos/token"; chmod 600 "$T/offline/secretos/token"
J="$KIT/jetson"
source "$J/comun.sh"
limpiar() {
  docker rm -fv $P-banda $P-enviador $P-ota > /dev/null 2>&1
  for v in modelos motores datos; do docker volume rm $P-$v > /dev/null 2>&1; done
}
trap 'limpiar; rm -rf "$T"' EXIT
fallas=0
ok() { echo "✓ $*"; }
mal() { echo "✗ $*"; fallas=$((fallas + 1)); }
E() { estado_json; }
k() { E | clave "$1"; }
ranura() { ota estado 2>/dev/null | sed -n '/^### ranuras/,$p' | grep "^$1 " | cut -d' ' -f2; }
esperar() {   # esperar "<expresión de Python sobre e (el estado)>" <segundos>
  local t0; t0=$(ahora)
  while :; do
    E | python3 -c "import json,sys; e=json.loads(sys.stdin.read() or '{}'); sys.exit(0 if ($1) else 1)" 2>/dev/null && { echo "  (en $(resta "$(ahora)" "$t0") s)"; return 0; }
    [ "$(python3 -c "print(int($(ahora) - $t0 > $2))")" = 1 ] && { echo "  (no pasó en $2 s: $1)"; return 1; }
    sleep 1
  done
}
historia() { ota historial 2>/dev/null | python3 -c '
import json, sys
for l in sys.stdin:
    if l.startswith("{"):
        h = json.loads(l)
        x = {k: v for k, v in h.items() if k in ("version", "ranura", "intento", "motivo", "decision", "a", "de", "resultado", "s_parada", "forzado")}
        print("  historial {} {}".format(h["tipo"], json.dumps(x, ensure_ascii=False, sort_keys=True)))' | tail -"${1:-8}"; }
evaluar_hasta() {   # evalúa cada 3 s hasta que no diga «esperar» (o se acabe el tiempo); deja la última evaluación
  local t0 d; t0=$(ahora)
  while :; do
    d="$(ota evaluar 2>/dev/null | sed -n 's/^decision //p')"
    [ -n "$d" ] && [ "$d" != esperar ] && break
    [ "$(python3 -c "print(int($(ahora) - $t0 > $1))")" = 1 ] && break
    sleep 3
  done
  ota evaluar 2>/dev/null | grep -E "^(filas|cuadros_ms|decision|razon|metricas) "
}
paquete() { python3 "$KIT/imagen/ota/falso.py" paquete "$T/entrante/$1" --comportamiento "$2" --n "$3" --padre m1 --criterio "$KIT/entrada/criterio.json" | sed 's/^/  /'; }
base() {   # volúmenes nuevos, el modelo de siempre adoptado en la ranura a (engine construido antes de arrancar la banda) y la banda
  limpiar
  ota adoptar --desde /entrante/m1 > /dev/null 2>&1
  DOJO_OTA_ENV="$DOJO_OTA_ENV -e DOJO_OTA_MEMAVAILABLE_MB=3300" ota construir a > /dev/null 2>&1
  bash "$J/servicio.sh" instalar > /dev/null 2>&1
  esperar "e.get('sana')" 60 > /dev/null || mal "la banda no llegó a sana con la ranura a"
}
{
echo "# mac-rollback | probar-rollback.sh v1 | $(fecha) | host $(hostname -s)"
echo "# en un contenedor de la Mac, con engines falsos: no es la Jetson (sin GPU ni TensorRT; la banda reproduce la captura sintética 40× más rápido)"
echo
echo "### config"
echo "imagen $IMG"
echo "docker $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)"
echo "criterio $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(" ".join("{}={}".format(k, d[k]) for k in sorted(d) if k not in ("nota", "esquema")))' "$KIT/entrada/criterio.json")"
echo "banda --fuente sintetica --ritmo 40 · VIGILAR_CADA_S=1 · ARRANQUE_MAX_S=20 · construir falso 1 s · MemAvailable falso: 2106 con la banda, 3300 en la ventana"
paquete m1 igual 1
for c in "bueno bueno" "cae cae-en-la-banda" "peor peor" "campo peor-en-campo"; do set -- $c; paquete "$1" "$2" 2; done
T00=$(ahora)

echo "### a-bueno"
base
bash "$J/ota.sh" instalar bueno | grep -E "^(destino|bytes|s_copiar) " | sed 's/^/  /'
bash "$J/construir.sh" b | sed 's/^/  /'
[ "$(ranura b)" = lista ] && ok "la ranura b quedó lista en la ventana (la banda construyó al arrancar)" || mal "la ranura b no quedó lista"
echo "  ventana $(k ultima_ventana)"
bash "$J/ota.sh" sombra iniciar b | grep -E "^(iniciada|pares_min|tope) " | sed 's/^/  /'
evaluar_hasta 150 | sed 's/^/  /'
bash "$J/ota.sh" promover | grep -E "^(ranura|version|anterior|forzado|### alto|codigo|motivo) " | sed 's/^/  /'
esperar "e.get('fase') == 'normal' and e.get('activa') == 'b'" 90 && ok "vigilancia: confirmó el modelo nuevo (activa b, fase normal)" || mal "la vigilancia no confirmó"
historia 6

echo "### b-cae-en-la-banda"
base
bash "$J/ota.sh" instalar cae > /dev/null
bash "$J/construir.sh" b > /dev/null
echo "  ranura b $(ranura b) (verificó bien: en el contenedor de la OTA sí carga)"
bash "$J/ota.sh" sombra iniciar b > /dev/null
evaluar_hasta 60 | grep -E "^(decision|razon) " | sed 's/^/  /'
[ "$(ota evaluar 2>/dev/null | sed -n 's/^decision //p')" = rechazar ] && ok "la sombra lo rechaza: el candidato no carga en la banda (caídas)" || mal "la sombra no lo rechazó"
bash "$J/ota.sh" sombra parar > /dev/null
esperar "e.get('fase') == 'normal' and e.get('sana')" 60 > /dev/null
bash "$J/ota.sh" promover --forzar | grep -E "^(ranura|version|forzado) " | sed 's/^/  /'
esperar "e.get('activa') == 'a' and e.get('fase') == 'normal'" 120 && ok "regresó SOLA a la ranura a" || mal "no regresó sola"
echo "  ranura b $(ranura b) · reinicios de Docker $(docker inspect -f '{{.RestartCount}}' $P-banda)"
historia 7
esperar "e.get('sana')" 60 > /dev/null && ok "la banda volvió a sana con el modelo anterior" || mal "la banda no volvió a sana"

echo "### c-peor"
base
bash "$J/ota.sh" instalar peor > /dev/null
bash "$J/construir.sh" b > /dev/null
bash "$J/ota.sh" sombra iniciar b > /dev/null
evaluar_hasta 150 | sed 's/^/  /'
[ "$(ota evaluar 2>/dev/null | sed -n 's/^decision //p')" = rechazar ] && ok "la sombra rechaza al peor (dudosos)" || mal "la sombra no rechazó al peor"
bash "$J/ota.sh" promover | grep -E "^(codigo|motivo) " | sed 's/^/  /'
[ "$(k activa)" = a ] && ok "promover se niega sin evaluar = promover (código 13)" || mal "promovió al peor"
echo "### c-peor-en-campo"
bash "$J/ota.sh" sombra parar > /dev/null
esperar "e.get('fase') == 'normal'" 30 > /dev/null
bash "$J/ota.sh" instalar campo | grep -E "^(destino|### alto|codigo) " | sed 's/^/  /'
bash "$J/construir.sh" b > /dev/null
bash "$J/ota.sh" sombra iniciar b > /dev/null
evaluar_hasta 150 | grep -E "^(decision|razon) " | sed 's/^/  /'
bash "$J/ota.sh" promover | grep -E "^(ranura|version) " | sed 's/^/  /'
esperar "e.get('activa') == 'a' and e.get('fase') == 'normal'" 90 && ok "la vigilancia lo regresó sola (en campo deja más dudosos que en la sombra)" || mal "la vigilancia no lo regresó"
historia 4

echo "### d-engine-corrupto"
base
bash "$J/ota.sh" instalar bueno > /dev/null
bash "$J/construir.sh" b > /dev/null
ENG="$(ota estado 2>/dev/null | sed -n '/^### ranuras/,$p' | grep '^b ')"; echo "  antes: $ENG"
RUTA="$(docker run --rm -v $P-modelos:/modelos --entrypoint python3 "$IMG" -c 'import json; print(json.load(open("/modelos/ranuras/b/ranura.json"))["engine_ruta"])')"
docker run --rm -v $P-motores:/motores --entrypoint python3 "$IMG" -c "
p='$RUTA'; b=bytearray(open(p,'rb').read()); b[len(b)//2]^=1; open(p,'wb').write(bytes(b)); print('  un bit cambiado en', p)"
for c in "sombra iniciar b" "promover --forzar" "verificar b"; do
  R="$(bash "$J/ota.sh" $c)"; RC=$?
  echo "  $c → $(echo "$R" | grep -E '^codigo |^motivo ' | head -2 | tr '\n' ' ')"
  [ $RC != 0 ] || mal "$c no se negó"
done
[ "$(k activa)" = a ] && [ "$(ranura b)" = fallida ] && ok "nadie usó el engine corrupto: activa a, ranura b fallida" || mal "algo usó el engine corrupto"

echo "### e-docker-kill"
base
bash "$J/ota.sh" instalar bueno > /dev/null
docker update --memory 3072m --memory-swap 6144m $P-banda > /dev/null
docker rm -f $P-banda > /dev/null 2>&1
DOJO_B5_ARGS="${B5/DOJO_OTA_S_CONSTRUIR=1/DOJO_OTA_S_CONSTRUIR=8}" bash "$J/servicio.sh" instalar > /dev/null 2>&1
esperar "e.get('sana')" 60 > /dev/null
ota construir b --ventana > /dev/null 2>&1
esperar "(e.get('construir') or {}).get('intentos') == 1" 30 > /dev/null; sleep 2
docker kill $P-banda > /dev/null; echo "  docker kill a media ventana (construyendo)"
sleep 3
echo "  banda $(docker inspect -f '{{.State.Status}} salió={{.State.ExitCode}}' $P-banda) · fase $(k fase) · estado.json se lee: $( [ -n "$(E)" ] && echo si || echo no)"
[ "$(docker inspect -f '{{.State.Status}}' $P-banda)" = exited ] && ok "con docker kill, unless-stopped NO la levanta (cuenta como parada a mano)" || mal "Docker la levantó sola"
docker start $P-banda > /dev/null; echo "  docker start a mano"
esperar "e.get('fase') == 'normal' and (e.get('ultima_ventana') or {}).get('resultado') == 'lista'" 60 && ok "siguió construyendo sola al volver: $(k ultima_ventana.intento)º intento, ranura b $(ranura b)" || mal "no terminó la ventana"
echo "  ventana $(k ultima_ventana)"
echo "  -- instalar cortado a media copia"
bash "$J/ota.sh" sombra iniciar b > /dev/null; bash "$J/ota.sh" sombra parar > /dev/null
esperar "e.get('fase') == 'normal'" 30 > /dev/null
ANT="$(E | python3 -c 'import json,sys; e=json.loads(sys.stdin.read()); print(e["activa"], e.get("anterior"), e["fase"])')"
temporales() { docker run --rm -v $P-modelos:/modelos --entrypoint sh "$IMG" -c 'ls -a /modelos/ranuras | grep "^\." | grep -v "^\.\.\?$" | tr "\n" " "'; }
(DOJO_OTA_NOMBRE=$P-ota DOJO_OTA_ENV="$DOJO_OTA_ENV -e DOJO_OTA_PAUSA_COPIA_S=20" ota instalar /entrante/peor > /dev/null 2>&1 &)
TMPS=""; for _ in 1 2 3 4 5 6 7 8 9 10; do sleep 1; TMPS="$(temporales)"; [ -n "$TMPS" ] && break; done
docker kill $P-ota > /dev/null 2>&1 && echo "  docker kill del contenedor de instalar a media copia (ya había escrito: ${TMPS:-nada})"
sleep 1
DESP="$(E | python3 -c 'import json,sys; e=json.loads(sys.stdin.read()); print(e["activa"], e.get("anterior"), e["fase"])')"
echo "  estado antes: $ANT · después: $DESP"
[ "$ANT" = "$DESP" ] && ok "el estado no cambió (el puntero es estado.json; la copia iba a un temporal)" || mal "el estado cambió con una copia a medias"
ota reparar 2>/dev/null | sed -n '/^### reparar/,$p' | sed 's/^/  /'
QUEDA="$(temporales)"
[ -n "$TMPS" ] && [ -z "$QUEDA" ] && ok "reparar borró el temporal (${TMPS% })" || mal "temporales antes «$TMPS», después de reparar «$QUEDA»"
bash "$J/ota.sh" instalar peor | grep -E "^(destino|bytes) " | sed 's/^/  /'
[ "$(ranura b)" = copiada ] && ok "instalar otra vez: ranura b copiada" || mal "no se pudo instalar después del corte"

echo "### resumen"
echo "segundos $(resta "$(ahora)" "$T00")"
echo "fallas $fallas"
echo "### fin"
} 2>&1 | tee "$SAL.tmp"
mv "$SAL.tmp" "$SAL"
echo "→ $SAL"
grep -q "^fallas 0$" "$SAL"
