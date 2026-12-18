#!/usr/bin/env bash
# Corre el Guiado de la estación 3 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso (lo demás, el esqueleto con sus provisionales) y corre lo que la
# persona correría con eso. Termina con las mediciones (≈ 60 a 80 min en total) y con el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+ e internet para bajar el 4B una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza el GGUF de ahí (con su sha256) en vez de bajarlo (≈ 2.5 GB).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-contexto"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/contexto.py, registro.py y memoria.py como quedan al terminar el paso N (lo de la solución hasta
# ahí; lo demás, el esqueleto con sus provisionales): cada check y cada comando corren con lo que existe en ese paso
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1   # stdout y stderr en el orden en que se escriben, como en una terminal

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · la conversación larga sin nada: el escritorio se llena y el servidor dice que no
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 verificar" python3 verificar.py mundo
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 servidor" python3 verificar.py servidor
paso "p0 ana nada" python3 pipeline/conversar.py --tarea ana --modo nada
paso "p0 esqueleto" python3 verificar.py tokens

# paso 1 · contar como cuenta el servidor
etapa 1
pasoh "p1 contar" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, contexto, tools
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
from mundo.oraculo import conversaciones
cfg = bucle.Config.cargar()
ana = conversaciones()['ana']['turnos']
inicio = contexto.mensajes_iniciales(Sesion(Tienda(), 'cli-01'))
escritorios = [('una pregunta', inicio + [{'role': 'user', 'content': ana[0]}]),
               ('un correo pegado', inicio + [{'role': 'user', 'content': ana[2]}]),
               ('tres textos pegados', inicio + [{'role': 'user', 'content': t} for t in (ana[2], ana[3], ana[5])])]
for nombre, ms in escritorios:
    a_ojo = len(json.dumps(ms, ensure_ascii=False) + json.dumps(tools.TOOLS, ensure_ascii=False)) // 4
    tuyo = contexto.contar(ms, tools.TOOLS, cfg)
    r = bucle.llamar(ms, replace(cfg, max_tokens=1), tools.TOOLS)
    print(f'{nombre:<20} caracteres ÷ 4: {a_ojo:>6,} · contar(): {tuyo:>6,} · el servidor cobró: {r[\"usage\"][\"prompt_tokens\"]:>6,}')"
EOF
pasoh "p1 plantilla" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
cfg = bucle.Config.cargar()   # pedir() agrega la clave de servidor.env
ms = [{'role': 'system', 'content': 'Eres el asistente.'}, {'role': 'user', 'content': '¿Qué trae mi pedido A-1003?'}]
print(bucle.pedir(cfg, '/apply-template', {'messages': ms})['prompt'])"
EOF
paso "p1 verificar" python3 verificar.py tokens

# paso 2 · el presupuesto: cabe o no cabe, antes de llamar
etapa 2
pasoh "p2 k_max" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from contexto import k_max, VENTANA
print('la lección (T0 985, Δ 1,062, respuesta 500, ventana 8,192):', k_max(985, 1062, 500, 8192), 'llamadas')
print('el caso (T0 1,900, Δ 250; el tope es de 6,000 tokens de ENTRADA por llamada, la respuesta va aparte):', k_max(1900, 250, 0, 6000), 'llamadas')
print('el dojo: la ventana es', f'{VENTANA:,}', 'y la respuesta se reserva aparte; T0 y Δ se miden en el paso 8 (medir.py escalera)')"
EOF
pasoh "p2 frontera" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import time, bucle, contexto
# timeout_s=300: la primera lee 8,190 tokens sin caché, y eso tarda más que los 60 s de agente.env
cfg = replace(bucle.Config.cargar(), max_tokens=512, temperatura=0, timeout_s=300)
texto, pruebas = 'hola ' * 4000, {}
while len(pruebas) < 3:   # crece de a poco hasta tener una entrada de 8,190, una de 8,191 y una de 8,192 tokens
    n = contexto.contar([{'role': 'user', 'content': texto}], None, cfg)
    if n in (8190, 8191, 8192):
        pruebas[n] = texto
    if n > 8192:
        sys.exit(f'me pasé: {n}')
    texto += ' ok' if n < 8191 else '.'
