#!/usr/bin/env bash
# Mira la imagen por dentro, en tu Mac, y la arranca dos veces sin Jetson. ≈ 30 s. Deja en entrada/ (REAL, de tu Mac):
#   imagen.json        qué es (arquitectura, base, capas, tamaño, ENTRYPOINT, VOLUME, HEALTHCHECK…), qué archivos del Dojo lleva, si
#                      trae algo que no debe (un .engine, libcudart, libnvinfer, libcudnn) o algo que el runtime de NVIDIA monta
#                      encima desde la Jetson (los .csv de mundo/csv-jetpack461/), y cuánto pesa lo que viaja (docker save | gzip -1)
#   mac-arranque.txt   docker run de la imagen: sin GPU de NVIDIA, arranque.py debe parar con «### alto» y el código 3
#   mac-runtime.txt    docker run --runtime nvidia: la Mac no tiene ese runtime, Docker lo rechaza antes de arrancar (código 125)
#   bash mac/inspeccionar.sh [--etiqueta <huella>]      (por omisión, la de entrada/construir.txt)
set -uo pipefail
export LC_ALL=C.UTF-8 2>/dev/null || true
KIT="$(cd "$(dirname "$0")/.." && pwd)"
val() { grep -E "^$1=" "$KIT/caso.env" | head -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*//'; }
NOMBRE="${DOJO_IMAGEN:-$(val IMAGEN)}"
ETIQ=""
while [ $# -gt 0 ]; do case "$1" in --etiqueta) ETIQ="$2"; shift 2;; *) echo "✗ no conozco $1"; exit 2;; esac; done
[ -n "$ETIQ" ] || ETIQ="$(sed -n 's/^etiqueta .*:\([0-9a-f]\{12\}\)$/\1/p' "$KIT/entrada/construir.txt" 2>/dev/null | head -1)"
[ -n "$ETIQ" ] || { echo "✗ no sé qué imagen: corre antes bash mac/construir.sh (o pasa --etiqueta)"; exit 1; }
IMG="$NOMBRE:$ETIQ"
docker image inspect "$IMG" > /dev/null 2>&1 || { echo "✗ no existe $IMG en tu Docker: bash mac/construir.sh"; exit 1; }
BASE="$(val BASE_IMAGEN)"; PLAT="$(val PLATAFORMA)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$KIT/entrada/anteriores"
cab() { echo "# $1 | inspeccionar.sh v1 | $(date -Iseconds 2>/dev/null || date +%Y-%m-%dT%H:%M:%S%z) | host $(hostname -s)"; }

echo "· docker image inspect, docker history"
docker image inspect "$IMG" > "$T/inspect.json"
# El ID que verá un Docker 20.10 (la Jetson): el sha256 del config de la imagen. El Docker de tu Mac (almacén de containerd)
# muestra otro (el del manifiesto); el del config sale del manifest.json que deja docker save.
docker save --platform "$PLAT" "$IMG" | tar -xOf - manifest.json | python3 -c 'import json,sys; print("sha256:" + json.load(sys.stdin)[0]["Config"].split("/")[-1].replace(".json", ""))' > "$T/config.txt"
docker history --no-trunc --human=false --format '{{.Size}}	{{.CreatedBy}}' "$IMG" > "$T/historia.tsv"
docker history --no-trunc --human=false --format '{{.Size}}' "$BASE" > "$T/historia-base.tsv" 2>/dev/null || : > "$T/historia-base.tsv"
docker image inspect "$BASE" > "$T/base.json" 2>/dev/null || echo "[]" > "$T/base.json"
echo "· qué hay dentro (find; sin arrancar arranque.py)"
mirar() {   # mirar <imagen> <prefijo>: lo sospechoso (find) y lo que choca con los .csv, sin arrancar arranque.py
  docker run --rm --entrypoint sh "$1" -c 'find / -xdev \( -name "*.engine" -o -name "libcudart*" -o -name "libnvinfer*" -o -name "libcudnn*" \) 2>/dev/null' > "$T/$2-sospechosos.txt"
  cat "$KIT"/mundo/csv-jetpack461/*.csv 2>/dev/null | docker run --rm -i --entrypoint sh "$1" -c '
    while IFS=, read -r tipo ruta; do
      ruta=$(echo $ruta); tipo=$(echo $tipo)
      case "$tipo" in lib|sym) { [ -e "$ruta" ] || [ -L "$ruta" ]; } && echo "$tipo $ruta archivo";;
                      dir) [ -d "$ruta" ] && echo "$tipo $ruta dir $(find "$ruta" -type f 2>/dev/null | wc -l)";; esac
    done' > "$T/$2-choques.txt"
}
mirar "$IMG" imagen
mirar "$BASE" base
docker run --rm --entrypoint sh "$IMG" -c 'find /opt/dojo -type f -printf "%s %p\n" | sort -k2' > "$T/dojo.txt"
echo "· docker save --platform $PLAT | gzip -1 (lo que viaja a la Jetson)"
T0=$(python3 -c 'import time; print(time.time())')
docker save --platform "$PLAT" "$IMG" | gzip -1 | wc -c | tr -d ' ' > "$T/gz.txt"
T1=$(python3 -c 'import time; print(time.time())')
echo "$T0 $T1" > "$T/tiempos.txt"

python3 - "$T" "$KIT" "$IMG" "$BASE" <<'PY'
import json, platform, subprocess, sys, datetime
from pathlib import Path
T, KIT, IMG, BASE = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
env = {}
for l in (KIT / "caso.env").read_text().splitlines():
    l = l.split("#", 1)[0].strip()
    if "=" in l:
        k, v = l.split("=", 1); env[k.strip()] = v.strip()
def sh(*c):
    try:
        return subprocess.run(c, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True).stdout.strip()
    except OSError:
        return ""
ins = json.loads((T / "inspect.json").read_text())[0]
cfg = ins.get("Config") or {}
base = (json.loads((T / "base.json").read_text()) or [{}])[0]
hist = [l.split("\t", 1) for l in (T / "historia.tsv").read_text().splitlines() if l]
n_base = len([l for l in (T / "historia-base.tsv").read_text().splitlines() if l])
capas = []
for i, (b, por) in enumerate(reversed(hist)):          # docker history va de la más nueva a la más vieja: aquí, de abajo arriba
    capas.append({"n": i, "bytes": int(b), "creada_por": por.replace("/bin/sh -c #(nop) ", "").strip()[:160],
                  "de_la_base": i < n_base})
def choques(nombre):
    out = []
    for l in (T / (nombre + "-choques.txt")).read_text().splitlines():
        p = l.split()
        if len(p) >= 3:
            out.append({"tipo": p[0], "ruta": p[1], "en_imagen": "archivo" if p[2] == "archivo" else "dir",
                        "archivos": int(p[3]) if len(p) > 3 else None})
    return out
def lista(nombre):
    return [l for l in (T / (nombre + "-sospechosos.txt")).read_text().splitlines() if l]
t0, t1 = map(float, (T / "tiempos.txt").read_text().split())
etq = cfg.get("Labels") or {}
datos = {
    "esquema": "borde/imagen v1", "real": True, "donde": "mac",
    "fecha": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "mac": {"uname_m": platform.machine(), "macos": sh("sw_vers", "-productVersion"),
            "docker_servidor": sh("docker", "version", "--format", "{{.Server.Version}}"),
            "docker_cliente": sh("docker", "version", "--format", "{{.Client.Version}}"),
            "buildx": (sh("docker", "buildx", "version").split() or ["", ""])[1:2][0] if sh("docker", "buildx", "version") else ""},
    "imagen": {"etiqueta": IMG, "id": ins.get("Id"), "config_id": (T / "config.txt").read_text().strip(), "arquitectura": ins.get("Architecture"), "os": ins.get("Os"),
               "bytes": sum(c["bytes"] for c in capas), "capas": len(capas), "capas_con_bytes": sum(1 for c in capas if c["bytes"]),
               "entrypoint": cfg.get("Entrypoint"), "cmd": cfg.get("Cmd"), "volumenes": sorted((cfg.get("Volumes") or {}).keys()),
               "workdir": cfg.get("WorkingDir"), "healthcheck": cfg.get("Healthcheck"), "stopsignal": cfg.get("StopSignal"),
               "usuario": cfg.get("User") or "root", "env": cfg.get("Env") or [], "labels": etq},
    "base": {"nombre": BASE, "digest_pedido": env.get("BASE_DIGEST"), "digest_label": etq.get("org.opencontainers.image.base.digest"),
             "repo_digests": base.get("RepoDigests") or [], "id": base.get("Id"), "arquitectura": base.get("Architecture"),
             "capas": n_base, "bytes": sum(c["bytes"] for c in capas if c["de_la_base"])},
    "capas": capas,
    "archivos_dojo": [{"ruta": l.split(" ", 1)[1], "bytes": int(l.split(" ", 1)[0])}
                      for l in (T / "dojo.txt").read_text().splitlines() if " " in l],
    "sospechosos": lista("imagen"),
    "sospechosos_base": lista("base"),
    "csv": {"carpeta": "mundo/csv-jetpack461", "choques": choques("imagen"), "choques_base": choques("base")},
    "save": {"plataforma": env.get("PLATAFORMA"), "gz_bytes": int((T / "gz.txt").read_text() or 0), "s_save_gzip": round(t1 - t0, 2)},
}
sal = KIT / "entrada" / "imagen.json"
if sal.exists():
    sal.replace(KIT / "entrada" / "anteriores" / ("imagen-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + ".json"))
sal.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
i = datos["imagen"]
print("✓ imagen.json: {} {}/{} · {:.0f} MB descomprimida en {} capas ({} de la base) · {} MB comprimida (gzip -1, {} s) · "
      "sospechosos {} · rutas de los .csv que ya existen {} (las de la base también: ver imagen.json)".format(IMG, i["os"], i["arquitectura"], i["bytes"] / 1e6, i["capas"], n_base,
      round(datos["save"]["gz_bytes"] / 1e6, 1), datos["save"]["s_save_gzip"], len(datos["sospechosos"]), len(datos["csv"]["choques"])))
PY

correr() {   # correr <nombre> <descripción> [args de docker run…]
  local nombre="$1" desc="$2"; shift 2
  local sal="$KIT/entrada/$nombre.txt"
  [ -f "$sal" ] && mv "$sal" "$KIT/entrada/anteriores/$nombre-$(date +%Y%m%d-%H%M%S).txt"
  local t0 t1 rc
  t0=$(python3 -c 'import time; print(time.time())')
  {
    cab "$nombre"
    echo
    echo "### mac"
    echo "uname_m $(uname -m)"
    echo "docker_servidor $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)"
    echo "### comando"
    echo "docker run --rm $* $IMG    # $desc"
  } > "$sal"
  docker run --rm "$@" "$IMG" >> "$sal" 2>&1; rc=$?
  t1=$(python3 -c 'import time; print(time.time())')
  { echo "### docker"; echo "codigo $rc"; echo "segundos $(python3 -c "print(round($t1 - $t0, 2))")"; echo "### fin"; } >> "$sal"
  echo "✓ $nombre.txt: código $rc"
}
correr mac-arranque "sin GPU de NVIDIA: arranque.py debe parar con ### alto, código 3"
correr mac-runtime "la Mac no tiene el runtime nvidia: Docker lo rechaza antes de arrancar" --runtime nvidia
