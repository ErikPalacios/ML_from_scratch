#!/usr/bin/env bash
# Revisa que la Jetson tenga lo que pide la estación 4. No instala ni cambia nada: todo viene con JetPack 4.6 o lo dejó la
# estación 3 en ~/dojo/camara/. ≈ 5 s. Sin sudo (dice si sudo pide contraseña). Deja capturas/preparar.txt.
#   ssh jetson-dojo 'bash ~/dojo/memoria/preparar.sh'
set -uo pipefail
export PYTHONIOENCODING=utf-8
AQUI="$(cd "$(dirname "$0")" && pwd)"
DOJO="$(dirname "$AQUI")"
THERMAL="${DOJO_THERMAL:-/sys/devices/virtual/thermal}"
FAN="${DOJO_FAN:-/sys/devices/pwm-fan}"
mkdir -p "$AQUI/capturas"
{
MAL=0
ok() { echo "✓ $*"; }
mal() { echo "✗ $*"; MAL=$((MAL + 1)); }
echo "# preparar | preparar.sh v1 | $(date -Iseconds) | host $(hostname)"
echo
echo "### revisar"
for f in camara.py gst.py captura.py motor.py preprocess.py decision.json caso.env; do
  [ -f "$DOJO/camara/$f" ] && ok "estación 3: ~/dojo/camara/$f" || mal "falta ~/dojo/camara/$f: corre la estación 3 (su mac/llevar.sh)"
done
[ -f "$DOJO/modelo/labels.json" ] && ok "labels.json en ~/dojo/modelo/" || mal "falta ~/dojo/modelo/labels.json (estación 2)"
if [ -f "$AQUI/decision.json" ]; then
  D3="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("esquema"), d.get("pre"), d.get("engine_sha256",""), "muestra" if d.get("muestra") else "")' "$AQUI/decision.json" 2>&1)"
  set -- $D3
  [ "${1:-} ${2:-}" = "borde/camara v1" ] && ok "decision.json de la estación 3: pre ${3:-?}${5:+ (MUESTRA del kit: trae la tuya)}" || mal "~/dojo/memoria/decision.json no es la de la estación 3 (esquema borde/camara v1): $D3"
  ENG="$(python3 -c 'import json,os,sys; print(os.path.expanduser(json.load(open(sys.argv[1])).get("engine","")))' "$DOJO/camara/decision.json" 2>/dev/null)"
  if [ -n "$ENG" ] && [ -f "$ENG" ]; then
    [ "$(sha256sum "$ENG" | cut -d' ' -f1)" = "${4:-}" ] && ok "engine $ENG: el de la decisión de la estación 3" \
      || mal "$ENG no es el engine con que se midió la estación 3 (otra huella): ¿se reconstruyó? Corre la estación 3 otra vez"
  else
    mal "no encuentro el engine que dice ~/dojo/camara/decision.json (${ENG:-sin ruta})"
  fi
else
  mal "falta ~/dojo/memoria/decision.json (la de la estación 3): bash mac/llevar.sh en la Mac"
fi
for c in tegrastats nvpmodel jetson_clocks gst-launch-1.0 free swapon; do
  command -v "$c" > /dev/null && ok "comando $c" || mal "no encuentro $c (viene con JetPack/Ubuntu)"
done
PY="$(python3 --version 2>&1)"; case "$PY" in *3.6.*) ok "$PY" ;; *) echo "· $PY (los scripts están escritos para 3.6, y corren en más nuevos)" ;; esac
command -v nvpmodel > /dev/null && echo "· nvpmodel -q: $(nvpmodel -q 2>&1 | tr '\n' ' ')"
if [ -e "$FAN/target_pwm" ]; then
  ok "ventilador PWM: $FAN/target_pwm = $(cat "$FAN/target_pwm")$([ -e "$FAN/temp_control" ] && echo " · temp_control = $(cat "$FAN/temp_control")")"
else
  echo "· no hay $FAN/target_pwm: sin ventilador PWM. Las corridas «con ventilador» necesitan uno (el del JetBot va en J15)"
fi
for z in "$THERMAL"/thermal_zone*; do
  [ -r "$z/temp" ] && echo "· zona $(basename "$z"): $(cat "$z/type" 2>/dev/null) $(awk -v m="$(cat "$z/temp")" 'BEGIN { printf "%.1f", m / 1000 }') °C"
done
echo "· swap: $(tail -n +2 /proc/swaps | awk '{printf "%s %s kB prio %s; ", $1, $3, $5}')"
echo "· swappiness $(cat /proc/sys/vm/swappiness) · MemAvailable $(awk '/MemAvailable/ {printf "%.0f MiB", $2 / 1024}' /proc/meminfo)"
T="$(systemctl get-default 2>/dev/null)"
if ! command -v systemctl > /dev/null; then echo "· sin systemctl (¿un contenedor?): no sé con qué arranca"
elif [ "$T" = multi-user.target ]; then ok "arranca sin escritorio (multi-user.target)"
else mal "arranca con «${T:-?}»: el escritorio se come ≈ 800 MB; sudo systemctl set-default multi-user.target y reinicia (estación 1)"; fi
L="$(df -m --output=avail /var 2>/dev/null | tail -1 | tr -d ' ')"
[ -n "$L" ] && [ "$L" -gt 4096 ] && ok "$L MB libres en /var (el archivo de swap de la prueba pide 2 GB + 1 GB de holgura)" || mal "solo ${L:-?} MB libres en /var: el archivo de swap de la prueba no cabe"
if pgrep -f "camara.py|gst-launch-1.0" > /dev/null; then mal "algo usa la cámara ahora (ps aux | grep -E 'camara.py|gst-launch'): ciérralo"; else ok "la cámara está libre"; fi
sudo -n true 2> /dev/null && ok "sudo sin contraseña (por ahora)" || echo "· sudo pide contraseña: los pasos con sudo van con «ssh -t» (te la pide una vez)"
[ "$MAL" = 0 ] && echo "✓ lista para la estación 4" || echo "✗ $MAL cosa(s) por arreglar"
echo "### fin"
} 2>&1 | tee "$AQUI/capturas/preparar.txt"
grep -q "^✓ lista para la estación 4" "$AQUI/capturas/preparar.txt"
