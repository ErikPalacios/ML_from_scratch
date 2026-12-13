#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 1 min: verificar.py corre antes y después de cada una)
set -uo pipefail
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=[^#]*/$1=$2/" caso.env; }
rehacer() { python3 pipeline/cupo.py >/dev/null && python3 pipeline/informe.py | grep -A2 "^## La decisión" | tail -1; }

paso "antes" python3 verificar.py

# 1 · sin-max-len: la línea AJUSTE de motor.sh sin --max-model-len
paso "sin-max-len romper" python3 romper.py --mostrar --falla sin-max-len
paso "sin-max-len sintoma" python3 verificar.py scripts
paso "sin-max-len confirma" sh -c 'grep -n "^AJUSTE" laptop/motor.sh; python3 -c "print(f\"sin --max-model-len: 40,960 × 144 KiB = {40960 * 147456 / 2**30:.2f} GiB de KV para UNA conversación; quedan 1.42\")"'
paso "sin-max-len arreglo" sh -c "sed -i '' 's/^AJUSTE=(--gpu-memory-utilization \"\$UTIL\")/AJUSTE=(--max-model-len \"\$CONTEXTO\" --gpu-memory-utilization \"\$UTIL\")/' laptop/motor.sh && grep -n '^AJUSTE' laptop/motor.sh"
paso "sin-max-len verificar" python3 romper.py --verificar

# 2 · seqs-de-mas: SEQS_SEGURO=8
paso "seqs-de-mas romper" python3 romper.py --mostrar --falla seqs-de-mas
paso "seqs-de-mas sintoma" python3 verificar.py cupo
paso "seqs-de-mas confirma" sh -c 'grep -n "^SEQS_" caso.env; python3 pipeline/cupo.py | grep "^| vllm-2"'
caso SEQS_SEGURO 2
paso "seqs-de-mas arreglo" rehacer
paso "seqs-de-mas verificar" python3 romper.py --verificar

# 3 · llama-ctx-total: -c "$SLOT_…" sin multiplicar por los slots
paso "llama-ctx-total romper" python3 romper.py --mostrar --falla llama-ctx-total
paso "llama-ctx-total sintoma" python3 verificar.py scripts
paso "llama-ctx-total confirma" sh -c 'grep -n "llama-[28])" laptop/motor.sh | cut -c1-170; python3 -c "print(\"llama-8: -c 2048 entre 8 slots =\", 2048 // 8, \"tokens por persona\")"'
paso "llama-ctx-total arreglo" sh -c "sed -i '' -e 's/-c \"\$SLOT_SEGURO\"/-c \$(( SEGURO * SLOT_SEGURO ))/' -e 's/-c \"\$SLOT_APUESTA\"/-c \$(( APUESTA * SLOT_APUESTA ))/' laptop/motor.sh && grep -n 'llama-[28])' laptop/motor.sh | cut -c1-170"
paso "llama-ctx-total verificar" python3 romper.py --verificar

# 4 · criterio-despues: TTFT_P95_MS=9000 después de medir
paso "criterio-despues romper" python3 romper.py --mostrar --falla criterio-despues
paso "criterio-despues sintoma" python3 verificar.py criterio
paso "criterio-despues confirma" sh -c 'grep -n "^TTFT_P95_MS" caso.env; grep -n "TTFT_P95_MS" CRITERIO.md | cut -c1-140; grep -h "criterio_sha256" entrada/*/carga.json | sort | uniq -c'
caso TTFT_P95_MS 3000
paso "criterio-despues arreglo" rehacer
paso "criterio-despues verificar" python3 romper.py --verificar

# 5 · carga-mezclada: en entrada/vllm-2/ quedó la carga de vllm-8
paso "carga-mezclada romper" python3 romper.py --mostrar --falla carga-mezclada
paso "carga-mezclada sintoma" python3 verificar.py entrada
paso "carga-mezclada confirma" sh -c 'grep -H "\"config\"" entrada/*/carga.json; ls entrada/anteriores/'
paso "carga-mezclada arreglo" sh -c 'mv entrada/anteriores/vllm-2-carga-*.json entrada/vllm-2/carga.json && rmdir entrada/anteriores && python3 pipeline/informe.py | grep "^- \*\*vllm-2"'
paso "carga-mezclada verificar" python3 romper.py --verificar

# 6 · puerto-abierto: motor.sh publica el puerto en todas las interfaces
paso "puerto-abierto romper" python3 romper.py --mostrar --falla puerto-abierto
paso "puerto-abierto sintoma" python3 verificar.py scripts
paso "puerto-abierto confirma" sh -c 'grep -n -- "-p [0-9]" laptop/motor.sh'
paso "puerto-abierto arreglo" sh -c "sed -i '' 's/-p 8000:8000/-p 127.0.0.1:8000:8000/' laptop/motor.sh && grep -n -- '-p 127' laptop/motor.sh"
paso "puerto-abierto verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
