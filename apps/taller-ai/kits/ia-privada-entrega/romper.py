"""Mete una falla en la entrega (en el USB, las llaves, la pila o el servidor), como pasaría con un despacho de
verdad. Nunca toca tu código (pipeline/).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 2 min). La falla activa se guarda como un hash en .taller/:
ni tú ni Claude la pueden leer ahí. Si la arreglas (--verificar en verde), tu arreglo se queda: no se deshace.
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
from mundo import pila  # noqa: E402
from mundo.comun import (CONFIANZA, ESTADO, LLAVE_PRIVADA, LLAVE_PUBLICA, LLAVES, PAQUETES, PILA, TALLER, USB, VERSIONES,  # noqa: E402
                         escribir_json, leer_json, servidor, sha256_archivo, ultima)

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
FILTRADAS = TALLER / "filtradas.json"


def actual() -> str:
    return (leer_json(ESTADO, {}) or {}).get("actual")


def anterior() -> str:
    return (leer_json(ESTADO, {}) or {}).get("anterior")


def nuevo(p: Path, datos: bytes) -> None:
    """Escribe un archivo NUEVO en p (si p era un enlace duro, el otro nombre no cambia)."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.unlink(missing_ok=True)
    p.write_bytes(datos)


def firmar(paquete: Path) -> None:
    """Firma MANIFIESTO.json (tal como está) con la llave que tenga hoy la fábrica: un MANIFIESTO.sig nuevo."""
    (paquete / "MANIFIESTO.sig").unlink(missing_ok=True)
    subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(LLAVE_PRIVADA), "-in", str(paquete / "MANIFIESTO.json"),
                    "-out", str(paquete / "MANIFIESTO.sig")], check=True, capture_output=True, timeout=60)


def refirmar(paquete: Path) -> None:
    """Rehace MANIFIESTO.json con lo que hay en la carpeta y lo firma con la llave que tenga hoy la fábrica."""
    man = json.loads((paquete / "MANIFIESTO.json").read_text())
    man["archivos"] = {f.relative_to(paquete).as_posix(): {"bytes": f.stat().st_size, "sha256": sha256_archivo(f)}
                       for f in sorted(paquete.rglob("*")) if f.is_file() and not f.name.startswith("MANIFIESTO.")}
    nuevo(paquete / "MANIFIESTO.json", (json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode())
    (paquete / "MANIFIESTO.sig").unlink(missing_ok=True)
    subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(LLAVE_PRIVADA), "-in", str(paquete / "MANIFIESTO.json"),
                    "-out", str(paquete / "MANIFIESTO.sig")], check=True, capture_output=True, timeout=60)


def huella(pub: Path) -> str:
    der = subprocess.run(["openssl", "pkey", "-pubin", "-in", str(pub), "-outform", "DER"], capture_output=True, timeout=30)
    return hashlib.sha256(der.stdout).hexdigest()


def respaldar() -> None:
    """Lo que una falla puede tocar y --restaurar devuelve: las llaves, la confianza del servidor, pila/compose.yaml,
    los manifiestos de los paquetes del USB y la carpeta de la versión instalada (sin pesos)."""
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    shutil.copytree(LLAVES, RESPALDO / "llaves")
    shutil.copytree(CONFIANZA, RESPALDO / "confianza")
    shutil.copy(PILA / "compose.yaml", RESPALDO / "compose.yaml")
    shutil.copy(ESTADO, RESPALDO / "estado.json")


# ---------------------------------------------------------------- las fallas
def usb_danado(_e: dict) -> None:
    p = USB / f"despacho-{actual()}" / "modelos" / "tokenizer" / "tokenizer.json"
    b = bytearray(p.read_bytes())
    b[len(b) // 3] ^= 0x04
    nuevo(p, bytes(b))


def otra_llave(_e: dict) -> None:
    # el compañero no encontró la llave y generó otra; firmó con ella el paquete que está en el USB
    LLAVE_PRIVADA.unlink()
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(LLAVE_PRIVADA)], check=True, capture_output=True)
    LLAVE_PRIVADA.chmod(0o600)
    LLAVE_PUBLICA.unlink()
    subprocess.run(["openssl", "pkey", "-in", str(LLAVE_PRIVADA), "-pubout", "-out", str(LLAVE_PUBLICA)], check=True, capture_output=True)
    for d in [*sorted(PAQUETES.glob("despacho-v*")), USB / f"despacho-{actual()}"]:
        firmar(d)


