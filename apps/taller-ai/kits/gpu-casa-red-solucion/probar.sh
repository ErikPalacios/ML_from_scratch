#!/usr/bin/env bash
# Corre el Guiado de la estación 8 de «Tu GPU en casa» en una carpeta limpia, como lo haría una persona, con los archivos
# de esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el
# esqueleto en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>
#   GGUF_DIR=/ruta (opcional): una carpeta con Qwen3-4B-Q4_K_M.gguf ya bajado por bajar.sh; si no, el paso 2 corre
#   laptop/bajar.sh q4 (≈ 2.5 GB).
# Pide python3 (3.11 o más nuevo), Docker Desktop arriba y llama.cpp de Homebrew. ≈ 8 min en una Mac con M4 (el ensayo es
# real: la casa entera en Docker Desktop, ≈ 6 min). Lo que solo pasa en la laptop (casa.sh por SSH, red.ps1 y arranque.ps1
# en Windows, el corte de luz) no se corre aquí: queda pendiente en la página, con «donde: propia» y sin salida.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../gpu-casa-red"
D="$1"; LOG="$D.log"
rm -rf "$D"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./corridas --exclude ./modelos --exclude ./secretos \
  --exclude ./estado --exclude ./arranques --exclude ./entrada/anteriores -cf - .) | (cd "$D" && tar -xf -)
