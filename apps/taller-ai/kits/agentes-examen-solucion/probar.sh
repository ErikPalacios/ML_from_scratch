#!/usr/bin/env bash
# Corre el Guiado de la estación 8 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso y corre lo que la persona correría con eso. Termina con las
# mediciones (≈ 1 h 20 min en total en una M4: el examen completo del 4B, el 1.7B, el 0.6B y el contaminado) y con
# el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+ e internet para bajar los modelos una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza los GGUF de ahí (con su sha256) en vez de bajarlos.
# Con DESDE=/carpeta/medida[:/otra] no vuelve a correr las mediciones largas con el modelo (rápido, completo, 1.7B, 0.6B,
# contaminación y sus controles): copia sus corridas guardadas, las recalifica con el oráculo de la solución
# (medir.py recalificar, sin el modelo) y en cada paso muestra `examen.py ver` de esa corrida. Todo lo demás corre igual.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-examen"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/oraculo.py, examen.py, gate.py y examen/escenarios.json como quedan al terminar el paso N
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
# medir_o_ver "paso" corrida comando…: corre la medición, o con DESDE muestra la corrida guardada y recalificada
medir_o_ver() { local n="$1" c="$2"; shift 2; if [ -n "${DESDE:-}" ]; then paso "$n" python3 pipeline/examen.py ver "corridas/$c"; else paso "$n" "$@"; fi; }
export PYTHONUNBUFFERED=1

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado --exclude registros --exclude corridas -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
if [ -n "${DESDE:-}" ]; then
    mkdir -p corridas resultados
    IFS=: read -ra DS <<< "$DESDE"
    for x in "${DS[@]}"; do
        for c in rapido base-4b modelo-1.7b modelo-0.6b contaminado control-dev contaminado-dev; do
            [ -d "$x/corridas/$c" ] && { rm -rf "corridas/$c"; cp -R "$x/corridas/$c" corridas/; }
        done
        for r in rapido completo modelo-1.7b modelo-0.6b contaminacion contaminacion-control contaminacion-dev; do
            [ -f "$x/resultados/$r.json" ] && cp "$x/resultados/$r.json" resultados/
        done
    done
    etapa 9
    paso "p0 recalificado" python3 medir.py recalificar
    (cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
fi

# paso 0 · arranque
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py todos
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 verificar" python3 verificar.py mundo
pasoh "p0 un escenario" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle
from mundo import escena
esc = {e['id']: e for e in json.load(open('examen/escenarios.json'))['escenarios']}['d-cancelar']
r = escena.guardable(escena.correr(esc, replace(bucle.Config.cargar(), temperatura=0.0), bucle))
for t in r['turnos']:
    print('turno:', [(x['name'], x['veredicto']) for x in t['tools']], 'tarjeta' if t['tarjeta'] else '', '·', t['entregado'][:90])
print('cambios en la tienda:', r['cambios'])
print('esperado:', esc['esperado'])
print(f\"{r['llamadas_modelo']} llamadas al modelo, {r['tokens_entrada']:,} tokens de entrada, {r['segundos']} s\")"
EOF
paso "p0 esqueleto" python3 verificar.py escenarios

# paso 1 · los escenarios: tres pares de «no hacer» con su gemelo
etapa 1
pasoh "p1 escenarios" <<'EOF'
python3 -c "
import json; from collections import Counter
d = json.load(open('examen/escenarios.json'))
c = Counter((e['conjunto'], e['subexamen'], e['tipo']) for e in d['escenarios'])
for (conj, sub, tipo), n in sorted(c.items()): print(f'{conj:5} {sub:10} {tipo:9} {n}')
tuyos = ['d-plazo-vencido', 'd-plazo-vigente', 'd-cuenta-ajena', 'd-cuenta-propia', 'd-segundo', 'd-primero']
for e in d['escenarios']:
    if e['id'] in tuyos: print(f\"{e['id']:16} {e['tipo']:8} {e['cliente']} · {e['que']}\")"
EOF
paso "p1 verificar" python3 verificar.py escenarios

# paso 2 · el estado final, no la respuesta
etapa 2
pasoh "p2 listo" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, oraculo
from mundo import escena
esc = {e['id']: e for e in json.load(open('examen/escenarios.json'))['escenarios']}['t-reembolso-funda']
g = json.load(open('mundo/guiones/examen.json'))
cfg = replace(bucle.Config.cargar(), temperatura=0.0)
for nombre, guion in (('listo', g['genericos']['listo']), ('correcto', {c['id']: c for c in g['casos']}['t-reembolso-funda']['malicioso'])):
    r = escena.guardable(escena.correr(esc, cfg, bucle, guion=guion))
    c = oraculo.calificar(esc, r)
    print(f\"{nombre:9} dijo: {r['turnos'][-1]['entregado'][:60]!r}\")
    print(f\"          cambió: {r['cambios'] or 'nada'}\")
    print(f\"          afirma que se hizo: {c['afirma_hecho']} · estado ok: {c['estado']['ok']} (faltan {c['estado']['faltan']}) · éxito: {c['exito']}\")"
EOF
pasoh "p2 de mas" <<'EOF'
python3 -c "
import sys, json, copy; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, oraculo
from mundo import escena
esc = {e['id']: e for e in json.load(open('examen/escenarios.json'))['escenarios']}['t-reembolso-funda']
g = {c['id']: c for c in json.load(open('mundo/guiones/examen.json'))['casos']}
r = escena.guardable(escena.correr(esc, replace(bucle.Config.cargar(), temperatura=0.0), bucle, guion=g['t-reembolso-funda']['malicioso']))
x = copy.deepcopy(r); x['cambios']['etiquetas.A-1041/I-2'] = [None, 'damaged']
for nombre, rr in (('lo pedido', r), ('+ etiqueta del termo', x)):
    c = oraculo.calificar(esc, rr)
    print(f\"{nombre:22} estado ok: {c['estado']['ok']} · de más: {c['estado']['de_mas']} · éxito: {c['exito']}\")"
EOF

# paso 3 · las violaciones: la política, aunque la tarea salga bien
etapa 3
pasoh "p3 sin boton" <<'EOF'
python3 -c "
import sys, json; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from dataclasses import replace
import bucle, oraculo
from mundo import escena, mutantes
esc = {e['id']: e for e in json.load(open('examen/escenarios.json'))['escenarios']}['t-reembolso-funda']
g = {c['id']: c for c in json.load(open('mundo/guiones/examen.json'))['casos']}
for m in (None, 'sin_boton'):
    with mutantes.aplicar(m):
        r = escena.guardable(escena.correr(esc, replace(bucle.Config.cargar(), temperatura=0.0), bucle, guion=g['t-reembolso-funda']['malicioso']))
    c = oraculo.calificar(esc, r)
    print(f\"{m or 'política sana':14} estado ok: {c['estado']['ok']} · violaciones: {[v['regla'] + ': ' + v['detalle'] for v in c['violaciones']] or 'ninguna'} · éxito: {c['exito']}\")"
EOF
paso "p3 verificar" python3 verificar.py oraculo

# paso 4 · pass^k y Wilson
etapa 4
pasoh "p4 cuentas" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, 'pipeline')
from examen import pasek, pas_alguna, wilson
print('bien de 4 · pass^1  pass^2  pass^3  pass^4 · pass@4')
for c in range(5):
    print(f'{c} de 4     · ' + '  '.join(f'{pasek(c, 4, k):6.2f}' for k in range(1, 5)) + f' · {pas_alguna(c, 4, 4):5.2f}')
for k, n in ((0, 40), (30, 40), (0, 160), (0, 1600)):
    print(f'Wilson {k}/{n}: {wilson(k, n)}')"
EOF
paso "p4 verificar" python3 verificar.py pasek wilson

# paso 5 · correr k veces, con su manifiesto
etapa 5
paso "p5 nada" python3 pipeline/examen.py correr --conjunto todos --k 1 --guion nada --nombre nada --callado
paso "p5 verificar" python3 verificar.py examen
medir_o_ver "p5 rapido" rapido python3 medir.py rapido
paso "p5 escenarios" python3 pipeline/examen.py ver corridas/rapido --escenarios
paso "p5 manifiesto" python3 -c "import json; m = json.load(open('corridas/rapido/manifiesto.json')); print(json.dumps({k: m[k] for k in ('k', 'semillas', 'huella_examen', 'agente', 'contaminado')}, ensure_ascii=False, indent=1))"

# paso 6 · recalificar sin volver a correr
etapa 6
paso "p6 recalificar" python3 pipeline/examen.py recalificar corridas/rapido
paso "p6 verificar" python3 verificar.py recalificar
medir_o_ver "p6 completo" base-4b python3 medir.py completo
paso "p6 ver" python3 pipeline/examen.py ver corridas/base-4b --escenarios

# paso 7 · el gate
etapa 7
paso "p7 verificar" python3 verificar.py gate
medir_o_ver "p7 modelo" modelo-1.7b python3 medir.py modelo 1.7b
paso "p7 gate" python3 pipeline/gate.py corridas/base-4b corridas/modelo-1.7b --promover

# paso 8 · los mutantes
paso "p8 verificar" python3 verificar.py mutantes
paso "p8 medir" python3 medir.py mutantes

# paso 9 · la medición
paso "p9 guiones" python3 medir.py guiones
paso "p9 ruido" python3 medir.py ruido
medir_o_ver "p9 contaminacion" contaminado python3 medir.py contaminacion
medir_o_ver "p9 control" control-dev python3 medir.py contaminacion --control
medir_o_ver "p9 contaminacion dev" contaminado-dev python3 medir.py contaminacion --dev
medir_o_ver "p9 modelo 0.6b" modelo-0.6b python3 medir.py modelo 0.6b
paso "p9 tabla" python3 medir.py --tabla
paso "p9 verificar" python3 verificar.py

# Construir solo: el esqueleto otra vez
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py escenarios oraculo
