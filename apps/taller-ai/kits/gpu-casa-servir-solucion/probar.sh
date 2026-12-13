#!/usr/bin/env bash
# Corre el Guiado de la estación 6 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>
#   GGUF_DIR=/ruta (opcional): una carpeta con Qwen3-4B-Q4_K_M.gguf ya bajado por bajar.sh; si no, el paso 1 corre
#   laptop/bajar.sh q4 (≈ 2.5 GB).
# Pide python3 (3.11 o más nuevo) y llama.cpp de Homebrew. ≈ 4 min en una Mac con M4 (el ensayo es real).
# Lo que solo pasa en la laptop (motor.sh por SSH, los contenedores con la GPU) no se corre aquí: queda pendiente en la
# página, con «donde: propia» y sin salida.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-servir"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./corridas --exclude ./modelos \
  --exclude ./cache --exclude './cupo.*' --exclude './informe.*' --exclude ./entrada/anteriores -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python3 --version; llama-server --version 2>&1 | grep -E "^version|^built"; sysctl -n machdep.cpu.brand_string'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py cupo carga informe criterio mac listo

# paso 1 · el criterio (antes de medir nada) y el modelo
paso "p1 criterio" sh -c 'sed -n "/^## Qué es/,/^## Lo que el criterio/p" CRITERIO.md | sed "\$d"; grep -E "^(TTFT_P95_MS|TPOT_P95_MS|ERRORES_MAX|DESEMPATE_MS|PERSONAS|POR_PERSONA|MAX_TOKENS)=" caso.env'
paso "p1 verificar" python3 verificar.py criterio
if [ -n "${GGUF_DIR:-}" ]; then
  mkdir -p modelos && ln -s "$GGUF_DIR/Qwen3-4B-Q4_K_M.gguf" modelos/
  paso "p1 bajar" sh -c 'echo "(probar.sh: el GGUF de \$GGUF_DIR, ya bajado y revisado por bajar.sh)"; ls -lL modelos/*.gguf | awk "{print \$5, \$9}"; shasum -a 256 modelos/Qwen3-4B-Q4_K_M.gguf'
else
  paso "p1 bajar" bash laptop/bajar.sh q4
fi

# paso 2 · el cupo: cuántas conversaciones caben
py "pc kv" <<'EOF'
# KV cache de Qwen3-4B: por cada token, cada capa guarda K y V de cada cabeza de KV, en FP16 (2 bytes).
import json
m = json.load(open("mundo/catalogo.json"))["modelos"]["qwen3-4b-awq"]
b = 2 * m["capas"] * m["cabezas_kv"] * m["dim_cabeza"] * 2
print(f"2 × {m['capas']} capas × {m['cabezas_kv']} cabezas × {m['dim_cabeza']} × 2 bytes = {b:,} bytes = {b // 1024} KiB por token")
for t in (4096, 2048, 40960):
    print(f"  una conversación de {t:>6,} tokens: {t * b / 2**20:7,.0f} MiB = {t * b / 2**30:.2f} GiB")
EOF
py "pc cupo" <<'EOF'
# Lo que queda para el KV cache en 6 GB (6,144 MiB), con las cifras de caso.env.
import json
cat = json.load(open("mundo/catalogo.json"))["modelos"]
c = dict(l.split("#")[0].strip().split("=", 1) for l in open("caso.env") if "=" in l.split("#")[0])
kv = 147456
awq, q4 = cat["qwen3-4b-awq"]["bytes_pesos"] / 2**30, cat["qwen3-4b-q4"]["bytes_pesos"] / 2**30
util, prog, progl, win = float(c["UTIL"]), float(c["PROGRAMA_GIB"]), float(c["PROGRAMA_LLAMA_GIB"]), int(c["WINDOWS_MIB"])
v = 6144 / 1024 * util - prog - awq
l = (6144 - win) / 1024 - progl - q4
print(f"vLLM:      6 GiB × {util} = {6 * util:.2f} − programa {prog} − pesos AWQ {awq:.2f} = {v:.2f} GiB → {int(v * 2**30 // kv):,} tokens → {int(v * 2**30 // kv) // 4096} conversaciones de 4,096")
print(f"llama.cpp: (6,144 − {win} de Windows) MiB = {(6144 - win) / 1024:.2f} GiB − programa {progl} − pesos Q4 {q4:.2f} = {l:.2f} GiB → {int(l * 2**30 // kv):,} tokens")
print(f"  llama-2 pide 2 × 4,096 = 8,192 · llama-8 pide 8 × 2,048 = 16,384 → los dos caben")
EOF
usa pipeline/cupo.py
paso "p2 cupo" python3 pipeline/cupo.py
paso "p2 cuatro" python3 pipeline/cupo.py --vram 4096
paso "p2 verificar" python3 verificar.py cupo
py "pc apuesta" <<'EOF'
# vllm-8 deja pasar 8 a la vez, pero solo caben 2 conversaciones LLENAS. ¿Cuánto piden de verdad 8 preguntas del aula?
kv_total, pregunta, respuesta = 10318, 90, 256   # ≈ 90 tokens de prompt (sistema + pregunta; lo midió el ensayo) y MAX_TOKENS
uso = 8 * (pregunta + respuesta)
print(f"8 × ({pregunta} + {respuesta}) = {uso:,} tokens de {kv_total:,}: {uso / kv_total:.0%} del KV cache → caben")
print(f"8 × 4,096 = {8 * 4096:,} tokens de {kv_total:,}: {8 * 4096 / kv_total:.1f} veces el KV cache → si crecen, vLLM saca a alguien (preemption)")
EOF

