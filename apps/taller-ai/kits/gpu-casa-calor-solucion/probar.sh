#!/usr/bin/env bash
# Corre el Guiado de la estación 7 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>
#   GGUF_DIR=/ruta (opcional): una carpeta con Qwen3-4B-Q4_K_M.gguf ya bajado por bajar.sh; si no, el paso 5 corre
#   laptop/bajar.sh q4 (≈ 2.5 GB).
# Pide python3 (3.11 o más nuevo) y llama.cpp de Homebrew. ≈ 4 min en una Mac con M4 (el ensayo es real: 2 min).
# Lo que solo pasa en la laptop (registrador.sh y motor.sh por SSH, pl.ps1 en Windows) no se corre aquí: queda pendiente
# en la página, con «donde: propia» y sin salida.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-calor"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline --exclude ./corridas --exclude ./modelos \
  --exclude ./registros --exclude './curva.*' --exclude './estable.*' --exclude ./entrada/anteriores -cf - .) | (cd "$D" && tar -xf -)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python3 --version; llama-server --version 2>&1 | grep -E "^version|^built"; sysctl -n machdep.cpu.brand_string'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py curva grafica estable mac listo
paso "p0 a6" sh -c 'python3 -c "
import json; d = json.load(open(\"entrada/informe-a6.json\"))[\"decision\"]
print(\"la estación 6 eligió:\", d[\"config\"], \"· atiende a\", d[\"atiende\"], \"a la vez\")"'

# paso 1 · el criterio (antes de medir nada)
paso "p1 criterio" sh -c 'sed -n "/^## Qué es/,/^## Lo que el criterio no mide/p" CRITERIO.md | sed "\$d"; grep -E "^(DURACION_MIN|RETENCION_MIN_PCT|TEMP_MAX_C|ERRORES_MAX|EMPATE_PCT|CORRIDAS|AJUSTADA_A_LA_VEZ)=" caso.env'
paso "p1 verificar" python3 verificar.py criterio
py "pc raya" <<'EOF2'
# La raya en tokens/s, con lo que midió la estación 6 en frío (llama-8 con 8 a la vez; son las MUESTRAS de la 6).
frio = 187.5
for pct in (85, 75):
    print(f"{pct} % de {frio} tokens/s = {frio * pct / 100:.1f} tokens/s en el minuto 20")
print("Cuidado: el criterio compara contra el minuto 1 de CADA corrida, no contra la estación 6 (otro día, otra temperatura del cuarto).")
EOF2

# paso 2 · el registro: leerlo y decodificar los frenos
paso "p2 registro" sh -c 'sed -n "1,/^### registro/p" entrada/base/registro.txt | cut -c1-170; sed -n "/^### registro/,\$p" entrada/base/registro.txt | sed -n "2,3p;100,101p"'
py "pc frenos" <<'EOF2'
# clocks_event_reasons.active es una máscara: cada bit, un freno. 0x24 = 0x20 + 0x4.
mascara = 0x24
bits = {0x1: "gpu_idle", 0x4: "sw_power_cap", 0x8: "hw_slowdown", 0x20: "sw_thermal_slowdown", 0x40: "hw_thermal_slowdown", 0x80: "hw_power_brake_slowdown"}
print(f"{mascara:#x} = {mascara:08b} en binario")
for b, n in bits.items():
    print(f"  bit {b:#06x}: {'PRENDIDO' if mascara & b else 'apagado '} {n}")
EOF2
python3 "$SOL/mezclar.py" pipeline/curva.py filas frenos > pipeline/curva.py
paso "p2 verificar" python3 verificar.py curva

# paso 3 · la curva: tokens/s de un contador que sube a saltos
py "pc saltos" <<'EOF2'
# El contador de llama.cpp (tokens_predicted_total) sube cuando TERMINA cada respuesta (≈ 200 tokens de golpe), no token por token.
# En una ventana, una respuesta que alcanza a terminar (o que no) mueve la cuenta ± una respuesta entera.
tps, largo = 187.5, 200
for ventana in (10, 30, 60):
    error = largo / ventana
    print(f"ventana de {ventana:>2} s: terminan ≈ {tps * ventana / largo:4.1f} respuestas; una de más o de menos = ±{error:4.1f} tokens/s (±{error / tps:.0%})")
EOF2
usa pipeline/curva.py
paso "p3 curva" python3 pipeline/curva.py
paso "p3 verificar" python3 verificar.py curva

# paso 4 · la gráfica, sin matplotlib
py "pc escala" <<'EOF2'
# escala(): llevar un dato a pixeles. El eje y del SVG crece hacia ABAJO: 0 tokens/s va abajo (y = 340), el máximo arriba (y = 40).
d0, d1, p0, p1 = 0, 200, 340, 40
for v in (0, 100, 187.5):
    print(f"{v:>5} tokens/s → y = {p0 + (v - d0) / (d1 - d0) * (p1 - p0):.1f}")
EOF2
usa pipeline/grafica.py
paso "p4 grafica" python3 pipeline/grafica.py
paso "p4 svg" sh -c 'head -c 600 curva.svg; echo; echo …; grep -c "<circle" curva.svg'
paso "p4 verificar" python3 verificar.py grafica

# paso 5 · el ensayo real en tu Mac: el registrador sin sensores y el contador de verdad
if [ -n "${GGUF_DIR:-}" ]; then
  mkdir -p modelos && ln -s "$GGUF_DIR/Qwen3-4B-Q4_K_M.gguf" modelos/
  paso "p5 bajar" sh -c 'echo "(probar.sh: el GGUF de \$GGUF_DIR, ya bajado y revisado por bajar.sh)"; ls -lL modelos/*.gguf | awk "{print \$5, \$9}"; shasum -a 256 modelos/Qwen3-4B-Q4_K_M.gguf'
else
  paso "p5 bajar" bash laptop/bajar.sh q4
fi
paso "p5 ensayo" bash mac/ensayo.sh
paso "p5 registro" sh -c 'sed -n "/^### fases/,/^### registro/p" corridas/mac-ensayo/registro.txt; sed -n "/^### registro/,\$p" corridas/mac-ensayo/registro.txt | sed -n "2p;12,24p"'
py "pc contadores" <<'EOF2'
# El mismo ensayo, por ventanas de 10 s: el contador de tokens (a saltos) contra los pasos × 4 lugares (parejo).
import sys
sys.path.insert(0, ".")
from mundo.comun import leer_texto, secciones
from pipeline.curva import filas, tasa
sec = secciones(leer_texto("corridas/mac-ensayo/registro.txt"))
fs = filas(sec["registro"])
f = {l.split()[0]: float(l.split()[1]) for l in sec["fases"]}
i, fin = f["carga"], f["fin-carga"]
for a in range(0, int(fin - i) - 9, 10):
    print(f"s {a:>3}-{a + 10:<3} contador {tasa(fs, i + a, i + a + 10, 'tokens') or 0:6.1f} tokens/s · pasos × 4 {tasa(fs, i + a, i + a + 10, 'pasos', 4):6.1f}")
print(f"toda la carga: contador {tasa(fs, i, fin, 'tokens'):.1f} · pasos × 4 {tasa(fs, i, fin, 'pasos', 4):.1f}")
EOF2
paso "p5 curva" python3 pipeline/curva.py --registro corridas/mac-ensayo
paso "p5 verificar" python3 verificar.py mac

# paso 6 · la laptop: lo que corre allá (aquí solo se revisan los scripts y las MUESTRAS)
paso "p6 bash" sh -c 'for f in laptop/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done; grep -n "^CAMPOS=\|clocks_throttle\|^SMI_WIN\|^win()" laptop/registrador.sh | cut -c1-170'
paso "p6 ps1" sh -c 'LC_ALL=C grep -c "[^ -~]" windows/pl.ps1 | sed "s/^/líneas con bytes fuera de ASCII: /"; grep -n "Corre \"\|-pl " windows/pl.ps1 | cut -c1-150'
paso "p6 pl" awk '/^### /{s=($2 ~ /^(quien|pl-pedido|pl-windows|pl-wsl|limites-despues)$/)} s' entrada/pl.txt
paso "p6 temperatura" sh -c 'awk "/^### /{s=(\$2==\"temperatura\")} s" entrada/pl.txt | grep -E "^###|Temp"'
python3 "$SOL/mezclar.py" pipeline/estable.py leer_pl > pipeline/estable.py
paso "p6 verificar" python3 verificar.py scripts entrada estable

# paso 7 · lo estable, con el criterio escrito antes de medir
usa pipeline/estable.py
paso "p7 estable" python3 pipeline/estable.py
paso "p7 verificar" python3 verificar.py estable criterio listo

paso "final verificar" python3 verificar.py
