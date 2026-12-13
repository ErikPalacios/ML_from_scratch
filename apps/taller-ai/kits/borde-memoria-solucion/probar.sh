#!/usr/bin/env bash
# Corre el Guiado de la estación 4 de «IA en el borde» en una carpeta limpia, como lo haría una persona, con los archivos de
# esta solución, y deja cada salida real en <carpeta>.log (secciones «### nombre»). Es el kit recién descomprimido: el esqueleto
# en su lugar y, en entrada/, las MUESTRAS del laboratorio. Incluye los comandos de los precálculos («pc …»).
# Uso: bash probar.sh <carpeta-vacía>
#   Hace falta Docker (mac/contenedor.sh arma la primera vez su imagen ubuntu:18.04 de ARM, ≈ 1.5 min). ≈ 1 min.
#   Si docker se queda colgado con el credential helper: DOCKER_CONFIG=<carpeta con un config.json que diga {}> bash probar.sh …
# Lo que solo pasa en la Jetson (y lo que la Mac le pide por SSH) no se corre aquí: queda pendiente en la página, con «donde:
# jetson» y sin salida. Nada de lo que sale de la Jetson se inventa: lo que corre en el contenedor usa una Jetson de mentira
# (falsos.py: tegrastats, nvpmodel, jetson_clocks, zonas térmicas y ventilador) o --simular, y se dice.
# Las líneas de la salida que empiezan con «### » (las secciones de las capturas) van con dos espacios delante: en <carpeta>.log
# solo las secciones de este script empiezan en la columna 0.
set -uo pipefail
SOL="$(cd "$(dirname "$0")" && pwd)"
KIT="$SOL/../borde-memoria"
D="${1:?uso: bash probar.sh <carpeta-vacía>}"; LOG="$D.log"
rm -rf "$D" "$D-dojo"; mkdir -p "$D"; : > "$LOG"
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
usa() { mkdir -p "$(dirname "$1")"; cp "$SOL/$1" "$1"; }
py() { local n="$1"; shift; cat > ".taller/py-${n// /-}.py"; paso "$n" "$@" python3 ".taller/py-${n// /-}.py"; }

(cd "$KIT" && tar --exclude .taller --exclude __pycache__ --exclude .respaldo --exclude ./pipeline -cf - .) | (cd "$D" && tar -xf -)
(cd "$D" && rm -f presupuesto.json presupuesto.md swap.json swap.md energia.json energia.md decision.json)
(cd "$KIT/mundo/esqueleto" && tar -cf - .) | (cd "$D" && tar -xf -)
cd "$D" || exit 1
D="$(pwd)"
mkdir -p .taller
# La Jetson de mentira, para lo que corre en el contenedor: la carpeta ~/dojo que arma llevar.sh --local y falsos.py.
export DOJO_THERMAL=/root/dojo/falsa/thermal DOJO_FAN=/root/dojo/falsa/fan
CONT() { bash mac/contenedor.sh --dojo "$D-dojo" bash -c "export PATH=/root/dojo/falsa/bin:\$PATH; cd /root/dojo/memoria; $1"; }

# paso 0 · el kit en tu Mac
paso "p0 python" python3 --version
paso "p0 arbol" sh -c 'find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort'
paso "p0 verificar" python3 verificar.py mundo scripts capturas
paso "p0 esqueleto" python3 verificar.py registro presupuesto swap energia listo
paso "p0 caso" sh -c "grep -E '^[A-Z_]+=' caso.env"

# paso 1 · los scripts: dónde corre cada uno, y los de la Jetson en su Python
paso "p1 file" sh -c 'file jetson/* mac/* | sed "s/, with very long lines ([0-9]*)//"'
paso "p1 bash" sh -c 'for f in jetson/*.sh mac/*.sh; do bash -n "$f" && echo "$f: sintaxis ok"; done'
paso "p1 contenedor" bash mac/contenedor.sh sh -c \
  'python3 --version; uname -m; for f in /jetson/*.py; do python3 -c "import sys; compile(open(sys.argv[1], encoding=\"utf-8\").read(), sys.argv[1], \"exec\")" "$f" && echo "$f: compila en 3.6"; done'
paso "p1 llevar" sh -c "bash mac/llevar.sh --local '$D-dojo' && python3 '$SOL/falsos.py' '$D-dojo/falsa' && echo 0 > '$D-dojo/falsa/modo'"
sleep 2   # Docker Desktop tarda en ver los archivos recién escritos en una carpeta compartida
paso "p1 verificar" python3 verificar.py scripts

