#!/usr/bin/env bash
# Prueba los scripts de jetson/ de la estación 4 en un Ubuntu 18.04 de ARM (Python 3.6.9, el de JetPack 4.6) con Docker, en esta
# Mac, con una Jetson de mentira:
#   1. arma la carpeta ~/dojo de la Jetson en la Mac: la estación 3 (borde-camara/mac/llevar.sh --local), la 4 (mac/llevar.sh
#      --local), labels.json de la estación 4 de «Tu GPU en casa», un engine de mentira (y una copia de la decisión de la
#      estación 3 con SU huella: la del kit es de una muestra), la Jetson falsa de la estación 3 (jetson_falsa.py: TensorRT y CUDA
#      de mentira) y la de esta (falsos.py: tegrastats, nvpmodel, jetson_clocks, zonas térmicas y ventilador de mentira);
#   2. en el contenedor (mac/contenedor.sh) corren todos los scripts: compilan en 3.6, preparar.sh, registrar.py (normal, Ctrl+C,
#      kill -9, rotación), escalones.py --falso, presion.py con un límite de memoria (docker run --memory) y su guarda, swap.sh
#      (ver y --simular), sostenido.sh (--simular, una corrida corta, Ctrl+C a la mitad y el aborto por temperatura);
#   3. mac/traer.sh --local trae las capturas a una copia del kit y la solución (pipeline/) las lee.
# Prueba que corran en 3.6, que se detengan limpio, que regresen lo que cambian y la forma de lo que escriben. NO mide nada de
# la Jetson: la memoria es la del contenedor y las temperaturas y potencias son de falsos.py.
#   bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>      # ≈ 3 min (+ ≈ 1.5 min la primera vez: la imagen)
# Deja todo en <carpeta>.log (secciones «### nombre»). Si docker se queda colgado con el credential helper:
#   DOCKER_CONFIG=<carpeta con un config.json que diga {}> bash probar-jetson.sh …
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$(cd "$SOL/../borde-memoria" && pwd)"
B3="$(cd "$SOL/../borde-camara" && pwd)"
B3SOL="$(cd "$SOL/../borde-camara-solucion" && pwd)"
D="${1:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>}"; LOG="$D.log"
A4="$(cd "${2:?uso: bash probar-jetson.sh <carpeta-vacía> <carpeta de la estación 4>}" && pwd)"
rm -rf "$D"; mkdir -p "$D"; D="$(cd "$D" && pwd)"; : > "$LOG"
# Las líneas de la salida que empiezan con «### » (las secciones de las capturas) van con dos espacios delante: en <carpeta>.log
# solo las secciones de este script empiezan en la columna 0.
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
# En el contenedor, con la Jetson falsa: tegrastats, nvpmodel y jetson_clocks de falsos.py en el PATH, sus zonas térmicas y su
# ventilador, y camara.py de la estación 3 con la Jetson falsa de la estación 3 (lector «tubo»: el cv2 de Ubuntu 18.04 no trae
# GStreamer).
export DOJO_CAMARA="python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py --lector tubo"
export DOJO_THERMAL=/root/dojo/falsa/thermal DOJO_FAN=/root/dojo/falsa/fan
CONT() { bash "$D/kit/mac/contenedor.sh" --dojo "$D/dojo" bash -c "export PATH=/root/dojo/falsa/bin:\$PATH; cd /root/dojo/memoria; $1"; }
CONTM() { local m="$1"; shift; bash "$D/kit/mac/contenedor.sh" --memoria "$m" --dojo "$D/dojo" bash -c "export PATH=/root/dojo/falsa/bin:\$PATH; cd /root/dojo/memoria; $1"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline -cf - .) | (mkdir -p "$D/kit" && cd "$D/kit" && tar -xf -)
cp -R "$SOL/pipeline" "$D/kit/pipeline"
cd "$D/kit" || exit 1

# La Jetson de mentira. El engine de mentira no tiene la huella de la decisión de muestra de la estación 3: en la copia del kit
# se le pone la suya (y se dice), para que llevar.sh, preparar.sh y escalones.py lo acepten.
mkdir -p "$D/dojo/modelo" "$D/dojo/motores" "$D/dojo/falsa"
printf 'FALSO engine de mentira\n' > "$D/dojo/motores/resnet50-fp16.engine"
paso "armar" sh -c "
  bash '$B3/mac/llevar.sh' --local '$D/dojo' | tail -1
  python3 - '$D/dojo/motores/resnet50-fp16.engine' entrada/estacion3/decision.json <<'PY'
