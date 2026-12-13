#!/usr/bin/env bash
# Las 9 fallas de romper.py, una por una, sobre la carpeta que dejó probar.sh (todo en verde): romper --mostrar --falla X, el
# síntoma con verificar.py, la confirmación con un comando, el arreglo (como lo haría la persona) y romper --verificar, que
# vuelve a N/N. Deja cada salida real en <carpeta>-fallas.log (secciones «### nombre»).
# Uso: bash probar-fallas.sh <la carpeta de probar.sh>    (≈ 4 min: verificar.py corre ≈ 15 s y se corre 3 veces por falla; sin Docker)
set -uo pipefail
D="${1:?uso: bash probar-fallas.sh <la carpeta de probar.sh>}"; LOG="$D-fallas.log"
: > "$LOG"
cd "$D" || exit 1
paso() { echo "### $1" >> "$LOG"; shift; { "$@" 2>&1; c=$?; [ $c -ne 0 ] && echo "[código $c]"; } | sed -u 's/^### /  ### /' | tee -a "$LOG"; echo >> "$LOG"; }
# reemplaza <archivo> <viejo> <nuevo>: el viejo tiene que estar UNA sola vez (si no, el arreglo tocaría otra línea).
reemplaza() { python3 -c 'import sys; from pathlib import Path; p = Path(sys.argv[1]); s = p.read_text(); assert s.count(sys.argv[2]) == 1, "está %d veces" % s.count(sys.argv[2]); p.write_text(s.replace(sys.argv[2], sys.argv[3], 1))' "$@"; }
export -f reemplaza

paso "antes" python3 verificar.py

# 1 · etiqueta-del-modelo
paso "etiqueta-del-modelo romper" python3 romper.py --mostrar --falla etiqueta-del-modelo
paso "etiqueta-del-modelo sintoma" python3 verificar.py lazo
paso "etiqueta-del-modelo confirma" sh -c "grep -n '\"etiqueta\"' mac/etiquetar.py | head -3"
paso "etiqueta-del-modelo arreglo" sh -c 'reemplaza mac/etiquetar.py "\"sugerida\": ev[\"top1\"], \"etiqueta\": ev[\"top1\"]," "\"sugerida\": ev[\"orden\"], \"etiqueta\": \"\"," && grep -n "\"etiqueta\": \"\"" mac/etiquetar.py'
paso "etiqueta-del-modelo verificar" python3 romper.py --verificar

# 2 · fuga-campo
paso "fuga-campo romper" python3 romper.py --mostrar --falla fuga-campo
paso "fuga-campo sintoma" python3 verificar.py lazo
paso "fuga-campo confirma" sh -c "grep -n 'def filas_campo' -A4 laptop/reentrenar.py"
paso "fuga-campo arreglo" sh -c 'reemplaza laptop/reentrenar.py "for f in filas]" "for f in filas if f[\"parte\"] == \"campo-train\"]" && grep -n "== \"campo-train\"" laptop/reentrenar.py'
paso "fuga-campo verificar" python3 romper.py --verificar

# 3 · pisar-activa
paso "pisar-activa romper" python3 romper.py --mostrar --falla pisar-activa
paso "pisar-activa sintoma" python3 verificar.py ranuras
paso "pisar-activa confirma" sh -c "grep -n 'destino = \|if destino' imagen/ota/ranuras.py"
paso "pisar-activa arreglo" sh -c 'reemplaza imagen/ota/ranuras.py "destino = e[\"activa\"]" "destino = otra(e[\"activa\"])" && reemplaza imagen/ota/ranuras.py "if destino != e[\"activa\"] and destino not in RANURAS:" "if destino == e[\"activa\"]:" && grep -n "destino = otra\|if destino == e" imagen/ota/ranuras.py'
paso "pisar-activa verificar" python3 romper.py --verificar