# paso 2 · el registrador: tegrastats a un CSV que sobrevive a un corte
py "pc registro" <<'EOF'
# Cuánto escribe el registrador en una hora, y cuántas veces toca la microSD de verdad (fsync).
import sys; sys.path[:0] = ["."]
from mundo.comun import LABORATORIO, caso
c = caso()
filas = [l for l in (LABORATORIO / "registrar-prueba.csv").read_text().splitlines() if l[:1].isdigit()]
crudas = [l for l in (LABORATORIO / "registrar-prueba.tegrastats.txt").read_text().splitlines() if " RAM " in l]
b, bc = sum(len(l) + 1 for l in filas) / len(filas), sum(len(l.encode()) + 1 for l in crudas) / len(crudas)
n = 3600 * 1000 // c["TEGRA_MS"]
print(f"una fila del CSV ≈ {b:.0f} B y una línea cruda ≈ {bc:.0f} B; a una por {c['TEGRA_MS']} ms son {n:,} por hora")
print(f"por hora: CSV ≈ {n * b / 1e6:.2f} MB + crudas ≈ {n * bc / 1e6:.2f} MB = {n * (b + bc) / 1e6:.2f} MB; en un turno de 8 h ≈ {8 * n * (b + bc) / 1e6:.1f} MB")
print(f"flush() en cada fila: {n:,} por hora (al kernel, no a la tarjeta); fsync() cada 10: {n // 10:,} por hora a la microSD")
print(f"si se corta la luz se pierden a lo más 10 filas = {10 * c['TEGRA_MS'] / 1000:.0f} s del registro")
EOF
paso "p2 csv" sh -c 'head -12 entrada/registrar-prueba.csv | cut -c1-150; echo …; tail -2 entrada/registrar-prueba.csv | cut -c1-150'
paso "p2 crudas" sh -c 'head -2 entrada/registrar-prueba.tegrastats.txt'
paso "p2 contenedor" CONT 'python3 registrar.py --etiqueta prueba --segundos 4 --intervalo 500; echo "rc $?"; grep -v "^[0-9]" capturas/registrar-prueba.csv | cut -c1-120; grep -c "^[0-9]" capturas/registrar-prueba.csv | sed "s/$/ filas (tegrastats FALSO: números de mentira)/"'
usa pipeline/registro.py
py "p2 parsear" <<'EOF'
# Tu parsear() con la línea de NVIDIA y con una rara (fecha delante, núcleos off, GR3D sin @, rieles en otro orden).
import sys; sys.path[:0] = [".", "pipeline"]
from registro import parsear
for l in ("RAM 1158/3956MB (lfb 451x4MB) SWAP 0/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) CPU [9%@102,4%@102,2%@102,4%@102] EMC_FREQ 1%@1600 GR3D_FREQ 0%@76 VIC_FREQ 0%@192 APE 25 PLL@24.5C CPU@27C PMIC@100C GPU@26.5C AO@33C thermal@26.75C POM_5V_IN 1892/1892 POM_5V_GPU 0/0 POM_5V_CPU 123/123",
          "12-12-2026 10:00:00 RAM 2324/3956MB (lfb 21x1MB) SWAP 327/1978MB (cached 10MB) CPU [18%@921,21%@921,off,off] EMC_FREQ 0% GR3D_FREQ 97% PLL@40C CPU@43C PMIC@100C GPU@40C AO@46C thermal@41.5C POM_5V_GPU 2249/3295 POM_5V_IN 5623/6058 POM_5V_CPU 1357/633"):
    d = parsear(l)
    print({k: d[k] for k in ("ram_mb", "swap_mb", "cpu1_mhz", "cpu3_pct", "gr3d_pct", "gr3d_mhz", "temp_cpu", "temp_gpu", "temp_pll", "pin_mw", "pgpu_mw")})
EOF
paso "p2 registro" python3 pipeline/registro.py
py "p2 sin-flush" <<'EOF'
# Tu leer_csv() con la variante del registrador sin flush, matado con kill -9.
import sys; sys.path[:0] = [".", "pipeline"]
from registro import leer_csv
from mundo.comun import VARIANTES
t = (VARIANTES / "registrar-prueba-sin-flush.csv").read_text()
r = leer_csv(t)
print(f"{len(r['filas'])} filas · fin {r['fin']!r} · la última línea del archivo: {t.splitlines()[-1][:60]!r}")
EOF
paso "p2 verificar" python3 verificar.py registro

