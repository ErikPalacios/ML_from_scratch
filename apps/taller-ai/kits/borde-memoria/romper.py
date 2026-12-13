"""Mete una falla en la estación (la entrada, la configuración o los scripts de la Jetson), como pasaría con una Jetson
de verdad. Nunca toca tu código (pipeline/).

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
from mundo.comun import ANTERIORES, CASO_ENV, TALLER, VARIANTES, captura, csv, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ESCALONES_PY = RAIZ / "jetson" / "escalones.py"
REGISTRAR_PY = RAIZ / "jetson" / "registrar.py"
SWAP_SH = RAIZ / "jetson" / "swap.sh"
ESCALONES = captura("escalones")
PRUEBA = csv("registrar-prueba")
SWAP_VER = captura("swap-ver")
M1_SIN, M1_SIN_CSV = captura("sostenido-m1-sin"), csv("sostenido-m1-sin")
ARCHIVOS = [CASO_ENV, ESCALONES_PY, REGISTRAR_PY, SWAP_SH, ESCALONES, PRUEBA, SWAP_VER, M1_SIN, M1_SIN_CSV]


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
    """Como lo haría traer.sh: la captura de hoy pasa a entrada/anteriores/ y llega la nueva."""
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"{p.stem}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}"
    shutil.copy2(p, viejo)
    shutil.copy2(variante, p)
    print(f"  la anterior quedó en {viejo.relative_to(RAIZ)}")


def memfree(_e: dict) -> None:
    cambiar(ESCALONES_PY, 'MEDIDA = "MemAvailable"          # la que se mide (no MemFree: la page cache se devuelve)',
            'MEDIDA = "MemFree"               # la RAM que de verdad no usa nadie: más honesta')
    a_anteriores(ESCALONES, VARIANTES / "escalones-memfree.txt")
    print("  jetson/escalones.py quedó «más honesto» y entrada/escalones.txt es nueva")


def escritorio(_e: dict) -> None:
    a_anteriores(ESCALONES, VARIANTES / "escalones-escritorio.txt")


def sin_flush(_e: dict) -> None:
    cambiar(REGISTRAR_PY, "            f.flush()                                # de Python al kernel: sobrevive a un kill -9",
            "            pass                                     # (el búfer de Python baja solo cuando se llena: menos escrituras)")
    a_anteriores(PRUEBA, VARIANTES / "registrar-prueba-sin-flush.csv")
    print("  jetson/registrar.py «escribe menos» y entrada/registrar-prueba.csv es nueva")


def fstab(_e: dict) -> None:
    cambiar(SWAP_SH, '    [ "$SIMULAR" = 1 ] || cat /proc/swaps\n    ;;\n  quitar-archivo)',
            '    echo "$ARCHIVO none swap sw 0 0" | raiz tee -a /etc/fstab > /dev/null   # que siga después de reiniciar\n    [ "$SIMULAR" = 1 ] || cat /proc/swaps\n    ;;\n  quitar-archivo)')
    a_anteriores(SWAP_VER, VARIANTES / "swap-ver-fstab.txt")
    print("  jetson/swap.sh quedó «más cómodo» y entrada/swap-ver.txt es nueva")


def olvido(_e: dict) -> None:
    a_anteriores(SWAP_VER, VARIANTES / "swap-ver-olvido.txt")


def caliente(_e: dict) -> None:
    a_anteriores(M1_SIN, VARIANTES / "sostenido-m1-sin-caliente.txt")
    a_anteriores(M1_SIN_CSV, VARIANTES / "sostenido-m1-sin-caliente.csv")


FALLAS = {
    "memfree": dict(
        tipo="scripts", titulo="escalones.py mide MemFree en lugar de MemAvailable", aplicar=memfree,
        historia="«MemAvailable es una estimación del kernel; MemFree es la RAM que de verdad está libre.» Alguien cambió MEDIDA en jetson/escalones.py, corrió los escalones otra vez y trajo la captura nueva.",
        explica="jetson/escalones.py quedó con MEDIDA = \"MemFree\" y entrada/escalones.txt dice «medida MemFree». MemFree es la RAM que nadie usa, ni para la page cache (las copias de archivos que Linux guarda en RAM por si se vuelven a leer); en cuanto un programa pide memoria, el kernel suelta esa cache. MemAvailable es la estimación del kernel de cuánto puede pedir un programa nuevo sin que nadie se vaya a swap: es la que importa para un presupuesto. Con MemFree, cada escalón parece costar más (la cache crece al leer el engine y las bibliotecas) y lo libre sale cientos de MiB más bajo. Se ve con python3 verificar.py scripts (la guarda MEDIDA = \"MemAvailable\"), capturas y presupuesto. Arreglo: regresar la línea de MEDIDA, correr escalones.py otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/escalones.txt) y rehacer presupuesto.py."),
    "escritorio": dict(
        tipo="mundo", titulo="Los escalones se midieron con el escritorio prendido", aplicar=escritorio,
        historia="Alguien conectó un monitor para ver la cámara, puso «sudo systemctl set-default graphical.target», reinició, y ya que estaba corrió escalones.py otra vez. Trajo la captura nueva.",
        explica="entrada/escalones.txt dice «default_target graphical.target»: la Jetson arrancó con el escritorio (Xorg, GNOME). NVIDIA (Hello AI World) dice que el escritorio Unity/GNOME se come ≈ 800 MB; en la variante el reposo queda 812 MiB más abajo y todo lo libre también. La Jetson de la banda no tiene monitor: medir con escritorio da un presupuesto que no es el de la banda. Se ve con python3 verificar.py presupuesto (primero la huella; al rehacerlo, el problema «graphical.target»). Arreglo: sudo systemctl set-default multi-user.target, reiniciar y medir otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/escalones.txt) y rehacer presupuesto.py."),
    "sin-flush": dict(
        tipo="scripts", titulo="registrar.py ya no baja cada fila (sin flush)", aplicar=sin_flush,
        historia="«Escribir en la microSD cada segundo la desgasta.» Alguien quitó el f.flush() de jetson/registrar.py. Después probó qué pasa si se cae: kill -9 al registrador a los 18 s de la prueba. Trajo el CSV.",
        explica="jetson/registrar.py perdió su f.flush(): cada fila se queda en el búfer de Python (≈ 8 KB) hasta que se llena, y un kill -9 (o el OOM killer, o un corte de luz) pierde todo lo que no bajó. entrada/registrar-prueba.csv quedó con la mitad de las filas, la última cortada a la mitad y sin «# fin». flush() no escribe en la microSD: solo pasa la fila al kernel (sobrevive a un kill -9); lo que la protege de un corte de luz es os.fsync(), que el registrador hace cada 10 filas. Se ve con python3 verificar.py scripts (la guarda f.flush()) y registro (sin «# fin»). Arreglo: regresar el f.flush() y correr la prueba otra vez (con las muestras: regresa el CSV de entrada/anteriores/ a entrada/registrar-prueba.csv)."),
    "fstab": dict(
        tipo="scripts", titulo="swap.sh escribe el archivo de swap en /etc/fstab", aplicar=fstab,
        historia="«Si se reinicia la Jetson, el swap desaparece.» Alguien agregó a jetson/swap.sh una línea que escribe el archivo en /etc/fstab (como las guías de internet), corrió swap.sh archivo, reinició y corrió swap.sh ver.",
        explica="jetson/swap.sh escribe «/var/dojo-swapfile none swap sw 0 0» en /etc/fstab, y entrada/swap-ver.txt lo muestra en ### fstab. Con eso, el archivo de swap se prende solo en cada arranque, en la microSD, aunque nadie se acuerde de él: la banda escribiría a la tarjeta cada vez que la memoria apriete (lenta, y la desgasta). La estación no deja nada escrito en /etc: lo que cambia se va al reiniciar o lo regresa el script. Se ve con python3 verificar.py scripts (escribe en /etc/fstab) y swap. Arreglo: quitar la línea de swap.sh, quitar la línea de /etc/fstab en la Jetson (sudo nano /etc/fstab), swap.sh quitar-archivo y swap.sh ver otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/swap-ver.txt)."),
    "olvido-swap": dict(
        tipo="mundo", titulo="El archivo de swap de la prueba sigue prendido", aplicar=olvido,
        historia="Después de la prueba de presión con el archivo, alguien prendió zram otra vez pero se le olvidó «swap.sh quitar-archivo». Corrió swap.sh ver y trajo la captura.",
        explica="entrada/swap-ver.txt muestra /var/dojo-swapfile en ### swapon (prioridad 0) además de los 4 zram, y el archivo existe. Mientras siga prendido, cuando zram se llene el kernel empieza a escribir en la microSD. Prenderlo para la prueba estuvo bien; dejarlo, no. Se ve con python3 verificar.py swap (primero la huella; al rehacerlo, «sigue prendido»). Arreglo: bash ~/dojo/memoria/swap.sh quitar-archivo, swap.sh ver y traer (con las muestras: regresa la captura de entrada/anteriores/ a entrada/swap-ver.txt) y rehacer swap.py."),
    "sin-enfriar": dict(
        tipo="capturas", titulo="La corrida m1-sin empezó caliente", aplicar=caliente,
        historia="«Esperar 5 minutos entre corridas es perder el tiempo.» Alguien repitió la corrida m1-sin justo después de m0-sin, con --sin-esperar, y trajo la captura y su CSV.",
        explica="entrada/sostenido-m1-sin.txt dice «esperar no (--sin-esperar)» y «temp_al_empezar 58.5»: empezó con el disipador lleno del calor de la corrida anterior. La temperatura de una corrida depende de dónde empieza: esa no se puede comparar con las que empezaron frías (< 45 °C), y la decisión cambia (m1-sin sale de las válidas y gana m1-ven). Se ve con python3 verificar.py energia (primero la huella; al rehacerlo, «empezó caliente») y listo. Arreglo: repetir la corrida dejando que enfríe (sostenido.sh espera solo, hasta ENFRIAR_S), o con las muestras regresar las dos de entrada/anteriores/ (el .txt y el .csv) y rehacer energia.py."),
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
    """Después de restaurar los archivos: presupuesto.json, swap.json, energia.json y decision.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/presupuesto.py", "pipeline/swap.py", "pipeline/energia.py"):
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