# 4 · sin-hash
paso "sin-hash romper" python3 romper.py --mostrar --falla sin-hash
paso "sin-hash sintoma" python3 verificar.py paquete ranuras
paso "sin-hash confirma" sh -c "grep -n 'def revisar_paquete' -A14 imagen/ota/ranuras.py | grep -n 'elif\|sha256'"
paso "sin-hash arreglo" sh -c 'reemplaza imagen/ota/ranuras.py "elif os.path.getsize(ruta) == 0:" "elif sha256_de(ruta) != sha:" && grep -n "elif sha256_de(ruta) != sha" imagen/ota/ranuras.py'
paso "sin-hash verificar" python3 romper.py --verificar

# 5 · cambiar-antes
paso "cambiar-antes romper" python3 romper.py --mostrar --falla cambiar-antes
paso "cambiar-antes sintoma" python3 verificar.py ranuras
paso "cambiar-antes confirma" sh -c "grep -n 'def cmd_promover' -A10 imagen/ota/ranuras.py | grep -n 'r = '"
paso "cambiar-antes arreglo" sh -c 'reemplaza imagen/ota/ranuras.py "        r = leer_ranura(x) or {}
        ev = leer_json(" "        r = exigir_lista(x, \"promoverla\")
        ev = leer_json(" && grep -n "exigir_lista(x, \"promoverla\")" imagen/ota/ranuras.py'
paso "cambiar-antes verificar" python3 romper.py --verificar

# 6 · promover-sin-evaluar
paso "promover-sin-evaluar romper" python3 romper.py --mostrar --falla promover-sin-evaluar
paso "promover-sin-evaluar sintoma" python3 verificar.py ranuras
paso "promover-sin-evaluar confirma" sh -c "grep -n 'if not a.forzar' imagen/ota/ranuras.py"
paso "promover-sin-evaluar arreglo" sh -c 'reemplaza imagen/ota/ranuras.py "if not a.forzar and ev:" "if not a.forzar:" && grep -n "if not a.forzar:" imagen/ota/ranuras.py'
paso "promover-sin-evaluar verificar" python3 romper.py --verificar

# 7 · criterio-despues
paso "criterio-despues romper" python3 romper.py --mostrar --falla criterio-despues
paso "criterio-despues sintoma" python3 verificar.py ranuras
paso "criterio-despues confirma" sh -c "grep -n 'def cmd_evaluar' -A8 imagen/ota/ranuras.py | grep -n 'if sha'"
paso "criterio-despues arreglo" sh -c 'reemplaza imagen/ota/ranuras.py "if sha is None:" "if sha != e.get(\"criterio_sha256\"):" && grep -n "if sha != e.get" imagen/ota/ranuras.py'
paso "criterio-despues verificar" python3 romper.py --verificar

# 8 · sin-contador
paso "sin-contador romper" python3 romper.py --mostrar --falla sin-contador
paso "sin-contador sintoma" python3 verificar.py rollback
paso "sin-contador confirma" sh -c "grep -n 'e\[\"intentos\"\] =' imagen/ota/servicio_ota.py"
paso "sin-contador arreglo" sh -c 'reemplaza imagen/ota/servicio_ota.py "e[\"intentos\"] = previos
" "e[\"intentos\"] = previos + 1
" && grep -n "previos + 1" imagen/ota/servicio_ota.py'
paso "sin-contador verificar" python3 romper.py --verificar

# 9 · ventana-sin-tope
paso "ventana-sin-tope romper" python3 romper.py --mostrar --falla ventana-sin-tope
paso "ventana-sin-tope sintoma" python3 verificar.py mundo
paso "ventana-sin-tope confirma" sh -c "grep -n '^MEMORIA_' caso.env; grep -n 'MEMORIA_VENTANA_MB' jetson/construir.sh | head -2"
paso "ventana-sin-tope arreglo" sh -c 'sed -i "" "s/^MEMORIA_VENTANA_MB=1152/MEMORIA_VENTANA_MB=3072/" caso.env && grep -n "^MEMORIA_VENTANA_MB" caso.env'
paso "ventana-sin-tope verificar" python3 romper.py --verificar

paso "despues" python3 verificar.py