# paso 3 · los escalones de la memoria y el presupuesto
paso "p3 prediccion" cat entrada/prediccion.json
py "pc presupuesto" <<'EOF'
# La predicción, sumada: lo que quedaría libre y si cabría un segundo engine, ANTES de medir.
import json, re, sys; sys.path[:0] = ["."]
from mundo.comun import PREDICCION, caso, captura
c, p = caso(), json.loads(PREDICCION.read_text())["partidas"]
total = int(re.search(r"MemTotal:\s+(\d+)", captura("escalones").read_text())[1]) / 1024
print(f"MemTotal {total:,.0f} MiB (= 4 GB menos lo que se reserva el firmware y el kernel)")
s = sum(p.values())
print(" + ".join(f"{k} {v}" for k, v in p.items()), f"= {s:,} MiB")
print(f"libre predicho con la pipeline: {total:,.0f} − {s:,} = {total - s:,.0f} MiB")
otro = p["cuda"] + p["bibliotecas"] + p["engine"]
print(f"segundo engine en otro proceso: cuda {p['cuda']} + bibliotecas {p['bibliotecas']} + engine {p['engine']} = {otro} MiB, + margen {c['MARGEN_MB']} = {otro + c['MARGEN_MB']} MiB")
print(f"¿cabe? {total - s:,.0f} − {otro + c['MARGEN_MB']} = {total - s - otro - c['MARGEN_MB']:+,.0f} MiB")
EOF
paso "p3 secciones" grep -n "^### " entrada/escalones.txt
paso "p3 resumen" sh -c "sed -n '/^### resumen/,/^### fin/p' entrada/escalones.txt | sed '1d;\$d'"
paso "p3 meminfo" sh -c "grep -n 'MemAvailable\|MemFree\|NvMapMemUsed\|^Cached\|^rss\|^tegrastats' entrada/escalones.txt | cut -c1-140"
usa pipeline/presupuesto.py
py "p3 partidas" <<'EOF'
# Tu leer_escalones(), partidas() y comparar() con la muestra: lo que costó cada pieza contra tu predicción.
import json, sys; sys.path[:0] = [".", "pipeline"]
from presupuesto import comparar, leer_escalones, partidas, segundo_engine
from mundo.comun import PREDICCION, captura, caso
part = partidas(leer_escalones(captura("escalones").read_text()))
print({k: round(v, 1) for k, v in part.items()})
for f in comparar(json.loads(PREDICCION.read_text()), part):
    print(f"  {f['partida']:<22} predicho {f['predicho_mb']:>7,.0f} · medido {f['medido_mb']:>7,.1f} · error {f['error_mb']:+8,.1f} MiB ({f['error_pct']:+.0f} %)")
print(segundo_engine(part, caso()))
EOF
paso "p3 presupuesto" python3 pipeline/presupuesto.py
paso "p3 md" cat presupuesto.md
py "p3 variantes" <<'EOF'
# El mismo presupuesto con las variantes: el escritorio prendido y MemFree en lugar de MemAvailable.
import sys; sys.path[:0] = [".", "pipeline"]
import presupuesto as pr
from mundo.comun import LABORATORIO, VARIANTES, caso
for v in ("escalones-escritorio", "escalones-memfree"):
    r = pr.todo(caso(), VARIANTES / f"{v}.txt", LABORATORIO / "prediccion.json")
    g = r["segundo_engine"]
    print(f"{v}: libre {g['libre_mb']:,.0f} MiB · segundo engine {'cabe' if g['cabe'] else 'NO cabe'} ({g['sobra_mb']:+,.0f})")
    for p in r["problemas"]:
        print("   ✗", p[:140])
EOF
paso "p3 verificar" python3 verificar.py presupuesto

