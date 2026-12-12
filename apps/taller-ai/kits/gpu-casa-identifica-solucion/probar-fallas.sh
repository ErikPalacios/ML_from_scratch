#!/usr/bin/env bash
# Las 6 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X,
# el síntoma con verificar.py, la confirmación, el arreglo (como lo haría la persona) y romper --verificar. Deja cada
# salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 1 min)
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
D="$1"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D"
source .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
caso() { sed -i '' "s/^$1=.*/$1=$2/" caso.env; }

paso "antes" python verificar.py

# 1 · utf16: la captura guardada con «>» en Windows PowerShell 5.1
paso "utf16 romper" python romper.py --mostrar --falla utf16
paso "utf16 sintoma" python verificar.py entrada
paso "utf16 confirma" sh -c 'xxd entrada/equipo-crudo.txt | head -2; file entrada/equipo-crudo.txt'
paso "utf16 arreglo" sh -c 'iconv -f UTF-16 -t UTF-8 entrada/equipo-crudo.txt > .taller/c.txt && mv .taller/c.txt entrada/equipo-crudo.txt && xxd entrada/equipo-crudo.txt | head -1 && shasum -a 256 entrada/equipo-crudo.txt'
paso "utf16 verificar" python romper.py --verificar

# 2 · ficha-vieja: una captura nueva y la ficha de la anterior
paso "ficha-vieja romper" python romper.py --mostrar --falla ficha-vieja
paso "ficha-vieja sintoma" python verificar.py prediccion
paso "ficha-vieja confirma" sh -c 'ls entrada/ entrada/anteriores/; head -1 entrada/equipo-crudo.txt; shasum -a 256 entrada/equipo-crudo.txt; python -c "import json; f = json.load(open(\"equipo.json\")); print(\"equipo.json:\", f[\"fuente\"][\"sha256\"], \"· driver\", f[\"gpu\"][\"driver\"], \"·\", f[\"capturado\"])"'
paso "ficha-vieja arreglo" sh -c 'python pipeline/ficha.py && python pipeline/predecir.py | grep -E "El más grande|driver|actualizaciones"'
paso "ficha-vieja verificar" python romper.py --verificar

# 3 · util-uno: UTIL=1.0 en caso.env
paso "util-uno romper" python romper.py --mostrar --falla util-uno
paso "util-uno sintoma" python verificar.py escalera
paso "util-uno confirma" sh -c 'grep -n "^UTIL" caso.env; python pipeline/predecir.py | grep -E "^\| Qwen/Qwen3-4B-AWQ|^## La escalera"'
caso UTIL 0.90
paso "util-uno arreglo" sh -c 'grep -n "^UTIL" caso.env; python pipeline/predecir.py | grep -E "^\| Qwen/Qwen3-4B-AWQ|^## La escalera"'
paso "util-uno verificar" python romper.py --verificar

# 4 · contexto-del-modelo: CONTEXTO=40960 (el máximo del modelo)
paso "contexto-del-modelo romper" python romper.py --mostrar --falla contexto-del-modelo
paso "contexto-del-modelo sintoma" python verificar.py escalera
paso "contexto-del-modelo confirma" sh -c 'grep -n "^CONTEXTO" caso.env; python pipeline/predecir.py | grep -E "^\| Qwen|El más grande"'
caso CONTEXTO 4096
paso "contexto-del-modelo arreglo" sh -c 'python pipeline/predecir.py | grep -E "El más grande"'
paso "contexto-del-modelo verificar" python romper.py --verificar

# 5 · windows-22h2: MIRRORED_BUILD=19045 (Windows 10 22H2)
paso "windows-22h2 romper" python romper.py --mostrar --falla windows-22h2
paso "windows-22h2 sintoma" python verificar.py avisos
paso "windows-22h2 confirma" sh -c 'grep -n "^MIRRORED_BUILD" caso.env; python pipeline/predecir.py --muestra envy-rtx2060-maxq-win10 | grep -E "mirrored"'
caso MIRRORED_BUILD 22621
paso "windows-22h2 arreglo" sh -c 'python pipeline/predecir.py --muestra envy-rtx2060-maxq-win10 | grep -E "mirrored"; python pipeline/predecir.py > /dev/null'
paso "windows-22h2 verificar" python romper.py --verificar

# 6 · esquema-flojo: el contrato aflojado para que pase una ficha mala
paso "esquema-flojo romper" python romper.py --mostrar --falla esquema-flojo
paso "esquema-flojo sintoma" python verificar.py esquema
paso "esquema-flojo confirma" sh -c 'python -c "import json; g = json.load(open(\"equipo.schema.json\"))[\"properties\"][\"gpu\"]; print(\"vram_mib:\", json.dumps(g[\"properties\"][\"vram_mib\"])); print(\"required:\", g[\"required\"])"'
cp "$SOL/equipo.schema.json" equipo.schema.json
paso "esquema-flojo arreglo" sh -c 'python -c "import json; g = json.load(open(\"equipo.schema.json\"))[\"properties\"][\"gpu\"]; print(\"vram_mib:\", json.dumps(g[\"properties\"][\"vram_mib\"])); print(\"required:\", g[\"required\"])"; python pipeline/ficha.py | tail -1; python pipeline/predecir.py > /dev/null'
paso "esquema-flojo verificar" python romper.py --verificar

paso "despues" python verificar.py
