"""Mete una falla en la estación (la configuración, los índices del dataset, una captura o el script de la laptop), como
pasaría con una laptop de verdad. Nunca toca tu código (pipeline/).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 5 s). La falla activa se guarda como un hash en .taller/: ni tú ni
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
from mundo.comun import ANTERIORES, CASO_ENV, ESCALERA, GROCERY, MUESTRAS, SCRIPTS_SH, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ENTRENAR_SH = SCRIPTS_SH[0]
TRAIN_TXT = GROCERY / "train.txt"
ARCHIVOS = [CASO_ENV, ESCALERA, ENTRENAR_SH, TRAIN_TXT]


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
    s2 = re.sub(rf"^{clave}=[^#\n]*", f"{clave}={valor}   ", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


# ---------------------------------------------------------------- las fallas
def dynamo(_e: dict) -> None:
    editar_caso("EXPORTADOR", "dynamo")


def bf16(_e: dict) -> None:
    editar_caso("DTYPE_MIXTO", "bfloat16")


ICONICAS = ["iconic-images-and-descriptions/Fruit/Apple/Golden-Delicious/Golden-Delicious_Iconic.jpg, 0, 0",
            "iconic-images-and-descriptions/Fruit/Apple/Granny-Smith/Granny-Smith_Iconic.jpg, 1, 0",
            "iconic-images-and-descriptions/Fruit/Apple/Pink-Lady/Pink-Lady_Iconic.jpg, 2, 0"]


def iconicas(_e: dict) -> None:
    lineas = TRAIN_TXT.read_text().splitlines()
    TRAIN_TXT.write_text("\n".join(lineas[:3] + ICONICAS + lineas[3:]) + "\n")


def etiquetas(_e: dict) -> None:
    s = CASO_ENV.read_text()
    m = re.search(r"^CLASES_GRUESAS=([^#\n]*)", s, flags=re.M)
    if not m:
        sys.exit("no encontré CLASES_GRUESAS en caso.env")
    editar_caso("CLASES_GRUESAS", ",".join(sorted(x.strip() for x in m.group(1).split(",") if x.strip())))


def sin_ipc(_e: dict) -> None:
    s = ENTRENAR_SH.read_text()
    s2 = s.replace("--gpus all --ipc=host", "--gpus all", 1)
    if s2 == s:
        sys.exit("no encontré «--gpus all --ipc=host» en el docker run de laptop/entrenar.sh")
    ENTRENAR_SH.write_text(s2)
    print("  laptop/entrenar.sh quedó guardado de nuevo")


def escalera_otra(_e: dict) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"{ESCALERA.stem}-{datetime.now():%Y%m%d-%H%M%S}{ESCALERA.suffix}"
    shutil.move(ESCALERA, viejo)
    shutil.copy2(MUESTRAS / "capturas" / "escalera-pavilion-gtx1660ti.txt", ESCALERA)
    print(f"  la escalera anterior quedó en {viejo.relative_to(RAIZ)}")


FALLAS = {
    "dynamo": dict(
        tipo="config", titulo="El ONNX sale bien en la Mac y la Jetson lo rechazaría", aplicar=dynamo,
        historia="«El exportador TorchScript está deprecado; el nuevo es el de omisión desde PyTorch 2.9.» Alguien cambió EXPORTADOR=dynamo en caso.env, y dejó OPSET=13 «para que la Jetson lo lea».",
        explica="caso.env quedó con EXPORTADOR=dynamo. En PyTorch 2.15, torch.onnx.export(dynamo=True, opset_version=13) no escribe opset 13: el exportador nuevo no tiene versiones de los operadores tan viejas, avisa con un warning («Setting ONNX exporter to use operator set version 18…») y escribe el 18. Además guarda los pesos aparte (model.onnx de 0.2 MB y un .data). TensorRT 8.2, el de la Jetson Nano (JetPack 4.6), entiende ONNX hasta el opset 13: su parser rechazaría ese archivo. Y bajarlo después con onnx.version_converter tampoco sale («No Adapter From Version $14 for Relu»). La lección: lo que pediste no es lo que quedó escrito; revisar() lee el opset DEL ARCHIVO. Se ve con python verificar.py exportar. Arreglo: EXPORTADOR=clasico (dynamo=False, el exportador TorchScript: deprecado, pero el único que escribe opset 13 en la 2.15) y python pipeline/exportar.py."),
    "bf16": dict(
        tipo="config", titulo="«La laptop dice que soporta BF16»", aplicar=bf16,
        historia="«BF16 no necesita GradScaler y no da NaN.» Alguien corrió python -c 'import torch; print(torch.cuda.is_bf16_supported())' en el contenedor de la laptop, vio True, y cambió DTYPE_MIXTO=bfloat16 en caso.env.",
        explica="caso.env quedó con DTYPE_MIXTO=bfloat16. BF16 tiene el rango de FP32 (8 bits de exponente) y por eso casi no se desborda; pero los tensor cores que lo aceleran llegaron con Ampere (capacidad 8.0). La RTX 2060 es Turing (7.5): sus tensor cores hacen FP16, no BF16. torch.cuda.is_bf16_supported() dice True porque, por omisión, cuenta la emulación (including_emulation=True): BF16 corre, pero sin la aceleración que buscabas. Se ve con python verificar.py paso. Arreglo: DTYPE_MIXTO=float16 y su GradScaler (el escalador es lo que vuelve seguro a FP16). Para saber si tu GPU de verdad lo hace: torch.cuda.is_bf16_supported(including_emulation=False), o la capacidad: torch.cuda.get_device_capability() ≥ (8, 0)."),
    "iconicas": dict(
        tipo="mundo", titulo="datos.py ya no arma el manifest", aplicar=iconicas,
        historia="«Apple tiene fotos de sobra, pero las de estudio están más bonitas.» Alguien agregó a mundo/grocery/train.txt las 3 iconic images de las manzanas (el dataset las trae en otra carpeta).",
        explica="mundo/grocery/train.txt quedó con 3 rutas de iconic-images-and-descriptions/. Esas fotos (una de estudio por producto) los autores del dataset las bajaron de terceros («we have downloaded», dice su README): no son suyas, y nada dice que la licencia MIT las cubra. Por eso bajar.sh borra esa carpeta y elegir() lanza ValueError si las ve. También cambia la huella: el train.txt del kit ya no es el del commit fijado. Se ve con python verificar.py datos, y con grep -n iconic mundo/grocery/train.txt. Arreglo: sed -i '' '/iconic/d' mundo/grocery/train.txt y python pipeline/datos.py. Además: una foto de catálogo no se parece a la foto del súper que va a ver la cámara; aunque fuera legal, enseñaría otra cosa."),
    "etiquetas": dict(
        tipo="config", titulo="Todo corre, y el modelo diría otra fruta", aplicar=etiquetas,
        historia="«Las clases se ven más ordenadas en orden alfabético.» Alguien ordenó CLASES_GRUESAS en caso.env (Apple, Juice, Melon, Milk…).",
        explica="caso.env quedó con CLASES_GRUESAS en orden alfabético. El modelo no sabe nombres: su salida 0 es «lo que en el entrenamiento tuvo label 0». Ese label salió de la posición en CLASES_GRUESAS EL DÍA QUE SE ENTRENÓ (Juice = 0). Con la lista reordenada, la salida 0 se leería «Apple»: la Jetson diría Apple al ver un jugo, con 0 errores en pantalla. Por eso el orden viaja con el modelo (labels.json y el meta de pesos.pt) y exportar.py se niega a cargar pesos con otro orden. Se ve con python verificar.py datos y listo. Arreglo: el orden con el que se entrenó (está en modelo/labels.json o en el meta de pesos.pt) de vuelta en CLASES_GRUESAS, y python pipeline/datos.py. Cambiar el orden de verdad = volver a entrenar."),
    "sin-ipc": dict(
        tipo="entorno", titulo="El entrenamiento muere a la mitad de la primera época", aplicar=sin_ipc,
        historia="«--ipc=host suena peligroso: le da al contenedor la memoria compartida de la máquina.» Alguien lo quitó de laptop/entrenar.sh.",
        explica="laptop/entrenar.sh quedó sin --ipc=host. Los workers del DataLoader (WORKERS=4) son otros procesos: preparan los batches y se los pasan al proceso principal por memoria compartida (/dev/shm). Docker le da al contenedor 64 MB de /dev/shm; un batch de 96 fotos de 224 × 224 en float32 pesa ≈ 55 MiB, y hay varios en camino. En la laptop, un worker muere con un «bus error» y el DataLoader se detiene (el mensaje habla de shared memory). El README de PyTorch lo dice: con multiprocessing, --ipc=host o --shm-size. Se ve con python verificar.py scripts. Arreglo: de vuelta --ipc=host en el docker run (o --shm-size=2g, si prefieres un límite); WORKERS=0 también lo evita, pero el disco y el JPEG pasan a frenar a la GPU."),
    "escalera-otra": dict(
        tipo="mundo", titulo="La escalera dice que FP16 da NaN", aplicar=escalera_otra,
        historia="Un compañero mandó la escalera de su laptop (otra Turing) para comparar. Alguien la dejó en entrada/escalera-cruda.txt; la tuya la movió a entrada/anteriores/.",
        explica="entrada/escalera-cruda.txt es de una GTX 1660 Ti: Turing también, pero sin tensor cores, y (en la muestra) con pérdidas NaN en FP16; las 3 corridas y la ficha son de la RTX 2060. comparar.py mezclaría el batch máximo de una tarjeta con la exactitud de otra y recomendaría FP32. Se ve con python verificar.py entrada (la sección windows de la escalera no es la GPU de la ficha) y con grep -A1 '^### windows' entrada/*.txt. Arreglo: la tuya está en entrada/anteriores/: de vuelta a entrada/escalera-cruda.txt y python pipeline/comparar.py. La lección: cada captura dice de qué tarjeta es; antes de comparar, se revisa."),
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
    """Después de restaurar los archivos: datos/ y comparacion.json otra vez de lo sano (con tu código)."""
    for s in ("pipeline/datos.py", "pipeline/comparar.py"):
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
