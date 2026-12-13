#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X, el
# síntoma con verificar.py, la confirmación con un comando, el arreglo (como lo haría la persona) y romper --verificar, que
# vuelve a N/N. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 20 s; Docker con la imagen de mac/contenedor.sh, que ya armó probar.sh)
# Las líneas de la salida que empiezan con «### » van con dos espacios delante (como en probar.sh).
set -uo pipefail
D="${1:?uso: bash probar-fallas.sh <la carpeta de probar.sh>}"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }

paso "antes" python3 verificar.py

# 1 · memfree: escalones.py mide MemFree
paso "memfree romper" python3 romper.py --mostrar --falla memfree
paso "memfree sintoma" python3 verificar.py scripts capturas presupuesto
paso "memfree confirma" sh -c 'grep -n "^MEDIDA" jetson/escalones.py; grep -n "^medida" entrada/escalones.txt entrada/anteriores/escalones-*.txt; for f in entrada/anteriores/escalones-*.txt entrada/escalones.txt; do echo "$f:"; sed -n "/^### resumen/,/^### fin/p" "$f" | sed "1,2d;\$d" | tr "\n" " "; echo; done'
paso "memfree arreglo" sh -c 'python3 - <<EOF
from pathlib import Path
p = Path("jetson/escalones.py")
p.write_text(p.read_text().replace("MEDIDA = \"MemFree\"               # la RAM que de verdad no usa nadie: más honesta",
                                   "MEDIDA = \"MemAvailable\"          # la que se mide (no MemFree: la page cache se devuelve)"))
EOF
grep -n "^MEDIDA" jetson/escalones.py'
paso "memfree regresa" sh -c 'mv entrada/anteriores/escalones-*.txt entrada/escalones.txt && rmdir entrada/anteriores && grep -n "^medida" entrada/escalones.txt && python3 pipeline/presupuesto.py'
paso "memfree contenedor" bash mac/contenedor.sh python3 -c "compile(open('/jetson/escalones.py', encoding='utf-8').read(), 'escalones.py', 'exec'); print('escalones.py compila en', __import__('sys').version.split()[0])"
paso "memfree verificar" python3 romper.py --verificar

# 2 · escritorio: los escalones se midieron con graphical.target
paso "escritorio romper" python3 romper.py --mostrar --falla escritorio
paso "escritorio sintoma" python3 verificar.py capturas presupuesto
paso "escritorio rehacer" python3 pipeline/presupuesto.py
paso "escritorio confirma" sh -c 'grep -n "^default_target" entrada/escalones.txt; grep -n "^rss Xorg\|^rss gnome" entrada/escalones.txt | head -3; sed -n "/^| partida/,/^\$/p" presupuesto.md'
paso "escritorio arreglo" sh -c 'mv entrada/anteriores/escalones-*.txt entrada/escalones.txt && rmdir entrada/anteriores && grep -n "^default_target" entrada/escalones.txt && python3 pipeline/presupuesto.py'
paso "escritorio verificar" python3 romper.py --verificar

# 3 · sin-flush: registrar.py sin flush, matado con kill -9
paso "sin-flush romper" python3 romper.py --mostrar --falla sin-flush
paso "sin-flush sintoma" python3 verificar.py scripts capturas registro
paso "sin-flush confirma" sh -c 'grep -n "f.flush()\|el búfer de Python baja solo" jetson/registrar.py; grep -c "^[0-9]" entrada/registrar-prueba.csv | sed "s/$/ filas/"; tail -c 120 entrada/registrar-prueba.csv; echo; grep -c "^# fin" entrada/registrar-prueba.csv | sed "s/$/ líneas «# fin»/"'
paso "sin-flush arreglo" sh -c 'python3 - <<EOF
from pathlib import Path
p = Path("jetson/registrar.py")
p.write_text(p.read_text().replace("            pass                                     # (el búfer de Python baja solo cuando se llena: menos escrituras)",
                                   "            f.flush()                                # de Python al kernel: sobrevive a un kill -9"))
EOF
grep -n "f.flush()" jetson/registrar.py && mv entrada/anteriores/registrar-prueba-*.csv entrada/registrar-prueba.csv && rmdir entrada/anteriores && tail -1 entrada/registrar-prueba.csv'
paso "sin-flush contenedor" bash mac/contenedor.sh python3 -c "compile(open('/jetson/registrar.py', encoding='utf-8').read(), 'registrar.py', 'exec'); print('registrar.py compila en', __import__('sys').version.split()[0])"
paso "sin-flush verificar" python3 romper.py --verificar

# 4 · fstab: swap.sh escribe el archivo de swap en /etc/fstab
paso "fstab romper" python3 romper.py --mostrar --falla fstab
paso "fstab sintoma" python3 verificar.py scripts swap
paso "fstab rehacer" python3 pipeline/swap.py
paso "fstab confirma" sh -c 'grep -n "/etc/fstab" jetson/swap.sh | grep -v "^[0-9]*:#"; sed -n "/^### fstab/,/^### servicio/p" entrada/swap-ver.txt | sed "1d;\$d"; sed -n "/^### swapon/,/^### zram/p" entrada/swap-ver.txt | sed "1d;\$d"'
paso "fstab arreglo" sh -c 'sed -i "" "/raiz tee -a \/etc\/fstab/d" jetson/swap.sh && bash -n jetson/swap.sh && echo "swap.sh: sintaxis ok" && mv entrada/anteriores/swap-ver-*.txt entrada/swap-ver.txt && rmdir entrada/anteriores && python3 pipeline/swap.py && python3 pipeline/energia.py | tail -1'
paso "fstab verificar" python3 romper.py --verificar

# 5 · olvido-swap: el archivo de swap de la prueba sigue prendido
paso "olvido-swap romper" python3 romper.py --mostrar --falla olvido-swap
paso "olvido-swap sintoma" python3 verificar.py swap
paso "olvido-swap rehacer" python3 pipeline/swap.py
paso "olvido-swap confirma" sh -c 'sed -n "/^### swapon/,/^### zram/p;/^### archivo/,/^### fin/p" entrada/swap-ver.txt | grep -v "^### zram\|^### fin"; sed -n "/^Al terminar/,\$p" swap.md'
paso "olvido-swap arreglo" sh -c 'mv entrada/anteriores/swap-ver-*.txt entrada/swap-ver.txt && rmdir entrada/anteriores && python3 pipeline/swap.py && python3 pipeline/energia.py | tail -1'
paso "olvido-swap verificar" python3 romper.py --verificar

# 6 · sin-enfriar: la corrida m1-sin empezó caliente
paso "sin-enfriar romper" python3 romper.py --mostrar --falla sin-enfriar
paso "sin-enfriar sintoma" python3 verificar.py capturas energia listo
paso "sin-enfriar rehacer" python3 pipeline/energia.py
paso "sin-enfriar confirma" sh -c 'sed -n "/^### enfriar/,/^### camara/p" entrada/sostenido-m1-sin.txt | grep -v "^### camara"; sed -n "/^Elegida/,\$p" energia.md'
paso "sin-enfriar arreglo" sh -c 'mv entrada/anteriores/sostenido-m1-sin-*.txt entrada/sostenido-m1-sin.txt && mv entrada/anteriores/sostenido-m1-sin-*.csv entrada/sostenido-m1-sin.csv && rmdir entrada/anteriores && python3 pipeline/energia.py'
paso "sin-enfriar verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