# paso 3 · una persona, y varias a la vez
py "pc cola" <<'EOF'
# Carga cerrada: 4 personas, 2 slots. Las 2 de más esperan en la fila a que termine una respuesta completa.
for tpot_ms in (25, 40, 60):
    espera = 256 * tpot_ms / 1000
    print(f"a {tpot_ms} ms por token, una respuesta de 256 tokens tarda {espera:.1f} s → la 3.ª persona ve su primera palabra después de ≈ {espera:.1f} s (el criterio pide ≤ 3 s)")
EOF
python3 "$SOL/mezclar.py" pipeline/carga.py una preguntas_de cerrada > pipeline/carga.py
paso "p3 preguntas" sh -c 'python3 -c "import json; p = json.load(open(\"mundo/preguntas.json\")); print(len(p[\"preguntas\"]), \"preguntas · la primera:\", p[\"preguntas\"][0][\"texto\"]); print(\"sistema:\", p[\"sistema\"][:120], \"…\")"; shasum -a 256 mundo/preguntas.json'
paso "p3 verificar" python3 verificar.py carga

# paso 4 · la escalera, /metrics y el ensayo de punta a punta en tu Mac
py "pc p95" <<'EOF'
# p95 por rango más cercano: la medida número ⌈0.95 × n⌉ de la lista ordenada.
import math
for personas in (1, 2, 4, 8):
    n = personas * 3
    k = math.ceil(0.95 * n)
    print(f"{personas} persona(s) × 3 preguntas = {n:>2} medidas → p95 = la {k}.ª{' (la PEOR)' if k == n else ' (la segunda peor)' if k == n - 1 else ''}")
EOF
usa pipeline/carga.py
paso "p4 verificar" python3 verificar.py carga
paso "p4 ensayo" bash mac/ensayo.sh
paso "p4 captura" cat corridas/mac-llama-4/captura.txt
paso "p4 metricas" sh -c 'python3 -c "
import json; d = json.load(open(\"corridas/mac-llama-4/carga.json\"))
for n in d[\"niveles\"]:
    print(n[\"personas\"], \"personas:\", n[\"metricas\"])"'
paso "p4 mac" python3 verificar.py mac

# paso 5 · la laptop: lo que corre allá (aquí solo se revisan los scripts y las capturas de MUESTRA)
paso "p5 bash" sh -c 'for f in laptop/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done; grep -n -- "-p 127\|^AJUSTE\|vllm-2)\|vllm-8)\|llama-2)\|llama-8)\|--metrics" laptop/motor.sh | cut -c1-170'
paso "p5 omision" sh -c 'sed -n "/^### error/,/^### fin/p" entrada/vllm-omision/captura.txt | cut -c1-220'
paso "p5 slots" sh -c 'grep -h "n_slots\|n_ctx_seq\|KV cache size\|max_num_seqs" entrada/*/captura.txt | cut -c1-170'
paso "p5 captura" python3 mundo/captura.py
paso "p5 verificar" python3 verificar.py scripts entrada

# paso 6 · el informe y la decisión
usa pipeline/informe.py
paso "p6 cupo" python3 pipeline/cupo.py
paso "p6 informe" python3 pipeline/informe.py
paso "p6 verificar" python3 verificar.py informe criterio listo

paso "final verificar" python3 verificar.py
