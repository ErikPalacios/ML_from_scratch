#!/usr/bin/env bash
# Corre la ronda Construir con ayuda de la estación 11 del RAG en una carpeta limpia, como lo haría una persona, con los
# archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién descomprimido: el esqueleto en su lugar.
# Uso: bash probar.sh <carpeta-vacía>   (crea su .venv con python3; necesita llama-server 1.1.0+ e internet para pip). Con
# DOJO_MODELOS=/otra/copia/modelo enlaza los modelos de ahí (≈ 4.2 GB). No corras nada pesado a la vez: mide tiempos.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../rag-indice-nuevo"
D="$1"; LOG="$D.log"
[ -f "$D/mundo/procesos.py" ] && (cd "$D" && .venv/bin/python mundo/procesos.py parar)
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { cp "$SOL/pipeline/$1.py" "pipeline/$1.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude almacen --exclude modelo --exclude cache --exclude indices --exclude corridas --exclude sombra --exclude .venv -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · el mundo
paso "p0 venv" sh -c 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt 2>&1 | grep -v "^\[notice\]"; .venv/bin/python --version; llama-server --version 2>&1 | grep -E "^version"'
source .venv/bin/activate
paso "p0 modelos" python mundo/modelos.py
paso "p0 crear" python mundo/crear.py
paso "p0 verificar" python verificar.py mundo
paso "p0 esqueleto" python verificar.py carril

# precálculos (en el dojo y en C11; los supuestos de C11 van escritos en cada comando)
paso "pc vectores" python -c "
f = lambda n, d: n * d * 4
print(f'dojo: 152 chunks × 384 × 4 bytes = {f(152, 384) / 1e3:.0f} KB (vigente) · 152 × 768 × 4 = {f(152, 768) / 1e3:.0f} KB (candidato)')
a, b = f(7.5e6, 384) / 1e9, f(7.5e6, 768) / 1e9
print(f'C11:  7.5 M de chunks × 384 × 4 = {a:.1f} GB · × 768 × 4 = {b:.1f} GB · mientras conviven, {a + b:.1f} GB (sin contar grafos ni el índice de texto)')"
paso "pc construir" python -c "
s = 7.5e6 * 300 / 30_000
print(f'C11:  7.5 M de chunks × 300 tokens = 2.25 mil millones ÷ 30,000 tokens/s por GPU L4 (supuesto) = {s:,.0f} s = {s / 3600:.0f} horas de GPU; con 8 GPUs, {s / 3600 / 8:.1f} h de reloj')
print(f'C11:  {s / 3600:.1f} h × 0.805 USD la hora (g6.xlarge bajo demanda) = {s / 3600 * .805:.0f} USD')
print(f'C11:  con 1,000 avisos de permisos al día (supuesto), en esas {s / 3600 / 8:.1f} h llegan ≈ {1000 * s / 3600 / 8 / 24:.0f}')"
paso "pc sombra" python -c "
print(f'dojo: 0 fugas en 60 preguntas → la tasa real puede ser hasta 3 ÷ 60 = {3 / 60:.0%} (regla del tres, 95 %)')
print(f'C11:  un día de sombra: 0 fugas en 25,000 → hasta 3 ÷ 25,000 = {3 / 25000:.3%}')
print(f'C11:  25,000 preguntas en 10 horas hábiles = {25000 / 36000:.1f} por segundo; × 3 en el pico ≈ {3 * 25000 / 36000:.0f}: la API verde atiende eso mismo')"
paso "pc cache" python -c "
print('dojo: ttl_s = 300 s: sin el índice en la llave, una respuesta del índice de antes se puede servir hasta 5 min después del cambio')
print(f'C11:  2 preguntas por segundo × 300 s = {2 * 300} preguntas en esa ventana; con ≈ 20 % de aciertos (supuesto), ≈ {2 * 300 * .2:.0f} con los pasajes del índice viejo')"

# paso 1 · el carril de permisos con más de un índice
usa carril
paso "p1 estado" python pipeline/carril.py --estado
paso "p1 arrancar" python mundo/procesos.py arrancar carril
paso "p1 verificar" python verificar.py carril

# paso 2 · el candidato, mientras llegan avisos
usa candidato
paso "p2 tarde" python mundo/tarde.py
paso "p2 estado" sh -c 'sleep 3; python pipeline/carril.py --estado; cat indices/*/acl_viva.json | grep -c cursor; du -sh indices/*/ | sed "s/\t/ /"'
paso "p2 verificar" python verificar.py candidato

# paso 3 · cambiar sin reiniciar
usa vivo
paso "p3 arrancar" python mundo/procesos.py arrancar llm azul verde
paso "p3 listo" sh -c 'curl -s 127.0.0.1:9932/listo | python -m json.tool --no-ensure-ascii; curl -s 127.0.0.1:9942/listo | python -c "import json,sys; print(\"la verde sirve\", json.load(sys.stdin)[\"indice\"][\"sirviendo\"])"'
paso "p3 trafico" python mundo/trafico.py
paso "p3 verificar" python verificar.py vivo

# paso 4 · la sombra: primero con la verde caída, luego con la verde arriba
usa sombra
sed -i '' 's/^  activa: false/  activa: true /' config.yaml
paso "p4 caida" sh -c 'python mundo/procesos.py parar verde; python mundo/procesos.py arrancar azul; python mundo/trafico.py; sleep 1; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; print(\"sombra:\", json.load(sys.stdin)[\"sombra\"])"; tail -1 sombra/comparaciones.jsonl | python -c "import json,sys; print(\"error:\", json.load(sys.stdin)[\"error\"])"; python pipeline/sombra.py'
paso "p4 arriba" sh -c 'python mundo/procesos.py arrancar verde; python mundo/trafico.py; until curl -s 127.0.0.1:9932/listo | python -c "import json,sys; c=json.load(sys.stdin)[\"sombra\"]; sys.exit(c[\"ofrecidas\"] != c[\"comparadas\"]+c[\"errores\"]+c[\"tiradas\"])"; do sleep 1; done; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; print(\"sombra:\", json.load(sys.stdin)[\"sombra\"])"'
paso "p4 resumen" python pipeline/sombra.py
paso "p4 verificar" python verificar.py sombra

# paso 5 · el gate, contra la verde
paso "p5 juez" sh -c 'python mundo/procesos.py arrancar juez && python pipeline/juez.py calibrar'
paso "p5 base" sh -c 'python pipeline/correr.py base --api azul && python pipeline/juez.py base && python pipeline/gate.py promover base'
paso "p5 examen" python pipeline/gate.py examen e5-base
paso "p5 parar" python mundo/procesos.py parar juez
paso "p5 verificar" python verificar.py gate

# paso 6 · publicar, con gente preguntando
usa publicar
paso "p6 requisitos" python pipeline/publicar.py requisitos
paso "p6 publicar" sh -c 'python mundo/trafico.py --segundos 25 > .taller/trafico.txt & sleep 8; python pipeline/publicar.py publicar; wait; cat .taller/trafico.txt; grep "\[vivo\]" .taller/azul.log'
paso "p6 verificar" python verificar.py publicar

# paso 7 · regresar, y lo que pide el regreso
paso "p7 volver" sh -c 'python mundo/trafico.py --segundos 15 > .taller/trafico.txt & sleep 5; python pipeline/publicar.py volver; wait; cat .taller/trafico.txt; grep "\[vivo\]" .taller/azul.log | tail -1'
paso "p7 aviso" sh -c 'python mundo/avisos.py; sleep 3; python pipeline/carril.py --estado'
sed -i '' 's/^  humo_min: 4/  humo_min: 6/' config.yaml      # imposible: son 5 preguntas
paso "p7 simulacro" sh -c 'python pipeline/publicar.py publicar; python pipeline/alias.py listar; tail -1 indices/publicaciones.jsonl'
sed -i '' 's/^  humo_min: 6/  humo_min: 4/' config.yaml
paso "p7 publicar" python pipeline/publicar.py publicar
paso "p7 retirar" python pipeline/publicar.py retirar c11-e5-2026-11-22
paso "p7 retirar viejo" sh -c 'python pipeline/candidato.py --modelo e5 --nombre c11-e5-2026-11-20 && python pipeline/publicar.py retirar c11-e5-2026-11-20 && ls indices'
paso "p7 verificar" python verificar.py regreso

# todo
paso "fin verificar" python verificar.py