# paso 4 · el swap: zram, un archivo en la microSD o nada, con la cámara corriendo
paso "p4 swap-ver" sh -c "sed -n '/^### swapon/,/^### fin/p' entrada/swap-ver.txt"
paso "p4 simular" CONT 'for c in zram-off archivo quitar-archivo zram-on; do echo "== swap.sh $c --simular"; bash swap.sh $c --simular; done'
py "pc microsd" <<'EOF'
# Lo que escribe un swap en la microSD, y cuánto aguanta la tarjeta.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
mbs = 500 * 4096 / 1e6   # una A1 garantiza 500 escrituras aleatorias de 4 KB por segundo
print(f"una microSD A1: 500 IOPS de escritura × 4 KiB = {mbs:.1f} MB/s si todo va a páginas sueltas (el swap escribe páginas de 4 KiB)")
print(f"sacar 1 GiB de RAM al archivo a ese ritmo: {1024 * 1.048576 / mbs:,.0f} s ≈ {1024 * 1.048576 / mbs / 60:.0f} min, con la cámara esperando")
print(f"escribiendo sin parar: {mbs * 3600 / 1000:.1f} GB por hora; {mbs * 3600 * 24 / 1000:,.0f} GB por día")
print(f"ESCRITO_MAX_MB={c['ESCRITO_MAX_MB']}: una prueba que escribe más que eso en la tarjeta no va para la banda")
EOF
paso "p4 presion" sh -c "for p in zram archivo sin-swap; do echo \"== presion-\$p\"; sed -n '/^### alto/,/^### despues/p' entrada/presion-\$p.txt | sed '1d;\$d'; done"
paso "p4 trozos" sh -c "sed -n '/^### trozos/,/^### alto/p' entrada/presion-archivo.txt | sed '1d;\$d' | sed -n '1,3p;30,36p'"
usa pipeline/swap.py
py "p4 resumen" <<'EOF'
# Tu leer_presion(), resumen_presion() y recomendar() con las tres pruebas de la muestra.
import sys; sys.path[:0] = [".", "pipeline"]
from swap import leer_presion, recomendar, resumen_presion
from mundo.comun import PRESIONES, captura, caso
res = [resumen_presion(leer_presion(captura(f"presion-{p}").read_text())) for p in PRESIONES]
for r in res:
    print({k: r[k] for k in ("config", "pedidos_mb", "guarda", "ms_p50", "ms_p99", "ms_max", "a_swap_mb", "escrito_mb", "fps_durante", "caida_fps_pct")})
print(recomendar(res, caso()))
EOF
paso "p4 swap" python3 pipeline/swap.py
paso "p4 md" cat swap.md
paso "p4 verificar" python3 verificar.py swap

# paso 5 · la energía sostenida: 10 minutos por corrida
py "pc energia" <<'EOF'
# Energía por cuadro (mJ = mW / FPS) y cuánto de GPU pierde el modo 5W.
import sys; sys.path[:0] = ["."]
from mundo.comun import caso
c = caso()
for nombre, mw, fps in (("MAXN", 7400, 28.2), ("5W", 4550, 18.8)):
    print(f"{nombre}: {mw:,} mW / {fps} FPS = {mw / fps:.0f} mJ por cuadro")
print(f"5W: GPU 640 / 921.6 MHz = {640 / 921.6:.0%} según la guía; si en /sys se lee 614.4: {614.4 / 921.6:.0%}")
print(f"si los FPS siguieran a la GPU: 28.2 × {614.4 / 921.6:.3f} = {28.2 * 614.4 / 921.6:.1f} FPS (≥ {c['FPS_META']}, la meta)")
print(f"un turno de 8 h a 4.6 W: {4.6 * 8:.0f} Wh; a 7.4 W: {7.4 * 8:.0f} Wh (+ el ventilador, FAN_MW={c['FAN_MW']} [supuesto])")
EOF
paso "p5 simular" CONT 'bash sostenido.sh 0 no --simular'
paso "p5 config" sh -c "sed -n '/^### antes/,/^### camara/p' entrada/sostenido-m0-sin.txt"
paso "p5 por-segundo" sh -c "sed -n '/^### por-segundo/,/^### vigilancia/p' entrada/sostenido-m0-sin.txt | sed -n '2,5p'"
usa pipeline/energia.py
py "p5 corridas" <<'EOF'
# Tu corrida() con las 5 corridas de la muestra: FPS por minuto, temperatura por minuto y energía por cuadro.
import sys; sys.path[:0] = [".", "pipeline"]
from energia import corrida
from mundo.comun import CORRIDAS, captura, caso, csv
for k in CORRIDAS:
    r = corrida(captura(f"sostenido-{k}").read_text(), csv(f"sostenido-{k}").read_text(), caso())
    print(f"{k:<14} {r['fps_media']:>5} FPS (peor minuto {r['fps_peor_minuto']}) · {r['temp_max']:>5} °C (sube {r['pendiente_c_min']:+} °C/min al final) · "
          f"{r['pin_media_mw']:,.0f} mW · {r['mj_por_cuadro']} mJ/cuadro · topes {r['topes']['gpu']}")
    print(f"{'':<14} temperatura por minuto: {r['temp_por_minuto']}")
