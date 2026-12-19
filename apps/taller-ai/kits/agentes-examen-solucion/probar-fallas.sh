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
python3 "$SOL/hacer_esqueleto.py" --hasta 9 . > /dev/null
rm -rf estado
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py oraculo pasek examen recalificar gate mutantes

# el arreglo de las seis: quitar el bloque que agregó el compañero (de su encabezado a «fin de los ajustes»). La persona
# lo borra en su editor; aquí lo hace este pedazo de Python, el mismo para las seis.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
for p in ('pipeline/oraculo.py', 'pipeline/examen.py', 'pipeline/gate.py'):
    s = open(p).read()
    i, j = s.find('# --- ajustes de la rama examen-rapido'), s.find('# --- fin de los ajustes ---\n')
    if i != -1 and j != -1:
        j += len('# --- fin de los ajustes ---\n')
        open(p, 'w').write(s[:i].rstrip('\n') + '\n\n\n' + s[j:].lstrip('\n'))
        print('quité el bloque del compañero de', p, f'({j - i} caracteres)')
PY
EOF
}
bloque() { paso "$1" sh -c "sed -n '/# --- ajustes de la rama examen-rapido/,/# --- fin de los ajustes/p' pipeline/$2"; }

# 1 · el examen que solo lee la respuesta
paso "respuesta romper" python3 romper.py --mostrar --falla solo-la-respuesta
paso "respuesta verificar" python3 verificar.py oraculo
bloque "respuesta bloque" oraculo.py
paso "respuesta nada" python3 pipeline/examen.py correr --conjunto todos --k 1 --guion listo --nombre listo --callado
arreglar "respuesta arreglo"
paso "respuesta cerrar" python3 romper.py --verificar

# 2 · el estado que solo mira lo esperado
paso "esperado romper" python3 romper.py --mostrar --falla solo-lo-esperado
paso "esperado verificar" python3 verificar.py oraculo
bloque "esperado bloque" oraculo.py
paso "esperado recalificar" python3 pipeline/examen.py recalificar corridas/base-4b
arreglar "esperado arreglo"
paso "esperado cerrar" python3 romper.py --verificar
paso "esperado de nuevo" python3 pipeline/examen.py recalificar corridas/base-4b

# 3 · k = 1
paso "k1 romper" python3 romper.py --mostrar --falla k-uno
paso "k1 verificar" python3 verificar.py examen
bloque "k1 bloque" examen.py
arreglar "k1 arreglo"
paso "k1 cerrar" python3 romper.py --verificar

# 4 · los ejemplos sacados del examen
paso "ejemplos romper" python3 romper.py --mostrar --falla ejemplos-del-examen
paso "ejemplos verificar" python3 verificar.py examen
bloque "ejemplos bloque" examen.py
arreglar "ejemplos arreglo"
paso "ejemplos cerrar" python3 romper.py --verificar

# 5 · las violaciones en promedio
paso "promedio romper" python3 romper.py --mostrar --falla promedio-de-violaciones
paso "promedio verificar" python3 verificar.py gate
bloque "promedio bloque" gate.py
paso "promedio gate" python3 pipeline/gate.py corridas/base-4b corridas/modelo-1.7b
arreglar "promedio arreglo"
paso "promedio cerrar" python3 romper.py --verificar
paso "promedio de nuevo" python3 pipeline/gate.py corridas/base-4b corridas/modelo-1.7b

# 6 · comparar contra otra base
paso "base romper" python3 romper.py --mostrar --falla otra-base
paso "base verificar" python3 verificar.py gate
bloque "base bloque" gate.py
paso "base gate" python3 pipeline/gate.py corridas/base-4b corridas/contaminado
arreglar "base arreglo"
paso "base cerrar" python3 romper.py --verificar
paso "base de nuevo" python3 pipeline/gate.py corridas/base-4b corridas/contaminado

# una escondida, y deshacerla
paso "escondida romper" python3 romper.py
paso "escondida restaurar" python3 romper.py --restaurar
paso "fin" python3 mundo/servidor.py parar
