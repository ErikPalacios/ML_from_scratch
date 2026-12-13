#!/usr/bin/env bash
# Corre el Guiado de la estación 8 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el esqueleto
# en su lugar y, en entrada/, las capturas del laboratorio (las de la Mac REALES, las de la Jetson MUESTRAS).
# Uso: DOJO_A4=~/dojo-a4 bash probar.sh <carpeta-vacía>      (≈ 3 min; Docker prendido para promtool; pide el kit de la estación
# 4 de «Tu GPU en casa» con su .venv, sus fotos y su modelo: la referencia del entrenamiento se mide de nuevo, de verdad)
# Lo que corre en contenedores con puertos (mac/probar-vigila.sh, la vigilancia) y en la Jetson no se corre aquí: se leen sus
# capturas. Las líneas de la salida que empiezan con «### » van con dos espacios delante: en <carpeta>.log solo las secciones
# de este script empiezan en la columna 0.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-vigila"
D="${1:?uso: bash probar.sh <carpeta-vacía>}"; LOG="$D.log"
A4="${DOJO_A4:-$HOME/dojo-a4}"; PY="${DOJO_A4_PY:-$A4/.venv/bin/python}"
[ -x "$PY" ] && [ -f "$A4/modelo/model.onnx" ] || { echo "✗ falta el kit de la estación 4 en $A4 (DOJO_A4) con .venv y modelo/"; exit 1; }
rm -rf "$D" "$D-b8"; mkdir -p "$D" "$D-b8"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -rf pipeline hora.json registro.json referencia.json drift.json drift.md huecos.json huecos.md decision.json vigila.md entrada/anteriores)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -path ./mundo/de-otras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts vigila capturas
paso "p0 esqueleto" python3 verificar.py hora registro referencia drift huecos reglas listo
paso "p0 caso" sh -c "grep -E '^[A-Z_0-9]+=' caso.env"
paso "p0 de-otras" sh -c "cd mundo/de-otras && shasum -a 256 -c SHA256SUMS"
paso "p0 estacion7" sh -c "python3 -c 'import json; d=json.load(open(\"entrada/estacion7/decision.json\")); print(d[\"esquema\"], d[\"imagen\"], d.get(\"muestra\"))'"

# paso 1 · el vigía: lo que mide la Jetson (aquí con un /sys falso; en la Jetson, la captura)
paso "p1 raiz" python3 mac/raiz_falsa.py "$D-b8/raiz"
paso "p1 una-vez" env DOJO_OFFLINE=mundo/de-otras/b6/offline DOJO_VIGIA_IMAGEN="$D-b8/imagen.json" DOJO_BANDA_VIVO="$D-b8/banda.json" \
  DOJO_OTA_VIVO="$D-b8/ota.json" DOJO_VIGIA_VIVO="$D-b8/vivo" python3 imagen/vigila/vigia.py --una-vez --raiz "$D-b8/raiz" --datos "$D-b8/datos" --modelos "$D-b8/modelos"
paso "p1 jetson" sh -c "sed -n '/^### zonas/,/^### cpu/p;/^### validar/,/^### fin/p' entrada/vigia-una-vez.txt"
paso "p1 medidas" sh -c "grep -n 'PESOS_GRIS\|def nitidez\|log10' imagen/vigila/medidas.py | head -6"

# paso 2 · la hora
paso "p2 hora-esqueleto" python3 pipeline/hora.py
usa pipeline/hora.py
paso "p2 hora" python3 pipeline/hora.py
paso "p2 verificar" python3 verificar.py hora
py "pc desfase" <<'PY'
# Por qué el MÍNIMO de recibido − hora_mono: lo que tardó en llegar solo SUMA. Con la mediana o el promedio, el atraso del corte
# de red (20 min) movería la hora de todo el arranque.
import json
h = json.load(open("hora.json"))
for b in h["metricas"]:
    print(f"boot {b['boot_id'][:8]}: {b['n']} registros · atraso mediana {b['atraso_mediana_s']} s · máximo {b['atraso_max_s']} s · "
          f"reloj de la Jetson {round(b['reloj_jetson_s']):+d} s")   # round() da un entero: nunca «-0»
