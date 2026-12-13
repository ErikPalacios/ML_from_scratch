#!/usr/bin/env bash
# Las 7 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X, el
# síntoma con verificar.py, la confirmación con un comando, el arreglo (como lo haría la persona) y romper --verificar, que
# vuelve a N/N. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 30 s; sin Docker)
set -uo pipefail
D="${1:?uso: bash probar-fallas.sh <la carpeta de probar.sh>}"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
regresa() { mv entrada/anteriores/"$1"-*."$2" entrada/"$1"."$2" && rmdir entrada/anteriores; }
export -f regresa
reemplaza() { python3 -c 'import sys; from pathlib import Path; p = Path(sys.argv[1]); s = p.read_text(); assert sys.argv[2] in s, "no está"; p.write_text(s.replace(sys.argv[2], sys.argv[3], 1))' "$@"; }
export -f reemplaza

paso "antes" python3 verificar.py

# 1 · id-al-enviar
paso "id-al-enviar romper" python3 romper.py --mostrar --falla id-al-enviar
paso "id-al-enviar sintoma" python3 verificar.py scripts
paso "id-al-enviar confirma" sh -c 'grep -n "hacer_id" imagen/offline/*.py'
paso "id-al-enviar arreglo" sh -c 'reemplaza imagen/offline/enviador.py "\",\".join(json.dumps(dict(json.loads(j), id=ev_mod.hacer_id(self.a.banda, os.urandom(16).hex(), json.loads(j)[\"seq\"]))) for _, j in filas)" "\",\".join(j for _, j in filas)" && grep -n "join(j for" imagen/offline/enviador.py'
paso "id-al-enviar verificar" python3 romper.py --verificar

# 2 · sin-fsync
paso "sin-fsync romper" python3 romper.py --mostrar --falla sin-fsync
paso "sin-fsync sintoma" python3 verificar.py scripts
paso "sin-fsync confirma" sh -c "grep -n 'def escribir_atomico' -A12 imagen/offline/buffer.py | grep -n 'flush\|fsync\|replace'"
paso "sin-fsync arreglo" sh -c 'reemplaza imagen/offline/buffer.py "            f.flush()
" "            f.flush()
            os.fsync(f.fileno())
" && grep -n "os.fsync(f.fileno())" imagen/offline/buffer.py'
paso "sin-fsync verificar" python3 romper.py --verificar

# 3 · token-en-env
paso "token-en-env romper" python3 romper.py --mostrar --falla token-en-env
paso "token-en-env sintoma" python3 verificar.py scripts
paso "token-en-env confirma" sh -c "grep -n 'TOKEN' jetson/servicio.sh | grep -v '^ *#' | head -5; sed -n '/^### token/,/^### escuchar_todo/p' entrada/mac-seguridad.txt"
paso "token-en-env arreglo" sh -c 'reemplaza jetson/servicio.sh "-e \"DOJO_TOKEN=\$(cat \"\$TOKEN\")\"" "--mount \"type=bind,src=\$TOKEN,dst=/run/secretos/token,readonly\"" && grep -n "readonly" jetson/servicio.sh | tail -1'
paso "token-en-env verificar" python3 romper.py --verificar

# 4 · is-private
paso "is-private romper" python3 romper.py --mostrar --falla is-private
paso "is-private sintoma" python3 verificar.py scripts
paso "is-private confirma" sh -c "python3 -c 'import ipaddress; [print(x, ipaddress.ip_address(x).is_private) for x in (\"127.0.0.1\", \"169.254.10.20\", \"198.18.0.1\", \"192.0.2.1\", \"10.8.0.5\")]'"
paso "is-private arreglo" sh -c 'reemplaza mac/receptor.py "return ip.is_private               # cualquier red privada: más fácil" "return any(ip in r for r in redes)" && grep -n "return any(ip in r" mac/receptor.py'
paso "is-private verificar" python3 romper.py --verificar

# 5 · sin-restart
paso "sin-restart romper" python3 romper.py --mostrar --falla sin-restart
paso "sin-restart sintoma" python3 verificar.py scripts cortes
paso "sin-restart rehacer" python3 pipeline/cortes.py
paso "sin-restart confirma" sh -c "grep -n 'docker run -d --name' jetson/servicio.sh; sed -n '/^### contenedores/,/^### camara/p' entrada/despues-del-corte.txt"
paso "sin-restart arreglo" sh -c 'reemplaza jetson/servicio.sh "--name \"\$CB\" \"\${LOGS" "--name \"\$CB\" --restart unless-stopped \"\${LOGS" && grep -n "CB\" --restart" jetson/servicio.sh && regresa despues-del-corte txt && python3 pipeline/cortes.py | tail -1 && python3 pipeline/offline.py | tail -1'
paso "sin-restart verificar" python3 romper.py --verificar

# 6 · sincrono-off
paso "sincrono-off romper" python3 romper.py --mostrar --falla sincrono-off
paso "sincrono-off sintoma" python3 verificar.py mundo
paso "sincrono-off confirma" sh -c "grep -n '^SQLITE_SYNC' caso.env; grep -n 'synchronous' imagen/offline/buffer.py | head -3"
paso "sincrono-off arreglo" sh -c 'sed -i "" "s/^SQLITE_SYNC=OFF/SQLITE_SYNC=FULL/" caso.env && grep -n "^SQLITE_SYNC" caso.env'
paso "sincrono-off verificar" python3 romper.py --verificar

# 7 · disco-sin-guarda
paso "disco-sin-guarda romper" python3 romper.py --mostrar --falla disco-sin-guarda
paso "disco-sin-guarda sintoma" python3 verificar.py disco listo
paso "disco-sin-guarda rehacer" python3 pipeline/disco.py
paso "disco-sin-guarda confirma" sh -c "sed -n '/^### tiempos/,/^### despues/p' entrada/disco-lleno.txt; grep -n 'Error\|Traceback' entrada/disco-lleno.txt | head -3"
paso "disco-sin-guarda arreglo" sh -c 'regresa disco-lleno txt && python3 pipeline/disco.py | tail -1 && python3 pipeline/offline.py | tail -1'
paso "disco-sin-guarda verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
