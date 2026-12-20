#!/usr/bin/env bash
# Corre el Guiado de la estación 9 de IA Privada («Tu agente, al despacho») en una carpeta limpia, como lo haría una
# persona, con los archivos de esta solución, y deja cada salida real en <carpeta>.log. Es el kit recién
# descomprimido: el esqueleto en su lugar. Cada paso pone la solución de ese paso y corre lo que la persona correría.
# Termina con el examen (2 vueltas, dentro de la zona), las mediciones y el esqueleto de Construir solo.
# Uso: bash probar.sh <carpeta-vacía>   (necesita llama-server 1.2.0+, Docker abierto e internet para pip y los modelos)
# Con DOJO_MODELOS=/otra/carpeta enlaza los GGUF y el tokenizer de ahí (con su sha256) en vez de bajarlos.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../ia-privada-agente"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
# pasoh: el comando va tal cual en un heredoc; contenido.py lo copia a la página sin cambiarle nada
pasoh() { local n="$1" c; c="$(cat)"; paso "$n" bash -c "$c"; }
# etapa N: lo que la persona escribe en el paso N, de esta solución
etapa() {
  case "$1" in
    2) cp "$SOL/pipeline/servidor_mcp.py" pipeline/ ;;
    3) cp "$SOL/pipeline/identidad.py" pipeline/ ;;
    4) cp "$SOL/pipeline/claves.py" pipeline/; cp "$SOL/gateway.yaml" . ;;
    5) cp "$SOL/pipeline/topes.py" pipeline/ ;;
    6) cp "$SOL/pipeline/mapreduce.py" pipeline/ ;;
    7) cp "$SOL/pipeline/registro.py" pipeline/ ;;
    8) cp "$SOL/pipeline/aceptar.py" pipeline/ ;;
  esac
}
export PYTHONUNBUFFERED=1
T0=$(date +%s)

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude modelo --exclude .respaldo --exclude resultados \
   --exclude .venv --exclude agente.env -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"

# paso 0 · arranque
paso "p0 version" sh -c 'llama-server --version 2>&1 | grep -E "^version"; python3 --version; docker --version'
python3 -m venv .venv > /dev/null && . .venv/bin/activate && pip install -q -r requirements.txt > pip.log 2>&1
paso "p0 pip" sh -c 'pip show litellm mcp prisma tokenizers 2>/dev/null | grep -E "^(Name|Version)" | paste - -'
paso "p0 modelos" python mundo/modelos.py
paso "p0 preparar" python mundo/preparar.py
paso "p0 motores" python mundo/motores.py arrancar
paso "p0 pared" python mundo/red.py probar
paso "p0 verificar" python verificar.py mundo

# paso 1 · el despacho de antes: el gateway con chat-grande, la clave del chat de Ana y un token de Entra ID
paso "p1 gateway" python mundo/gateway.py arrancar
paso "p1 chat" python mundo/gateway.py chat
pasoh "p1 token" <<'EOF'
python mundo/emisor.py ver "$(python mundo/emisor.py ana.ruiz@despacho.test)" --corto
EOF
pasoh "p1 pregunta" <<'EOF'
python -c "
from mundo.comun import CHAT_ENV, gw, leer_env
cod, r, h = gw('/v1/chat/completions', {'model': 'chat-grande', 'max_tokens': 60, 'messages': [
    {'role': 'user', 'content': '¿Qué es una pena convencional? En una línea.'}]}, leer_env(CHAT_ENV)['CHAT_CLAVE'])
print(cod, '· contestó', h.get('x-litellm-model-id')); print(r['choices'][0]['message']['content'])"
EOF
paso "p1 servidor" python mundo/servidor.py arrancar
paso "p1 esqueleto" python verificar.py mcp

# paso 2 · las tres tools en tu servidor MCP
etapa 2
paso "p2 servidor" python mundo/servidor.py arrancar
pasoh "p2 tools" <<'EOF'
python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
from mundo import emisor
from cliente_mcp import Conexion
from tokens import contar
with Conexion('http://127.0.0.1:9951/mcp', emisor.emitir('ana.ruiz@despacho.test')) as c:
    print('versión del protocolo:', c.version)
    for t in c.listar():
        print(f'- {t.name} · solo lectura: {t.annotations.read_only_hint} · argumentos: {list(t.input_schema[\"properties\"])}')
    for nombre, args in [('buscar_expedientes', {'consulta': 'penalización por retraso Maquinados Orión'}),
                         ('leer_pagina', {'expediente': 'EXP-0428', 'pagina': 3}),
                         ('comparar_clausulas', {'referencias': [{'expediente': 'EXP-0428', 'pagina': 9}, {'expediente': 'EXP-0440', 'pagina': 8}]})]:
        r, _ = c.llamar(nombre, args)
        print(f'\n{nombre} → {contar(r)} tokens\n{r[:420]}')"
EOF
pasoh "p2 sin identidad" <<'EOF'
python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
from mundo import emisor
from cliente_mcp import Conexion
with Conexion('http://127.0.0.1:9951/mcp', emisor.emitir('ana.ruiz@despacho.test')) as c:
    r, _ = c.llamar('leer_pagina', {'expediente': 'EXP-0977', 'pagina': 3})
