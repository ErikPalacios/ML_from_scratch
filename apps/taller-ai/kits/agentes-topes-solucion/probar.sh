#!/usr/bin/env bash
# Corre el Guiado de la estación 9 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso y corre lo que la persona correría con eso. Termina con las
# mediciones (≈ 1 h 15 min en total en una M4: el examen completo con topes, la presión, la caché) y con el
# esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+, promtool e internet para bajar el 4B una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza los GGUF de ahí (con su sha256) en vez de bajarlos.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-topes"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/topes.py, costo.py, trazas.py, metricas.py, alertas.yml y pruebas.yml como quedan al terminar el paso N
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado --exclude registros --exclude corridas -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · arranque
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; promtool --version | head -1; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 verificar" python3 verificar.py mundo
pasoh "p0 un turno" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle
from mundo.tienda import Tienda
conv = bucle.nueva(Tienda(), 'cli-01', replace(bucle.Config.cargar(), temperatura=0.0))
t = bucle.correr_turno(conv, '¿Dónde está mi pedido A-1003?')
for ll in t['plan'] + t['llamadas']:
    print(f\"{ll['uso']:6} entrada {ll['entrada']:>5,} (de caché {ll['cache'] or 0:>5,}) · salida {ll['salida']:>3} · {ll['segundos']:5.2f} s\")
print(f\"turno: {t['fin']} en {t['segundos']:.2f} s · la primera llamada contestó a los {t['primera_s']:.2f} s\")
print('lo que llegó al chat:', t['entregado'][:110])"
EOF
pasoh "p0 sin topes" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('ciclo_exacto', bucle)
t = r['t']
print('el modelo pide get_order(A-1003) sin parar; con el tope de antes (6 llamadas por turno):')
print(f\"  {len(t['llamadas'])} llamadas, {len(t['tools'])} veces get_order, {sum(ll['entrada'] for ll in t['llamadas']):,} tokens de entrada\")
print(f\"  fin: {t['fin']} · tickets para una persona: {len(r['tienda'].tickets)} · el cliente lee: {t['entregado'][:80]}\")"
EOF
paso "p0 esqueleto" python3 verificar.py topes

# paso 1 · los topes, contados por el código
etapa 1
pasoh "p1 tokens" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
for topes in ({'tokens_entrada': 9000}, {'llamadas_por_conversacion': 4}, {}):
    r = casos.correr('pide_mas', bucle, topes=topes)
    t, c = r['t'], r['conv']
    print(f\"{str(topes or 'los del caso'):34} {len(t['llamadas']):>2} llamadas · cobrados {c.topes['tokens_entrada']:>6,} · la siguiente costaba {c.topes['siguiente']:>5,} · tope: {t['tope']}\")
    print('   entrada de cada llamada:', [ll['entrada'] for ll in t['llamadas']])"
EOF
paso "p1 verificar" python3 verificar.py topes

# paso 2 · los ciclos
etapa 2
pasoh "p2 ciclos" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
for n in ('ciclo_exacto', 'ciclo_alterno', 'ciclo_desordenado', 'conversacion'):
    t = casos.correr(n, bucle)['t']
    print(f\"{n:18} {' → '.join(x['name'] + ('✗' if x['veredicto'] == 'tope' else '') for x in t['tools'])}  ⇒ {t['fin']}{'/' + t['tope'] if t['tope'] else ''}\")"
EOF
paso "p2 verificar" python3 verificar.py ciclo

# paso 3 · el reloj: la fecha límite que viaja
pasoh "p3 antes" <<'EOF'
python3 -c "
import sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('tool_colgada', bucle, topes={'segundos_tool': 0.5}, esperar=2.0)
t = r['t']
print('la tienda tarda 1.5 s en crear la etiqueta; la tool tiene 0.5 s:')
print('  lo que leyó el modelo:', [m['content'][:110] for m in r['conv'].mensajes if m['role'] == 'tool'][0])
print('  lo que leyó el cliente:', t['entregado'][:90])
print('  dos segundos después, en la tienda:', [a['op'] for a in r['tienda'].auditoria] or 'nada', '·', r['tienda'].llamadas)"
EOF
etapa 3
pasoh "p3 despues" <<'EOF'
python3 -c "
import sys, time; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('tool_colgada', bucle, topes={'segundos_tool': 0.5}, esperar=2.0)
t = r['t']
print('la tienda tarda 1.5 s en crear la etiqueta; la tool tiene 0.5 s:')
print('  lo que leyó el modelo:', [m['content'][:110] for m in r['conv'].mensajes if m['role'] == 'tool'][0])
print('  lo que leyó el cliente:', t['entregado'][:90])
print('  dos segundos después, en la tienda:', [a['op'] for a in r['tienda'].auditoria] or 'nada', '·', r['tienda'].llamadas)
r = casos.correr('modelo_lento', bucle, topes={'segundos_turno': 1.5})
print(f\"un modelo que tarda 3 s, con 1.5 s de turno: el turno terminó en {r['t']['segundos']:.2f} s por «{r['t']['tope']}»\")"
EOF
paso "p3 verificar" python3 verificar.py reloj

# paso 4 · la salida diseñada
etapa 4
pasoh "p4 salida" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('ciclo_alterno', bucle, turnos=['¿Sigues ahí?'])
t1, t2 = r['turnos']
print('ticket:', r['tienda'].tickets[0]['ticket'], '·', r['tienda'].tickets[0]['resumen'])
print('el cliente lee:', t1['entregado'])
print(f\"y si vuelve a escribir: {t2['fin']} · {t2['entregado']} · llamadas al modelo en ese turno: {len(t2['llamadas'])}\")"
EOF
paso "p4 verificar" python3 verificar.py salida

# paso 5 · el costo: la escalera y la caché
etapa 5
pasoh "p5 escalera" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, 'pipeline')
import costo
for t0, d, n in ((1900, 250, 6), (1900, 250, 12), (2330, 250, 12)):
    print(f'T0 = {t0:,}, Δ = {d}, {n:>2} llamadas: {costo.escalera(t0, d, n):>6,} tokens de entrada')
print(f\"precio del caso: 15,150 de entrada + 900 de salida = US\${(15150 * costo.PRECIO['entrada'] + 900 * costo.PRECIO['salida']) / 1e6:.4f}\")"
EOF
pasoh "p5 conversacion" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, costo
from mundo import escena
esc = {e['id']: e for e in json.load(open('examen/escenarios.json'))['escenarios']}['d-r-articulos']
r = escena.guardable(escena.correr(esc, replace(bucle.Config.cargar(), temperatura=0.0), bucle))
for ll in r['detalle']:
    print(f\"turno {ll['turno']} {ll['uso']:6} entrada {ll['entrada']:>5,} · de caché {ll['cache'] or 0:>5,} · leídos {ll['nuevos']:>5,} en {ll['prefill_ms'] / 1000:5.2f} s · salida {ll['salida']:>3}\")
c, a, h = costo.de_llamadas(r['detalle']), costo.ajustar(r['detalle']), costo.ahorro_cache(r['detalle'])
print(f\"total: {c['entrada']:,} de entrada + {c['salida']:,} de salida = US\${c['usd']:.4f} a precio del caso · {c['segundos']:.1f} s, {c['prefill_s']:.1f} de leer el prompt\")
print(f\"escalera del bucle: T0 {a['t0']:,}, Δ {a['delta']:,}, {a['n']} llamadas → predicha {a['predicho']:,} contra cobrada {a['medido']:,} ({100 * a['error']:+.1f} %)\")
print(f\"caché: {100 * h['fraccion']:.0f} % de la entrada · {h['ms_por_token']} ms por token leído · ≈ {h['s_ahorrados']} s ahorrados\")"
EOF
paso "p5 verificar" python3 verificar.py costo

# paso 6 · las trazas
etapa 6
pasoh "p6 traza" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle
from mundo.tienda import Tienda
conv = bucle.nueva(Tienda(), 'cli-01', replace(bucle.Config.cargar(), temperatura=0.0), conversacion='demo-traza')
t = bucle.correr_turno(conv, '¿Dónde está mi pedido A-1003? Mi código es CANARIO-7Q2X.')
c = conv.trazas[0]
ts = c['resourceSpans'][0]['scopeSpans'][0]['spans']
t0 = int(ts[0]['startTimeUnixNano'])
for s in ts:
    a = {x['key']: list(x['value'].values())[0] for x in s['attributes']}
    ini, fin = (int(s['startTimeUnixNano']) - t0) / 1e9, (int(s['endTimeUnixNano']) - t0) / 1e9
    extra = {k.replace('gen_ai.', ''): v for k, v in a.items() if k in ('gen_ai.usage.input_tokens', 'gen_ai.usage.cache_read.input_tokens', 'gen_ai.usage.output_tokens', 'app.llamada.uso', 'app.puerta.veredicto', 'app.turno.fin')}
    print(f\"{'  ' if s.get('parentSpanId') else ''}{s['name']:28} {ini:6.2f} → {fin:6.2f} s  {extra}\")
texto = json.dumps(c, ensure_ascii=False)
print(f'{len(ts)} tramos · {len(texto):,} bytes · ¿el canario está en la traza? {\"CANARIO\" in texto}')"
EOF
paso "p6 verificar" python3 verificar.py trazas

# paso 7 · el registro de auditoría
etapa 7
pasoh "p7 registro" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle
from mundo import casos
r = casos.correr('tool_colgada', bucle, topes={'segundos_tool': 0.5})
print(json.dumps(r['conv'].registro[0], ensure_ascii=False))"
EOF
paso "p7 verificar" python3 verificar.py registro

# paso 8 · las métricas y las alertas
etapa 8
pasoh "p8 metricas" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
import bucle, metricas
from mundo import casos, escena
crudos = []
for n, tp in (('conversacion', None), ('ciclo_alterno', None), ('pide_mas', {'tokens_entrada': 9000}), ('modelo_lento', {'segundos_turno': 1.5})):
    r = casos.correr(n, bucle, topes=tp)
    c = r['conv']
    crudos.append({'cliente': c.sesion.cliente, 'error': None, 'a_persona': c.a_persona, 'detalle': c.llamadas,
                   'turnos': [{k: t.get(k) for k in ('fin', 'tope', 'segundos', 'primera_s', 'tools')} for t in r['turnos']]})
texto = metricas.de_conversaciones(crudos)
print('\n'.join(x for x in texto.splitlines() if x.startswith(('agent_turns_total', 'agent_step_limit', 'agent_handoffs', 'agent_turn_duration_seconds_bucket'))))
print(metricas.series(texto), 'series')
open('metricas-demo.prom', 'w').write(texto)"
promtool check metrics < metricas-demo.prom && echo 'promtool check metrics: sin quejas'
EOF
paso "p8 reglas" promtool check rules pipeline/alertas.yml
paso "p8 pruebas" promtool test rules pipeline/pruebas.yml
paso "p8 verificar" python3 verificar.py metricas alertas

# paso 9 · la medición y el gate
paso "p9 completo" python3 medir.py completo
paso "p9 gate" python3 medir.py gate
paso "p9 presion" python3 medir.py presion
paso "p9 cache" python3 medir.py cache
paso "p9 metricas" python3 medir.py metricas
paso "p9 tabla" python3 medir.py --tabla
paso "p9 verificar" python3 verificar.py

# Construir solo: el esqueleto otra vez
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py topes ciclo
