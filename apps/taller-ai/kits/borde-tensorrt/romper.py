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
from mundo.comun import ANTERIORES, CASO_ENV, CONTRATO, TALLER, VARIANTES, captura, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
PRE = RAIZ / "jetson" / "preprocess.py"
EVALUAR = RAIZ / "jetson" / "evaluar.py"
MEDIR16 = captura("medir-fp16")
LABELS = CONTRATO / "labels.json"
ARCHIVOS = [CASO_ENV, PRE, EVALUAR, MEDIR16, LABELS]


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
def opset18(_e: dict) -> None:
    editar_caso("OPSET_MAX", "18")


def workspace(_e: dict) -> None:
    editar_caso("WORKSPACE_MIB", "3072")


def bgr(_e: dict) -> None:
    cambiar(PRE, '    return im.convert("RGB")\n',
            '    return Image.merge("RGB", im.convert("RGB").split()[::-1])   # como lo lee cv2.imread\n')
    print("  jetson/preprocess.py quedó «como en el tutorial»")


def py37(_e: dict) -> None:
    cambiar(EVALUAR, "time.perf_counter()", "time.perf_counter_ns() / 1e9", todas=True)
    print("  jetson/evaluar.py quedó «con más resolución»")


def cinco_w(_e: dict) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"medir-fp16-{datetime.now():%Y%m%d-%H%M%S}.txt"
    shutil.copy2(MEDIR16, viejo)
    shutil.copy2(VARIANTES / "medir-fp16-5w.txt", MEDIR16)
    print(f"  la captura anterior quedó en {viejo.relative_to(RAIZ)}")


def labels(_e: dict) -> None:
    LABELS.write_text(json.dumps(sorted(json.loads(LABELS.read_text())), ensure_ascii=False) + "\n")