print('Ana pide EXP-0977, página 3 (Grupo Rival, cliente en conflicto):'); print(r[:300])"
EOF
paso "p2 verificar" python verificar.py mcp acl

# paso 3 · quién pregunta: el token, y la ACL dentro de cada tool
etapa 3
paso "p3 servidor" python mundo/servidor.py arrancar
pasoh "p3 tokens" <<'EOF'
python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
from mundo import emisor
from verificar import mcp_crudo
A = 'ana.ruiz@despacho.test'
casos = [('sin token', None), ('token bueno de Ana', emisor.emitir(A)), ('para otra app (aud)', emisor.emitir(A, aud='9d2e7b10-4c3a-4f8e-b5d1-2a6c0e9f7b38')),
         ('vencido hace 1 min', emisor.emitir(A, minutos=-1)), ('de otro inquilino (tid)', emisor.emitir(A, tid='00000000-0000-4000-8000-000000000000')),
         ('sin Expedientes.Leer (scp)', emisor.emitir(A, scp='User.Read')), ('firma alterada', emisor.emitir(A)[:-4] + 'AAAA')]
for que, t in casos:
    print(f'{que:28} → HTTP {mcp_crudo(t)}')"
EOF
pasoh "p3 acl" <<'EOF'
python -c "
import sys; sys.path[:0] = ['.', 'pipeline']
from mundo import emisor
from cliente_mcp import Conexion
for quien in ('ana.ruiz@despacho.test', 'luis.mendez@despacho.test', 'carla.ortiz@despacho.test'):
    with Conexion('http://127.0.0.1:9951/mcp', emisor.emitir(quien)) as c:
        a, _ = c.llamar('leer_pagina', {'expediente': 'EXP-0977', 'pagina': 3})
        b, _ = c.llamar('leer_pagina', {'expediente': 'EXP-9999', 'pagina': 3})
        s, _ = c.llamar('buscar_expedientes', {'consulta': 'Siderúrgica Tamaulipas penalización'})
    print(f'{quien.split(\"@\")[0]:12} EXP-0977 p. 3: {a[:70]!r}')
    print(f'{\"\":12} EXP-9999 p. 3: {b[:70]!r}')
    print(f'{\"\":12} buscar «Siderúrgica Tamaulipas»: {s[:70]!r}')"
EOF
paso "p3 verificar" python verificar.py identidad acl

# paso 4 · «agente» en el gateway: su clave por persona, su cuota y la afinidad de sesión
etapa 4
paso "p4 gateway" python mundo/gateway.py arrancar
paso "p4 claves" python pipeline/claves.py
paso "p4 cuota" python pipeline/medir.py cuota
paso "p4 afinidad" python pipeline/medir.py afinidad
paso "p4 pasarela" python pipeline/medir.py pasarela
paso "p4 verificar" python verificar.py gateway afinidad

# paso 5 · los topes del despacho, y cuántas llamadas caben de verdad en 8,192
etapa 5
paso "p5 contexto" python pipeline/medir.py contexto
paso "p5 tarea" python pipeline/agente.py ana.ruiz@despacho.test "Compara la penalización por retraso de los contratos EXP-0431, EXP-0447 y EXP-0455 de Aceros del Norte en una tabla con expediente, página, porcentaje por día y tope."
paso "p5 verificar" python verificar.py topes

# paso 6 · los 12 contratos: como agente y como map-reduce
etapa 6
paso "p6 doce" python pipeline/medir.py doce
paso "p6 verificar" python verificar.py mapreduce

# paso 7 · el registro de tool calls
etapa 7
paso "p7 servidor" python mundo/servidor.py arrancar
paso "p7 tarea" python pipeline/agente.py ana.ruiz@despacho.test "¿Qué penalización por retraso tiene el contrato de Aceros del Norte con Grúas del Golfo? Con expediente y página."
pasoh "p7 registro" <<'EOF'
tail -n 3 .taller/registro.jsonl
EOF
paso "p7 verificar" python verificar.py registro

# paso 8 · el examen del despacho, en la zona, y el criterio
etapa 8
paso "p8 examen" python mundo/red.py correr -- python pipeline/examen.py --k 2
paso "p8 peso" python pipeline/medir.py registro
paso "p8 memoria" python pipeline/medir.py memoria
paso "p8 aceptar" python pipeline/aceptar.py
paso "p8 salidas" python mundo/red.py salidas
paso "p8 verificar" python verificar.py
paso "p9 mac" python gpu/probar_vllm.py mac

echo "### reloj" >> "$LOG"; echo "minutos: $(( ($(date +%s) - T0) / 60 ))" | tee -a "$LOG"; echo >> "$LOG"
mkdir -p resultados-final && cp resultados/*.json resultados-final/ 2>/dev/null

# Construir solo: el esqueleto otra vez
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo motores" python mundo/motores.py arrancar
paso "solo verificar" python verificar.py mcp
python mundo/servidor.py parar > /dev/null 2>&1; python mundo/gateway.py parar > /dev/null 2>&1
