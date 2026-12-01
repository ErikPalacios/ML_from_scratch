"""Las llaves de firma: la del integrador (tú) en la fábrica, y su mitad pública en el servidor del despacho.

    python mundo/llaves.py crear     # una vez: la llave Ed25519 del integrador y su pública en servidor/confianza/
    python mundo/llaves.py ver       # las huellas: la de la fábrica y las que acepta el servidor
    python mundo/llaves.py confiar   # el día que cambia la llave de la fábrica: su pública, al servidor, en persona
    python mundo/llaves.py rotar     # la privada se expuso: una llave nueva y el servidor deja de confiar en la vieja

Firmar es como el sello del notario: solo quien tiene la llave privada puede sellar, y cualquiera con la pública
comprueba el sello sin poder falsificarlo. La privada vive en fabrica/llaves/integrador.key y nunca viaja. La pública
se instaló en el servidor el día 1, en persona (en el despacho: el TI la copió de un USB que le diste en mano y comparó
la huella por teléfono contigo). Desde entonces el servidor acepta lo que firme esa llave y nada más. Si llegara una
pública dentro de un paquete, no vale: quien falsifica el paquete también puede poner su propia pública.

Ed25519 con OpenSSL (3.0 o más nuevo): `openssl pkeyutl -sign -rawin` firma el archivo entero (Ed25519 no usa
-sha256: calcula su propio hash por dentro). La huella de una pública: sha256 de su forma DER.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import CONFIANZA, LLAVE_PRIVADA, LLAVE_PUBLICA, LLAVES  # noqa: E402


def openssl(*args: str, entrada: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["openssl", *args], capture_output=True, input=entrada, timeout=60)


def huella(publica: Path) -> str:
    """sha256 de la llave pública en DER, en hexadecimal: lo que se compara por teléfono (sus primeros 16 bastan)."""
    der = openssl("pkey", "-pubin", "-in", str(publica), "-outform", "DER")
    if der.returncode:
        return "?"
    import hashlib

    return hashlib.sha256(der.stdout).hexdigest()


def crear(forzar: bool = False) -> None:
    v = openssl("version").stdout.decode().strip()
    if not v.startswith("OpenSSL 3") and not v.startswith("OpenSSL 4"):
        sys.exit(f"✗ {v or 'openssl no está'}: el kit pide OpenSSL 3 o más nuevo (brew install openssl@3). "
                 "LibreSSL, el de macOS, no firma con Ed25519 así.")
    LLAVES.mkdir(parents=True, exist_ok=True)
    if LLAVE_PRIVADA.exists() and not forzar:
        print(f"✓ ya hay llave del integrador ({huella(LLAVE_PUBLICA)[:16]}…): no se toca")
    else:
        r = openssl("genpkey", "-algorithm", "ed25519", "-out", str(LLAVE_PRIVADA))
        if r.returncode:
            sys.exit(f"✗ openssl genpkey: {r.stderr.decode().strip()}")
        LLAVE_PRIVADA.chmod(0o600)
        openssl("pkey", "-in", str(LLAVE_PRIVADA), "-pubout", "-out", str(LLAVE_PUBLICA))
        print(f"✓ llave del integrador creada: fabrica/llaves/integrador.key (privada, 0600) y .pub ({v})")
    CONFIANZA.mkdir(parents=True, exist_ok=True)
    destino = CONFIANZA / "integrador.pub"
    if not destino.exists() and not list(CONFIANZA.glob("*.pub")):
        destino.write_bytes(LLAVE_PUBLICA.read_bytes())
        print("  el día 1, en persona: la pública quedó en servidor/confianza/integrador.pub")
    print(f"  huella: {huella(LLAVE_PUBLICA)[:16]}… (la que el TI del despacho comparó por teléfono)")


def confiar() -> None:
    """La pública que hoy tiene la fábrica, instalada en el servidor como hace el TI: en persona y comparando la
    huella por teléfono. Es el único camino por el que una llave nueva entra a servidor/confianza/."""
    if not LLAVE_PUBLICA.exists():
        sys.exit("✗ no hay fabrica/llaves/integrador.pub: python mundo/llaves.py crear")
    h = huella(LLAVE_PUBLICA)
    for p in CONFIANZA.glob("*.pub"):
        if huella(p) == h:
            print(f"✓ el servidor ya confía en esta llave (servidor/confianza/{p.name}, {h[:16]}…)")
            return
    destino = CONFIANZA / f"integrador-{h[:8]}.pub"
    destino.write_bytes(LLAVE_PUBLICA.read_bytes())
    print(f"✓ en persona: servidor/confianza/{destino.name} ({h[:16]}…). Desde hoy el servidor acepta lo que firme esta llave.")


def rotar() -> None:
    """La llave privada se expuso (viajó en un paquete, la vio alguien): se hace una nueva, su pública se instala en el
    servidor en persona, y el servidor deja de confiar en la vieja. Lo firmado con la vieja hay que volver a firmarlo
    (vuelve a empacar). La privada vieja se borra: si alguien la copió, ya no le sirve de nada al servidor."""
    vieja = huella(LLAVE_PUBLICA) if LLAVE_PUBLICA.exists() else None
    LLAVE_PRIVADA.unlink(missing_ok=True)
    LLAVE_PUBLICA.unlink(missing_ok=True)
    crear()
    for p in CONFIANZA.glob("*.pub"):
        if vieja and huella(p) == vieja:
            p.unlink()
            print(f"  el servidor ya no confía en la vieja ({vieja[:16]}…): servidor/confianza/{p.name} borrada")
    confiar()
    refirmados = refirmar_archivo()
    print(f"  la fábrica volvió a firmar con la nueva sus paquetes revisados: {', '.join(refirmados) or 'ninguno'}")
    print("  siguiente: copia otra vez al USB lo que vayas a instalar: lo firmado con la vieja ya no pasa")


def refirmar_archivo() -> list[str]:
    """Después de rotar: cada paquete de fabrica/paquetes/ se revisa contra su propio manifiesto (sha256 de cada
    archivo, ninguna llave privada adentro) y, si cuadra, se vuelve a firmar con la llave nueva. Si no cuadra, se queda
    sin firmar: lo que no se puede revisar no se firma."""
    import json

    from mundo.comun import PAQUETES, sha256_archivo

    hechos = []
    for d in sorted(PAQUETES.glob("despacho-*")) if PAQUETES.exists() else []:
        man = json.loads((d / "MANIFIESTO.json").read_text())
        hay = {f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file() and not f.name.startswith("MANIFIESTO.")}
        bien = hay == set(man["archivos"]) and all(
            not r.endswith((".key", ".pem")) and (d / r).stat().st_size == a["bytes"] and sha256_archivo(d / r) == a["sha256"]
            for r, a in man["archivos"].items())
        (d / "MANIFIESTO.sig").unlink(missing_ok=True)
        if bien:
            openssl("pkeyutl", "-sign", "-rawin", "-inkey", str(LLAVE_PRIVADA), "-in", str(d / "MANIFIESTO.json"), "-out", str(d / "MANIFIESTO.sig"))
            hechos.append(d.name)
    return hechos


def ver() -> None:
    if LLAVE_PUBLICA.exists():
        print(f"fábrica  fabrica/llaves/integrador.pub  {huella(LLAVE_PUBLICA)[:16]}…")
    for p in sorted(CONFIANZA.glob("*.pub")):
        print(f"servidor servidor/confianza/{p.name:<16} {huella(p)[:16]}…")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if cmd == "crear":
        crear("--forzar" in sys.argv)
    elif cmd == "ver":
        ver()
    elif cmd == "confiar":
        confiar()
    elif cmd == "rotar":
        rotar()
    else:
        sys.exit(__doc__)
