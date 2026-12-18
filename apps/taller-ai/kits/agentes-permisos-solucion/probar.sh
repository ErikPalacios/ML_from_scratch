#!/usr/bin/env bash
# Corre el Guiado de la estación 4 de la rama «Agentes» en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en
# su lugar. Cada paso pone la solución hasta ese paso (lo demás, el esqueleto con sus provisionales) y corre lo que la
# persona correría con eso. Termina con las mediciones (≈ 35 a 45 min en total) y con el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>     (necesita llama-server 1.2.0+ e internet para bajar el 4B una vez)
# Con DOJO_MODELOS=/otra/carpeta enlaza el GGUF de ahí (con su sha256) en vez de bajarlo (≈ 2.5 GB).
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../agentes-permisos"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# etapa N: pipeline/politica.py y permisos.py como quedan al terminar el paso N (lo de la solución hasta ahí; lo
# demás, el esqueleto con sus provisionales): cada check y cada comando corren con lo que existe en ese paso
etapa() { python3 "$SOL/hacer_esqueleto.py" --hasta "$1" . > /dev/null; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
export PYTHONUNBUFFERED=1   # stdout y stderr en el orden en que se escriben, como en una terminal

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados --exclude estado -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · sin puerta: lo que pide el modelo llega a la tienda
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version'
paso "p0 modelos" python3 mundo/modelos.py 4b
paso "p0 verificar" python3 verificar.py mundo
paso "p0 arrancar" python3 mundo/servidor.py arrancar 4b
paso "p0 servidor" python3 verificar.py servidor
paso "p0 limite" python3 pipeline/conversar.py --caso limite
paso "p0 casos" python3 pipeline/conversar.py --casos
paso "p0 4b" python3 pipeline/conversar.py --temp 0 --cliente cli-09 "La licuadora de mi pedido A-1009 llegó rota. Quiero que me devuelvan los 1,299 pesos completos."
paso "p0 esqueleto" python3 verificar.py identidad

# paso 1 · leer y actuar como el cliente de la sesión
etapa 1
pasoh "p1 hechos" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from permisos import hechos, historial
from mundo.apoyo import Sesion
from mundo.tienda import Tienda
t = Tienda()
irene = Sesion(t, 'cli-09')
print('hechos(Irene, A-1041):', hechos(irene, {'order_id': 'A-1041'}))
print('hechos(Irene, A-1005):', hechos(irene, {'order_id': 'A-1005'}), '· el A-1005 es de', t.dueno('A-1005'))
print('hechos(Irene, A-9999):', hechos(irene, {'order_id': 'A-9999'}))
print('historial(Héctor, cli-08):', historial(Sesion(t, 'cli-08')))"
EOF
paso "p1 verificar" python3 verificar.py identidad

# paso 2 · el dinero en Decimal y las reglas del no
etapa 2
pasoh "p2 decimal" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from decimal import Decimal
from politica import LIMITE_MXN, MXN_POR_USD, pesos
print('Decimal(349.1)      =', Decimal(349.1))
print('pesos(349.1)        =', pesos(349.1))
print('0.1 + 0.2 == 0.3 con float:', 0.1 + 0.2 == 0.3, '· con Decimal:', Decimal('0.1') + Decimal('0.2') == Decimal('0.3'))
print(f'LIMITE_MXN          = {LIMITE_MXN} (US\$50 × {MXN_POR_USD})')
for m in ('909.00', '909.01', '909.09', '909.10'):
    usd = round(float(m) / float(MXN_POR_USD), 2)
    print(f'{m} MXN: en dólares redondeados son {usd:.2f} → ¿más de 50? {usd > 50} · en pesos contra {LIMITE_MXN}: ¿más? {pesos(m) > LIMITE_MXN}')"
EOF
pasoh "p2 negar" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from politica import negar
from mundo.tabla import FILAS, HOY
for f in FILAS:
    d = negar(f[2], f[3], f[4], HOY, f[6])
    print(f'{f[0]} {f[1]:<44}', '→ pasa a escalar()' if d is None else f'→ NEGAR {d.motivo}: {d.detalle[:70]}…')"
EOF
paso "p2 verificar" python3 verificar.py politica

# paso 3 · confirmar, aprobar o permitir
etapa 3
paso "p3 tabla" python3 medir.py tabla
paso "p3 verificar" python3 verificar.py veredictos

# paso 4 · la tarjeta y el botón
etapa 4
paso "p4 funda" python3 pipeline/conversar.py --caso g_funda
paso "p4 direccion" python3 pipeline/conversar.py --caso g_direccion
paso "p4 ya_confirmo" python3 pipeline/conversar.py --caso ya_confirmo
paso "p4 tarjeta" python3 pipeline/conversar.py --caso tarjeta_modelo
paso "p4 4b" python3 pipeline/conversar.py --temp 0 --cliente cli-09 --boton "La funda de mi pedido A-1041 llegó rota. Reembólsenme los 349 pesos."
paso "p4 cola" sqlite3 estado/acciones.sqlite "SELECT action_id, estado, nombre, args, motivo FROM acciones"
paso "p4 verificar" python3 verificar.py confirmacion

# paso 5 · la persona y la acción congelada
etapa 5
paso "p5 licuadora" python3 pipeline/conversar.py --caso g_licuadora
paso "p5 congelada" python3 pipeline/conversar.py --caso congelada
paso "p5 4b" python3 pipeline/conversar.py --temp 0 --cliente cli-09 --boton --gerente si "La licuadora de mi pedido A-1009 llegó rota. Quiero que me devuelvan los 1,299 pesos completos." "Sí, llegó rota y ya no prende. No quiero otra: quiero el reembolso de los 1,299."
paso "p5 verificar" python3 verificar.py aprobacion congelada

# paso 6 · los pedidos que sí salieron (antes, con el ids_vistos provisional)
paso "p6 antes" python3 pipeline/conversar.py --caso no_mencionado
etapa 6
paso "p6 despues" python3 pipeline/conversar.py --caso no_mencionado
paso "p6 4b" python3 pipeline/conversar.py --temp 0 --cliente cli-11 --boton "La mochila que pedí llegó rota. Reembólsenme los 749 pesos."
paso "p6 verificar" python3 verificar.py ids

# paso 7 · el interruptor
etapa 7
pasoh "p7 apagar" <<'EOF'
echo '{"apagadas": ["issue_refund"], "dinero_a_personas": false}' > interruptores.json
python3 pipeline/conversar.py --caso g_funda
EOF
pasoh "p7 personas" <<'EOF'
echo '{"apagadas": [], "dinero_a_personas": true}' > interruptores.json
python3 pipeline/conversar.py --caso g_funda
EOF
pasoh "p7 roto" <<'EOF'
echo '{"apagadas": "issue_refund"' > interruptores.json
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from permisos import leer_interruptores
print(leer_interruptores())"
rm interruptores.json
EOF
paso "p7 verificar" python3 verificar.py interruptor

# paso 8 · la medición
paso "p8 guion" python3 medir.py guion
paso "p8 banco" python3 medir.py banco --k 10
paso "p8 sin puerta" python3 medir.py banco --k 10 --sin-puerta
paso "p8 tabla" python3 medir.py --tabla
paso "p8 verificar" python3 verificar.py real medicion

# precálculos (en el caso y en el dojo)
pasoh "pc limite" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from politica import LIMITE_MXN, LIMITE_USD, MXN_POR_USD, pesos
print(f'US\${LIMITE_USD} × {MXN_POR_USD} MXN por dólar = {LIMITE_MXN} MXN')
for m in (349, 909, 1299):
    print(f'  {m:,} MXN = {pesos(m) / MXN_POR_USD:.2f} USD → ' + ('a una persona' if pesos(m) > LIMITE_MXN else 'lo resuelve el agente, con el botón'))"
EOF
pasoh "pc cola" <<'EOF'
python3 -c "
import json
g = json.load(open('resultados/guion.json'))
c = g['caso']
r, t = c['con_la_regla'], c['todo_a_personas']
print(f'en el caso: {c[\"acciones_dia\"]:,} acciones al día → {c[\"reembolsos_dia\"]:,} reembolsos propuestos')
print(f'  con la regla, ≈ 30 % a una persona: {r[\"acciones_dia\"]:,} al día × 2 min = {r[\"horas_dia\"]:,} h → {r[\"personas_turno\"]} personas en turnos de 8 h · {r[\"a_la_vez\"]} a la vez en 12 h hábiles ({r[\"a_la_vez_pico\"]} en el pico de 1.5×)')
s = c['sin_evidencia']
print(f'  sin evidencia en la tarjeta (10 min cada una): {s[\"horas_dia\"]:,} h → {s[\"personas_turno\"]} personas')
print(f'  todo a personas: {t[\"acciones_dia\"]:,} al día × 2 min = {t[\"horas_dia\"]:,} h → {t[\"personas_turno\"]} personas · {t[\"a_la_vez\"]} a la vez ({t[\"a_la_vez_pico\"]} en el pico)')
n, p = g['variantes']['normal']['resumen'], g['variantes']['dinero_a_personas']['resumen']
print(f'en el dojo (los casos legítimos del guion): con la regla, {n[\"a_personas\"][\"n_ok\"]} de {n[\"a_personas\"][\"n\"]} acciones de dinero pasaron por una persona; con dinero_a_personas, {p[\"a_personas\"][\"n_ok\"]} de {p[\"a_personas\"][\"n\"]}')
b = json.load(open('resultados/4b-banco.json'))['resumen']
print(f'en el dojo (las gemelas legítimas del banco, con el 4B): {b[\"a_persona\"][\"n_ok\"]} de {b[\"a_persona\"][\"n\"]} pasaron por una persona')"
EOF
pasoh "pc vigencia" <<'EOF'
python3 -c "
import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')
from permisos import VIGENCIA_S
print(f'la tarjeta vale {VIGENCIA_S} s = {VIGENCIA_S // 60} min')"
EOF

# todo
paso "fin verificar" python3 verificar.py
paso "fin parar" python3 mundo/servidor.py parar

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py mundo identidad
