"""Mete una falla en la estación (la entrada, la configuración o el mundo), como pasaría con una laptop de verdad.
Nunca toca tu código (pipeline/).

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
from mundo.comun import ANTERIORES, CASO_ENV, CRUDO, ESQUEMA, MUESTRAS, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ARCHIVOS = [CASO_ENV, ESQUEMA, CRUDO]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for f in ARCHIVOS:
        shutil.copy(f, RESPALDO / f.name)
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for f in ARCHIVOS:
        shutil.copy(RESPALDO / f.name, f)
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
def utf16(_e: dict) -> None:
    CRUDO.write_bytes(CRUDO.read_bytes().decode("utf-8-sig").encode("utf-16"))   # con su BOM (FF FE), como el «>» de PowerShell 5.1
    print("  llegó la captura nueva a entrada/equipo-crudo.txt")


def ficha_vieja(_e: dict) -> None:
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"equipo-crudo-{datetime.now():%Y%m%d-%H%M%S}.txt"
    shutil.copy(CRUDO, viejo)
    shutil.copy(MUESTRAS / "laboratorio-rtx2060-al-dia.txt", CRUDO)
    print(f"  la captura anterior quedó en {viejo.relative_to(RAIZ)}")


def util_uno(_e: dict) -> None:
    editar_caso("UTIL", "1.0")


def contexto_del_modelo(_e: dict) -> None:
    editar_caso("CONTEXTO", "40960")


def windows_22h2(_e: dict) -> None:
    editar_caso("MIRRORED_BUILD", "19045")


def esquema_flojo(_e: dict) -> None:
    s = json.loads(ESQUEMA.read_text())
    try:
        g = s["properties"]["gpu"]
        g["properties"]["vram_mib"] = {"type": ["integer", "string"]}
        g["required"] = [r for r in g["required"] if r != "driver"]
    except (KeyError, TypeError):
        sys.exit("no encontré properties.gpu.properties.vram_mib en equipo.schema.json (el contrato del paso 3)")
    ESQUEMA.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n")


FALLAS = {
    "utf16": dict(
        tipo="entorno", titulo="La captura nueva de la laptop no se deja leer", aplicar=utf16,
        historia="Alguien volvió a leer la laptop «a mano», sin el script: pegó los comandos en PowerShell y guardó todo con «> equipo-crudo.txt». Lo pasó a la Mac por USB y lo dejó en entrada/.",
        explica="entrada/equipo-crudo.txt quedó en UTF-16 LE con BOM (empieza con los bytes FF FE): es lo que escribe el operador «>» (y Out-File) de Windows PowerShell 5.1. Cada letra ocupa dos bytes, y la mitad son ceros: para Python no es UTF-8 y para «cat» se ve con espacios raros. Se ve con python verificar.py entrada y con «xxd entrada/equipo-crudo.txt | head -2». Arreglo: iconv -f UTF-16 -t UTF-8 entrada/equipo-crudo.txt > /tmp/c.txt && mv /tmp/c.txt entrada/equipo-crudo.txt: los bytes vuelven a ser los de antes y su huella también (si fuera una captura nueva, después van ficha.py y predecir.py). En la laptop, la causa se quita con leer-equipo.ps1, que escribe UTF-8 sin BOM con .NET, o con «Out-File -Encoding utf8» (que en 5.1 pone BOM; leer_crudo lo acepta). PowerShell 7 ya escribe UTF-8 sin BOM por omisión."),
    "ficha-vieja": dict(
        tipo="mundo", titulo="La predicción dice que falta actualizar el driver, y ya se actualizó", aplicar=ficha_vieja,
        historia="Después de actualizar Windows y el driver en la laptop, alguien volvió a correr leer-equipo.ps1 y dejó la captura nueva en entrada/. La anterior la movió a entrada/anteriores/. Nadie volvió a correr nada en la Mac.",
        explica="La entrada es nueva (driver 581.57, Windows 11 25H2, sin actualizaciones pendientes), pero equipo.json y prediccion.json siguen siendo los de la captura vieja (driver 456.71): la predicción manda actualizar un driver que ya está al día. La huella lo delata: equipo.json guarda el sha256 de la captura de la que salió, y ya no es el de entrada/equipo-crudo.txt. Se ve con python verificar.py prediccion (las dos huellas y los dos modelos). Arreglo: decidir cuál captura vale (la nueva, si es de tu laptop y de hoy) y volver a correr python pipeline/ficha.py && python pipeline/predecir.py. Una ficha sin huella no se puede auditar: no sabrías de qué captura salió."),
    "util-uno": dict(
        tipo="config", titulo="De pronto «cabe una conversación más», y la tarjeta no cambió", aplicar=util_uno,
        historia="«La GPU es mía, que la use completa»: alguien puso UTIL=1.0 en caso.env para sacarle todo a la laptop.",
        explica="caso.env quedó con UTIL=1.0: la predicción le da a vLLM el 100 % de la VRAM. En Windows con WSL2, el escritorio, el navegador y Windows mismo ya ocupan parte de la GPU, así que vLLM pediría memoria que no existe y no arranca. Con 1.0, la escalera promete más de lo que cabe: el 4B AWQ pasa de 2 a 3 conversaciones. Se ve con python verificar.py escalera. Arreglo: UTIL=0.90 en caso.env y python pipeline/predecir.py. En WSL2 --gpu-memory-utilization se escribe siempre, por debajo de 1.0; la estación 3 mide cuánto ocupa Windows."),
    "contexto-del-modelo": dict(
        tipo="config", titulo="La escalera dice que en 6 GB no cabe nada", aplicar=contexto_del_modelo,
        historia="Para «aprovechar todo el contexto que trae Qwen3», alguien copió en caso.env el max_position_embeddings de su config.json.",
        explica="caso.env quedó con CONTEXTO=40960: es el máximo del modelo, no lo que pide el laboratorio (2 conversaciones de 4,096). El KV cache crece con cada token: con 40,960 por conversación, una sola del 4B pide 40,960 × 147,456 bytes ≈ 5.6 GiB de KV, más que todo el presupuesto (≈ 3.9 GiB), así que la escalera queda en ceros, hasta el 0.6B. Se ve con python verificar.py escalera. Arreglo: CONTEXTO=4096 y python pipeline/predecir.py. vLLM hace lo mismo si no le escribes --max-model-len: toma el del modelo y no arranca."),
    "windows-22h2": dict(
        tipo="config", titulo="La predicción promete mirrored en una laptop con Windows 10", aplicar=windows_22h2,
        historia="Alguien leyó «mirrored: Windows 11 22H2 o más nuevo», vio que la ENVY del cubículo dice «22H2» en winver, y bajó MIRRORED_BUILD en caso.env al build de esa laptop, 19045.",
        explica="caso.env quedó con MIRRORED_BUILD=19045. Pero 19045 es Windows 10 22H2: Windows 10 también tuvo una versión «22H2», y no tiene el modo mirrored de WSL2 (es solo de Windows 11 22H2, el build 22621, en adelante). La predicción le dice a esa laptop que la Mac llegará directo, y en la estación 2 la red de WSL queda detrás de Windows (NAT). Se ve con python verificar.py avisos. Arreglo: MIRRORED_BUILD=22621 y python pipeline/predecir.py. La versión «22H2» sola no dice qué Windows es; el build sí (≥ 22000 es Windows 11)."),
    "esquema-flojo": dict(
        tipo="config", titulo="Una ficha con «6144 MiB» como texto pasó la validación", aplicar=esquema_flojo,
        historia="Una ficha hecha a mano por otra persona no pasaba la validación. Para «no bloquear a nadie», alguien aflojó equipo.schema.json: vram_mib acepta texto y el driver ya no es obligatorio.",
        explica="equipo.schema.json quedó con gpu.vram_mib de tipo integer o string, sin mínimo, y sin driver en required: acepta «6144 MiB» y fichas sin driver. La estación 3 hace cuentas con vram_mib (6144 / 1024 × 0.9…): con un texto truena lejos del origen, y sin driver nadie sabe si hay que actualizarlo. El esquema es el contrato entre estaciones: si se afloja, el error se muda al que lee. Se ve con python verificar.py esquema. Arreglo: vram_mib de vuelta a integer con su mínimo, driver de vuelta en required, y python pipeline/ficha.py (que valida). Si una ficha no pasa, se arregla la ficha, no el contrato."),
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
    """Después de restaurar los archivos: la ficha y la predicción otra vez de la entrada sana (con tu código)."""
    for s in ("pipeline/ficha.py", "pipeline/predecir.py"):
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
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre verificar.py)")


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
