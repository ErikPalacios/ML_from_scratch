#!/usr/bin/env bash
# Prueba las 6 fallas sobre la carpeta que dejó probar.sh (todo en verde, los procesos arriba): cada una se mete con
# romper.py, se ve cómo se nota y qué check la detecta, se cierra con su arreglo documentado y romper.py --verificar la da
# por buena. Al final, una con --restaurar, y la ronda Construir solo desde el esqueleto. Salidas en <carpeta>-fallas.log.
# Uso: bash probar.sh /ruta/x && bash probar-fallas.sh /ruta/x
set -uo pipefail
D="$1"; LOG="$D-fallas.log"; : > "$LOG"
cd "$D"; source .venv/bin/activate
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
cfg() { python - "$1" "$2" <<'P'
import re, sys
s = open("config.yaml").read()
s2 = re.sub(rf"(?m)^([ \t]*{sys.argv[1]}:[ \t]*)(\[[^\]]*\]|[^\s#]+)", lambda m: m.group(1) + sys.argv[2], s, count=1)
assert s != s2; open("config.yaml", "w").write(s2); print(f"config.yaml → {sys.argv[1]}: {sys.argv[2]}")
P
}
paso "f0 sano" python verificar.py

paso "carril romper" python romper.py --mostrar --falla carril-solo-vigente
paso "carril estado" python pipeline/carril.py --estado
paso "carril verificar" python verificar.py carril regreso
paso "carril arreglo" cfg indices todos
paso "carril despues" sh -c 'sleep 3; python pipeline/carril.py --estado'
paso "carril cerrar" python romper.py --verificar

paso "cache romper" python romper.py --mostrar --falla cache-sin-indice
paso "cache sintoma" python - <<'P'
import json, sys, time, urllib.request
sys.path.insert(0, "."); sys.path.insert(0, "pipeline")
from mundo.comun import TOKENS, leer_json
from mundo.procesos import url
import alias
t = next(k for k, p in leer_json(TOKENS).items() if p.startswith("elena"))
def pide():
    r = urllib.request.Request(url("azul") + "/v1/recuperar", json.dumps({"pregunta": "el cupón de bienvenida no jala"}).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {t}"})
    d = json.loads(urllib.request.urlopen(r).read()); print(f"  índice {d['indice']} · de la cache: {d['de_cache']} · primero: {d['top'][0]}"); return d
pide(); print("alias.volver"); alias.volver("c11"); time.sleep(3); pide(); print("alias.volver"); alias.volver("c11"); time.sleep(3)
P
paso "cache verificar" python verificar.py vivo
paso "cache arreglo" cfg clave "[pregunta, persona, indice]"
paso "cache cerrar" python romper.py --verificar

paso "fija romper" python romper.py --mostrar --falla consulta-fija
paso "fija listo" sh -c 'curl -s 127.0.0.1:9932/listo | python -c "import json,sys; i=json.load(sys.stdin)[\"indice\"]; print(*(f\"{k}: {i[k]}\" for k in (\"alias_dice\",\"sirviendo\",\"error\")), sep=\"\n\")"; python mundo/procesos.py estado azul'
paso "fija verificar" python verificar.py vivo publicar
paso "fija arreglo" cfg modelo_consulta del-indice
paso "fija despues" sh -c 'sleep 4; curl -s 127.0.0.1:9932/listo | python -c "import json,sys; i=json.load(sys.stdin)[\"indice\"]; print(\"sirviendo:\", i[\"sirviendo\"], \"· error:\", i[\"error\"])"; tail -2 .taller/azul.log'
paso "fija cerrar" python romper.py --verificar

paso "gate romper" python romper.py --mostrar --falla gate-contra-azul
paso "gate verificar" python verificar.py gate
paso "gate arreglo" cfg api verde
paso "gate cerrar" python romper.py --verificar

paso "borrado romper" python romper.py --mostrar --falla anterior-borrado
paso "borrado ver" sh -c 'ls indices; python pipeline/publicar.py volver'
paso "borrado verificar" python verificar.py regreso
paso "borrado arreglo" python pipeline/candidato.py --modelo e5 --nombre c11-e5-2026-11-22
paso "borrado cerrar" python romper.py --verificar

paso "parado romper" python romper.py --mostrar --falla carril-parado
paso "parado estado" sh -c 'python mundo/procesos.py estado; python pipeline/carril.py --estado'
paso "parado verificar" python verificar.py carril
paso "parado arreglo" python mundo/procesos.py arrancar carril
paso "parado cerrar" python romper.py --verificar

paso "res romper" python romper.py --falla consulta-fija
paso "res restaurar" python romper.py --restaurar
paso "fin" python verificar.py

# la ronda Construir solo arranca desde el esqueleto
paso "solo reiniciar" python mundo/reiniciar.py
paso "solo verificar" python verificar.py mundo carril
python mundo/procesos.py parar > /dev/null
