#!/usr/bin/env bash
# Prueba las 7 fallas sobre la carpeta que dejó probar.sh (todo en verde, los procesos arriba): cada una se mete con
# romper.py, se mide cuánto tarda su alerta en llegar al buzón, se ve qué check la detecta, se cierra con su arreglo
# documentado y romper.py --verificar la da por buena. Al final, una con --restaurar y la ronda Construir solo desde el
# esqueleto. Salidas en <carpeta>-fallas.log. Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"; source .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
cat > .taller/espera.py <<'P'
"""espera.py Alerta: cuánto pasó desde que se rompió hasta que esa alerta llegó al buzón (y cuál llegó primero)."""
import json, sys, time
from datetime import datetime
sys.path.insert(0, ".")
from mundo.comun import TALLER, leer_json, leer_jsonl
t0 = datetime.fromisoformat(leer_json(TALLER / "romper.json")["inicio"])
fin = time.time() + 240
while time.time() < fin:
    n = [(round((datetime.fromisoformat(e["hora"]) - t0).total_seconds()), e["alerta"], e["etiquetas"]) for e in leer_jsonl(TALLER / "buzon.jsonl")
         if e["estado"] == "prendida" and datetime.fromisoformat(e["hora"]) > t0]
    if any(a == sys.argv[1] for _, a, _ in n):
        print(" · ".join(f"{a}{json.dumps(et) if et else ''} a los {s} s" for s, a, et in n)); sys.exit()
    time.sleep(1)
sys.exit(f"✗ {sys.argv[1]} no llegó en 240 s; llegaron: {n}")
P
dirj() { python - "$@" <<'P'
import json, sys
p = "almacen/directorio.json"; d = json.load(open(p)); g = d["grupos"][sys.argv[2]]["miembros"]
getattr(g, {"quitar": "remove", "poner": "append"}[sys.argv[1]])(sys.argv[3]); json.dump(d, open(p, "w"), ensure_ascii=False, indent=1); print(f"directorio.json: {sys.argv[1]} {sys.argv[3]} en {sys.argv[2]}")
P
}
falla() { paso "$1 romper" python romper.py --mostrar --falla "$1"; paso "$1 alerta" python .taller/espera.py "$2"; }
cierra() { paso "$1 cerrar" python romper.py --verificar; }
paso "f0 sano" python verificar.py

falla grupo-abierto FugaDePermisos
paso "grupo-abierto ver" sh -c 'python -c "import json; print(\"fugas:\", json.load(open(\"vigilancia/sonda.json\"))[\"fugas\"])"; python pipeline/preguntar.py --persona ana.ruiz@marketplace.test "qué cuentas de vendedor están en revisión" | head -2'
paso "grupo-abierto verificar" python verificar.py sonda
paso "grupo-abierto arreglo" dirj quitar group:fraude@marketplace.test group:todos@marketplace.test
cierra grupo-abierto

falla sonda-sin-grupo SondaCiega
paso "sonda-sin-grupo ver" sh -c 'tail -1 .taller/sonda.log'
paso "sonda-sin-grupo verificar" python verificar.py sonda
paso "sonda-sin-grupo arreglo" dirj poner group:sonda-canarios@marketplace.test user:sonda.con@marketplace.test
cierra sonda-sin-grupo

falla llave-vencida IngestaAtrasada
paso "llave-vencida ver" sh -c 'cat .taller/ingesta.log | tail -2; grep respuesta indices/ingesta.json; curl -s 127.0.0.1:9934/metrics | grep "^rag_ingesta"'
paso "llave-vencida verificar" python verificar.py atraso
paso "llave-vencida arreglo" sh -c 'python mundo/cambios.py --renovar wiki; sleep 10; grep respuesta indices/ingesta.json; tail -1 .taller/ingesta.log'
cierra llave-vencida

falla umbral-subido RetrievalVacio
paso "umbral-subido ver" sh -c 'curl -s 127.0.0.1:9932/metrics | grep personas | grep -v " 0.0$"; python mundo/trafico.py'
paso "umbral-subido verificar" python verificar.py contar
paso "umbral-subido arreglo" sh -c 'sed -i "" "s/^  umbral: 6.5/  umbral: -1.0/" config.yaml; grep "umbral:" config.yaml; python mundo/trafico.py'
cierra umbral-subido

falla metrica-tirada SondaCiega
paso "metrica-tirada ver" sh -c 'echo "el medidor:"; curl -s 127.0.0.1:9934/metrics | grep "^rag_sonda_fugas"; echo "Prometheus:"; curl -s "127.0.0.1:9935/api/v1/query?query=rag_sonda_fugas"; echo'
paso "metrica-tirada verificar" python verificar.py avisos
paso "metrica-tirada arreglo" sh -c 'python - <<P
import re
p = "observabilidad/prometheus.yml"; s = open(p).read()
open(p, "w").write(re.sub(r"(?ms)^    metric_relabel_configs:.*?action: drop\n", "", s))
P
python mundo/promtool.py cargar'
cierra metrica-tirada

falla carril-lento PermisosAtrasados
paso "carril-lento ver" sh -c 'python mundo/procesos.py estado carril sonda; tail -1 .taller/sonda.log; python pipeline/carril.py --estado'
paso "carril-lento verificar" python verificar.py atraso sonda
paso "carril-lento arreglo" sh -c 'sed -i "" "s/^  cada_s: 600/  cada_s: 2/" config.yaml; python mundo/procesos.py arrancar carril'
cierra carril-lento

falla juez-chico FidelidadSinMedir
paso "juez-chico ver" sh -c 'python -c "import json; d=json.load(open(\"vigilancia/fidelidad.json\")); print({k: d[k] for k in (\"modelo\", \"proporcion\", \"control\", \"fallos\")})"'
paso "juez-chico verificar" python verificar.py fidelidad
paso "juez-chico arreglo" sh -c 'sed -i "" "s#^  juez: http://127.0.0.1:9931#  juez: http://127.0.0.1:9933#" config.yaml; python mundo/procesos.py arrancar juez; python pipeline/fidelidad.py; python mundo/procesos.py parar juez'
cierra juez-chico

paso "res romper" python romper.py --falla llave-vencida
paso "res restaurar" python romper.py --restaurar
paso "fin buzon" python mundo/buzon.py leer 40
paso "fin" python verificar.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo verificar" sh -c 'python mundo/procesos.py arrancar; python verificar.py mundo contar'
python mundo/procesos.py parar > /dev/null
