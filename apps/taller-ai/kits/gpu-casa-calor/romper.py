"""Mete una falla en la estación (caso.env, un registro de la laptop o un script), como pasaría con una laptop de verdad.
Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 3 s). La falla activa se guarda como un hash en .taller/: ni tú ni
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
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ANTERIORES, CASO_ENV, SCRIPTS_PS1, SCRIPTS_SH, TALLER, carpeta, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
REGISTRADOR, CALOR, PL_PS1 = SCRIPTS_SH[0], SCRIPTS_SH[3], SCRIPTS_PS1[0]
VENT = carpeta("ventilada")
ARCHIVOS = {"caso.env": CASO_ENV, "registrador.sh": REGISTRADOR, "calor.sh": CALOR, "pl.ps1": PL_PS1, "ventilada-registro.txt": VENT / "registro.txt"}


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
    s2 = re.sub(rf"^{clave}=[^#\n]*", f"{clave}={valor} ", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


def a_anteriores(p: Path, nombre: str) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, ANTERIORES / f"{nombre}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}")


# ---------------------------------------------------------------- las fallas
def cambiar(p: Path, viejo: str, nuevo: str) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo))


def fuente_wsl(_e: dict) -> None:
    cambiar(REGISTRADOR, 'gpu="$(win --query-gpu=', 'gpu="$(nvidia-smi --query-gpu=')


def pl_silencioso(_e: dict) -> None:
    cambiar(PL_PS1, "& $b 2>&1", "& $b 2>$null")


def corrida_corta(_e: dict) -> None:
    editar_caso("DURACION_MIN", "3")


def criterio_despues(_e: dict) -> None:
    editar_caso("RETENCION_MIN_PCT", "75")


def registro_mezclado(_e: dict) -> None:
    a_anteriores(VENT / "registro.txt", "ventilada-registro")
    shutil.copy2(carpeta("base") / "registro.txt", VENT / "registro.txt")


def reloj_mac(_e: dict) -> None:
    cambiar(CALOR, 'marcar() { ssh "$HOST" "bash ~/$REMOTO/laptop/registrador.sh marcar $1"; }',
            'marcar() { ssh "$HOST" "echo $1 $(python3 -c \'import time; print(time.time())\') >> ~/$REMOTO/registros/fases.txt"; }')


FALLAS = {
    "fuente-wsl": dict(
        tipo="entorno", titulo="La curva sin la mitad de los datos", aplicar=fuente_wsl,
        historia="«¿Para qué ir hasta /mnt/c por nvidia-smi.exe, si en WSL ya hay nvidia-smi?» Alguien cambió el registrador para leer la GPU con el nvidia-smi de WSL.",
        explica="laptop/registrador.sh quedó leyendo la GPU con el nvidia-smi de WSL. Ese responde, pero la guía de CUDA en WSL dice que la utilización de la GPU todavía no está soportada ahí: el campo sale vacío o como error, y en algunas laptops tampoco da bien la potencia. El registro se ve normal y la curva sale sin la mitad de las columnas: no sabrías si la GPU estaba al 100 % cuando bajó el reloj. Se ve con python3 verificar.py scripts. Arreglo: gpu=\"$(win --query-gpu=…)\" (win corre nvidia-smi.exe, el de Windows, desde /mnt/c)."),
    "pl-silencioso": dict(
        tipo="entorno", titulo="El límite de potencia «se cambió sin errores»", aplicar=pl_silencioso,
        historia="«pl.txt sale lleno de rojo; mejor que no guarde los errores, solo lo que sí funciona.» Alguien cambió 2>&1 por 2>$null en windows/pl.ps1.",
        explica="windows/pl.ps1 quedó tirando los errores (2>$null). En una laptop, nvidia-smi -pl contesta con un error o un aviso («not supported», «Insufficient Permissions»): ESE es el resultado del paso 6. Sin él, pl.txt dice que no pasó nada, y alguien leerá «All done.» como si se hubiera podido. La prueba nunca es el mensaje: es volver a leer power.limit. Se ve con python3 verificar.py scripts. Arreglo: & $b 2>&1, y vuelve a correr pl.ps1 como administrador."),
    "corrida-corta": dict(
        tipo="config", titulo="Una curva perfecta en 3 minutos", aplicar=corrida_corta,
        historia="«20 minutos por corrida son 3 horas con el enfriado. Con 3 minutos ya se ve.» Alguien puso DURACION_MIN=3 en caso.env.",
        explica="caso.env quedó con DURACION_MIN=3. Una laptop guarda calor en el disipador, los heat pipes y el chasis: en 3 minutos la GPU apenas va subiendo y casi ningún freno se prende. La curva sale perfecta y no dice nada; el estrangulamiento aparece después de varios minutos (en las MUESTRAS, el reloj de base cae después del minuto 5). Además el criterio compara el minuto 1 contra el minuto 20. Se ve con python3 verificar.py mundo. Arreglo: DURACION_MIN=20."),
    "criterio-despues": dict(
        tipo="mundo", titulo="La raya bajó después de medir", aplicar=criterio_despues,
        historia="Después de ver que base retiene 82.6 %, alguien pensó «85 % es muy estricto, con 75 % ya pasa» y puso RETENCION_MIN_PCT=75 en caso.env.",
        explica="caso.env quedó con RETENCION_MIN_PCT=75, pero CRITERIO.md (escrito ANTES de medir) dice 85 %, y cada carga.json guarda la huella (sha256) del criterio con el que se midió. Bajar la raya después de 20 minutos viendo caer la curva es lo más tentador y lo que más engaña: el criterio termina eligiendo lo que ya querías. Se ve con python3 verificar.py criterio. Arreglo: RETENCION_MIN_PCT=85. Si de verdad 85 % no sirve, se cambia CRITERIO.md con su fecha y su por qué, y se vuelve a medir TODO."),
    "registro-mezclado": dict(
        tipo="mundo", titulo="La laptop ventilada se calienta igual", aplicar=registro_mezclado,
        historia="Alguien copió registros a mano por scp y dejó en entrada/ventilada/registro.txt el de base (el bueno se movió a entrada/anteriores/).",
        explica="entrada/ventilada/registro.txt es el de base: su cabecera lo dice (la tercera columna de la primera línea). La curva diría que levantar la laptop no sirvió de nada, y lo estable saldría mal. Cada registro dice de qué corrida es: antes de comparar, se revisa. Se ve con python3 verificar.py entrada (y con head -1 entrada/*/registro.txt). Arreglo: el bueno está en entrada/anteriores/: de vuelta a entrada/ventilada/registro.txt, y python3 pipeline/curva.py."),
    "reloj-mac": dict(
        tipo="entorno", titulo="El minuto 1 no es el minuto 1", aplicar=reloj_mac,
        historia="«¿Para qué pedirle a la laptop que marque las fases? La Mac sabe a qué hora empezó la carga.» Alguien cambió marcar() en mac/calor.sh para escribir la hora de la Mac.",
        explica="mac/calor.sh quedó escribiendo la hora de TU MAC en las marcas de fase, y las lecturas del registrador llevan la hora de WSL en la laptop. Son dos relojes distintos: pueden estar separados segundos (o minutos, si WSL se durmió). El minuto 1 de la curva deja de ser el minuto 1 de la carga, y la tasa a los 10 s sale de antes o después de empezar. Una medición, un reloj. Se ve con python3 verificar.py scripts. Arreglo: marcar() { ssh \"$HOST\" \"bash ~/$REMOTO/laptop/registrador.sh marcar $1\"; } (la laptop marca con su propio reloj)."),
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
    """Después de restaurar los archivos: curva, gráfica y estable otra vez de lo sano (con tu código)."""
    for s in ("pipeline/curva.py", "pipeline/grafica.py", "pipeline/estable.py"):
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
