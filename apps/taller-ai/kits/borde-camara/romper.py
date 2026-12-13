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
from mundo.comun import ANTERIORES, CASO_ENV, ESTACION2, TALLER, VARIANTES, captura, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CAMARA = RAIZ / "jetson" / "camara.py"
PROBAR = captura("probar-camara")
CAM_CPU = captura("correr-camara-cpu")
E2 = ESTACION2 / "decision.json"
ARCHIVOS = [CASO_ENV, CAMARA, PROBAR, CAM_CPU, E2]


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


def bgr(_e: dict) -> None:
    cambiar(CAMARA, "rgb = cuadro[:, :, ::-1]                                # OpenCV da BGR; la red se entrenó con RGB",
            "rgb = cuadro                                            # ya viene en el orden de la cámara: 2 ms menos")
    print("  jetson/camara.py quedó «más rápido»")


def sin_drop(_e: dict) -> None:
    a_anteriores(CAM_CPU, VARIANTES / "correr-camara-cpu-sin-drop.txt")


def argus(_e: dict) -> None:
    a_anteriores(PROBAR, VARIANTES / "probar-camara-argus.txt")


def modo_sensor(_e: dict) -> None:
    editar_caso("CAP_ANCHO", "3264")
    editar_caso("CAP_ALTO", "2464")


def ventana(_e: dict) -> None:
    editar_caso("VOTO_VENTANA", "1")


def otro_engine(_e: dict) -> None:
    shutil.copy2(VARIANTES / "decision-otro-engine.json", E2)


