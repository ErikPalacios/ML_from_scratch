"""Mete una falla en la estación (la entrada, la configuración o los scripts de la Jetson y de la Mac), como pasaría con
una Jetson de verdad. Nunca toca tu código (pipeline/).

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
from mundo.comun import ANTERIORES, CASO_ENV, JETSON_CRUDO, MUESTRAS, SSHD_CONF, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
LEER = RAIZ / "jetson" / "leer-jetson.py"
GRABAR = RAIZ / "mac" / "grabar-sd.sh"
ARCHIVOS = [CASO_ENV, SSHD_CONF, LEER, GRABAR, JETSON_CRUDO]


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


def cambiar(p: Path, viejo: str, nuevo: str) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo[:40]}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo, 1))


# ---------------------------------------------------------------- las fallas
def capture_output(_e: dict) -> None:
    cambiar(LEER, "p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)",
            "p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)")
    cambiar(LEER, 'return p.stdout.rstrip("\\n")', 'return (p.stdout + p.stderr).rstrip("\\n")')
    print("  jetson/leer-jetson.py quedó «más moderno»")


def contrasena(_e: dict) -> None:
    cambiar(SSHD_CONF, "PasswordAuthentication no", "PasswordAuthentication yes")


def jetpack_viejo(_e: dict) -> None:
    editar_caso("L4T_MIN", "32.5")


def riel_orin(_e: dict) -> None:
    editar_caso("RIEL_ENTRADA", "VDD_IN")


def fabrica(_e: dict) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"jetson-crudo-{datetime.now():%Y%m%d-%H%M%S}.txt"
    shutil.copy2(JETSON_CRUDO, viejo)
    shutil.copy2(MUESTRAS / "jetson" / "fabrica.txt", JETSON_CRUDO)
    print(f"  la captura anterior quedó en {viejo.relative_to(RAIZ)}")


def sin_guarda(_e: dict) -> None:
    cambiar(GRABAR, '[ "$DISCO" != "disk0" ] && [ "$DISCO" != "$ARRANQUE" ] || { echo "✗ $DISCO es el disco de tu Mac: no grabo ahí."; exit 1; }\n', "")
    print("  mac/grabar-sd.sh quedó «más corto»")


FALLAS = {
    "capture-output": dict(
        tipo="entorno", titulo="leer-jetson.py truena en la Jetson con «unexpected keyword argument 'capture_output'»", aplicar=capture_output,
        historia="Alguien «modernizó» jetson/leer-jetson.py en su Mac: cambió stdout=PIPE, stderr=STDOUT y universal_newlines=True por capture_output=True y text=True, como en cualquier guía de Python de hoy. En la Mac corre perfecto.",
        explica="jetson/leer-jetson.py quedó con subprocess.run(cmd, capture_output=True, text=True). Esas dos palabras clave llegaron en Python 3.7; la Jetson Nano tiene el Python 3.6.9 de Ubuntu 18.04 (JetPack 4.6) y ahí no existen: sudo python3 leer-jetson.py truena con «TypeError: __init__() got an unexpected keyword argument 'capture_output'». En tu Mac (Python 3.10+) no pasa nada: por eso el kit lo revisa leyendo el código, no corriéndolo. Se ve con python3 verificar.py scripts. Arreglo: de vuelta a stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True (y return p.stdout…). La lección: el código que corre en un dispositivo se escribe para SU Python; se prueba con ese Python (docker run python:3.6-slim) antes de copiarlo."),
    "contrasena": dict(
        tipo="config", titulo="El sshd de la Jetson vuelve a aceptar contraseñas", aplicar=contrasena,
        historia="«Con la llave no puedo entrar desde la compu del almacén.» Alguien cambió jetson/sshd-dojo.conf a PasswordAuthentication yes para entrar con la contraseña.",
        explica="jetson/sshd-dojo.conf quedó con PasswordAuthentication yes. La Jetson está en la red de la bodega con el puerto 22 abierto: cualquiera en esa red puede probar contraseñas sin límite (fuerza bruta, brute force). Una llave ed25519 no se adivina. Se ve con python3 verificar.py scripts; en la Jetson, mac/probar-ssh.sh lo delata: sin llave, el sshd responde «Permission denied (publickey,password)». Arreglo: PasswordAuthentication no. Si ya llegó a la Jetson: vuelve a correr sudo bash ~/dojo/jetson/usuario.sh <tu-usuario> ~/dojo/jetson-dojo.pub, que cambia el bloque «# >>> dojo» de arriba de /etc/ssh/sshd_config, lo revisa con sshd -t y reinicia ssh. Para otra compu, su .pub va a ~/.ssh/authorized_keys; nunca una contraseña."),
    "jetpack-viejo": dict(
        tipo="config", titulo="La ficha dice que el JetPack del JetBot ya sirve", aplicar=jetpack_viejo,
        historia="«La imagen del JetBot arranca, trae su Jupyter y sus ejemplos: no le muevas.» Alguien bajó L4T_MIN a 32.5 en caso.env para no grabar la microSD.",
        explica="caso.env quedó con L4T_MIN=32.5. La imagen del JetBot trae L4T R32.5 (JetPack 4.5), con TensorRT 7.1; la rama necesita R32.7 (JetPack 4.6.x), con TensorRT 8.2: es el que entiende el ONNX con opset 13 de la estación 2 y el que trae los engines de esa versión. Con 32.5, grabar() deja de pedir la microSD nueva y el error aparece hasta la estación 2, con un parser que no entiende el modelo. Se ve con python3 verificar.py identifica (jetbot-jp45 tiene que decir «se graba»). Arreglo: L4T_MIN=32.7, python3 pipeline/ficha.py y python3 pipeline/revisar.py. El JetBot no se pierde: guarda su microSD y graba JetPack 4.6.x en otra."),
    "riel-orin": dict(
        tipo="config", titulo="tegra.py ya no encuentra la entrada de 5 V", aplicar=riel_orin,
        historia="Alguien siguió una guía de tegrastats escrita para una Jetson Orin y cambió RIEL_ENTRADA=VDD_IN en caso.env: «así se llama la potencia total».",
        explica="caso.env quedó con RIEL_ENTRADA=VDD_IN. En las Orin, tegrastats llama VDD_IN a la entrada de la tarjeta; en la Jetson Nano (L4T R32) el sensor INA3221 la llama POM_5V_IN, junto a POM_5V_GPU y POM_5V_CPU. tegra.py no encuentra VDD_IN en ninguna fila y se detiene con un ValueError que dice qué rieles sí hay. Se ve con python3 verificar.py tegra. Arreglo: RIEL_ENTRADA=POM_5V_IN y python3 pipeline/tegra.py. La lección: cada familia de Jetson nombra distinto sus rieles; el nombre se lee de la captura, no de una guía de otro equipo."),
    "fabrica": dict(
        tipo="mundo", titulo="revision.md dice «lista», y la captura nueva tiene un usuario con contraseña de fábrica", aplicar=fabrica,
        historia="Para probar el tutorial viejo del JetBot, alguien creó en la Jetson el usuario jetbot con la contraseña jetbot, «como dice la guía». Volvió a correr leer-jetson.py y dejó la captura nueva en entrada/; la anterior la movió a entrada/anteriores/. Nadie corrió nada en la Mac.",
        explica="entrada/jetson-crudo.txt es nueva y su sección «usuarios» dice jetbot contrasena=de-fabrica: un usuario que entra con una contraseña que está en internet. Pero jetson.json y revision.json son de la captura anterior: siguen diciendo «lista». La huella lo delata: jetson.json guarda el sha256 de la captura de la que salió, y revision.json el de jetson.json. Se ve con python3 verificar.py ficha listo. Arreglo: rehacer en orden (python3 pipeline/ficha.py y python3 pipeline/revisar.py) y leer revision.md: ahora «fabrica» está en falta. En la Jetson: sudo passwd -l jetbot (o sudo deluser jetbot) y otra captura. Con el sshd solo con llave, esa contraseña no entra por la red, pero sí por la consola serie o con un teclado: un dispositivo de campo no lleva contraseñas conocidas."),
    "sin-guarda": dict(
        tipo="entorno", titulo="grabar-sd.sh ya no revisa que el disco no sea el de tu Mac", aplicar=sin_guarda,
        historia="«El script pregunta demasiado.» Alguien borró de mac/grabar-sd.sh la línea que rechaza disk0 y el disco de arranque, porque «ya sé cuál es mi microSD».",
        explica="mac/grabar-sd.sh perdió la guarda que rechaza disk0 y el disco del que arranca tu Mac («Part of Whole» de diskutil info /). dd no pregunta: con un número equivocado (disk0 en vez de disk4) escribe la imagen encima de tu disco. Las otras guardas ayudan (removible, ≤ 128 GB, escribir el disco otra vez), pero una sola línea menos es una red menos. Se ve con python3 verificar.py scripts. Arreglo: de vuelta la línea [ \"$DISCO\" != \"disk0\" ] && [ \"$DISCO\" != \"$ARRANQUE\" ] || { …; exit 1; } antes de la de «Removable Media». Un script que borra discos nunca pierde guardas por comodidad."),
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
    """Después de restaurar los archivos: jetson.json, carga.json y revision.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/ficha.py", "pipeline/tegra.py", "pipeline/revisar.py"):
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