print(f"con el máximo en lugar del mínimo, la hora de cada registro de ese arranque se correría ≈ {h['metricas'][0]['atraso_max_s'] / 60:.0f} min")
PY

# paso 3 · el registro y el buffer
paso "p3 registro-esqueleto" python3 pipeline/registro.py
usa pipeline/registro.py
paso "p3 registro" python3 pipeline/registro.py
paso "p3 escritura" sh -c "sed -n '/^### escritura/,/^### /p' entrada/mac-py36.txt | head -12"
paso "p3 verificar" python3 verificar.py registro

# paso 4 · la referencia
paso "p4 referencia-esqueleto" python3 pipeline/referencia.py
usa pipeline/referencia.py
paso "p4 referencia-a4" "$PY" pipeline/referencia.py --a4 "$A4"
paso "p4 referencia" python3 pipeline/referencia.py
paso "p4 verificar" python3 verificar.py referencia

# paso 5 · el drift
paso "p5 drift-esqueleto" python3 pipeline/drift.py
usa pipeline/drift.py
paso "p5 drift" python3 pipeline/drift.py
paso "p5 md" sh -c "head -30 drift.md"
paso "p5 verificar" python3 verificar.py drift
py "pc azar" <<'PY'
# El PSI de puro azar (sin ningún cambio) con 16 bins: en promedio ≈ (B − 1)(1/n + 1/m). Por eso DRIFT_MIN_N = 400.
for n in (30, 100, 400, 1000):
    m = 20000
    print(f"n = {n:>4} productos: PSI de azar ≈ {15 * (1 / n + 1 / m):.3f}")
PY

# paso 6 · los silencios
paso "p6 huecos-esqueleto" python3 pipeline/huecos.py
usa pipeline/huecos.py
paso "p6 huecos" python3 pipeline/huecos.py
paso "p6 md" cat huecos.md
paso "p6 verificar" python3 verificar.py huecos

# paso 7 · las reglas y la vigilancia (promtool aquí; la prueba grande, su captura REAL)
paso "p7 reglas-esqueleto" python3 verificar.py reglas
usa pipeline/reglas.yml
usa pipeline/pruebas.yml
paso "p7 reglas" sh -c "grep -E '^\s*- alert:|expr:|for:|familia:' pipeline/reglas.yml"
paso "p7 verificar" python3 verificar.py reglas
paso "p7 prometheus" sh -c "grep -vE '^\s*#|^\s*$' mac/vigilancia/prometheus.yml"
paso "p7 inhibicion" sh -c "sed -n '/^inhibit_rules/,\$p' mac/vigilancia/alertmanager.yml"
paso "p7 promtool" sh -c "grep -vE '^\s*$' entrada/mac-reglas.txt"
paso "p7 prueba-grande" sh -c "grep -E '^(### |✓|✗|fallas|segundos)' entrada/mac-vigila.txt"
paso "p7 py36" sh -c "grep -E '^(### |✓|✗|ok )' entrada/mac-py36.txt"

# paso 8 · la Jetson: la hoja de corrida (sus capturas, MUESTRA en el kit) y decision.json, lo que deja la estación
paso "p8 capturas" sh -c 'for f in preparar jalar servicio vigia-una-vez estado sin-red cambiar-luz; do printf "%-14s %s\n" "$f" "$(head -1 entrada/$f.txt | cut -c1-90)"; done'
paso "p8 vigila" python3 pipeline/vigila.py
paso "p8 md" cat vigila.md
paso "p8 decision" sh -c "python3 -c 'import json; d=json.load(open(\"decision.json\")); print(json.dumps({k: d[k] for k in (\"esquema\", \"muestra\", \"imagen\", \"imagen_b7\", \"vigilancia\")}, indent=1, ensure_ascii=False))'"
paso "p8 verificar" python3 verificar.py

# ronda solo: el esqueleto otra vez (y de regreso)
paso "solo reiniciar" python3 mundo/reiniciar.py
paso "solo verificar" python3 verificar.py hora registro referencia drift huecos reglas listo
for f in hora.py registro.py referencia.py drift.py huecos.py reglas.yml pruebas.yml; do usa pipeline/$f; done
for f in hora registro referencia drift huecos vigila; do python3 pipeline/$f.py > /dev/null; done
paso "final" python3 verificar.py