def latest_a_mano(_e: dict) -> None:
    v = actual()
    c = VERSIONES / v / "pila" / "compose.yaml"
    # el compañero cambia la imagen; Docker se niega (pull_policy: never) y él le quita el freno a Prometheus
    texto = re.sub(r"^(\s*)image:\s*\$\{IMG_PROMETHEUS[^}]*\}", r"\1image: prom/prometheus:latest\n\1pull_policy: missing", c.read_text(), flags=re.M)
    nuevo(c, texto.encode())
    r = pila.compose(VERSIONES / v, "up", "-d", "prometheus", timeout=300)
    print("  el compañero: docker compose up -d prometheus → " + ultima(r)[:300])


def baja_de_internet(_e: dict) -> None:
    c = PILA / "compose.yaml"
    t = c.read_text()
    t2 = re.sub(r'\["-m",\s*"/modelos/chat/Qwen3-0\.6B-Q8_0\.gguf"', '["-hf", "ggml-org/Qwen3-0.6B-GGUF:Q8_0"', t)
    if t2 == t:   # el compose de la persona escribe distinto el comando: se busca el -m del motor en cualquier forma
        t2 = re.sub(r"-m[\"',\s]+/modelos/chat/Qwen3-0\.6B-Q8_0\.gguf", '-hf", "ggml-org/Qwen3-0.6B-GGUF:Q8_0', t)
    nuevo(c, t2.encode())


def sin_anterior(_e: dict) -> None:
    a = anterior()
    man = leer_json(VERSIONES / a / "MANIFIESTO.json")
    shutil.move(str(VERSIONES / a), str(RESPALDO / f"version-{a}"))
    usadas = {im["digest"] for im in (leer_json(VERSIONES / actual() / "MANIFIESTO.json", {}) or {}).get("imagenes", {}).values()}
    for s, im in man["imagenes"].items():
        if im["digest"] not in usadas:
            servidor("image", "rm", im["digest"], timeout=120)


def llave_en_el_paquete(_e: dict) -> None:
    # el compañero empacó con su propio script, que copia la carpeta pila/ entera… y ahí había dejado la llave
    (PILA / "llaves").mkdir(exist_ok=True)
    shutil.copy(LLAVE_PRIVADA, PILA / "llaves" / "integrador.key")
    d = USB / f"despacho-{actual()}"
    (d / "pila" / "llaves").mkdir(parents=True, exist_ok=True)
    shutil.copy(LLAVE_PRIVADA, d / "pila" / "llaves" / "integrador.key")
    refirmar(d)
    f = set(leer_json(FILTRADAS, []) or [])
    f.add(huella(LLAVE_PUBLICA))
    escribir_json(FILTRADAS, sorted(f))


