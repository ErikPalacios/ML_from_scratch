"""Mete una falla en la estación (caso.env, un script de Windows o de tu Mac, o lo que trajiste de la laptop), como pasaría
con una casa de verdad. Nunca toca tu código (pipeline/) ni la laptop.

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 2 s). La falla activa se guarda como un hash en .taller/: ni tú ni
Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ANTERIORES, APAGON, CASO_ENV, SCRIPTS_PS1, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
RED_PS1, ARRANQUE_PS1 = SCRIPTS_PS1[0], SCRIPTS_PS1[1]
TRAER = RAIZ / "mac" / "traer.sh"
LAPTOP_TXT = APAGON / "laptop.txt"
ARCHIVOS = {"caso.env": CASO_ENV, "red.ps1": RED_PS1, "arranque.ps1": ARRANQUE_PS1, "traer.sh": TRAER, "apagon-laptop.txt": LAPTOP_TXT}


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for n, f in ARCHIVOS.items():
        shutil.copy2(f, RESPALDO / n)
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for n, f in ARCHIVOS.items():
        shutil.copy2(RESPALDO / n, f)
    shutil.rmtree(ANTERIORES, ignore_errors=True)
    if (RESPALDO / "anteriores").exists():
        shutil.copytree(RESPALDO / "anteriores", ANTERIORES)


def editar_caso(clave: str, valor: str) -> None:
    s = CASO_ENV.read_text()
    s2 = re.sub(rf"^{clave}=[^#\n]*", f"{clave}={valor}", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


def cambiar(p: Path, viejo: str, nuevo: str) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo))


# ---------------------------------------------------------------- las fallas
def motor_en_la_red(_e: dict) -> None:
    editar_caso("PUERTAS", "2222:red,4000:red,9400:red,8000:red,5432:cerrado")


def regla_cualquier_red(_e: dict) -> None:
    cambiar(RED_PS1, "-Action Allow -Profiles Private -RemoteAddresses $Subred", "-Action Allow -Profiles Any -RemoteAddresses $Subred")


def tarea_al_arrancar(_e: dict) -> None:
    cambiar(ARRANQUE_PS1, "New-ScheduledTaskTrigger -AtLogOn -User $usuario", "New-ScheduledTaskTrigger -AtStartup")


def maestra_viaja(_e: dict) -> None:
    cambiar(TRAER, "for f in aula.llave prometheus.llave metricas.token; do", "for f in aula.llave prometheus.llave metricas.token maestra; do")


def raya_despues(_e: dict) -> None:
    editar_caso("ARRANQUE_MAX_MIN", "10")


def arranque_de_otro_dia(_e: dict) -> None:
    """laptop.txt de un arranque del día anterior: las mismas horas, un día antes (el bueno se va a entrada/anteriores/)."""
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(LAPTOP_TXT, ANTERIORES / f"apagon-laptop-{datetime.now():%Y%m%d-%H%M%S}.txt")
    lineas = []
    for l in LAPTOP_TXT.read_text().splitlines():
        p = l.split(" ", 1)
        try:
            t = datetime.fromisoformat(p[0])
            l = (t - timedelta(days=1, minutes=37)).isoformat(timespec="seconds") + (" " + p[1] if len(p) > 1 else "")
        except ValueError:
            pass
        lineas.append(l)
    LAPTOP_TXT.write_text("\n".join(lineas) + "\n")


FALLAS = {
    "motor-en-la-red": dict(
        tipo="config", titulo="El motor, a un paso de toda la casa", aplicar=motor_en_la_red,
        historia="«Para probar desde la Mac sin abrir el túnel cada vez, que el 8000 también se vea en la red; total, es mi casa.» Alguien cambió PUERTAS en caso.env.",
        explica="caso.env quedó con 8000:red. El motor no pide llave: cualquier equipo de tu casa (la tele, el celular de una visita, un estudiante con un script) le habla directo a la GPU, sin pasar por el gateway: sin llave, sin tope por minuto y sin que nadie lo cuente. Por eso el motor va solo en 127.0.0.1 y TODO entra por el gateway. Se ve con python3 verificar.py mundo. Arreglo: PUERTAS=…,8000:laptop,… (y python3 pipeline/plan.py, para que casa.env vuelva a publicar el motor en 127.0.0.1)."),
    "regla-cualquier-red": dict(
        tipo="entorno", titulo="La laptop abre sus puertas en el café", aplicar=regla_cualquier_red,
        historia="«La regla no funcionaba; con -Profiles Any sí funcionó.» Alguien cambió el perfil de la regla en windows/red.ps1.",
        explica="windows/red.ps1 quedó creando la regla con -Profiles Any: abre el 4000 y el 9400 en CUALQUIER red, también en la Pública del café o de la escuela. Si «no funcionaba» con Private, casi siempre es que Windows tiene la red de tu casa como Pública: el arreglo es ponerla en Privada (Set-NetConnectionProfile … -NetworkCategory Private), no abrir en todas. Se ve con python3 verificar.py scripts. Arreglo: -Profiles Private, y vuelve a correr red.ps1 -Accion abrir como administrador."),
    "tarea-al-arrancar": dict(
        tipo="entorno", titulo="La tarea corre, pero Ubuntu nunca arranca", aplicar=tarea_al_arrancar,
        historia="«¿Para qué esperar a iniciar sesión? Que arranque con Windows, y así no hace falta Autologon.» Alguien cambió el disparador de la tarea a -AtStartup.",
        explica="windows/arranque.ps1 quedó con la tarea «al arrancar» (-AtStartup): corre en la sesión 0, la de los servicios, antes de que alguien inicie sesión. Las notas de WSL lo dicen: lanzar WSL desde la sesión 0 no funciona (las distros son de cada usuario). La tarea aparece como ejecutada y Ubuntu nunca arranca: el simulacro termina en «se-rindio». Por eso es Autologon + «al iniciar sesión». Se ve con python3 verificar.py scripts. Arreglo: New-ScheduledTaskTrigger -AtLogOn -User $usuario, y arranque.ps1 -Accion instalar otra vez."),
    "maestra-viaja": dict(
        tipo="entorno", titulo="La llave maestra en la Mac", aplicar=maestra_viaja,
        historia="«Si traigo también la maestra, puedo crear llaves desde la Mac sin entrar a la laptop.» Alguien agregó maestra a mac/traer.sh llaves.",
        explica="mac/traer.sh llaves quedó copiando también secretos/maestra a tu Mac. Con la maestra se crean y se borran llaves y se ve todo lo del gateway: es la llave de la casa, y cada copia es una puerta más (la Mac se presta, se respalda en la nube, se pierde). La regla: la maestra no sale de la laptop; para administrar, ssh laptop-dojo y casa.sh llaves. Se ve con python3 verificar.py scripts (y la sonda lo marca: maestra_en_mac). Arreglo: quítala del for, y borra secretos/maestra de tu Mac si llegó a copiarse."),
    "raya-despues": dict(
        tipo="mundo", titulo="Diez minutos también está bien", aplicar=raya_despues,
        historia="Después de esperar casi 8 minutos a que la laptop volviera del apagón, alguien pensó «5 minutos era muy poco» y puso ARRANQUE_MAX_MIN=10 en caso.env.",
        explica="caso.env quedó con ARRANQUE_MAX_MIN=10, pero CRITERIO.md (escrito ANTES de medir) dice 5, y carga.json y el simulacro guardan la huella (sha256) del criterio con el que se midieron. Mover la raya después de ver el resultado es elegir lo que ya querías. Si 5 minutos de verdad no alcanzan, el informe dice cuál tramo se come el tiempo (casi siempre el motor cargando del disco o Windows Update). Se ve con python3 verificar.py criterio. Arreglo: ARRANQUE_MAX_MIN=5; si de verdad cambia, se cambia CRITERIO.md con su fecha y su por qué, y se vuelve a medir TODO."),
    "arranque-de-otro-dia": dict(
        tipo="mundo", titulo="La laptop arrancó antes de que se fuera la luz", aplicar=arranque_de_otro_dia,
        historia="Alguien trajo arranques/ultimo.txt con scp un día después, sin fijarse que la laptop ya se había reiniciado por Windows Update: entrada/apagon/laptop.txt es de otro arranque (el bueno se movió a entrada/anteriores/).",
        explica="entrada/apagon/laptop.txt es de un arranque del día anterior: Windows «arrancó» antes de que tu Mac viera caer la laptop. Juntar dos días da tramos negativos y una línea de tiempo que no pasó. Cada lado guarda su hora con zona y el desfase de los relojes; antes de restar, se revisa que los dos hablen del MISMO arranque. Se ve con python3 verificar.py entrada. Arreglo: el bueno está en entrada/anteriores/: de vuelta a entrada/apagon/laptop.txt, y python3 pipeline/arranque.py."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    r = subprocess.run([sys.executable, "verificar.py"], cwd=RAIZ, capture_output=True, text=True, timeout=600)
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
    """Después de restaurar los archivos: el plan, las puertas, el arranque y el informe otra vez de lo sano (con tu código)."""
    for s in ("pipeline/plan.py", "pipeline/puertas.py", "pipeline/arranque.py", "pipeline/informe.py"):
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