for n, t in sorted(pruebas.items()):
    t0 = time.time()
    try:
        r = bucle.llamar([{'role': 'user', 'content': t}], cfg, None)
        print(f'entrada {n:,}: HTTP 200 en {time.time() - t0:.1f} s · {r[\"usage\"][\"completion_tokens\"]} token(s) de respuesta de 512 · finish_reason {r[\"choices\"][0][\"finish_reason\"]}')
    except bucle.ErrorModelo as e:
        print(f'entrada {n:,}: {e} ({time.time() - t0:.1f} s)')"
EOF
paso "p2 ana" python3 pipeline/conversar.py --tarea ana --modo recorte
paso "p2 verificar" python3 verificar.py presupuesto

# paso 3 · el recorte: los resultados viejos de las tools se vuelven un talón
etapa 3
paso "p3 guion" python3 pipeline/conversar.py --guion mundo/guiones/larga.json --modo recorte --quieto
pasoh "p3 talon" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from contexto import talon
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
import tools
completo = tools.ejecutar('get_order', '{\"order_id\": \"A-1041\"}', Sesion(Tienda(), 'cli-09'))['contenido']
corto = talon('get_order', {'order_id': 'A-1041'}, completo)
print(f'el resultado ({len(completo):,} caracteres):', completo)
print(f'su talón ({len(corto)} caracteres):', corto)"
EOF
paso "p3 ana" python3 pipeline/conversar.py --tarea ana --modo recorte
paso "p3 verificar" python3 verificar.py recorte

# paso 4 · los hechos y la compactación
etapa 4
paso "p4 guion" python3 pipeline/conversar.py --guion mundo/guiones/larga.json --modo completo --quieto
pasoh "p4 hechos" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, contexto
from mundo.comun import GUIONES
from mundo.guion import ServidorGuion, leer_guion
from mundo.tienda import Tienda
g = leer_guion(GUIONES / 'larga.json')
with ServidorGuion(g, puerto=0) as s:
    conv = bucle.nueva(Tienda(), g['cliente'], replace(bucle.Config.cargar(), url=s.url, clave=None), modo='completo')
    for t in g['turnos']:
        bucle.correr_turno(conv, t)
print(contexto.texto_hechos(conv.hechos))
print()
print('el escritorio después:', [m['role'] for m in conv.mensajes])"
EOF
paso "p4 ana" python3 pipeline/conversar.py --tarea ana --modo completo
paso "p4 resumen" python3 medir.py resumen
paso "p4 bloque" python3 medir.py bloque
paso "p4 verificar" python3 verificar.py compactacion

# paso 5 · un principio que no cambia (y el caché del prefijo)
etapa 5
pasoh "p5 principio" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from contexto import mensajes_iniciales
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
for cli in ('cli-09', 'cli-01'):
    ms = mensajes_iniciales(Sesion(Tienda(), cli))
    print(cli, '→', len(ms), 'mensajes system · el primero:', len(ms[0]['content']), 'caracteres, termina en «…' + ms[0]['content'][-40:] + '»')
    print('       el segundo:', ms[1]['content'])"
EOF
paso "p5 cache" python3 medir.py cache
paso "p5 verificar" python3 verificar.py prefijo

# paso 6 · el registro de pasos: reanudar sin repetir efectos
etapa 6
pasoh "p6 sqlite" <<'EOF'
python3 -c "
import sys, tempfile; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from pathlib import Path
from registro import Registro
r = Registro(Path(tempfile.mkdtemp()) / 'r.sqlite')
print('journal_mode:', r.db.execute('PRAGMA journal_mode').fetchone()[0], '· synchronous:', r.db.execute('PRAGMA synchronous').fetchone()[0], '(2 = FULL)')"
EOF
paso "p6 caida" python3 pipeline/conversar.py --guion mundo/guiones/caida.json --registro
pasoh "p6 pasos" <<'EOF'
python3 -c "
import sqlite3
db = sqlite3.connect('estado/registro.sqlite')
for f in db.execute('SELECT conversacion, turno, tool, llave, estado, empezo, termino FROM pasos'):
    print(f)"
EOF
paso "p6 reanudar" python3 medir.py reanudar
paso "p6 verificar" python3 verificar.py registro

