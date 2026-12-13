#!/usr/bin/env bash
# Las 8 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X, el
# síntoma con verificar.py, la confirmación con un comando, el arreglo (como lo haría la persona) y romper --verificar, que
# vuelve a N/N. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 3 min; Docker prendido: el check «reglas» corre promtool)
set -uo pipefail
D="${1:?uso: bash probar-fallas.sh <la carpeta de probar.sh>}"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
# reemplaza <archivo> <viejo> <nuevo>: el viejo tiene que estar UNA sola vez (si no, el arreglo tocaría otra línea).
reemplaza() { python3 -c 'import sys; from pathlib import Path; p = Path(sys.argv[1]); s = p.read_text(); assert s.count(sys.argv[2]) == 1, "está %d veces" % s.count(sys.argv[2]); p.write_text(s.replace(sys.argv[2], sys.argv[3], 1))' "$@"; }
export -f reemplaza

paso "antes" python3 verificar.py

# 1 · hora-de-llegada
paso "hora-de-llegada romper" python3 romper.py --mostrar --falla hora-de-llegada
paso "hora-de-llegada sintoma" python3 verificar.py hora
paso "hora-de-llegada confirma" sh -c "grep -n 'f\[\"hora_real\"\] =' mac/puente.py"
paso "hora-de-llegada arreglo" sh -c 'reemplaza mac/puente.py "f[\"hora_real\"] = f[\"recibido\"]" "f[\"hora_real\"] = hora.hora_real(f, dm, \"boot_id\")" && grep -n "hora.hora_real(f, dm" mac/puente.py'
paso "hora-de-llegada verificar" python3 romper.py --verificar

# 2 · pull-a-la-jetson
paso "pull-a-la-jetson romper" python3 romper.py --mostrar --falla pull-a-la-jetson
paso "pull-a-la-jetson sintoma" python3 verificar.py scripts
paso "pull-a-la-jetson confirma" sh -c "grep -n 'job_name\|targets' mac/vigilancia/prometheus.yml"
paso "pull-a-la-jetson arreglo" sh -c 'reemplaza mac/vigilancia/prometheus.yml "  - job_name: jetson
    static_configs:
      - targets: [\"192.168.1.50:9100\"]
" "" && grep -n "job_name" mac/vigilancia/prometheus.yml'
paso "pull-a-la-jetson verificar" python3 romper.py --verificar

# 3 · sin-inhibir
paso "sin-inhibir romper" python3 romper.py --mostrar --falla sin-inhibir
paso "sin-inhibir sintoma" python3 verificar.py reglas
paso "sin-inhibir confirma" sh -c "grep -c inhibit_rules mac/vigilancia/alertmanager.yml; tail -4 mac/vigilancia/alertmanager.yml"
paso "sin-inhibir arreglo" sh -c 'cat >> mac/vigilancia/alertmanager.yml <<YML

# La segunda capa (la primera es la compuerta «unless» de tus reglas): mientras Silencio esté prendida para una banda, las de
# modelo y equipo de ESA banda no se mandan. promtool no evalúa esto: lo prueba mac/probar-vigila.sh en vivo
# (GET /api/v2/alerts → status.inhibitedBy).
inhibit_rules:
  - name: silencio-calla-modelo-y-equipo
    source_matchers: ['"'"'alertname="Silencio"'"'"']
    target_matchers: ['"'"'familia=~"modelo|equipo"'"'"']
    equal: [banda]
YML
tail -5 mac/vigilancia/alertmanager.yml'
paso "sin-inhibir verificar" python3 romper.py --verificar

# 4 · sin-minimo
paso "sin-minimo romper" python3 romper.py --mostrar --falla sin-minimo
paso "sin-minimo sintoma" python3 verificar.py mundo
paso "sin-minimo confirma" sh -c "grep -n '^DRIFT_MIN_N' caso.env"
paso "sin-minimo arreglo" sh -c 'sed -i "" "s/^DRIFT_MIN_N=3\$/DRIFT_MIN_N=400/" caso.env && grep -n "^DRIFT_MIN_N" caso.env'
paso "sin-minimo verificar" python3 romper.py --verificar

# 5 · medidas-distintas
paso "medidas-distintas romper" python3 romper.py --mostrar --falla medidas-distintas
paso "medidas-distintas sintoma" python3 verificar.py referencia
paso "medidas-distintas confirma" sh -c "grep -n 'g += ' imagen/vigila/medidas.py; shasum -a 256 imagen/vigila/medidas.py; python3 -c 'import json; print(json.load(open(\"referencia.json\"))[\"medidas_sha256\"])'"
paso "medidas-distintas arreglo" sh -c 'reemplaza imagen/vigila/medidas.py "g += (x[c] * desv[c] + media[c]) / 3.0" "g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])" && grep -n "g += " imagen/vigila/medidas.py'
paso "medidas-distintas verificar" python3 romper.py --verificar

# 6 · metricas-antes
paso "metricas-antes romper" python3 romper.py --mostrar --falla metricas-antes
paso "metricas-antes sintoma" python3 verificar.py registro
paso "metricas-antes confirma" sh -c "grep -n 'def vuelta' -A9 imagen/vigila/enviador_vigila.py"
paso "metricas-antes arreglo" python3 -c '
from pathlib import Path
p = Path("imagen/vigila/enviador_vigila.py"); s = p.read_text()
malo = "        n, mas = Base.vuelta(self)\n        return n + m"
assert s.count(malo) == 1
s = s.replace(malo, "        return n + m")
i = s.index("    def vuelta(self):\n")
j = s.index("        try:\n", i)
s = s[:j] + "        n, mas = Base.vuelta(self)\n" + s[j:]
p.write_text(s)
print("".join(s[i:].splitlines(True)[:4]))'
paso "metricas-antes verificar" python3 romper.py --verificar

# 7 · sin-ooo
paso "sin-ooo romper" python3 romper.py --mostrar --falla sin-ooo
paso "sin-ooo sintoma" python3 verificar.py vigila
paso "sin-ooo confirma" sh -c "sed -n '/^storage:/,/^[a-z]/p' mac/vigilancia/prometheus.yml"
paso "sin-ooo arreglo" sh -c 'reemplaza mac/vigilancia/prometheus.yml "  tsdb:
" "  tsdb:
    out_of_order_time_window: 7d
" && grep -n "out_of_order_time_window:" mac/vigilancia/prometheus.yml'
paso "sin-ooo verificar" python3 romper.py --verificar

# 8 · fsync-por-muestra
paso "fsync-por-muestra romper" python3 romper.py --mostrar --falla fsync-por-muestra
paso "fsync-por-muestra sintoma" python3 verificar.py registro
paso "fsync-por-muestra confirma" sh -c "grep -n 'def paso' -A12 imagen/vigila/vigia.py | grep -n 'if '"
paso "fsync-por-muestra arreglo" sh -c 'reemplaza imagen/vigila/vigia.py "if self.muestras:" "if t >= self.proxima_ventana and self.muestras:" && grep -n "proxima_ventana and self.muestras" imagen/vigila/vigia.py'
paso "fsync-por-muestra verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