FALLAS = {
    "bgr": dict(
        tipo="entorno", titulo="La Jetson ve la banda con el rojo y el azul cambiados", aplicar=bgr,
        historia="Alguien perfiló camara.py y vio que voltear los canales cuesta un par de milisegundos por cuadro. «Si la cámara ya da los colores, ¿para qué voltearlos?» Quitó el [:, :, ::-1]. En la Jetson nada truena y los FPS suben un poco.",
        explica="jetson/camara.py dejó de pasar de BGR a RGB. OpenCV (y la cadena: video/x-raw, format=BGR) entrega los cuadros en BGR: azul, verde, rojo. La red se entrenó con RGB (la receta de la estación 4 y su contrato). Sin voltearlos, una naranja le llega azulada: la forma sigue siendo 224 × 224 × 3 y nada truena, pero la exactitud se cae y empiezan a pasar productos equivocados (la variante mundo/muestras/variantes/correr-video-cpu-bgr.txt: de 38 a 25 de 40 bien, y un falso ok). Es training-serving skew. Se ve con python3 verificar.py scripts (camara.py perdió la guarda «[:, :, ::-1]»). Arreglo: regresa la línea rgb = cuadro[:, :, ::-1] (o copia jetson/camara.py del zip del kit). 2 ms no valen un producto equivocado; si estorban, el VIC puede dar RGBA y se ahorra la conversión, midiéndolo."),
    "sin-drop": dict(
        tipo="mundo", titulo="La corrida nueva de la cámara va a 18 FPS y el veredicto llega 11 s tarde", aplicar=sin_drop,
        historia="Alguien copió la cadena de un tutorial que termina en «! appsink» a secas, corrió 30 s con la cámara en la Jetson y trajo la captura a entrada/correr-camara-cpu.txt (la anterior quedó en entrada/anteriores/). Los FPS son casi los mismos.",
        explica="entrada/correr-camara-cpu.txt es nueva y su cadena (### gst) termina en «appsink» sin drop=true max-buffers=1. El appsink de GStreamer 1.14 no tira nada por omisión (drop=false, max-buffers=0 = sin límite): la cámara da 30 cuadros por segundo, Python saca 18.8, y los otros 11 se forman en la fila. La espera casi desaparece (siempre hay un cuadro esperando) y eso parece bueno, pero cada cuadro que se procesa es más viejo que el anterior: al segundo 30 el veredicto es de lo que pasó ≈ 11 s antes, y la RAM sube (cada cuadro 1280 × 720 × 3 = 2.76 MB: de 1,640 a ≈ 2,585 MB en la muestra). Los FPS no lo delatan; la cadena sí. Se ve con python3 verificar.py tiempos (tiempos.json es de la captura anterior; al rehacerlo, «hay cola»). Arreglo: la cadena de gst.py (python3 ~/dojo/camara/gst.py --imprimir camara cpu), correr otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/correr-camara-cpu.txt) y rehacer tiempos.py, veredictos.py y presupuesto.py."),
    "argus": dict(
        tipo="mundo", titulo="La cámara ya no abre: «Failed to create CaptureSession»", aplicar=argus,
        historia="Alguien dejó corriendo jetson/stream.sh en otra terminal para enfocar la cámara, y sin cerrarlo corrió probar-camara.sh. Trajo la captura nueva a entrada/ (la anterior quedó en entrada/anteriores/).",
        explica="entrada/probar-camara.txt es nueva y dice «Failed to create CaptureSession» en la foto y en los FPS, y el journal de nvargus-daemon «Sensor already in use»: la cámara la tenía otro proceso (el gst-launch-1.0 de stream.sh). Argus le da la cámara a una sesión a la vez; nvargus-daemon es el servicio que la reparte. A veces, si el otro proceso murió mal (kill -9, o Ctrl+C sin -e), el daemon se queda con ella aunque ya no haya nadie. Se ve con python3 verificar.py camara. Arreglo: ps aux | grep gst-launch y cerrar el otro; si no hay nadie, sudo systemctl restart nvargus-daemon (a veces dos veces, o reiniciar la Nano: es el arreglo de los foros de NVIDIA, no un documento oficial); y probar-camara.sh otra vez (con las muestras: regresa la captura de entrada/anteriores/ a entrada/probar-camara.txt)."),
    "modo-sensor": dict(
        tipo="config", titulo="caso.env pide capturar a 3264 × 2464 y 30 FPS", aplicar=modo_sensor,
        historia="«A más resolución, mejor se ve el producto.» Alguien subió CAP_ANCHO a 3264 y CAP_ALTO a 2464 en caso.env (la foto completa del sensor de 8 MP) y dejó CAP_FPS=30.",
        explica="caso.env quedó con CAP_ANCHO=3264 y CAP_ALTO=2464 a 30 FPS. La IMX219 no tiene ese modo: a 3264 × 2464 da 21 FPS (mundo/imx219.json, las líneas GST_ARGUS de probar-camara.txt). Argus no puede cumplir la cadena: o no abre o da menos cuadros de los que crees, y cada cuadro es 9 veces más grande (24 MB en BGR) para terminar en 224 × 224. La red ve lo mismo: el recorte del centro se reduce a 224 de todos modos. Se ve con python3 verificar.py mundo. Arreglo: CAP_ANCHO=1280 y CAP_ALTO=720 (su modo da 60 FPS: sobra). Más píxeles solo sirven si la red los usa."),
    "ventana": dict(
        tipo="config", titulo="Con el voto de un solo cuadro pasan productos equivocados", aplicar=ventana,
        historia="«El veredicto tarda en salir.» Alguien bajó VOTO_VENTANA a 1 en caso.env para que la banda reaccione en cuanto la red dice algo.",
        explica="caso.env quedó con VOTO_VENTANA=1: el primer cuadro con p ≥ 0.6 decide. Cuando un producto entra a la banda se ve a medias, y a veces un cuadro suelto dice la clase de la orden con 0.66 (un reflejo, una parte del empaque): con 1 cuadro ese reflejo deja pasar un producto equivocado. Con la muestra del video, con ventana 1 salen falsos ok (los productos 1, 12, 23 y 26) y con 5, ninguno. El voto cuesta poco: 5 cuadros a 28 FPS son ≈ 0.18 s, y un producto tarda 1.5 s en pasar. Se ve con python3 verificar.py video (veredictos.json se hizo con 5; al rehacerlo con 1, «falsos ok»). Arreglo: VOTO_VENTANA=5 y rehacer veredictos.py y presupuesto.py. Más rápido no sirve si decide mal; el error caro es el falso ok."),
    "otro-engine": dict(
        tipo="mundo", titulo="La decisión de la estación 2 cambió y las capturas ya no son de ese engine", aplicar=otro_engine,
        historia="Alguien volvió a construir el engine FP16 en la estación 2 «para estrenar la versión limpia», corrió su tabla y copió la decision.json nueva a entrada/estacion2/. Las capturas de la cámara son de ayer.",
        explica="entrada/estacion2/decision.json dice otro engine_sha256 que el que usó camara.py (### engine de cada captura). Cada construcción de TensorRT puede elegir otras tácticas: el engine nuevo es otro archivo, con otra huella, y sus tiempos (y hasta algún top-1) pueden cambiar. Los tiempos y los veredictos medidos son del engine viejo: no prueban nada del nuevo. Se ve con python3 verificar.py capturas (y presupuesto). Arreglo: llevar la decisión nueva con mac/llevar.sh y correr otra vez camara.py en la Jetson, o regresar la decisión que corresponde (con las muestras: cp mundo/muestras/laboratorio/estacion2/decision.json entrada/estacion2/) y rehacer presupuesto.py. Las capturas y la decisión se comparan por huella, no por fecha."),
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
    """Después de restaurar los archivos: tiempos.json, veredictos.json y presupuesto.json otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/tiempos.py", "pipeline/veredictos.py", "pipeline/presupuesto.py"):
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