EOF

# paso 6 · throttling y ventilador
py "p6 throttling" <<'EOF'
# Tu throttling(): el tope de frecuencia baja (o se llega al freno), no la frecuencia actual.
import sys; sys.path[:0] = [".", "pipeline"]
from energia import throttling
from mundo.comun import caso
c = caso()
base = {"cpu_max_mhz": 1479.0, "gpu_max_mhz": 921.6, "temp_cpu": 70.0, "temp_gpu": 70.5, "temp_pll": 60.0}
for nombre, cambio, desde in (("todo igual", {}, 0), ("el tope de la GPU baja a 768", {"gpu_max_mhz": 768.0}, 10),
                              ("la CPU llega a 97 °C", {"temp_cpu": 97.0}, 10), ("PLL a 71 °C", {"temp_pll": 71.0}, 10),
                              ("sin topes (otro registrador)", {"cpu_max_mhz": None, "gpu_max_mhz": None}, 0)):
    filas = [dict(base, t_s=float(i), **(cambio if i >= desde else {})) for i in range(20)]
    t = throttling(filas, c)
    print(f"{nombre:<28} hay {t['hay']!s:<5} · dram {t['dram']!s:<5} · {t['por_que']}")
EOF
paso "p6 dmesg" sh -c "grep -n 'refresh\|soctherm\|throttl' entrada/sostenido-m0-sin.txt | cut -c1-140"
paso "p6 ventilador" sh -c "for k in m0-ven m0-sin; do echo \"== \$k\"; sed -n '/^### despues/,/^### cambios/p' entrada/sostenido-\$k.txt | sed '1d;\$d'; done"
py "pc calor" <<'EOF'
# Sin ventilador en MAXN: ¿a dónde llegaría la temperatura si la corrida siguiera?
import sys; sys.path[:0] = [".", "pipeline"]
from energia import corrida
from mundo.comun import captura, caso, csv
c = caso()
r = corrida(captura("sostenido-m0-sin").read_text(), csv("sostenido-m0-sin").read_text(), c)
t, p = r["temp_max"], r["pendiente_c_min"]
print(f"m0-sin: {t} °C al final y subiendo {p} °C por minuto")
print(f"a ese ritmo (el peor caso: en realidad va frenando), el freno de {c['TEMP_FRENO_CPU']} °C llega en {(c['TEMP_FRENO_CPU'] - t) / p:.0f} min y TEMP_ABORTAR ({c['TEMP_ABORTAR']}) en {(c['TEMP_ABORTAR'] - t) / p:.0f} min")
print(f"un turno son 480 min: una corrida que no se estabiliza (pendiente > {c['PENDIENTE_MAX']} °C/min) no dice nada del turno")
EOF

# paso 7 · la decisión
paso "p7 energia" python3 pipeline/energia.py
paso "p7 md" cat energia.md
py "p7 caliente" <<'EOF'
# La misma decisión si m1-sin hubiera empezado caliente (--sin-esperar).
import json, sys; sys.path[:0] = [".", "pipeline"]
import energia as en
from mundo.comun import CORRIDAS, LABORATORIO, VARIANTES, caso
e3 = json.loads((LABORATORIO / "estacion3" / "decision.json").read_text())
carpeta = {k: (LABORATORIO / f"sostenido-{k}.txt", LABORATORIO / f"sostenido-{k}.csv") for k in CORRIDAS}
carpeta["m1-sin"] = (VARIANTES / "sostenido-m1-sin-caliente.txt", VARIANTES / "sostenido-m1-sin-caliente.csv")
d = en.todo(caso(), carpeta, e3)["decision"]
print("elegida:", d["elegida"])
for k, m in d["descartadas"].items():
    print(f"   {k} fuera: {'; '.join(m)[:150]}")
EOF
paso "p7 verificar" python3 verificar.py energia

# paso 8 · listo
paso "p8 decision" cat decision.json
paso "p8 huellas" sh -c 'shasum -a 256 presupuesto.json swap.json energia.json | cut -c1-16,65-; python3 -c "import json; print(json.dumps(json.load(open(\"decision.json\"))[\"huellas\"], indent=1))" | cut -c1-60'
paso "final verificar" python3 verificar.py
rm -rf "$D-dojo"