import hashlib, json, sys
sha = hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest()
d = json.load(open(sys.argv[2]))
print('decisión de la estación 3 (copia del kit): engine_sha256', d['engine_sha256'][:16], '→', sha[:16], '(el engine de mentira)')
d['engine_sha256'] = sha
json.dump(d, open(sys.argv[2], 'w'), indent=2, ensure_ascii=False)
PY
  bash mac/llevar.sh --local '$D/dojo'
  cp '$A4/modelo/labels.json' '$D/dojo/modelo/'
  cp '$B3SOL/jetson_falsa.py' '$B3SOL/colores.json' '$D/dojo/falsa/'
  python3 '$SOL/falsos.py' '$D/dojo/falsa'
  echo 0 > '$D/dojo/falsa/modo'"
sleep 2   # Docker Desktop tarda en ver los archivos recién escritos en una carpeta compartida
paso "viaja" sh -c "cd '$D/dojo' && find memoria falsa -type f | sort && du -sh memoria | cut -f1"

paso "py36 versiones" CONT 'python3 --version; uname -m; id -un'
paso "py36 compila" CONT 'for f in *.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done; for f in *.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "preparar" CONT 'bash preparar.sh; echo "rc $?"; ls capturas'

# registrar.py: normal, Ctrl+C, kill -9 y rotación
paso "registrar" CONT 'python3 registrar.py --etiqueta prueba --segundos 5 --intervalo 500; echo "rc $?"; head -14 capturas/registrar-prueba.csv | cut -c1-160; echo …; tail -2 capturas/registrar-prueba.csv | cut -c1-160; echo; head -2 capturas/registrar-prueba.tegrastats.txt | cut -c1-160'
paso "registrar ctrl-c" CONT 'set -m; python3 registrar.py --etiqueta int --intervalo 500 & P=$!; sleep 3.2; kill -INT $P; wait $P; echo "rc $?"; tail -2 capturas/registrar-int.csv | cut -c1-80; echo "tegrastats vivos: $(pgrep -fc "[f]alsa/bin/tegrastats" || true)"'
paso "registrar kill-9" CONT 'python3 registrar.py --etiqueta k9 --intervalo 500 & P=$!; sleep 3.2; kill -9 $P; wait $P 2>/dev/null; echo "kill -9 → rc $?"; sleep 1; pkill -f "[f]alsa/bin/tegrastats" || true
  echo "filas en el CSV: $(grep -c "^[0-9]" capturas/registrar-k9.csv) · líneas crudas: $(grep -c " RAM " capturas/registrar-k9.tegrastats.txt)"
  echo "la última fila (entera, sin «# fin»):"; tail -1 capturas/registrar-k9.csv | cut -c1-120
  python3 -c "import sys; l = open(sys.argv[1]).read().splitlines(); n = len(l[-1].split(\",\")); h = [x for x in l if x.startswith(\"t_s,\")][0]; print(\"columnas:\", n, \"de\", len(h.split(\",\")))" capturas/registrar-k9.csv'
paso "registrar rotar" CONT 'python3 registrar.py --etiqueta rota --segundos 5 --intervalo 500 --rotar-s 2; echo "rc $?"; for f in capturas/registrar-rota*.csv; do echo "$f: $(grep -c "^[0-9]" "$f") filas · $(grep "^# fin" "$f")"; done'

# escalones.py --falso (sin GPU ni cámara: la memoria es la del contenedor)
paso "escalones falso" CONT 'python3 escalones.py --falso --asentar 1 --lecturas 2 --pipeline-s 12 --medir-a 4 2>&1 | tail -4; grep -n "^medida\|^falso\|^drop\|^engine_sha\|^decision_engine\|^media_mb\|^detalle\|^camara fps\|^NvMap" capturas/escalones.txt | cut -c1-140; sed -n "/^### resumen/,\$p" capturas/escalones.txt'

# presion.py dentro de un límite de memoria: la guarda la detiene antes del OOM killer
paso "presion memoria" CONTM 512m 'cat /sys/fs/cgroup/memory/memory.limit_in_bytes 2>/dev/null || cat /sys/fs/cgroup/memory.max; python3 presion.py 1024 --config contenedor --reserva 100 --con-camara --antes-s 6 --sostener-s 3 2>&1 | tail -5; echo "rc $?"; f=capturas/presion-contenedor.txt; head -1 $f; grep -n "^### " $f | tr "\n" " "; echo; sed -n "/^### alto/,/^### despues/p" $f | sed "1d;\$d"; sed -n "/^### camara/,/^### fin/p" $f | sed "1d;\$d"; echo "oom_kill en el contenedor: $(grep -h oom_kill /sys/fs/cgroup/memory/memory.oom_control /sys/fs/cgroup/memory.events 2>/dev/null | tr "\n" " ")"'
paso "presion sin camara" CONTM 512m 'python3 presion.py 2048 --config sin-camara --reserva 100 --antes-s 1 --sostener-s 1 2>&1 | tail -3; sed -n "/^### alto/,/^### despues/p" capturas/presion-sin-camara.txt | sed "1d;\$d"'

