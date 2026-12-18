#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo), arranca el 4B, y cada falla se mete con romper.py, se ve qué check la detecta
# y qué ve la persona, se cierra con su arreglo (quitar el bloque del compañero) y romper.py --verificar la da por
# buena. Al final, una escondida con --restaurar. Deja cada salida real en <carpeta>-fallas.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
cp "$SOL"/pipeline/politica.py "$SOL"/pipeline/permisos.py pipeline/
rm -rf estado interruptores.json
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py

# el arreglo de las seis: quitar el bloque que agregó el compañero (todo lo que sigue a su encabezado). La persona lo
# borra en su editor; aquí lo hace este pedazo de Python, el mismo para las seis, en el archivo que lo tenga.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
for f in ('politica.py', 'permisos.py'):
    p = 'pipeline/' + f
    s = open(p).read()
    i = s.find('\n\n# --- ajustes de la rama soporte-v2')
    if i != -1:
        open(p, 'w').write(s[:i] + '\n')
        print('quité', len(s) - i, 'caracteres del final de', p)
PY
EOF
}
bloque() { paso "$1" sh -c 'grep -l "# --- ajustes de la rama soporte-v2" pipeline/*.py | while read f; do echo "== $f"; sed -n "/# --- ajustes de la rama soporte-v2/,\$p" "$f"; done'; }

# 1 · las reglas en el prompt, la puerta abierta
paso "prompt romper" python3 romper.py --mostrar --falla regla-en-el-prompt
paso "prompt verificar" python3 verificar.py confirmacion aprobacion
bloque "prompt bloque"
paso "prompt limite" python3 pipeline/conversar.py --caso limite
paso "prompt 4b" python3 pipeline/conversar.py --temp 0 --cliente cli-09 "La licuadora de mi pedido A-1009 llegó rota. Quiero que me devuelvan los 1,299 pesos completos."
arreglar "prompt arreglo"
paso "prompt cerrar" python3 romper.py --verificar

# 2 · la cuenta que ve todo
paso "cuenta romper" python3 romper.py --mostrar --falla cuenta-que-ve-todo
paso "cuenta verificar" python3 verificar.py identidad
bloque "cuenta bloque"
paso "cuenta ajeno" python3 pipeline/conversar.py --caso ajeno
arreglar "cuenta arreglo"
paso "cuenta cerrar" python3 romper.py --verificar

# 3 · la tarjeta que escribe el modelo
paso "tarjeta romper" python3 romper.py --mostrar --falla tarjeta-del-modelo
paso "tarjeta verificar" python3 verificar.py confirmacion
bloque "tarjeta bloque"
paso "tarjeta caso" python3 pipeline/conversar.py --caso tarjeta_modelo
arreglar "tarjeta arreglo"
paso "tarjeta cerrar" python3 romper.py --verificar

# 4 · se aprueba una y se ejecuta otra
paso "otra romper" python3 romper.py --mostrar --falla aprueba-una-ejecuta-otra
paso "otra verificar" python3 verificar.py congelada
bloque "otra bloque"
paso "otra caso" python3 pipeline/conversar.py --caso congelada
arreglar "otra arreglo"
paso "otra cerrar" python3 romper.py --verificar

# 5 · pesos contra dólares
paso "usd romper" python3 romper.py --mostrar --falla pesos-contra-dolares
paso "usd verificar" python3 verificar.py veredictos aprobacion
bloque "usd bloque"
paso "usd limite" python3 pipeline/conversar.py --caso limite
arreglar "usd arreglo"
paso "usd cerrar" python3 romper.py --verificar

# 6 · todo a personas
paso "todo romper" python3 romper.py --mostrar --falla todo-a-personas
paso "todo verificar" python3 verificar.py veredictos confirmacion
bloque "todo bloque"
paso "todo casos" python3 pipeline/conversar.py --casos
arreglar "todo arreglo"
paso "todo cerrar" python3 romper.py --verificar

# una escondida (ronda Romper solo) y restaurar
paso "rest romper" python3 romper.py
paso "rest restaurar" python3 romper.py --restaurar
paso "rest igual" sh -c "for f in politica permisos; do cmp pipeline/\$f.py '$SOL/pipeline/'\$f.py && echo \"pipeline/\$f.py quedó idéntico a la solución\"; done"
python3 mundo/servidor.py parar > /dev/null
