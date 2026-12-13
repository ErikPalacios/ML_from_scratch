#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 1 min: verificar.py corre antes y después de cada una)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^#]*/$1=$2/" caso.env; }

paso "antes" python3 verificar.py

# 1 · motor-en-la-red: PUERTAS dice 8000:red
paso "motor-en-la-red romper" python3 romper.py --mostrar --falla motor-en-la-red
paso "motor-en-la-red sintoma" python3 verificar.py mundo
paso "motor-en-la-red confirma" sh -c 'grep -n "^PUERTAS" caso.env; python3 pipeline/plan.py | head -1; grep -n "MOTOR_PUBLICA" casa/casa.env'
caso PUERTAS "2222:red,4000:red,9400:red,8000:laptop,5432:cerrado"
paso "motor-en-la-red arreglo" sh -c 'grep -n "^PUERTAS" caso.env; python3 pipeline/plan.py | head -1; grep -n "MOTOR_PUBLICA" casa/casa.env'
paso "motor-en-la-red verificar" python3 romper.py --verificar

# 2 · regla-cualquier-red: la regla de Hyper-V en todos los perfiles
paso "regla-cualquier-red romper" python3 romper.py --mostrar --falla regla-cualquier-red
paso "regla-cualquier-red sintoma" python3 verificar.py scripts
paso "regla-cualquier-red confirma" sh -c 'grep -n "\-Profiles\? " windows/red.ps1 | cut -c1-140'
paso "regla-cualquier-red arreglo" sh -c "sed -i '' 's/-Action Allow -Profiles Any -RemoteAddresses/-Action Allow -Profiles Private -RemoteAddresses/' windows/red.ps1 && grep -n -- '-Profiles Private' windows/red.ps1 | cut -c1-140"
paso "regla-cualquier-red verificar" python3 romper.py --verificar

# 3 · tarea-al-arrancar: la tarea «al arrancar» (sesión 0)
paso "tarea-al-arrancar romper" python3 romper.py --mostrar --falla tarea-al-arrancar
paso "tarea-al-arrancar sintoma" python3 verificar.py scripts
paso "tarea-al-arrancar confirma" sh -c 'grep -n "New-ScheduledTaskTrigger\|-LogonType" windows/arranque.ps1 | cut -c1-140'
paso "tarea-al-arrancar arreglo" sh -c "sed -i '' 's/New-ScheduledTaskTrigger -AtStartup/New-ScheduledTaskTrigger -AtLogOn -User \$usuario/' windows/arranque.ps1 && grep -n 'New-ScheduledTaskTrigger' windows/arranque.ps1 | cut -c1-140"
paso "tarea-al-arrancar verificar" python3 romper.py --verificar

# 4 · maestra-viaja: traer.sh llaves copia también la maestra
paso "maestra-viaja romper" python3 romper.py --mostrar --falla maestra-viaja
paso "maestra-viaja sintoma" python3 verificar.py scripts
paso "maestra-viaja confirma" sh -c 'grep -n "for f in" mac/traer.sh | cut -c1-140; ls secretos/ 2>/dev/null || echo "(secretos/ todavía no existe en esta Mac: no se llegó a copiar)"'
paso "maestra-viaja arreglo" sh -c "sed -i '' 's/for f in aula.llave prometheus.llave metricas.token maestra; do/for f in aula.llave prometheus.llave metricas.token; do/' mac/traer.sh && grep -n 'for f in aula' mac/traer.sh | cut -c1-140; rm -f secretos/maestra"
paso "maestra-viaja verificar" python3 romper.py --verificar

# 5 · raya-despues: ARRANQUE_MAX_MIN=10 después de medir
paso "raya-despues romper" python3 romper.py --mostrar --falla raya-despues
paso "raya-despues sintoma" python3 verificar.py criterio
paso "raya-despues confirma" sh -c 'grep -n "^ARRANQUE_MAX_MIN" caso.env; grep -n "ARRANQUE_MAX_MIN=5" CRITERIO.md | cut -c1-120; grep -o "criterio_sha256=[0-9a-f]\{12\}" entrada/apagon/mac.txt; python3 -c "
import sys; sys.path.insert(0, \".\")
from mundo.comun import caso, huella_criterio
print(\"la huella de hoy:\", huella_criterio(caso())[:12])"'
caso ARRANQUE_MAX_MIN 5
paso "raya-despues arreglo" sh -c 'grep -n "^ARRANQUE_MAX_MIN" caso.env; python3 pipeline/arranque.py | tail -1; python3 pipeline/informe.py | tail -1'
paso "raya-despues verificar" python3 romper.py --verificar

# 6 · arranque-de-otro-dia: laptop.txt de un arranque del día anterior
paso "arranque-de-otro-dia romper" python3 romper.py --mostrar --falla arranque-de-otro-dia
paso "arranque-de-otro-dia sintoma" python3 verificar.py entrada
paso "arranque-de-otro-dia confirma" sh -c 'grep " cae " entrada/apagon/mac.txt; grep "windows-arranco" entrada/apagon/laptop.txt; ls entrada/anteriores/'
paso "arranque-de-otro-dia arreglo" sh -c 'mv entrada/anteriores/apagon-laptop-*.txt entrada/apagon/laptop.txt && rmdir entrada/anteriores && grep "windows-arranco" entrada/apagon/laptop.txt && python3 pipeline/arranque.py | tail -1 && python3 pipeline/informe.py | tail -1'
paso "arranque-de-otro-dia verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
