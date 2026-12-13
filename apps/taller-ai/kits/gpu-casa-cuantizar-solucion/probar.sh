#!/usr/bin/env bash
# Corre el Guiado de la estación 5 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>
#   GGUF_DIR=/ruta (opcional): una carpeta con Qwen3-4B-Q4_K_M.gguf (y llama-2-7b.Q4_0.gguf) ya bajados por bajar.sh; si
#   no, el paso 1 corre laptop/bajar.sh q4 (≈ 2.5 GB). Con llama-2-7b.Q4_0.gguf ahí, corre también el bench de la Mac.
# Pide python3 (3.11 o más nuevo) y llama.cpp de Homebrew. ≈ 4 min en una Mac con M4 (el ensayo y el bench son reales).
# Lo que solo pasa en la laptop (motor.sh y bench.sh por SSH, los contenedores con la GPU) no se corre aquí: queda pendiente
# en la página, con «donde: propia» y sin salida.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-cuantizar"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./corridas --exclude ./modelos \
  --exclude ./cache --exclude './prediccion.*' --exclude './tabla.*' -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python3 --version; llama-server --version 2>&1 | grep -E "^version|^built"'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py cabe cliente examen captura tabla listo

# paso 1 · los modelos: qué pesa cada uno, y el GGUF en tu Mac
py "pc pesos" <<'EOF'
# Lo que pesan los pesos: parámetros × bits por peso ÷ 8. Los bytes de verdad son los de Hugging Face (mundo/catalogo.json).
import json
cat = json.load(open("mundo/catalogo.json"))["modelos"]
for k in ("qwen3-4b", "qwen3-4b-awq", "qwen3-4b-q4", "qwen3-1.7b"):
    m = cat[k]
    cuenta = m["parametros_b"] * 1e9 * m["bits"] / 8
    print(f"{k:<13} {m['parametros_b']:>4} B parámetros × {m['bits']:>4} bits ÷ 8 = {cuenta / 1e9:5.2f} GB · Hugging Face: {m['bytes_pesos'] / 1e9:5.2f} GB ({m['bytes_pesos'] / 2**30:.2f} GiB)")
EOF
paso "p1 catalogo" sh -c 'grep -E "^(VLLM_IMAGEN|LLAMA_IMAGEN|REV_4B_AWQ|GGUF_Q4|GGUF_Q4_BYTES|CONTEXTO|UTIL|VLLM_DTYPE)=" caso.env'
if [ -n "${GGUF_DIR:-}" ]; then
  mkdir -p modelos && ln -s "$GGUF_DIR/Qwen3-4B-Q4_K_M.gguf" modelos/ && { [ -f "$GGUF_DIR/llama-2-7b.Q4_0.gguf" ] && ln -s "$GGUF_DIR/llama-2-7b.Q4_0.gguf" modelos/ || true; }
  paso "p1 bajar" sh -c 'echo "(probar.sh: el GGUF de \$GGUF_DIR, ya bajado y revisado por bajar.sh)"; ls -laL modelos/ | tail -n +2 | awk "{print \$5, \$9}"; shasum -a 256 modelos/Qwen3-4B-Q4_K_M.gguf'
else
  paso "p1 bajar" bash laptop/bajar.sh q4
fi

# paso 2 · la cuenta: ¿qué cabe en 6 GB?
py "pc kv" <<'EOF'
# KV cache: por cada token, cada capa guarda K y V de cada cabeza de KV, en FP16 (2 bytes).
for nombre, capas, kv, dim in (("Qwen3-4B", 36, 8, 128), ("Qwen3-1.7B", 28, 8, 128)):
    b = 2 * capas * kv * dim * 2
    print(f"{nombre:<11} 2 × {capas} capas × {kv} cabezas × {dim} × 2 bytes = {b:,} bytes = {b // 1024} KiB por token · 4,096 tokens = {b * 4096 / 2**20:,.0f} MiB")
EOF
usa pipeline/cabe.py
paso "p2 cabe" python3 pipeline/cabe.py
paso "p2 cuatro" python3 pipeline/cabe.py --vram 4096
paso "p2 verificar" python3 verificar.py cabe

# paso 3 · el cliente: hablarle al motor como una persona
py "pc tiempos" <<'EOF'
# TTFT y tokens/s con los números del ensayo de la Mac: el largo tiene 2,930 tokens de prompt.
for nombre, prompt, leer, escribir in (("corto", 68, 223, 36.3), ("largo", 2930, 279, 31.4)):
    ttft = prompt / leer
    print(f"{nombre}: TTFT ≈ {prompt:,} ÷ {leer} = {ttft:.2f} s · 128 tokens de respuesta ≈ {ttft + 127 / escribir:.1f} s en total")
EOF
usa pipeline/cliente.py
paso "p3 verificar" python3 verificar.py cliente

# paso 4 · el examen, y el ensayo de punta a punta en tu Mac
paso "p4 examen" sh -c 'python3 -c "import json; e = json.load(open(\"mundo/ia-privada-2/examen.json\")); p = e[\"preguntas\"][0]; print(len(e[\"preguntas\"]), \"preguntas · la primera:\", p[\"pregunta\"], \"· espera:\", p[\"espera\"])"; shasum -a 256 mundo/ia-privada-2/*.json'
paso "p4 verificar" python3 verificar.py examen
paso "p4 ensayo" bash mac/ensayo.sh
paso "p4 captura" cat corridas/mac-q4/captura.txt
if [ -e modelos/llama-2-7b.Q4_0.gguf ]; then paso "p4 bench" bash mac/ensayo.sh bench; fi
paso "p4 mac" python3 verificar.py mac

# paso 5 · leer lo que deja la laptop
usa pipeline/captura.py
paso "p5 secciones" sh -c 'grep -n "^### " entrada/awq-vllm/captura.txt; echo; sed -n "/^### log/,/^### fin/p" entrada/awq-vllm/captura.txt | cut -c1-160'
paso "p5 captura" python3 pipeline/captura.py
paso "p5 nocabe" sh -c 'sed -n "/^### error/,/^### fin/p" entrada/fp16-4b-vllm/captura.txt | cut -c1-200'
paso "p5 verificar" python3 verificar.py captura entrada

# paso 6 · la laptop: lo que corre allá (aquí solo se revisan los scripts)
paso "p6 bash" sh -c 'for f in laptop/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done; grep -n -- "-p 127\|--gpu-memory-utilization\|--dtype\|enable_thinking\|-ngl 99" laptop/motor.sh | cut -c1-150'

# paso 7 · la tabla y la decisión
usa pipeline/tabla.py
paso "p7 tabla" python3 pipeline/tabla.py
paso "p7 verificar" python3 verificar.py tabla listo

paso "final verificar" python3 verificar.py