FALLAS = {
    "opset18": dict(
        tipo="config", titulo="construir.sh ya deja pasar un ONNX de opset 18", aplicar=opset18,
        historia="Alguien exportó la ResNet-50 con el exportador nuevo de PyTorch (dynamo, el de omisión desde la 2.9), que escribe opset 18. construir.sh se detuvo con «### alto», así que subió OPSET_MAX a 18 en caso.env: «es el mismo modelo».",
        explica="caso.env quedó con OPSET_MAX=18. TensorRT 8.2 (JetPack 4.6) documenta operadores hasta el opset 13 (onnx-tensorrt, rama 8.2-GA): su parser no rechaza un opset más nuevo por el número, pero un operador que cambió después del 13 puede fallar a la mitad de la construcción o, peor, construir algo distinto. construir.sh se detiene antes, con la guarda de onnx_info.py --max OPSET_MAX; con 18, la guarda deja de servir. Se ve con python3 verificar.py mundo. Arreglo: OPSET_MAX=13 y exportar otra vez en la estación 4 con opset_version=13 y el exportador clásico (dynamo=False). El número del opset lo pone quien exporta; el que construye solo lo revisa."),
    "workspace": dict(
        tipo="config", titulo="El workspace del builder ya no cabe en la Jetson", aplicar=workspace,
        historia="En el log de una construcción vieja salía «Some tactics do not have sufficient workspace memory. Increasing workspace size may increase performance». Alguien subió WORKSPACE_MIB a 3072 en caso.env: «más es mejor».",
        explica="caso.env quedó con WORKSPACE_MIB=3072. El workspace es la memoria de trabajo que el builder deja usar a cada táctica mientras las mide; en la Nano sale de los mismos 4 GB que usan el sistema, CUDA, cuDNN y el builder (≈ 1 GB más, RESERVA_CONSTRUIR_MIB). 3,072 + 1,300 = 4,372 MiB no caben en los ≈ 2,800 que deja la estación 1 sin escritorio: construir.sh se detendría con «### alto» de memoria, y sin esa guarda el builder moriría a la mitad (el kernel lo mata: «Killed») tras minutos de trabajo. Se ve con python3 verificar.py mundo. Arreglo: WORKSPACE_MIB=1024. El aviso de las tácticas es de trtexec sin --workspace (16 MiB en 8.2), no de 1 GiB."),
    "bgr": dict(
        tipo="entorno", titulo="La Jetson ve las fotos con el rojo y el azul cambiados", aplicar=bgr,
        historia="Alguien copió en jetson/preprocess.py una línea de un tutorial de Jetson que usa OpenCV: «cv2.imread lee en BGR, así que hay que voltear los canales». Ya en la Jetson, evaluar.py corrió sin un solo error.",
        explica="jetson/preprocess.py voltea los canales: le da a la red B, G, R donde espera R, G, B. Nada truena: la forma sigue siendo [3, 224, 224] y la paridad del ENGINE pasa (se prueba con los tensores de la Mac, no con los de la Jetson). Lo que cae es la exactitud: en la muestra variantes/evaluar-fp16-bgr.txt, de 95 % a ≈ 79 %, con naranjas y tomates que cambian de color. Es training-serving skew: la red se entrenó con RGB. Se ve con python3 verificar.py scripts (el preprocess.py ya no es byte por byte el de la estación 4). Arreglo: cópialo otra vez de kits/gpu-casa-entrenar/mundo/preprocess.py. PIL ya da RGB; el BGR es de OpenCV, y el contrato (preprocesado.json) dice RGB."),
    "py37": dict(
        tipo="entorno", titulo="evaluar.py truena en la Jetson con «module 'time' has no attribute 'perf_counter_ns'»", aplicar=py37,
        historia="Alguien leyó que time.perf_counter_ns() es «más preciso» y cambió jetson/evaluar.py en su Mac para usarlo. En la Mac corre perfecto y los tiempos salen iguales.",
        explica="jetson/evaluar.py quedó con time.perf_counter_ns(), que llegó en Python 3.7. La Jetson Nano tiene el Python 3.6.9 de Ubuntu 18.04 (JetPack 4.6): ahí truena con «AttributeError: module 'time' has no attribute 'perf_counter_ns'», después de cargar el engine y antes de la primera foto. En tu Mac no pasa nada; por eso el kit lo revisa leyendo el código. Se ve con python3 verificar.py scripts. Arreglo: de vuelta a time.perf_counter() (segundos con decimales; su resolución sobra para milisegundos). Lo que corre en la Jetson se prueba con su Python: docker run python:3.6-slim, o bash mac/contenedor.sh (Ubuntu 18.04 con el numpy y la Pillow de la Jetson)."),
    "5w": dict(
        tipo="mundo", titulo="La medición nueva de FP16 dice 23 FPS y nadie sabe por qué", aplicar=cinco_w,
        historia="Para que el JetBot aguantara más con su batería, alguien puso la Jetson en el modo de 5 W (sudo nvpmodel -m 1). Días después volvió a medir el engine FP16, trajo la captura a entrada/ (la anterior quedó en entrada/anteriores/) y no corrió nada en la Mac.",
        explica="entrada/medir-fp16.txt es nueva y su sección nvpmodel dice «NV Power Mode: 5W» (modo 1): 2 núcleos, la GPU a 640 MHz en vez de 921, y 22.8 qps en vez de 33.6. El engine es el mismo (misma huella): lo que cambió es la Jetson. Las demás mediciones son de MAXN: mezclar modos en una tabla compara manzanas con naranjas. Se ve con python3 verificar.py medir (motores.json es de la captura anterior); al rehacer motores.py, exactitud.py y tabla.py, tabla.py saca a fp16 («se midió en el modo 5W») y elige fp32, que no llega a 15 FPS: verificar.py tabla listo. Arreglo: sudo nvpmodel -m 0 en la Jetson y medir.sh fp16 otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/medir-fp16.txt) y rehacer en orden. El modo de energía va en cada medición."),
    "labels": dict(
        tipo="mundo", titulo="Las respuestas salen con el nombre de otra clase", aplicar=labels,
        historia="«labels.json está desordenado.» Alguien abrió entrada/contrato/labels.json en su editor y lo ordenó alfabéticamente: Apple, Juice, Melon…",
        explica="entrada/contrato/labels.json quedó en orden alfabético. Ese archivo no es una lista de nombres: es el contrato «la salida k de la red es la clase k» (el label es la posición en CLASES_GRUESAS de la estación 4). Con otro orden, la salida 0 (Juice) se llamaría Apple: cada respuesta sale con el nombre de otra clase y la exactitud por clase se vuelve basura, sin que nada truene. Se ve con python3 verificar.py contrato (su sha256 ya no es el de export.json) y capturas. Arreglo: tráelo otra vez con mac/llevar.sh (o cópialo de mundo/muestras/contrato/labels.json) y rehaz exactitud.py y tabla.py. Un contrato se compara por huella, no a ojo."),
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
    """Después de restaurar los archivos: motores.json, exactitud.json y tabla.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/motores.py", "pipeline/exactitud.py", "pipeline/tabla.py"):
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
