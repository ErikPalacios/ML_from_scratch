"""Mete una falla en la estación (la entrada, la configuración o los scripts de la laptop), como pasaría con una laptop de
verdad. Nunca toca tu código (pipeline/).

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
import json
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ANTERIORES, CASO_ENV, ENTORNO_CRUDO, MUESTRAS, SSHD_CONF, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
INSTALAR = RAIZ / "wsl" / "instalar.sh"
ARCHIVOS = [CASO_ENV, SSHD_CONF, INSTALAR, ENTORNO_CRUDO]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy2(f, RESPALDO / f.name)
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy2(RESPALDO / f.name, f)
    shutil.rmtree(ANTERIORES, ignore_errors=True)
    if (RESPALDO / "anteriores").exists():
        shutil.copytree(RESPALDO / "anteriores", ANTERIORES)


def editar_caso(clave: str, valor: str) -> None:
    s = CASO_ENV.read_text()
    s2 = re.sub(rf"^{clave}=.*$", f"{clave}={valor}", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


# ---------------------------------------------------------------- las fallas
def crlf(_e: dict) -> None:
    INSTALAR.write_bytes(INSTALAR.read_bytes().replace(b"\n", b"\r\n"))
    print("  wsl/instalar.sh quedó guardado de nuevo")


def puerto_22(_e: dict) -> None:
    editar_caso("PUERTO_SSH", "22")


def contrasena(_e: dict) -> None:
    s = SSHD_CONF.read_text()
    s2 = re.sub(r"^PasswordAuthentication no$", "PasswordAuthentication yes", s, count=1, flags=re.M)
    s2 = re.sub(r"^KbdInteractiveAuthentication no$", "KbdInteractiveAuthentication yes", s2, count=1, flags=re.M)
    if s2 == s:
        sys.exit("no encontré PasswordAuthentication no en wsl/sshd-dojo.conf")
    SSHD_CONF.write_text(s2)


def idle(_e: dict) -> None:
    editar_caso("INSTANCE_IDLE_MS", "15000")


def entorno_viejo(_e: dict) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"entorno-crudo-{datetime.now():%Y%m%d-%H%M%S}.txt"
    shutil.copy2(ENTORNO_CRUDO, viejo)
    shutil.copy2(MUESTRAS / "entorno" / "sin-toolkit.txt", ENTORNO_CRUDO)
    print(f"  la captura anterior quedó en {viejo.relative_to(RAIZ)}")


def fuente_wsl(_e: dict) -> None:
    editar_caso("FUENTE_CALOR", "wsl")


FALLAS = {
    "crlf": dict(
        tipo="entorno", titulo="instalar.sh truena en la laptop con «$'\\r': command not found»", aplicar=crlf,
        historia="Alguien abrió wsl/instalar.sh en el Bloc de notas de Windows para leerlo con calma, le agregó un espacio al final de un comentario y lo guardó. Lo copió de vuelta al kit.",
        explica="wsl/instalar.sh quedó con saltos de línea de Windows: cada línea termina en CR LF («\\r\\n», los bytes 0D 0A) en lugar de solo LF («\\n», 0A). bash no sabe de CR: lo toma como parte de cada comando, y en la laptop sale «$'\\r': command not found» o «set: pipefail\\r: invalid option name», antes de instalar nada. Se ve con python3 verificar.py scripts, con «file wsl/instalar.sh» («with CRLF line terminators») y con «grep -c $'\\r' wsl/instalar.sh». Arreglo: sed -i '' 's/\\r$//' wsl/instalar.sh (en la Mac; en Linux es sed -i sin las comillas vacías) y vuelve a correr python3 verificar.py scripts. La causa se quita en el editor: VS Code muestra «CRLF» abajo a la derecha y lo cambias a «LF»; Git en Windows con core.autocrlf=true hace lo mismo al hacer checkout, y se arregla con un .gitattributes «*.sh text eol=lf»."),
    "puerto-22": dict(
        tipo="config", titulo="La receta abre el puerto 22 de la laptop para el sshd de WSL", aplicar=puerto_22,
        historia="«SSH siempre es el 22; el 2222 es una rareza»: alguien puso PUERTO_SSH=22 en caso.env para no tener que escribir -p en cada comando.",
        explica="caso.env quedó con PUERTO_SSH=22. Con mirrored, WSL y Windows comparten las direcciones y los puertos de la laptop: el 22 ya puede ser del servidor OpenSSH de Windows (una «característica opcional»), y si los dos lo quieren, el que arranca primero se lo queda y el otro no escucha. Con NAT, el portproxy de Windows en el 22 choca igual. Además el 22 es el puerto que cualquier escáner de internet prueba primero. Se ve con python3 verificar.py scripts (sshd-dojo.conf dice 2222 y caso.env 22: ya no coinciden) y python3 verificar.py receta (el paso windows abre el 22). Arreglo: PUERTO_SSH=2222 en caso.env y python3 pipeline/receta.py. El puerto no es secreto ni protege nada; la llave sí. El 2222 solo evita el choque, y es el que esperan IA Privada 7 y 8."),
    "contrasena": dict(
        tipo="config", titulo="El sshd de la laptop acepta contraseñas", aplicar=contrasena,
        historia="«La llave es un lío; con la contraseña de Ubuntu basta.» Alguien cambió wsl/sshd-dojo.conf a PasswordAuthentication yes para entrar desde la compu de otro alumno.",
        explica="wsl/sshd-dojo.conf quedó con PasswordAuthentication yes y KbdInteractiveAuthentication yes. Con mirrored, el sshd de WSL escucha en la red del laboratorio: cualquiera en esa red puede probar contraseñas sin límite (fuerza bruta, brute force), y la de Ubuntu suele ser corta. Con llave (una llave ed25519, que es un número de 256 bits), adivinar no es práctico. Se ve con python3 verificar.py scripts. Arreglo: de vuelta PasswordAuthentication no y KbdInteractiveAuthentication no. Si ya lo copiaste a la laptop: vuelve a correr wsl/sshd.sh (instala el .conf, revisa con sshd -t y reinicia ssh.socket) y confirma con «sudo sshd -T | grep -i passwordauth». Para otra compu, se agrega su .pub a ~/.ssh/authorized_keys, no una contraseña."),
    "idle": dict(
        tipo="config", titulo="La Mac pierde la laptop a los pocos segundos de salir", aplicar=idle,
        historia="Alguien leyó que el valor de omisión de instanceIdleTimeout es 15000 y lo copió a caso.env «para dejarlo como viene».",
        explica="caso.env quedó con INSTANCE_IDLE_MS=15000, así que el .wslconfig de la receta dice instanceIdleTimeout=15000: 15 s después de que se cierra la última terminal o sesión de WSL, WSL apaga Ubuntu (y con él sshd y Docker). Que sshd o Docker estén corriendo no cuenta como uso: según Microsoft, los servicios de systemd no mantienen viva la distro. La Mac entra, sale, y 15 s después ya no hay nadie escuchando en el 2222 (con mirrored, «Connection refused»). Se ve con python3 verificar.py wslconfig, y en la laptop con la sección «despues» de probar-ssh.sh (el uptime vuelve a empezar). Arreglo: INSTANCE_IDLE_MS=-1 (Microsoft: «-1 para desactivar el apagado automático»), python3 pipeline/receta.py, copiar receta/wslconfig a %UserProfile%\\.wslconfig y wsl --shutdown (espera 8 s antes de volver a entrar)."),
    "entorno-viejo": dict(
        tipo="mundo", titulo="entorno.md dice que todo está listo, y la captura nueva dice otra cosa", aplicar=entorno_viejo,
        historia="El fin de semana alguien «limpió» Docker en la laptop, volvió a correr wsl/revisar-entorno.sh y dejó la captura nueva en entrada/. La anterior la movió a entrada/anteriores/. Nadie corrió nada en la Mac.",
        explica="entrada/entorno-crudo.txt es nueva y dice que falta el NVIDIA Container Toolkit (no hay nvidia-ctk ni runtime nvidia en Docker, y el contenedor con --gpus all truena con «could not select device driver»). Pero entorno.json y entorno.md son de la captura vieja: siguen en 19/19. La huella lo delata: entorno.json guarda el sha256 de cada archivo del que salió. Se ve con python3 verificar.py listo. Arreglo: decidir cuál captura vale (la nueva, si es de tu laptop y de hoy), correr python3 pipeline/revisar.py y leer entorno.md: ahora dice qué falta (toolkit y gpu-contenedor). En la laptop se arregla con bash ~/dojo/wsl/instalar.sh, y luego otra captura. Un informe que no dice de qué entrada salió no se puede auditar."),
    "fuente-wsl": dict(
        tipo="config", titulo="calor.py ya no lee la corrida de carga", aplicar=fuente_wsl,
        historia="«Si todo lo demás corre dentro de WSL, el calor también.» Alguien cambió FUENTE_CALOR=wsl en caso.env para usar la tabla del nvidia-smi de Linux.",
        explica="caso.env quedó con FUENTE_CALOR=wsl. carga.sh anota dos tablas a la vez: la del nvidia-smi.exe de Windows y la del nvidia-smi de WSL (/usr/lib/wsl/lib/nvidia-smi). La de WSL no trae utilization.gpu: NVIDIA lo dice en la guía de CUDA en WSL («GPU utilization … not yet supported»), y sale [N/A]. Sin utilización no se sabe cuándo la GPU estaba trabajando, así que calor.py no puede separar la carga del reposo y se detiene con un ValueError que dice «utilization». Se ve con python3 verificar.py calor. Arreglo: FUENTE_CALOR=windows y python3 pipeline/calor.py. Las dos tablas se miden al mismo tiempo; la de Windows ve la GPU completa (driver, utilización, frenos)."),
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
    """Después de restaurar los archivos: la receta, entorno.json y calor.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/receta.py", "pipeline/revisar.py", "pipeline/calor.py"):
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
