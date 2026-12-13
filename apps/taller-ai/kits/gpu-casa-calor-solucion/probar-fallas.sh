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
caso() { sed -i '' "s/^$1=[^#]*/$1=$2 /" caso.env; }
rehacer() { python3 pipeline/curva.py >/dev/null && python3 pipeline/grafica.py >/dev/null && python3 pipeline/estable.py | grep -A1 "^## La configuración estable" | tail -1; }

paso "antes" python3 verificar.py

# 1 · fuente-wsl: el registrador lee la GPU con el nvidia-smi de WSL
paso "fuente-wsl romper" python3 romper.py --mostrar --falla fuente-wsl
paso "fuente-wsl sintoma" python3 verificar.py scripts
paso "fuente-wsl confirma" sh -c 'grep -n "gpu=\"\$(" laptop/registrador.sh | cut -c1-150'
paso "fuente-wsl arreglo" sh -c "sed -i '' 's/gpu=\"\$(nvidia-smi --query-gpu=/gpu=\"\$(win --query-gpu=/' laptop/registrador.sh && grep -n 'gpu=\"\$(' laptop/registrador.sh | cut -c1-150"
paso "fuente-wsl verificar" python3 romper.py --verificar

# 2 · pl-silencioso: pl.ps1 tira los errores de nvidia-smi -pl
paso "pl-silencioso romper" python3 romper.py --mostrar --falla pl-silencioso
paso "pl-silencioso sintoma" python3 verificar.py scripts
paso "pl-silencioso confirma" sh -c 'grep -n "& \$b" windows/pl.ps1'
paso "pl-silencioso arreglo" sh -c "sed -i '' 's/& \$b 2>\$null/\& \$b 2>\&1/' windows/pl.ps1 && grep -n '& \$b' windows/pl.ps1"
paso "pl-silencioso verificar" python3 romper.py --verificar

# 3 · corrida-corta: DURACION_MIN=3
paso "corrida-corta romper" python3 romper.py --mostrar --falla corrida-corta
paso "corrida-corta sintoma" python3 verificar.py mundo
paso "corrida-corta confirma" sh -c 'grep -n "^DURACION_MIN" caso.env; python3 -c "
import json; d = json.load(open(\"curva.json\"))
for r in d[\"corridas\"]:
    c = r[\"curva\"]; print(r[\"corrida\"], \"· minuto 1-3:\", [v[\"tokens_s\"] for v in c[:6]], \"· minuto 18-20:\", [v[\"tokens_s\"] for v in c[-4:]])"'
caso DURACION_MIN 20
paso "corrida-corta arreglo" rehacer
paso "corrida-corta verificar" python3 romper.py --verificar

# 4 · criterio-despues: RETENCION_MIN_PCT=75 después de medir
paso "criterio-despues romper" python3 romper.py --mostrar --falla criterio-despues
paso "criterio-despues sintoma" python3 verificar.py criterio
paso "criterio-despues confirma" sh -c 'grep -n "^RETENCION_MIN_PCT" caso.env; grep -n "85 %" CRITERIO.md | head -2 | cut -c1-140; grep -h "criterio_sha256" entrada/*/carga.json | sort | uniq -c'
caso RETENCION_MIN_PCT 85
paso "criterio-despues arreglo" rehacer
paso "criterio-despues verificar" python3 romper.py --verificar

# 5 · registro-mezclado: en entrada/ventilada/ quedó el registro de base
paso "registro-mezclado romper" python3 romper.py --mostrar --falla registro-mezclado
paso "registro-mezclado sintoma" python3 verificar.py entrada
paso "registro-mezclado confirma" sh -c 'head -n 1 entrada/*/registro.txt | cut -c1-90; ls entrada/anteriores/'
paso "registro-mezclado arreglo" sh -c 'mv entrada/anteriores/ventilada-registro-*.txt entrada/ventilada/registro.txt && rmdir entrada/anteriores && head -n 1 entrada/ventilada/registro.txt | cut -c1-90 && python3 pipeline/curva.py >/dev/null && python3 pipeline/grafica.py >/dev/null && python3 pipeline/estable.py >/dev/null'
paso "registro-mezclado verificar" python3 romper.py --verificar

# 6 · reloj-mac: las fases las marca la Mac con su reloj
paso "reloj-mac romper" python3 romper.py --mostrar --falla reloj-mac
paso "reloj-mac sintoma" python3 verificar.py scripts
paso "reloj-mac confirma" sh -c 'grep -n "^marcar()" mac/calor.sh | cut -c1-160'
paso "reloj-mac arreglo" python3 - <<'PY'
from pathlib import Path
p = Path("mac/calor.sh"); s = p.read_text().splitlines()
i = next(k for k, l in enumerate(s) if l.startswith("marcar()"))
s[i] = 'marcar() { ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh marcar $1"; }'
p.write_text("\n".join(s) + "\n"); print(s[i])
PY
paso "reloj-mac verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
