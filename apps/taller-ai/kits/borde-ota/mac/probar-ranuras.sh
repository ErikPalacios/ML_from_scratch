#!/usr/bin/env bash
# Las reglas de las ranuras A/B, en tu Mac, sin Docker y sin Jetson: ranuras.py (el de la imagen) con engines falsos y tres
# carpetas temporales en lugar de los volúmenes. ≈ 10 s. Deja entrada/mac-ranuras.txt (REAL: corre en tu Mac).
#   bash mac/probar-ranuras.sh
# Qué prueba: adoptar · instalar nunca pisa la activa · un byte cambiado → no se instala (10) · promover sin engine → 14 · reparar deshace un cambio a
# medias (.b.viejo) y borra temporales · construir en caliente sin memoria → 6 · instalar durante la sombra → 11 ·
# criterio cambiado después de iniciar la sombra → 12 · promover sin evaluar → 13 · el historial lo cuenta todo.
set -uo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
SAL="${1:-$KIT/entrada/mac-ranuras.txt}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export DOJO_MODELOS="$T/modelos" DOJO_MOTORES="$T/motores" DOJO_DATOS="$T/datos" DOJO_OTA_FALSO=1 DOJO_OTA_S_CONSTRUIR=0.2 \
  DOJO_ARRANQUE_DIR="$KIT/mundo/de-otras/b5" PYTHONPATH="$KIT/pipeline"
mkdir -p "$DOJO_MODELOS" "$DOJO_MOTORES" "$DOJO_DATOS"
R() { python3 "$KIT/imagen/ota/ranuras.py" "$@"; }
F() { python3 "$KIT/imagen/ota/falso.py" "$@" > /dev/null; }
fallas=0
ok() { echo "✓ $*"; }
mal() { echo "✗ $*"; fallas=$((fallas + 1)); }
codigo() { R "$@" > "$T/ultimo.txt" 2>&1; echo $?; }
est() { R estado | sed -n '/^### estado/{n;p;}' | python3 -c 'import json,sys; e=json.loads(sys.stdin.read()); print(e.get("activa"), e.get("fase"), e.get("candidata"))'; }
ranura() { R estado | grep -E "^$1 " | cut -d' ' -f2; }
{
echo "# mac-ranuras | probar-ranuras.sh v1 | $(date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"
echo "# ranuras.py en tu Mac (Python $(python3 -c 'import platform; print(platform.python_version())')), con engines falsos y carpetas en lugar de volúmenes"
echo
echo "### preparar"
F paquete "$T/m1" --comportamiento igual --n 1 --criterio "$KIT/entrada/criterio.json"
F paquete "$T/bueno" --comportamiento bueno --n 2 --padre m1 --criterio "$KIT/entrada/criterio.json"
F paquete "$T/roto" --comportamiento bueno --n 3 --padre m1 --criterio "$KIT/entrada/criterio.json"
printf 'Z' | dd of="$T/roto/model.onnx" bs=1 seek=0 conv=notrunc 2> /dev/null
echo "paquetes m1 (igual), bueno y roto (un byte cambiado en model.onnx)"
echo "### adoptar"
R adoptar --desde "$T/m1" > /dev/null && DOJO_OTA_MEMAVAILABLE_MB=3300 R construir a > /dev/null
[ "$(ranura a)" = lista ] && ok "adoptar: el modelo de siempre en la ranura a, lista" || mal "ranura a: $(ranura a)"
echo "### instalar"
R instalar "$T/bueno" | grep -E "^(destino|bytes|hash_ok) "
[ "$(ranura b)" = copiada ] && [ "$(est)" = "a normal None" ] && ok "instalar va a la ranura que NO corre (b) y no cambia la activa" || mal "b $(ranura b) · estado $(est)"
c="$(codigo instalar "$T/roto")"; grep -E "^motivo " "$T/ultimo.txt"
[ "$c" = 10 ] && [ "$(ranura b)" = copiada ] && ok "un byte cambiado: instalar se niega (código $c) y la ranura b sigue como estaba" || mal "roto: código $c, b $(ranura b)"
c="$(codigo promover --forzar)"; grep -E "^motivo " "$T/ultimo.txt"
[ "$c" = 14 ] && [ "$(est)" = "a normal None" ] && ok "promover a una ranura sin engine verificado: se niega (código $c), ni con --forzar" || mal "promover b copiada: código $c, estado $(est)"
echo "### reparar"
mv "$T/modelos/ranuras/b" "$T/modelos/ranuras/.b.viejo"; mkdir -p "$T/modelos/ranuras/.b.tmp-999"
echo "a mano: b → .b.viejo (un corte entre los dos rename) y un temporal .b.tmp-999"
R reparar | sed -n '/^### reparar/,$p' | tail -n +2
[ "$(ranura b)" = copiada ] && [ ! -e "$T/modelos/ranuras/.b.tmp-999" ] && ok "reparar: la ranura b volvió y el temporal se borró" || mal "después de reparar: b $(ranura b)"
echo "### memoria"
c="$(DOJO_OTA_MEMAVAILABLE_MB=2106 codigo construir b)"; grep -E "^(memavailable_mb|necesita_mb|cabe) " "$T/ultimo.txt"
[ "$c" = 6 ] && ok "construir en caliente con 2106 MiB libres: se niega (código 6) → ventana" || mal "construir sin memoria: código $c"
DOJO_OTA_MEMAVAILABLE_MB=3300 R construir b > /dev/null
[ "$(ranura b)" = lista ] && ok "con memoria (3300 MiB, la ventana): ranura b lista y verificada" || mal "b $(ranura b)"
echo "### sombra"
R sombra iniciar b | grep -E "^(iniciada|pares_min) "
[ "$(est)" = "a sombra b" ] && ok "sombra de b: la activa sigue siendo a" || mal "estado $(est)"
c="$(codigo instalar "$T/bueno")"; grep -E "^motivo " "$T/ultimo.txt"
[ "$c" = 11 ] && ok "instalar durante la sombra: se niega (código $c)" || mal "instalar en sombra: código $c"
c="$(codigo promover)"; grep -E "^motivo " "$T/ultimo.txt"
[ "$c" = 13 ] && ok "promover sin evaluar: se niega (código $c)" || mal "promover sin evaluar: código $c"
cp "$T/modelos/ranuras/b/criterio.json" "$T/crit.bak"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["margen_no_peor"]=10; json.dump(d, open(p, "w"))' "$T/modelos/ranuras/b/criterio.json"
c="$(codigo evaluar)"; grep -E "^motivo " "$T/ultimo.txt"
[ "$c" = 12 ] && ok "criterio cambiado después de iniciar la sombra: evaluar se niega (código $c)" || mal "criterio cambiado: código $c"
cp "$T/crit.bak" "$T/modelos/ranuras/b/criterio.json"
R sombra parar > /dev/null
echo "### historial"
R historial | sed -n '/^### historial/,$p' | tail -n +2 | python3 -c 'import json,sys
for l in sys.stdin:
    d=json.loads(l); print(d["tipo"], d.get("version") or d.get("ranura") or "")'
echo "### resumen"
echo "fallas $fallas"
echo "### fin"
} > "$SAL.tmp" 2>&1
mv "$SAL.tmp" "$SAL"
cat "$SAL"
echo "→ $SAL"
[ "$(grep '^fallas ' "$SAL" | cut -d' ' -f2)" = 0 ]