# paso 7 · la memoria entre conversaciones
etapa 7
paso "p7 guion" python3 pipeline/conversar.py --guion mundo/guiones/memoria.json --memoria --quieto
paso "p7 nota" cat estado/memoria/cli-09.json
paso "p7 siguiente" python3 pipeline/conversar.py --temp 0 --cliente cli-09 --memoria "Hola de nuevo. ¿Qué pasó con el reembolso de mi licuadora? ¿Y ya me hicieron el de la funda?"
paso "p7 verificar" python3 verificar.py memoria

# paso 8 · la medición
paso "p8 escalera" python3 medir.py escalera
paso "p8 largas" python3 medir.py largas
paso "p8 tabla" python3 medir.py --tabla
paso "p8 verificar" python3 verificar.py real medicion

# precálculos (en el caso y en el dojo)
pasoh "pc escalera" <<'EOF'
python3 -c "
import json
p = json.load(open('resultados/4b-escalera.json'))['prediccion']
t0, d = 1900, 250
E = lambda n: n * t0 + d * n * (n - 1) // 2
print(f'en el caso: E_k = {t0:,} + (k − 1)·{d} → la llamada 6 lleva {t0 + 5 * d:,} y la 12 (el tope de llamadas), {t0 + 11 * d:,}')
s = 150   # salida por llamada en el caso (≈ 900 en 6 llamadas)
print(f'  6 llamadas: n·T0 + Δ·n(n−1)/2 = {6 * t0:,} + {d * 15:,} = {E(6):,} tokens de entrada · con ≈ {6 * s} de salida, ≈ {(E(6) + 6 * s) / 1000:.0f}k por conversación (el caso lo redondea a ≈ 15.9k) · × 150,000 al día = {E(6) * 150_000 / 1e9:.2f} mil millones de entrada')
print(f'  12 llamadas: {E(12):,} de entrada (el doble de llamadas, {E(12) / E(6):.1f} veces los tokens) · con ≈ {12 * s:,} de salida, ≈ {(E(12) + 12 * s) / 1000:.0f}k: el tope de 40,000 por conversación (entrada más salida) y el de 12 llamadas llegan casi juntos')
print(f'en el dojo (ana, sin nada, temperatura 0): T0 = {p[\"t0\"]:,}; con el Δ de las 2 primeras llamadas ({p[\"delta_primeras\"]:,}), k_máx = {p[\"k_max_con_delta_primeras\"]}; cupieron {p[\"llamadas_que_cupieron\"]}')
print(f'  con el Δ promedio de toda la conversación ({p[\"delta_promedio\"]:,}) sale {p[\"k_max_con_delta_promedio\"]}, pero ese Δ ya salió de la conversación medida: no es una predicción')
print(f'  la suma con la fórmula (Δ promedio): {p[\"total_formula\"]:,} · la medida: {p[\"total_medido\"]:,}')"
EOF
pasoh "pc cache" <<'EOF'
python3 -c "
import json
c = json.load(open('resultados/4b-cache.json'))
f, h = c['variantes']['fijo'], c['variantes']['con_hora']
print(f'en el dojo: el prefijo con las 8 tools pesa {c[\"prefijo_tokens\"]:,} tokens; leer la llamada cuesta {h[\"prefill_ms_mediana\"]:,} ms sin caché y {f[\"prefill_ms_mediana\"]:,} ms con caché (medianas)')
t0, d, pre, n = 1900, 250, 1500, 6
sin = n * t0 + d * n * (n - 1) // 2
con = (t0 - pre) + (n - 1) * d
print(f'en el caso, una conversación de {n} llamadas: sin caché se leen {sin:,} tokens; con el prefijo de {pre:,} y la conversación en caché, solo lo nuevo: {t0 - pre} + {n - 1} × {d} = {con:,}')
print(f'  × 150,000 conversaciones al día: {sin * 150_000 / 1e9:.2f} mil millones contra {con * 150_000 / 1e9:.2f} mil millones ({sin / con:.0f} veces menos)')"
EOF

# todo
paso "fin verificar" python3 verificar.py
paso "fin parar" python3 mundo/servidor.py parar

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py mundo tokens