# swap.sh: ver (solo lee) y lo que haría cada cambio
paso "swap ver" CONT 'bash swap.sh ver; echo "rc $?"; grep -n "^### " capturas/swap-ver.txt | tr "\n" " "'
paso "swap simular" CONT 'for c in zram-off archivo quitar-archivo zram-on; do echo "== swap.sh $c --simular"; bash swap.sh $c --simular; echo "rc $?"; done'
paso "swap fstab" sh -c "grep -n 'fstab' jetson/swap.sh | cut -c1-140"

# sostenido.sh: lo que haría, una corrida corta, Ctrl+C a la mitad y el aborto por temperatura
paso "sostenido simular" CONT 'bash sostenido.sh 1 no --clocks --simular; echo "rc $?"'
paso "sostenido corto" CONT ': > /root/dojo/falsa/llamadas; bash sostenido.sh 0 si --segundos 12 --reposo 2; echo "rc $?"
  echo "== llamadas a nvpmodel y jetson_clocks:"; cat /root/dojo/falsa/llamadas
  echo "== al final: modo $(cat /root/dojo/falsa/modo) · target_pwm $(cat /root/dojo/falsa/fan/target_pwm) · temp_control $(cat /root/dojo/falsa/fan/temp_control)"
  f=capturas/sostenido-m0-ven.txt; head -1 $f; grep -n "^### " $f | tr "\n" " "; echo; sed -n "/^### por-segundo/,/^### vigilancia/p" $f | sed "1d;\$d" | head -6; sed -n "/^### vigilancia/,\$p" $f | grep -v "^ *$"
  head -3 capturas/sostenido-m0-ven.csv | cut -c1-100'
paso "sostenido ctrl-c" CONT ': > /root/dojo/falsa/llamadas; set -m; bash sostenido.sh 1 no --clocks --segundos 60 --reposo 2 > /tmp/s.txt 2>&1 & P=$!; sleep 9; kill -INT $P; wait $P; echo "rc $?"; tail -4 /tmp/s.txt
  echo "== llamadas:"; cat /root/dojo/falsa/llamadas
  echo "== al final: modo $(cat /root/dojo/falsa/modo) · target_pwm $(cat /root/dojo/falsa/fan/target_pwm) · temp_control $(cat /root/dojo/falsa/fan/temp_control)"
  echo "cámara viva: $(pgrep -fc "[c]amara.py --lector" || true) · registrador vivo: $(pgrep -fc "[r]egistrar.py --salida" || true)"
  sed -n "/^### vigilancia/,/^### alarmas/p;/^### cambios/,\$p" capturas/sostenido-m1-sin-clocks.txt | grep -v "^ *$"'
paso "sostenido abortar" CONT 'T=/root/dojo/falsa/thermal/thermal_zone1/temp; (sleep 8; echo 96000 > $T) & bash sostenido.sh 0 no --segundos 40 --reposo 2; echo "rc $?"; echo 38000 > $T
  echo "== al final: modo $(cat /root/dojo/falsa/modo) · target_pwm $(cat /root/dojo/falsa/fan/target_pwm) · temp_control $(cat /root/dojo/falsa/fan/temp_control)"
  sed -n "/^### vigilancia/,/^### alarmas/p" capturas/sostenido-m0-sin.txt | grep -v "^ *$"; grep -c "^[0-9]" capturas/sostenido-m0-sin.csv | sed "s/$/ filas en el CSV/"'
paso "sostenido caliente" CONT 'T=/root/dojo/falsa/thermal/thermal_zone2/temp; echo 60000 > $T; bash sostenido.sh 1 si --segundos 5 --reposo 1 --sin-esperar 2>&1 | tail -2; echo "rc $?"; echo 38000 > $T; grep -n "^temp_al_empezar\|^esperar" capturas/sostenido-m1-ven.txt'

# traer.sh y la solución con lo que escribió el contenedor
paso "traer" bash mac/traer.sh --local "$D/dojo"
paso "solucion registro" sh -c "ls entrada/ | tr '\n' ' '; echo; python3 pipeline/registro.py"
paso "solucion presupuesto" sh -c "python3 pipeline/presupuesto.py | tail -6"
# verificar.py rechaza lo del contenedor (escalones --falso, una prueba de 5 s): esos dos ✗ son lo que se espera
paso "solucion verificar" python3 verificar.py scripts capturas registro
echo "listo: $LOG"