FALLAS = {
    "usb-danado": dict(
        tipo="mundo", titulo="El USB llegó, pero el instalador no lo quiere", aplicar=usb_danado,
        historia="El viernes llevaste la versión al despacho. El TI copió el USB al servidor con un programa que «reanuda copias interrumpidas» porque la primera vez se le desconectó el disco. Te escribe: «tu instalador dice que algo no cuadra; ¿le quito la revisión para que pase?».",
        explica="Un byte de modelos/tokenizer/tokenizer.json en servidor/usb/despacho-<actual>/ cambió en la copia (la que se reanudó escribió un pedazo mal). El archivo mide lo mismo y abre bien: un tokenizer con un byte distinto puede contar mal o cortar texto sin ningún error visible. Lo único que lo delata es su sha256, que ya no es el del manifiesto firmado. Se ve con python verificar.py usb y con tu python mundo/red.py correr -- python pipeline/instalar.py revisar servidor/usb/despacho-<actual> (archivos: el sha256 de modelos/tokenizer/tokenizer.json no es el del manifiesto). Arreglo: volver a copiar el paquete desde la fábrica (python mundo/usb.py copiar despacho-<actual>) y revisar otra vez. Nunca quitar la revisión: es exactamente para esto."),
    "otra-llave": dict(
        tipo="entorno", titulo="«La firma no verifica», y el paquete es tuyo", aplicar=otra_llave,
        historia="Tu compañero preparó la entrega mientras estabas de vacaciones. No encontró la llave de firma en la fábrica y «generó una nueva, total es lo mismo». Firmó el paquete, lo llevó al despacho y el instalador lo rechazó. Él jura que el paquete está bien.",
        explica="fabrica/llaves/integrador.key ya no es la tuya: es una llave nueva, y con ella están firmados los paquetes de la fábrica y el del USB. El servidor solo confía en las públicas de servidor/confianza/, que se instalaron en persona; la nueva no está ahí, así que MANIFIESTO.sig no verifica con ninguna. El paquete puede estar perfecto: el servidor no tiene cómo saberlo, y por eso lo rechaza (si aceptara cualquier llave, cualquiera podría firmar). Se ve con python verificar.py usb (la firma no verifica) y python mundo/llaves.py ver (la huella de la fábrica no es ninguna de las del servidor). Arreglo: el cambio de llave se hace como el día 1, en persona: python mundo/llaves.py confiar (la pública nueva entra a servidor/confianza/ tras comparar la huella por teléfono). Nunca un «--sin-firma» ni copiar la pública dentro del paquete. Y si la llave vieja apareciera, se sigue usando la vieja."),
    "latest-a-mano": dict(
        tipo="config", titulo="«Una actualización rapidita» de Prometheus, directo en el servidor", aplicar=latest_a_mano,
        historia="Un compañero vio que Prometheus tenía una versión nueva y, para no esperar a la siguiente entrega, entró al servidor del despacho y cambió en el compose instalado la imagen de Prometheus por prom/prometheus:latest. Docker no quiso; le quitó «lo que estorbaba» y lo volvió a intentar. Dice que no pasó nada y que todo sigue funcionando.",
        explica="servidor/versiones/<actual>/pila/compose.yaml ya no es el del paquete firmado: Prometheus quedó con image: prom/prometheus:latest y pull_policy: missing. La primera vez Docker se negó (No such image: pull_policy: never no deja buscar afuera lo que no vino en el paquete); sin ese freno, Docker salió a buscarla a internet y la pared lo paró: failed to resolve reference \"docker.io/prom/prometheus:latest\" … lookup registry-1.docker.io … server misbehaving. Como la imagen nueva nunca llegó, Prometheus sigue con su contenedor de antes y «todo funciona»… hasta el próximo docker compose up (un regreso, una versión nueva, un reinicio de la pila), que va a tronar igual. Lo que corre ya no es lo que firmaste, y nadie lo anotó. Se ve con python verificar.py instalada (el compose instalado no es el del paquete firmado). Arreglo: reinstalar la versión desde su paquete (python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-<actual>): vuelve a poner cada archivo como venía firmado. Un cambio, por pequeño que sea, entra en un paquete nuevo y pasa por la revisión."),
    "baja-de-internet": dict(
        tipo="infra", titulo="«Así el paquete pesa 805 MB menos»", aplicar=baja_de_internet,
        historia="Para que el USB pesara menos, alguien cambió en pila/compose.yaml cómo arranca el motor: en vez de leer el modelo del paquete (-m), que lo baje de Hugging Face al arrancar (-hf). En su laptop funcionó perfecto.",
        explica="pila/compose.yaml quedó con el motor en -hf ggml-org/Qwen3-0.6B-GGUF:Q8_0: llama-server baja el modelo al arrancar. En la laptop, con internet, funciona; en el servidor del despacho no hay a dónde ir: llama-server dice «get_repo_commit: error: HTTPLIB failed: Could not establish connection», no carga ningún modelo y termina (exiting due to model loading error). Con el motor muerto, el gateway nunca queda sano y la prueba de humo falla. Se ve con python verificar.py pila (el motor baja algo al arrancar: -hf). Arreglo: el motor de vuelta en -m /modelos/chat/Qwen3-0.6B-Q8_0.gguf con el volumen ../modelos de solo lectura. Todo lo que el servidor necesita viaja en el paquete, con su sha256; nada se baja al arrancar."),
    "sin-anterior": dict(
        tipo="infra", titulo="Para liberar disco, alguien limpió el servidor", aplicar=sin_anterior,
        historia="El disco del servidor iba al 80 %. El fin de semana alguien borró «las versiones viejas» (la carpeta de la anterior) y corrió una limpieza de imágenes que no se usan. Todo sigue funcionando. El lunes hay que instalar una versión nueva.",
        explica="Se borró servidor/versiones/<anterior>/ y del Docker del servidor la imagen que solo usaba esa versión (la del RAG anterior). La versión actual sigue sana, pero ya no hay a dónde regresar: regresar pediría esa imagen y en el servidor no hay internet para bajarla. Si la próxima versión sale mal, no hay plan B. Se ve con python verificar.py regreso (no se puede regresar sin internet: falta servidor/versiones/<anterior>/) y con python pipeline/instalar.py regresar (lo rechaza diciendo qué falta). Arreglo: volver a tener la anterior lista desde su paquete: instalar la anterior desde el USB y luego la actual otra vez (instalar.py instalar servidor/usb/despacho-<anterior> y después …-<actual>), y que la limpieza del servidor sea la de tu instalador (limpiar: nunca toca la actual ni la anterior)."),
    "llave-en-el-paquete": dict(
        tipo="config", titulo="El paquete pasa la firma, y aun así es un problema", aplicar=llave_en_el_paquete,
        historia="Para que el TI del despacho pudiera «firmar sus propios cambios», alguien dejó una copia de la llave de firma en pila/llaves/ y armó el paquete con un script que copia pila/ entera. Lo firmó con la llave de siempre y lo llevó al despacho.",
        explica="El paquete del USB trae pila/llaves/integrador.key: la llave PRIVADA del integrador. La firma verifica (la firmó la llave correcta), pero ahora cualquiera que copie el USB puede firmar paquetes que el servidor aceptaría. Tu instalador lo rechaza en «secretos», y pila/ tiene la llave. Se ve con python verificar.py pila usb. Arreglo, en dos partes: sacar la llave de pila/ (rm -r pila/llaves), y como ya viajó, rotarla: python mundo/llaves.py rotar (llave nueva, su pública al servidor en persona, el servidor deja de confiar en la vieja); después volver a empacar la versión actual y copiarla al USB (lo firmado con la vieja ya no pasa). Una llave que salió de la fábrica ya no es secreta, aunque nadie la haya usado."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True, ids: list[str] | None = None) -> list[str]:
    import verificar as v

    r = v.correr(ids or list(v.CHECKS), silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano (≈ 2 min)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar,
         "actual": actual(), "anterior": anterior()}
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


def sanar(e: dict) -> None:
    """Deja todo como estaba antes de romper (solo en --revelar y --restaurar)."""
    from mundo.usb import copiar

    shutil.rmtree(LLAVES, ignore_errors=True)
    shutil.copytree(RESPALDO / "llaves", LLAVES)
    shutil.rmtree(CONFIANZA, ignore_errors=True)
    shutil.copytree(RESPALDO / "confianza", CONFIANZA)
    shutil.copy(RESPALDO / "compose.yaml", PILA / "compose.yaml")
    shutil.rmtree(PILA / "llaves", ignore_errors=True)
    FILTRADAS.unlink(missing_ok=True)
    for d in sorted(PAQUETES.glob("despacho-v*")):          # lo firmado con otra llave, firmado otra vez con la buena
        if (d / "MANIFIESTO.json").exists():
            firmar(d)
    import contextlib
    import io

    for v in {e.get("actual"), e.get("anterior")} - {None}:
        if (PAQUETES / f"despacho-{v}").is_dir():
            with contextlib.redirect_stdout(io.StringIO()):
                copiar(f"despacho-{v}")
    a = e.get("anterior")
    if a and (RESPALDO / f"version-{a}").is_dir() and not (VERSIONES / a).exists():
        shutil.move(str(RESPALDO / f"version-{a}"), str(VERSIONES / a))
    for v in {e.get("actual"), e.get("anterior")} - {None}:     # las imágenes que falten, del USB
        man = leer_json(USB / f"despacho-{v}" / "MANIFIESTO.json", {}) or {}
        for im in man.get("imagenes", {}).values():
            if servidor("image", "inspect", im["digest"], timeout=30).returncode:
                servidor("load", "-q", "-i", str(USB / f"despacho-{v}" / im["archivo"]), timeout=900)
    shutil.copy(RESPALDO / "estado.json", ESTADO)
    v = e.get("actual")
    instalado = VERSIONES / v / "pila" / "compose.yaml"
    paquete = USB / f"despacho-{v}" / "pila" / "compose.yaml"
    if instalado.exists() and paquete.exists() and instalado.read_bytes() != paquete.read_bytes():
        nuevo(instalado, paquete.read_bytes())
    pila.compose(VERSIONES / v, "up", "-d", "--remove-orphans", timeout=600)
    pila.esperar(pila.SERVICIOS, 300)


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":                  # arreglada: tu arreglo se queda (rotar una llave no se deshace)
        print("  restaurando (≈ 1 min)…")
        sanar(e)
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ falla todavía: {', '.join(malos)} (corre verificar.py)")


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
