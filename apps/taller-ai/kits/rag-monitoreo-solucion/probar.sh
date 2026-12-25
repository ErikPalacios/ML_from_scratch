#!/usr/bin/env bash
# Corre la ronda Construir con ayuda de la estación 12 del RAG en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en su lugar.
# Uso: bash probar.sh <carpeta-vacía>   (crea su .venv con python3; necesita llama-server 1.1.0+, prometheus 3+ e internet
# para pip). Con DOJO_MODELOS=/otra/copia/modelo enlaza los modelos de ahí (≈ 3.9 GB). Tarda ≈ 12 min: no corras nada pesado a la vez.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../rag-monitoreo"
D="$1"; LOG="$D.log"
[ -f "$D/mundo/procesos.py" ] && (cd "$D" && .venv/bin/python mundo/procesos.py parar)
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { cp "$SOL/pipeline/$1.py" "pipeline/$1.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude almacen --exclude modelo --exclude cache --exclude indices --exclude vigilancia --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"; prometheus --version 2>&1 | head -1'
source .venv/bin/activate
paso "p0 modelos" python mundo/modelos.py
paso "p0 crear" python mundo/crear.py
paso "p0 arrancar" python mundo/procesos.py arrancar
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py contar

# precálculos (en el dojo y en C11; los supuestos de C11 van escritos en cada comando)
paso "pc plazo" python -c "
f = lambda umbral, dura, lee, evalua: umbral + dura + lee + evalua
d, c = f(120, 30, 5, 5), f(120, 60, 15, 15) + 30
print(f'dojo: 120 s de atraso + 30 s de «for» + 5 de lectura + 5 de evaluación = {d} s: quedan {300 - d} s del plazo de 5 min')
print(f'C11:  120 + 60 + 15 + 15, más 30 que Alertmanager espera para juntar avisos = {c} s: quedan {300 - c} s para que alguien actúe')
print(f'C11:  con el umbral en 300 s (el plazo): {f(300, 60, 15, 15) + 30} s. Te enteras cuando ya lo incumpliste')"
paso "pc series" python -c "
finales = 1 + 3 + 1 + 6
print(f'dojo: 2 (personas, sonda) × {finales} finales = {2 * finales} series')
print(f'C11:  con el correo como etiqueta, 3,000 personas (supuesto) × {finales} = {3000 * finales:,} series, y el monitoreo sabría quién preguntó')"
paso "pc sonda" python -c "
print(f'dojo: 4 canarios × 2 cuentas + 1 pública + 2 de revocación (o más, si tarda) = 11 preguntas por ronda, cada 15 s = {11 * 240:,} por hora')
print(f'C11:  10 fuentes (supuesto) × 2 cuentas, cada minuto = {20 * 1440:,} preguntas al día, más que las 25,000 de las personas')
print(f'C11:  por eso va por /v1/recuperar: a 1.5 s de GPU cada una (supuesto), con LLM serían {20 * 1440 * 1.5 / 3600:.0f} horas de GPU al día')"
paso "pc fidelidad" python -c "
def w(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, m = (p + z * z / (2 * n)) / d, z / d * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5
    return f'{c - m:.0%} a {min(1, c + m):.0%}'
print(f'dojo: 14 de 16 fieles = 88 %: la verdad puede ir de {w(14, 16)}')
print(f'C11:  44 de 50 = 88 %: de {w(44, 50)} · con 300 preguntas distintas, 264 fieles: de {w(264, 300)}')"
paso "pc vacias" python -c "
f = lambda p, n: (p * (1 - p) / n) ** .5
s, c = f(.35, 60), f(.35, 1250)
print(f'dojo: base 35 % en 60 preguntas: el ruido es ±{s:.1%}; base + 3 × ruido = {.35 + 3 * s:.0%} → la alerta va en 55 %')
print(f'C11:  25,000 en 10 horas hábiles = 1,250 cada media hora: ±{c:.1%}; con la misma base, bastaría {.35 + 3 * c:.0%}')"

# paso 1 · contar cómo termina cada pregunta
usa contar
paso "p1 arrancar" python mundo/procesos.py arrancar azul
paso "p1 trafico" python mundo/trafico.py
paso "p1 metricas" sh -c 'curl -s 127.0.0.1:9932/metrics | grep -v "^#" | grep -v " 0.0$"'
paso "p1 una" python pipeline/preguntar.py --persona elena.cruz@marketplace.test "el cupón de bienvenida no jala"
paso "p1 verificar" python verificar.py contar

# paso 2 · el atraso
usa medidor
paso "p2 cambio" sh -c 'python mundo/cambios.py; python pipeline/medidor.py | grep wiki; sleep 14; python pipeline/medidor.py; grep -v "^$" .taller/ingesta.log | tail -1'
paso "p2 arrancar" python mundo/procesos.py arrancar medidor
paso "p2 verificar" python verificar.py atraso

# paso 3 · la sonda
usa sonda
paso "p3 ronda" python pipeline/sonda.py
paso "p3 arrancar" python mundo/procesos.py arrancar sonda
paso "p3 seguir" sh -c 'sleep 35; cat .taller/sonda.log; python mundo/avisos.py --ver | tail -4; curl -s 127.0.0.1:9934/metrics | grep "^rag_sonda"'
paso "p3 verificar" python verificar.py sonda

# paso 4 · la fidelidad
usa fidelidad
paso "p4 chico" sh -c 'sed -i "" "s#^  juez: http://127.0.0.1:9933#  juez: http://127.0.0.1:9931#" config.yaml; python pipeline/fidelidad.py --controles; sed -i "" "s#^  juez: http://127.0.0.1:9931#  juez: http://127.0.0.1:9933#" config.yaml'
paso "p4 juez" python mundo/procesos.py arrancar juez
paso "p4 medir" python pipeline/fidelidad.py
paso "p4 ver" sh -c 'python -c "import json; [print(k, \"→\", v) for k, v in json.load(open(\"vigilancia/fidelidad.json\"))[\"infieles\"].items()]"; python mundo/procesos.py parar juez'
paso "p4 verificar" python verificar.py fidelidad

# paso 5 · las reglas y sus pruebas
cp "$SOL"/observabilidad/{reglas,pruebas}.yml observabilidad/
paso "p5 revisar" python mundo/promtool.py revisar
paso "p5 prueba" python mundo/promtool.py prueba
paso "p5 verificar" python verificar.py reglas

# paso 6 · Prometheus y el buzón
paso "p6 arrancar" python mundo/procesos.py arrancar buzon prometheus
paso "p6 estado" sh -c 'sleep 20; python mundo/procesos.py estado; python mundo/buzon.py leer'
paso "p6 trafico" sh -c 'python mundo/trafico.py; sleep 75; python mundo/buzon.py leer'
paso "p6 consulta" sh -c 'curl -s "127.0.0.1:9935/api/v1/query" --data-urlencode "query=sum by (resultado, motivo) (increase(rag_preguntas_total{quien=\"personas\"}[10m])) > 0" | python -c "import json,sys; [print(x[\"metric\"], x[\"value\"][1]) for x in json.load(sys.stdin)[\"data\"][\"result\"]]"'
paso "p6 verificar" python verificar.py avisos

# paso 7 · el simulacro
paso "p7 simulacro" python mundo/simulacro.py
paso "p7 buzon" python mundo/buzon.py leer
paso "p7 verificar" python verificar.py simulacro

# todo
paso "fin verificar" python verificar.py
