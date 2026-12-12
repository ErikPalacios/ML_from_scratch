"""Mete una falla en la estación (la entrada, la configuración o el script de la laptop), como pasaría con una laptop de
verdad. Nunca toca tu código (pipeline/).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo como estaba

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
from mundo.comun import ANTERIORES, CASO_ENV, FICHA, MEDICION_CRUDA, MEDIR_PY, MUESTRAS, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = [CASO_ENV, FICHA, MEDICION_CRUDA, MEDIR_PY]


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


def a_anteriores(p: Path) -> Path:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"{p.stem}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}"
    shutil.copy2(p, viejo)
    return viejo


# ---------------------------------------------------------------- las fallas
def contexto_cero(_e: dict) -> None:
    editar_caso("CONTEXTO_MIB", "0")


def sgd(_e: dict) -> None:
    editar_caso("OPTIMIZADOR", "sgd")


def sin_inference_mode(_e: dict) -> None:
    s = MEDIR_PY.read_text()
    s2 = s.replace("        with torch.inference_mode():                 # sin esto, el forward guarda activaciones como si fuera a entrenar\n"
                   "            y = modelo(x)\n", "        y = modelo(x)\n", 1)
    if s2 == s:
        sys.exit("no encontré el bloque de inference_mode en laptop/medir.py")
    MEDIR_PY.write_text(s2)
    print("  laptop/medir.py quedó guardado de nuevo")


def cortada(_e: dict) -> None:
    t = MEDICION_CRUDA.read_text()
    corte = t.index("### entrenamiento")
    MEDICION_CRUDA.write_text(t[:corte] + "\n".join(t[corte:].splitlines()[:5]) + "\n")


def ficha_4gb(_e: dict) -> None:
    viejo = a_anteriores(FICHA)
    shutil.copy2(MUESTRAS / "fichas" / "victus15-rtx2050.json", FICHA)
    print(f"  la ficha anterior quedó en {viejo.relative_to(RAIZ)}")


def medicion_vieja(_e: dict) -> None:
    viejo = a_anteriores(MEDICION_CRUDA)
    shutil.copy2(MUESTRAS / "medicion" / "laboratorio-con-video.txt", MEDICION_CRUDA)
    print(f"  la medición anterior quedó en {viejo.relative_to(RAIZ)}")


FALLAS = {
    "contexto-cero": dict(
        tipo="config", titulo="La predicción promete un batch que la laptop no aguanta", aplicar=contexto_cero,
        historia="«El contexto de CUDA es cosa del driver, no de mi modelo.» Alguien puso CONTEXTO_MIB=0 en caso.env para que la cuenta fuera «solo lo mío».",
        explica="caso.env quedó con CONTEXTO_MIB=0. El contexto de CUDA es la memoria que el driver, el runtime de CUDA, cuBLAS y cuDNN apartan en la GPU para tu proceso antes de tu primer tensor (y crece cuando se cargan los kernels de cuDNN en el primer forward). No es de PyTorch: memory_allocated() y memory_reserved() no lo ven, pero nvidia-smi sí, y ocupa la misma VRAM. Sin él, la predicción suma unos cientos de MiB de menos y promete un batch que termina en OOM. Se ve con python verificar.py prediccion. Arreglo: CONTEXTO_MIB=400 (el supuesto del kit) y python pipeline/presupuesto.py; cuando midas, el tuyo sale en comparacion.md («el contexto de CUDA apartó…»): con ese se recalcula el batch máximo."),
    "sgd": dict(
        tipo="config", titulo="La cuenta del entrenamiento queda muy por debajo de lo medido", aplicar=sgd,
        historia="«AdamW, SGD, da igual: es solo la regla con la que se actualizan los pesos.» Alguien cambió OPTIMIZADOR=sgd en caso.env para que la predicción diera un batch más grande.",
        explica="caso.env quedó con OPTIMIZADOR=sgd. SGD sin momentum no guarda nada por parámetro; AdamW guarda dos números por cada uno (el promedio del gradiente y el de su cuadrado), en FP32: 2 × 4 bytes × 23.5 millones ≈ 180 MiB que la cuenta deja fuera. La medición de la laptop sí entrenó con AdamW: la predicción queda decenas por ciento abajo con batches chicos, donde el optimizador pesa más que las activaciones. Se ve con python verificar.py comparar. Arreglo: OPTIMIZADOR=adamw y python pipeline/presupuesto.py && python pipeline/comparar.py. Si de verdad quieres entrenar con SGD, cambia el optimizador en los dos lados (la cuenta y laptop/medir.py) y vuelve a medir."),
    "sin-inference-mode": dict(
        tipo="entorno", titulo="La inferencia mide casi lo mismo que el entrenamiento", aplicar=sin_inference_mode,
        historia="Alguien «limpió» laptop/medir.py: quitó el with torch.inference_mode() de la inferencia porque «modelo.eval() ya la pone en modo inferencia».",
        explica="laptop/medir.py quedó sin torch.inference_mode() en la inferencia. model.eval() solo cambia cómo se portan BatchNorm y Dropout; no apaga autograd. Sin inference_mode (o no_grad), cada capa guarda sus activaciones para un backward que nunca llega: la «inferencia» ocupa ≈ 82 MiB por foto, como el entrenamiento, en vez de ≈ 9. En un servidor, eso es la diferencia entre atender un batch de 128 o de 50. Se ve con python verificar.py scripts. Arreglo: de vuelta el with torch.inference_mode(): alrededor de y = modelo(x) en la sección de inferencia, y medir otra vez en la laptop si ya habías medido así."),
    "cortada": dict(
        tipo="mundo", titulo="La medición se ve completa, pero no lo está", aplicar=cortada,
        historia="La sesión de SSH se cortó a la mitad de medir.sh (la Mac se durmió). Alguien copió lo que había en ~/dojo/vram/ a entrada/ «porque ya traía números».",
        explica="entrada/medicion-cruda.txt quedó cortada a la mitad del entrenamiento: no tiene «### fin», ni el OOM, ni la tabla de Windows del final. Una captura incompleta da un batch máximo medido falso (el último que alcanzó a escribir, no el último que cupo). Por eso cada captura del kit termina con «### fin». Se ve con python verificar.py entrada, y con tail -3 entrada/medicion-cruda.txt. Arreglo: volver a traer la captura completa (scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/) o volver a medir. Para que no se corte: ssh laptop-dojo con la Mac despierta (caffeinate -i ssh …), o nohup en la laptop."),
    "ficha-4gb": dict(
        tipo="mundo", titulo="La predicción dice 31 y la laptop aguantó 48", aplicar=ficha_4gb,
        historia="En la carpeta de descargas había dos equipo.json. Alguien copió el de la Victus de un compañero (una RTX 2050) a entrada/ sin fijarse.",
        explica="entrada/equipo.json es la ficha de otra laptop: una RTX 2050 de 4,096 MiB. La medición es de la RTX 2060 de 6,144 MiB. La predicción usa la VRAM de la ficha, así que sale con 2 GiB menos que la tarjeta medida, y la comparación pierde sentido. Se ve con python verificar.py entrada (nombre y memoria de las dos no coinciden) y con grep -m1 vram_mib entrada/equipo.json contra la sección windows de la medición. Arreglo: la ficha buena está en entrada/anteriores/; de vuelta a entrada/equipo.json y python pipeline/presupuesto.py && python pipeline/comparar.py."),
    "medicion-vieja": dict(
        tipo="mundo", titulo="comparacion.md recomienda 48, y la medición nueva dice otra cosa", aplicar=medicion_vieja,
        historia="Alguien volvió a medir en la laptop con un video abierto en el navegador y dejó la captura nueva en entrada/. La anterior la movió a entrada/anteriores/. Nadie corrió nada en la Mac.",
        explica="entrada/medicion-cruda.txt es nueva: Windows ya ocupaba ≈ 1,186 MiB (un video en el navegador también usa la GPU), así que el OOM llegó en el 48 y no en el 56. Pero comparacion.json y comparacion.md son de la captura vieja: siguen recomendando 48 para la estación 4, y con un video abierto el 48 ya no cabe. La huella lo delata: comparacion.json guarda el sha256 de la medición de la que salió. Se ve con python verificar.py listo. Arreglo: decidir cuál medición vale (para entrenar de noche, la que se hizo sin nada abierto; si la laptop va a tener otras cosas abiertas, la nueva) y correr python pipeline/comparar.py. La lección: lo que ya ocupa Windows cambia, y el batch recomendado deja margen por eso (LIBRE_MIN_MIB)."),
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
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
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
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def regenerar() -> None:
    """Después de restaurar los archivos: prediccion.json y comparacion.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/presupuesto.py", "pipeline/comparar.py"):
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
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre python verificar.py)")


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