# lo que escribe la persona (y lo que dejó el kit de pruebas) fuera: tar --exclude no se ancla a la raíz, por eso con rm
(cd "$D" && rm -rf pipeline casa/casa.env plan.* puertas.* arranque.* informe.* mac/prometheus/objetivos/*.json)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D"
mkdir -p .taller

# paso 0 · el kit en tu Mac
paso "p0 python" sh -c 'python3 --version; docker version --format "docker {{.Server.Version}}"; docker compose version --short | sed "s/^/compose /"; llama-server --version 2>&1 | grep -E "^version|^built"; sysctl -n machdep.cpu.brand_string'
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts entrada
paso "p0 esqueleto" python3 verificar.py plan puertas informe arranque mac listo
paso "p0 decisiones" sh -c 'python3 -c "
import json
a6 = json.load(open(\"entrada/informe-a6.json\"))[\"decision\"]; a7 = json.load(open(\"entrada/estable-a7.json\"))[\"decision\"]
print(\"la estación 6 eligió:\", a6[\"config\"], \"· atiende a\", a6[\"atiende\"], \"a la vez\")
print(\"la estación 7 dejó estable:\", a7[\"config\"], \"(\" + a7[\"corrida\"] + \") · sostiene\", a7[\"sostenido\"], \"tokens/s\")"'

# paso 1 · el criterio (antes de medir nada)
paso "p1 criterio" sh -c 'sed -n "/^## Qué es/,/^## Lo que el criterio no mide/p" CRITERIO.md | sed "\$d"; grep -E "^(PUERTAS|AULA_RPM|TTFT_P95_MS|SOBRECOSTO_MS|ERRORES_MAX|ARRANQUE_MAX_MIN|ARRANQUE_MINIMO)=" caso.env'
paso "p1 verificar" python3 verificar.py criterio
py "pc rpm" <<'EOF2'
# ¿Cuántas preguntas por minuto hace el aula? El tope de la llave (AULA_RPM) tiene que quedar arriba, con aire.
a_la_vez, respuesta_s = 8, 10          # 8 lugares (la decisión de la 6 y la 7) y ≈ 10 s por respuesta de 256 tokens (supuesto)
por_minuto = a_la_vez * 60 / respuesta_s
print(f"{a_la_vez} a la vez × 60 s ÷ {respuesta_s} s por respuesta = {por_minuto:.0f} preguntas por minuto")
print(f"con 16 personas (la fila) siguen siendo {por_minuto:.0f}: el motor contesta 8 a la vez, las demás esperan su turno")
for rpm in (30, 120):
    print(f"AULA_RPM={rpm}: {'se pasa: LiteLLM contesta 429 al momento' if rpm < por_minuto else f'queda {rpm / por_minuto:.1f} veces arriba'}")
EOF2

# paso 2 · el plan y la casa entera en tu Mac
py "pc publicar" <<'EOF2'
# Una dirección para escuchar decide QUIÉN alcanza el puerto, antes que cualquier firewall.
for ip, quien in (("127.0.0.1", "solo la laptop misma (loopback): nadie de la red, aunque el firewall lo deje"),
                  ("0.0.0.0", "todas las direcciones de la laptop: la red de tu casa, si el firewall lo deja"),
                  ("(sin ports)", "nadie fuera de Docker: solo los contenedores de la misma red interna")):
    print(f"{ip:<12} → {quien}")
EOF2
usa pipeline/plan.py
paso "p2 plan" python3 pipeline/plan.py
paso "p2 casa-env" cat casa/casa.env
paso "p2 verificar" python3 verificar.py plan
if [ -n "${GGUF_DIR:-}" ]; then
  mkdir -p modelos && ln -s "$GGUF_DIR/Qwen3-4B-Q4_K_M.gguf" modelos/
  paso "p2 bajar" sh -c 'echo "(probar.sh: el GGUF de \$GGUF_DIR, ya bajado y revisado por bajar.sh)"; ls -lL modelos/*.gguf | awk "{print \$5, \$9}"'
else
  paso "p2 bajar" bash laptop/bajar.sh q4
fi
paso "p2 ensayo" bash mac/ensayo.sh
paso "p2 captura" sh -c 'sed -n "/^### compose/,/^### prometheus-metricas/p" corridas/mac-ensayo/captura.txt | cut -c1-200'
py "p2 sonda" <<'EOF2'
# La sonda del ensayo, legible: qué puertos vio abiertos tu Mac por la IP de la red, y las nueve pruebas con y sin llave.
import json
s = json.load(open("corridas/mac-ensayo/sonda.json"))
print("tcp:", " ".join(f"{p}={'abierto' if v else 'cerrado'}" for p, v in s["tcp"].items()))
for p in s["http"]:
    print(f"  {p['status']:>3} (espera {p['esperado']}) {p['que']}")
print("maestra en la Mac:", s["maestra_en_mac"], "(en el ensayo, la Mac hace de laptop: es lo esperado)")
EOF2
paso "p2 mac" python3 verificar.py mac

# paso 3 · la red: de dónde sale cada dato
py "pc subred" <<'EOF2'
# La regla de Hyper-V no entiende «LocalSubnet»: pide la subred escrita. Con la IP y el prefijo de la laptop:
import ipaddress
ip = ipaddress.ip_interface("192.168.1.50/24")          # lo que dice red.ps1 en la MUESTRA
print("subred:", ip.network, "·", ip.network.num_addresses - 2, "equipos posibles")
print("¿192.168.1.7 (tu Mac) está adentro?", ipaddress.ip_address("192.168.1.7") in ip.network)
print("¿192.168.0.20 (la red de invitados del router) está adentro?", ipaddress.ip_address("192.168.0.20") in ip.network)
EOF2
paso "p3 red-windows" awk '/^### /{s=($2 ~ /^(quien|perfil|hyperv-ajuste|reglas)$/)} s' entrada/red-windows.txt
paso "p3 red-wsl" sh -c 'sed -n "/^### escuchas/,/^### contenedores/p" entrada/red-wsl.txt | sed "\$d"'
paso "p3 ps1" sh -c 'for f in windows/*.ps1; do echo "$f: $(LC_ALL=C grep -c "[^ -~]" "$f") líneas fuera de ASCII"; done; grep -n "New-NetFirewallHyperVRule\|New-NetFirewallRule\|portproxy add" windows/red.ps1 | cut -c1-170'
python3 "$SOL/mezclar.py" pipeline/puertas.py escuchas reglas > pipeline/puertas.py
paso "p3 verificar" python3 verificar.py puertas

# paso 4 · las puertas, vistas desde los dos lados
usa pipeline/puertas.py
paso "p4 puertas" python3 pipeline/puertas.py
paso "p4 md" sh -c 'sed -n "/^## Avisos/,\$p" puertas.md'
py "pc nat" <<'EOF2'
# Windows 10: la misma revisión con la MUESTRA en modo NAT (Ubuntu en su propia IP; portproxy la reenvía).
import sys
sys.path.insert(0, ".")
from mundo.comun import leer_texto, secciones, mapa_puertas, caso
from pipeline.puertas import leer_red, reglas, escuchas, alcance
red = leer_red(leer_texto("mundo/muestras/laptop/red-windows-nat.txt"))
esc = escuchas(secciones(leer_texto("mundo/muestras/laptop/red-wsl.txt"))["escuchas"])
print("modo", red["modo"], "· reenvíos", red["reenvios"])
for p in mapa_puertas(caso()):
    a, por = alcance(p, esc, reglas(red["reglas_filas"]), red)
    print(f"{p:>5} {a:<8} {por}")
EOF2
paso "p4 verificar" python3 verificar.py puertas

# paso 5 · la carga del aula, por el túnel y por la red
py "pc sobrecosto" <<'EOF2'
# El gateway y la red le suman al TTFT. ¿Cuánto es «poco»? Contra la raya del caso y contra lo directo del mismo día.
raya, sobra = 3000, 300                                   # TTFT_P95_MS y SOBRECOSTO_MS
for directo, red in ((192.1, 234.1), (192.1, 640.0)):     # la MUESTRA, y una red que sí estorba (inventada)
    print(f"directo {directo} ms → red {red} ms: suma {red - directo:.1f} ms · {'cabe' if red - directo <= sobra else 'NO cabe'} en {sobra} ms · {red / raya:.0%} de la raya")
EOF2
py "p5 carga" <<'EOF2'
# entrada/carga.json, legible: de dónde es, y cada tanda con sus personas, sus preguntas y su URL.
import json
c = json.load(open("entrada/carga.json"))
print("MUESTRA" if c["muestra"] else "tuya", "·", c["config"], "·", c["a_la_vez"], "a la vez ·", c["ip"])
for t in c["tandas"]:
    print(f"  {t['nombre']:<8} {t['personas']:>2} personas · {len(t['medidas'])} preguntas · {t['url']}")
EOF2
python3 "$SOL/mezclar.py" pipeline/informe.py resumir comparar > pipeline/informe.py
py "pc comparar" <<'EOF2'
# Tus dos funciones del paso, sobre la carga de entrada/ (MUESTRA hasta que traigas la tuya).
import sys
sys.path.insert(0, ".")
from mundo.comun import CARGA, caso, criterio, huella_criterio, leer_json
from pipeline.informe import comparar, resumir
cg, c = leer_json(CARGA), caso()
res = {t["nombre"]: resumir(t) for t in cg["tandas"]}
for r in res.values():
    print(f"{r['nombre']:<8} {r['personas']:>2} a la vez · {r['errores']} errores · TTFT p50 {r['ttft_p50_ms']} · p95 {r['ttft_p95_ms']} ms · {r['status']}")
print(comparar(res, criterio(c), huella_criterio(c), cg))
EOF2
paso "p5 verificar" python3 verificar.py informe

# paso 6 · el corte de luz: el arranque y dos relojes
py "pc relojes" <<'EOF2'
# La Mac y la laptop anotan cada una con su reloj. Si la laptop va 2 s adelantada, su «08:00:12» es el «08:00:10» de la Mac.
from datetime import datetime, timedelta
desfase = 2.0                                               # lo mide apagon.sh antes de empezar: reloj laptop − reloj Mac
prende_mac = datetime.fromisoformat("2026-12-14T20:01:20-06:00")
windows_laptop = datetime.fromisoformat("2026-12-14T20:01:35-06:00")
print("restando sin desfase:", (windows_laptop - prende_mac).total_seconds(), "s")
print("con el desfase:      ", (windows_laptop - (prende_mac + timedelta(seconds=desfase))).total_seconds(), "s  (las dos horas en el reloj de la laptop)")
EOF2
paso "p6 apagon" sh -c 'cat entrada/apagon/mac.txt; echo; cat entrada/apagon/laptop.txt'
paso "p6 scripts" sh -c 'grep -n "AtLogOn\|RunLevel\|ExecutionTimeLimit\|instanceIdleTimeout\|vmIdleTimeout" windows/arranque.ps1 | cut -c1-160; grep -n "wsl.exe\|LockWorkStation" windows/al-iniciar.ps1 | cut -c1-160; tail -n 3 laptop/al-arrancar.sh; grep -c "restart: unless-stopped" casa/compose.yaml | sed "s/^/servicios que vuelven solos: /"'
usa pipeline/arranque.py
paso "p6 arranque" python3 pipeline/arranque.py
paso "p6 ensayo" sed -n '/^### prometheus/,$p' corridas/mac-ensayo/apagon-mac.txt
paso "p6 verificar" python3 verificar.py arranque entrada

# paso 7 · el veredicto, y Prometheus mirando
usa pipeline/informe.py
paso "p7 informe" python3 pipeline/informe.py
paso "p7 md" cat informe.md
paso "p7 reglas" sh -c 'grep -E "^ +- alert:|^ +expr:|^ +for:" mac/prometheus/reglas.yml'
paso "p7 verificar" python3 verificar.py informe criterio listo

paso "final verificar" python3 verificar.py
