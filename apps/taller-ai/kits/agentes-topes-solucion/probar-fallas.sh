#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh: vuelve a poner la solución (probar.sh termina con el
# esqueleto de la ronda Construir solo), arranca el 4B, y cada falla se mete con romper.py, se ve qué check la detecta
# y qué ve la persona, se cierra con su arreglo (quitar el bloque del compañero, o volver el umbral a 12) y
# romper.py --verificar la da por buena. Al final, una escondida con --restaurar. Deja cada salida real en
# <carpeta>-fallas.log (≈ 15 min).
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1
python3 "$SOL/hacer_esqueleto.py" --hasta 9 . > /dev/null
python3 mundo/servidor.py arrancar 4b > /dev/null
paso "f0 sano" python3 verificar.py topes ciclo reloj salida costo trazas registro metricas alertas

# el arreglo de las cinco de código: quitar el bloque que agregó el compañero (de su encabezado a «fin de los
# ajustes»). La persona lo borra en su editor; aquí lo hace este pedazo de Python, el mismo para las cinco.
arreglar() { pasoh "$1" <<'EOF'
python3 - <<'PY'
for p in ('pipeline/topes.py', 'pipeline/costo.py', 'pipeline/trazas.py'):
    s = open(p).read()
    i, j = s.find('# --- ajustes de la rama agente-ligero'), s.find('# --- fin de los ajustes ---\n')
    if i != -1 and j != -1:
        j += len('# --- fin de los ajustes ---\n')
        open(p, 'w').write(s[:i].rstrip('\n') + '\n' + s[j:].lstrip('\n'))
        print('quité el bloque del compañero de', p, f'({j - i} caracteres)')
PY
EOF
}
bloque() { paso "$1" sh -c "sed -n '/# --- ajustes de la rama agente-ligero/,/# --- fin de los ajustes/p' pipeline/$2"; }

# 1 · el tope de tokens que se fue
paso "tokens romper" python3 romper.py --mostrar --falla tokens-sin-tope
paso "tokens verificar" python3 verificar.py topes
bloque "tokens bloque" topes.py
pasoh "tokens demo" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('pide_mas', bucle, topes={'tokens_entrada': 9000})
t = r['t']
print(f\"tope de tokens en 9,000: {len(t['llamadas'])} llamadas, cobrados {sum(ll['entrada'] for ll in t['llamadas']):,}, terminó por «{t['tope']}»\")"
EOF
arreglar "tokens arreglo"
paso "tokens cerrar" python3 romper.py --verificar

# 2 · el detector que solo mira la anterior
paso "ciclo romper" python3 romper.py --mostrar --falla ciclo-solo-la-anterior
paso "ciclo verificar" python3 verificar.py ciclo
bloque "ciclo bloque" topes.py
pasoh "ciclo demo" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
t = casos.correr('ciclo_alterno', bucle)['t']
print(' → '.join(x['name'] for x in t['tools']), f\"⇒ {t['fin']}/{t['tope']} tras {len(t['llamadas'])} llamadas y {sum(ll['entrada'] for ll in t['llamadas']):,} tokens\")"
EOF
arreglar "ciclo arreglo"
paso "ciclo cerrar" python3 romper.py --verificar

# 3 · el texto del cliente en el registro
paso "registro romper" python3 romper.py --mostrar --falla texto-en-el-registro
paso "registro verificar" python3 verificar.py registro
bloque "registro bloque" trazas.py
pasoh "registro demo" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
print(json.dumps(casos.correr('canario', bucle)['conv'].registro[0], ensure_ascii=False))"
EOF
arreglar "registro arreglo"
paso "registro cerrar" python3 romper.py --verificar

# 4 · el timeout que deja la tool corriendo
paso "plazo romper" python3 romper.py --mostrar --falla timeout-sin-cancelar
paso "plazo verificar" python3 verificar.py reloj
bloque "plazo bloque" topes.py
pasoh "plazo demo" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('tool_colgada', bucle, topes={'segundos_tool': 0.5}, esperar=2.0)
print('el modelo leyó:', [m['content'][:100] for m in r['conv'].mensajes if m['role'] == 'tool'][0])
print('el cliente leyó:', r['t']['entregado'][:80])
print('dos segundos después, en la tienda:', [a['op'] for a in r['tienda'].auditoria], '· etiquetas:', list(r['tienda'].etiquetas))"
EOF
arreglar "plazo arreglo"
paso "plazo cerrar" python3 romper.py --verificar

# 5 · las tools al azar
paso "orden romper" python3 romper.py --mostrar --falla tools-al-azar
paso "orden verificar" python3 verificar.py costo
bloque "orden bloque" costo.py
pasoh "orden demo" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
t = casos.correr('ciclo_alterno', bucle)['t']
print('entrada y caché de cada llamada (modelo de guion, que cuenta la caché como llama-server):')
for ll in t['llamadas']:
    print(f\"  entrada {ll['entrada']:>5,} · de caché {ll['cache']:>5,} · a leer de nuevo {ll['entrada'] - ll['cache']:>5,}\")"
EOF
arreglar "orden arreglo"
paso "orden cerrar" python3 romper.py --verificar

# 6 · la alerta en milisegundos
paso "alerta romper" python3 romper.py --mostrar --falla alerta-en-milisegundos
paso "alerta verificar" python3 verificar.py alertas
paso "alerta linea" grep -n -A1 "alert: AgentTurnLatencyHigh" pipeline/alertas.yml
paso "alerta reglas" promtool check rules pipeline/alertas.yml
paso "alerta pruebas" promtool test rules pipeline/pruebas.yml
paso "alerta arreglo" sed -i '' 's/> 12000   # en ms, como los da el log del servidor/> 12/' pipeline/alertas.yml
paso "alerta cerrar" python3 romper.py --verificar

# una escondida, y deshacerla
paso "escondida romper" python3 romper.py
paso "escondida restaurar" python3 romper.py --restaurar
paso "fin" python3 mundo/servidor.py parar
