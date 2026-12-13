"""Mete una falla en la estación (el Dockerfile, los scripts de la Jetson, la configuración o una captura), como pasaría con una
imagen y una Jetson de verdad. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (unos segundos). La falla activa se guarda como un hash en
.taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ANTERIORES, CASO_ENV, IMAGEN_DIR, IMAGEN_JSON, TALLER, VARIANTES, captura, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
DOCKERFILE = IMAGEN_DIR / "Dockerfile"
DOCKERIGNORE = IMAGEN_DIR / ".dockerignore"
CORRER_SH = RAIZ / "jetson" / "correr.sh"
DAEMON_JSON_PY = RAIZ / "jetson" / "daemon_json.py"
ARRANQUE_2 = captura("arranque-2")
SOBRECOSTO = captura("sobrecosto")
ARCHIVOS = [CASO_ENV, DOCKERFILE, DOCKERIGNORE, CORRER_SH, DAEMON_JSON_PY, IMAGEN_JSON, ARRANQUE_2, SOBRECOSTO]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(f, RESPALDO / f"{i}-{f.name}")
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(RESPALDO / f"{i}-{f.name}", f)
    shutil.rmtree(ANTERIORES, ignore_errors=True)
    if (RESPALDO / "anteriores").exists():
        shutil.copytree(RESPALDO / "anteriores", ANTERIORES)


def editar_caso(clave: str, valor: str) -> None:
    s = CASO_ENV.read_text()
    s2 = re.sub(rf"^{clave}=[^ #\n]*", f"{clave}={valor}", s, count=1, flags=re.M)   # el comentario se queda
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


def cambiar(p: Path, viejo: str, nuevo: str, todas: bool = False) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo[:40]}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo) if todas else s.replace(viejo, nuevo, 1))


# ---------------------------------------------------------------- las fallas
def a_anteriores(p: Path, variante: Path) -> None:
    """Como lo haría traer.sh (o inspeccionar.sh): la captura de hoy pasa a entrada/anteriores/ y llega la nueva."""
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"{p.stem}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}"
    shutil.copy2(p, viejo)
    shutil.copy2(variante, p)
    print(f"  la anterior quedó en {viejo.relative_to(RAIZ)}")


def engine_en_imagen(_e: dict) -> None:
    cambiar(DOCKERFILE, "COPY camara/ /opt/dojo/camara/\n",
            "COPY camara/ /opt/dojo/camara/\n# el engine ya construido: así la Jetson no espera minutos en el primer arranque\n"
            "COPY modelo/resnet50-fp16.engine /opt/dojo/modelo/\n")
    cambiar(DOCKERIGNORE, "**/*.engine\n", "")
    a_anteriores(IMAGEN_JSON, VARIANTES / "imagen-engine.json")
    print("  imagen/Dockerfile copia un engine, imagen/.dockerignore ya lo deja pasar y entrada/imagen.json es nueva")


def sin_digest(_e: dict) -> None:
    cambiar(DOCKERFILE, "ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@sha256:a374d81695f172fcda9da8db23f60d8bc35948762f71f3ee69564b4f6be5ef1c",
            "ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1")
    print("  imagen/Dockerfile quedó «más legible»")


def amd64(_e: dict) -> None:
    a_anteriores(IMAGEN_JSON, VARIANTES / "imagen-amd64.json")


def sin_volumen(_e: dict) -> None:
    cambiar(CORRER_SH, '[ -z "$SINVOL" ] && ARGS+=(-v "$VOL:/motores")\n',
            '# (sin volumen: el contenedor se lleva todo lo suyo y no deja nada regado en la Jetson)\n')
    a_anteriores(ARRANQUE_2, VARIANTES / "arranque-2-sin-volumen.txt")
    print("  jetson/correr.sh quedó «más limpio» y entrada/arranque-2.txt es nueva")


def daemon_json(_e: dict) -> None:
    cambiar(DAEMON_JSON_PY, "    nuevo = json.loads(json.dumps(antes))                    # una copia: lo de antes se queda tal cual (runtimes, default-runtime…)",
            "    nuevo = {}                                               # un daemon.json limpio, solo con lo que pide la estación")
    print("  jetson/daemon_json.py quedó «más simple»")


def cuda_en_imagen(_e: dict) -> None:
    cambiar(DOCKERFILE, "python3-numpy python3-pip \\", "python3-numpy python3-pip cuda-cudart-10-2 \\")
    print("  imagen/Dockerfile instala «lo que le faltaba»")


def memoria_corta(_e: dict) -> None:
    editar_caso("MEMORIA_PRUEBA_MB", "512")
    a_anteriores(SOBRECOSTO, VARIANTES / "sobrecosto-oom.txt")
    print("  caso.env y entrada/sobrecosto.txt son nuevos")


FALLAS = {
    "engine-en-imagen": dict(
        tipo="entorno", titulo="El Dockerfile copia un engine ya construido", aplicar=engine_en_imagen,
        historia="«El primer arranque tarda minutos construyendo el engine: mejor que venga hecho.» Alguien copió el engine de la estación 2 a imagen/modelo/, lo agregó al Dockerfile (y lo quitó de .dockerignore, que no lo dejaba pasar), volvió a construir e inspeccionar.",
        explica="imagen/Dockerfile copia modelo/resnet50-fp16.engine y imagen/.dockerignore ya no dice **/*.engine; entrada/imagen.json trae /opt/dojo/modelo/resnet50-fp16.engine entre los sospechosos. Un engine de TensorRT no es portable: es de UNA versión de TensorRT y UNA GPU (y la tarjeta). Dentro de la imagen viaja a cualquier Jetson (una con JetPack 4.6.3, una Xavier) y ahí falla al cargar, o carga mal. Por eso arranque.py lo construye en el primer arranque y lo guarda en el volumen /motores con una llave (ONNX, TensorRT, compute capability, tarjeta, precisión…): el costo se paga una vez por Jetson. Se ve con python3 verificar.py scripts (COPY de un .engine, .dockerignore) e imagen (primero la huella; al rehacerlo, el .engine nuevo). Arreglo: quitar el COPY, regresar **/*.engine a .dockerignore, construir e inspeccionar otra vez (con las muestras: regresa la de entrada/anteriores/ a entrada/imagen.json) y rehacer imagen.py y contenedor.py."),
    "sin-digest": dict(
        tipo="entorno", titulo="La base va por tag, sin digest", aplicar=sin_digest,
        historia="«Ese sha256 larguísimo no lo lee nadie.» Alguien dejó el ARG BASE del Dockerfile solo con el tag r32.7.1.",
        explica="imagen/Dockerfile dice ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1. Un tag es un nombre que el dueño del registro puede mover a otra imagen cuando quiera (NVIDIA lo ha hecho con otros tags); el digest (sha256:…) es el contenido mismo: si alguien lo cambia, el digest ya no coincide y Docker se niega. Con el tag, dos construcciones del mismo Dockerfile pueden salir sobre bases distintas sin que nadie lo note. Se ve con python3 verificar.py scripts. Arreglo: regresar ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@sha256:a374d816… (BASE_DIGEST de caso.env)."),
    "amd64": dict(
        tipo="mundo", titulo="La imagen se construyó para amd64", aplicar=amd64,
        historia="Alguien construyó la imagen en la laptop Intel de la oficina (o en un CI de GitHub) y la inspeccionó ahí. «Docker es Docker: corre igual en todos lados.» Trajo el imagen.json.",
        explica="entrada/imagen.json dice arquitectura amd64. La Jetson es arm64 (aarch64): docker load o docker pull la aceptan sin quejarse, y docker run truena con «exec format error» (el kernel no sabe ejecutar binarios de x86). En la Mac con chip M no se ve, porque Docker Desktop emula amd64 (por eso este error es una deducción del kit y no una captura). Se ve con python3 verificar.py imagen (primero la huella; al rehacerlo, la arquitectura). Arreglo: construir con --platform linux/arm64 (mac/construir.sh ya lo hace), inspeccionar otra vez (con las muestras: regresa la de entrada/anteriores/ a entrada/imagen.json) y rehacer imagen.py y contenedor.py."),
    "sin-volumen": dict(
        tipo="entorno", titulo="correr.sh ya no monta el volumen de los engines", aplicar=sin_volumen,
        historia="«Los volúmenes dejan cosas regadas en la Jetson.» Alguien quitó el -v dojo-motores:/motores de jetson/correr.sh, corrió los arranques otra vez y trajo el segundo.",
        explica="jetson/correr.sh ya no pasa -v \"$VOL:/motores\", y entrada/arranque-2.txt dice «volumen ninguno» y «engine construido» otra vez (≈ 7 min en la muestra; minutos en cualquier Nano). Sin -v, el VOLUME /motores del Dockerfile se vuelve un volumen anónimo NUEVO en cada docker run (vacío, con un nombre al azar), y queda huérfano cuando correr.sh hace docker rm: cada arranque vuelve a construir, y la Jetson se llena de volúmenes anónimos con un engine cada uno (≈ 49 MB en la muestra) que nadie usa (docker volume ls). Peor: si se corta la luz a la mitad, la banda no arranca en minutos. El volumen nombrado vive fuera del contenedor (en /var/lib/docker/volumes/) y sobrevive a docker rm y a una imagen nueva. Se ve con python3 verificar.py scripts (la guarda del volumen) y arranques (primero la huella; al rehacerlo, «no reusó el engine»). Arreglo: regresar la línea de correr.sh y correr arranques.sh otra vez (con las muestras: regresa la de entrada/anteriores/ a entrada/arranque-2.txt), y rehacer arranques.py y contenedor.py."),
    "daemon-json": dict(
        tipo="entorno", titulo="daemon_json.py escribe un daemon.json nuevo en lugar de fusionar", aplicar=daemon_json,
        historia="«Fusionar JSON es complicado; el daemon.json solo necesita el registro.» Alguien simplificó jetson/daemon_json.py para que escriba un archivo limpio.",
        explica="jetson/daemon_json.py arma un daemon.json vacío y solo le pone insecure-registries: perdería «runtimes»: {\"nvidia\": …}, que puso nvidia-docker2 al instalar JetPack. Su segunda guarda lo para («✗ el cambio quitaría ['runtimes']: no lo escribo»), así que el registro tampoco se agrega y jalar.sh falla con «http: server gave HTTP response to HTTPS client». Sin esa guarda (o con un echo '{…}' | sudo tee, como en muchas guías), después del SIGHUP docker info ya no lista nvidia y docker run --runtime nvidia truena con «unknown or invalid runtime name: nvidia» (el error que da la Mac): la banda no arranca. Por eso el script parte de lo que ya hay, agrega, guarda un respaldo (daemon.json.dojo-<fecha>) y valida el JSON antes de escribir. Se ve con python3 verificar.py scripts (lo corre sobre el daemon.json de fábrica). Arreglo: regresar la línea «nuevo = json.loads(json.dumps(antes))». Si ya lo corriste en la Jetson: sudo python3 daemon_json.py --deshacer (regresa el respaldo) y sudo pkill -SIGHUP dockerd."),
    "cuda-en-imagen": dict(
        tipo="entorno", titulo="El Dockerfile instala CUDA", aplicar=cuda_en_imagen,
        historia="«Sin GPU el contenedor se detiene porque no encuentra libcudart: hay que instalarla.» Alguien agregó cuda-cudart-10-2 al apt-get del Dockerfile.",
        explica="imagen/Dockerfile instala cuda-cudart-10-2. En JetPack 4, CUDA, cuDNN y TensorRT NO van dentro de la imagen: el runtime de NVIDIA los monta desde la Jetson al arrancar, archivo por archivo, según los .csv de /etc/nvidia-container-runtime/host-files-for-container.d/ (mundo/csv-jetpack461/). Si la imagen trae los suyos, chocan con los que monta el runtime (otra versión en la misma ruta), y la imagen pesa cientos de MB más. Y no arregla nada: el «### alto» de la Mac es porque no hay GPU de NVIDIA, no porque falte la biblioteca. Se ve con python3 verificar.py scripts. Arreglo: quitar cuda-cudart-10-2 del apt-get."),
    "memoria-corta": dict(
        tipo="mundo", titulo="La prueba de sobrecosto corrió con --memory 512m", aplicar=memoria_corta,
        historia="«1.5 GB para una cámara es demasiado.» Alguien bajó MEMORIA_PRUEBA_MB a 512 en caso.env, corrió sobrecosto.sh otra vez y trajo la captura.",
        explica="caso.env dice MEMORIA_PRUEBA_MB=512 y entrada/sobrecosto.txt dice «oom si» y código 137 (128 + 9: SIGKILL) a los 7 s: el cgroup del contenedor llegó a 512 MB y el kernel lo mató (OOMKilled). La banda dentro usa ≈ 800 MB de memoria de CPU (Python, numpy, TensorRT, los búferes de la cámara); el límite sale del pico medido más MARGEN_MB, no de un número redondo. Se ve con python3 verificar.py contenedor (primero la huella; al rehacerlo, el OOM). Arreglo: regresar MEMORIA_PRUEBA_MB=1536, correr sobrecosto.sh otra vez (con las muestras: regresa la de entrada/anteriores/ a entrada/sobrecosto.txt) y rehacer contenedor.py."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    r = subprocess.run([sys.executable, "verificar.py"], cwd=RAIZ, capture_output=True, text=True, timeout=300)
    if not silencio:
        print(r.stdout.rstrip())
    return [l.split()[1] for l in r.stdout.splitlines() if l.startswith("✗ ")]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    f["aplicar"](e)
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def regenerar() -> None:
    """Después de restaurar los archivos: imagen-revisada.json, arranques.json, contenedor.json y decision.json otra vez de la
    entrada sana (con tu código)."""
    for s in ("pipeline/imagen.py", "pipeline/arranques.py", "pipeline/contenedor.py"):
        subprocess.run([sys.executable, s], cwd=RAIZ, capture_output=True, text=True, timeout=120)


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":
        devolver()
        regenerar()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre python3 verificar.py)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        malos = verificar(silencio=False)
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
