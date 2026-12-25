# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Mete una falla en el mundo, la configuración o la instalación, como pasaría en una planta. Nunca toca lo que tú escribiste.

    uv run romper.py                       # una falla al azar, escondida (ronda Romper solo)
    uv run romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    uv run romper.py --mostrar --falla X   # una falla concreta
    uv run romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    uv run romper.py --revelar             # me rindo: explica la falla y restaura
    uv run romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py. Las fallas de la estación están en mundo/fallas.py (spoilers).
"""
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
sys.dont_write_bytecode = True
sys.path[:0] = [str(RAIZ)]
ESTADO = RAIZ / ".taller" / "romper.json"
ULTIMA = RAIZ / ".taller" / "ultima.json"
RESPALDO = RAIZ / ".taller" / "respaldo"


# ---------------------------------------------------------------- lo que usan las fallas (mundo/fallas.py)
class Taller:
    """Cada falla recibe uno y con él cambia el mundo. Solo puede tocar los archivos que declara en `toca`."""

    def __init__(self, toca):
        self.toca = toca

    def _abre(self, rel):
        if rel not in self.toca:
            raise SystemExit(f"esta falla no declaró {rel} en «toca»")
        return RAIZ / rel

    def mundo(self, **cambios):
        """Cambia el mundo físico: mundo/estado.json."""
        p = self._abre("mundo/estado.json")
        p.write_text(json.dumps((json.loads(p.read_text()) if p.exists() else {}) | cambios, ensure_ascii=False, indent=1) + "\n")

    def config(self, clave, valor, rel="pipeline/config.toml"):
        """Cambia un número de config.toml y respeta su comentario. `clave`: "optica.exposicion"."""
        p, (seccion, nombre) = self._abre(rel), clave.split(".")
        partes = re.split(rf"(?m)^(\[{re.escape(seccion)}\]\s*$)", p.read_text(), maxsplit=1)
        if len(partes) != 3:
            raise SystemExit(f"no encontré [{seccion}] en {rel}")
        fin = re.search(r"(?m)^\[", partes[2])
        cuerpo, resto = (partes[2][:fin.start()], partes[2][fin.start():]) if fin else (partes[2], "")
        nuevo, n = re.subn(rf"(?m)^({re.escape(nombre)}\s*=\s*)(\"[^\"]*\"|[^\s#]+)", lambda m: m[1] + json.dumps(valor), cuerpo, count=1)
        if n != 1:
            raise SystemExit(f"no encontré {clave} en {rel}")
        p.write_text(partes[0] + partes[1] + nuevo + resto)

    def copia(self, rel, origen):
        """Pone otro archivo en su lugar (una calibración de otra cámara). `origen` vive en mundo/."""
        shutil.copy2(RAIZ / origen, self._abre(rel))

    def enlaza(self, rel, destino):
        """Apunta un enlace a otra carpeta (la versión que corre). `destino`, como se ve desde donde está el enlace."""
        p = self._abre(rel)
        _sin_carpeta(rel)
        p.unlink(missing_ok=True)
        p.symlink_to(destino)

    def cambia(self, rel, viejo, nuevo):
        """Cambia un texto exacto de un archivo de la instalación (un servicio, un script). No para lo que escribe la persona."""
        p = self._abre(rel)
        s = p.read_text()
        if s.count(viejo) != 1:
            raise SystemExit(f"«{viejo[:40]}» aparece {s.count(viejo)} veces en {rel} y debe aparecer una")
        p.write_text(s.replace(viejo, nuevo))

    def dato(self, rel, clave, cambio):
        """Cambia un dato de un .json. `cambio` recibe el valor de hoy: t.dato("…/arranque.json", "hora", lambda h: h - 27 * 3600)."""
        p = self._abre(rel)
        d = json.loads(p.read_text())
        d[clave] = cambio(d[clave])
        p.write_text(json.dumps(d, ensure_ascii=False))

    def version(self, archivo, viejo, nuevo):
        """Entra una versión nueva: v3, copia de la que corre pero con un cambio, y el enlace «actual» queda apuntando a ella.
        Declara instalacion/actual en `toca`. Al cerrar la falla, v3 se borra."""
        base, nueva = (RAIZ / "instalacion" / "actual").resolve(), RAIZ / VERSION_NUEVA
        shutil.copytree(base, nueva)
        s = (nueva / archivo).read_text()
        if s.count(viejo) != 1:
            raise SystemExit(f"«{viejo[:40]}» aparece {s.count(viejo)} veces en {archivo} y debe aparecer una")
        (nueva / archivo).write_text(s.replace(viejo, nuevo))
        self.enlaza("instalacion/actual", nueva.name)


VERSION_NUEVA = "instalacion/v3"


def _sin_carpeta(rel):
    """Una falla toca archivos y enlaces, nunca una carpeta completa: así siempre se puede deshacer."""
    p = RAIZ / rel
    if p.is_dir() and not p.is_symlink():
        raise SystemExit(f"✗ {rel} es una carpeta y debía ser un archivo o un enlace. Si es la instalación, vuelve a hacerla: uv run correr.py instala")


def respaldar(toca):
    shutil.rmtree(RESPALDO, ignore_errors=True)
    for rel in toca:
        _sin_carpeta(rel)
    for rel in toca:
        if (RAIZ / rel).exists() or (RAIZ / rel).is_symlink():
            (RESPALDO / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(RAIZ / rel, RESPALDO / rel, follow_symlinks=False)


def devolver(toca):
    shutil.rmtree(RAIZ / VERSION_NUEVA, ignore_errors=True)
    for rel in toca:
        (RAIZ / rel).unlink(missing_ok=True)
        if (RESPALDO / rel).exists() or (RESPALDO / rel).is_symlink():
            shutil.copy2(RESPALDO / rel, RAIZ / rel, follow_symlinks=False)


# ---------------------------------------------------------------- comandos
def huella(sal, falla):
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def _ultima(fallas):
    """La falla anterior, para no repetirla al azar. Se guarda revuelta: abrir el archivo no te la cuenta."""
    e = json.loads(ULTIMA.read_text()) if ULTIMA.exists() else {}
    return next((f for f in fallas if e and huella(e["sal"], f) == e["hash"]), None)


def _cerradas(fallas):
    """Las que ya cerraste alguna vez, según taller/progreso.json. Así al azar salen primero las que te faltan."""
    try:
        rondas = json.loads((RAIZ / "taller" / "progreso.json").read_text())["rondas"]
        return {x["id"] for r in ("romper_ayuda", "romper_solo") for x in rondas.get(r, {}).get("fallas", [])} & set(fallas)
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def verificar(silencio=True):
    """Los ids que fallan. Si verificar.py ni siquiera corre, también cuenta como falla."""
    r = subprocess.run(["uv", "run", "--quiet", "verificar.py"], cwd=RAIZ, capture_output=True, text=True, timeout=600)
    if not silencio:
        print(r.stdout.rstrip())
    malos = [x.split()[1] for x in r.stdout.splitlines() if x.startswith("✗ ")]
    if r.returncode and not malos:
        print((r.stdout + r.stderr).strip()[-600:])
        malos = ["verificar.py"]
    return malos


def romper(fallas, mostrar, cual):
    if ESTADO.exists():
        raise SystemExit("✗ ya hay una falla activa: uv run romper.py --verificar (o --restaurar)")
    if cual and cual not in fallas:
        raise SystemExit(f"✗ no existe la falla «{cual}». Hay: {', '.join(fallas)}")
    print("reviso que todo esté sano antes de romper…", flush=True)
    malos = verificar()
    if malos:
        raise SystemExit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    otras, ya = [f for f in fallas if f != _ultima(fallas)], _cerradas(fallas)
    falla = cual or secrets.choice([f for f in otras if f not in ya] or otras)
    f, sal = fallas[falla], secrets.token_hex(8)
    respaldar(f["toca"])
    ESTADO.parent.mkdir(exist_ok=True)
    ESTADO.write_text(json.dumps({"sal": sal, "hash": huella(sal, falla), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar, "config": _config()}))
    try:
        f["aplicar"](Taller(f["toca"]))
        ESTADO.write_text(json.dumps(json.loads(ESTADO.read_text()) | {"version": _version()}))
    except BaseException:
        devolver(f["toca"])
        ESTADO.unlink()
        raise
    if mostrar:
        print(f"[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: uv run verificar.py, y a diagnosticar.")
    print("Cuando sepas qué es, arréglalo: un número, en pipeline/config.toml; algo de la celda, con uv run correr.py manos; lo demás, con los comandos que ya conoces.")


def _sigue_viva():
    """¿Lo que se descompuso en la celda sigue descompuesto? Compara mundo/estado.json con su respaldo de antes de la falla."""
    hoy, antes = (json.loads(p.read_text()) if p.exists() else {} for p in (RAIZ / "mundo" / "estado.json", RESPALDO / "mundo" / "estado.json"))
    return any(v != antes.get(k) for k, v in hoy.items())


def _config():
    p = RAIZ / "pipeline" / "config.toml"
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _version():
    """La versión que metió la falla, tal como quedó instalada; None si no metió ninguna."""
    d = RAIZ / VERSION_NUEVA
    if not d.exists():
        return None
    todo = hashlib.sha256()
    for p in sorted(d.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            todo.update(p.read_bytes())
    return todo.hexdigest()


def cerrar(fallas, e, falla, como):
    f = fallas[falla]
    if como != "Restaurada":
        from taller.registro import anotar_falla
        anotar_falla(falla, e["inicio"], e["mostrada"], rendido=como == "Revelada")
        print(f"Llevas {len(_cerradas(fallas))} de {len(fallas)} fallas distintas.")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":
        devolver(f["toca"])
    shutil.rmtree(RAIZ / VERSION_NUEVA, ignore_errors=True)
    ESTADO.replace(ULTIMA)
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = [] if como == "✓ arreglado" else verificar()          # si la arreglaste, acaba de pasar todo: no se corre dos veces
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)}")


def main():
    from mundo.fallas import FALLAS
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--mostrar", action="store_true")
    a.add_argument("--falla")
    g = a.add_mutually_exclusive_group()
    for x in ("verificar", "revelar", "restaurar"):
        g.add_argument(f"--{x}", action="store_true")
    a = a.parse_args()
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(FALLAS, a.mostrar, a.falla)
    e = json.loads(ESTADO.read_text()) if ESTADO.exists() else None
    falla = next((f for f in FALLAS if e and huella(e["sal"], f) == e["hash"]), None)
    if not falla:
        raise SystemExit("No hay ninguna falla activa.")
    if a.verificar:
        malos = verificar(silencio=False)
        if malos:
            raise SystemExit(f"\n✗ todavía no: {len(malos)} sin pasar")
        parche = FALLAS[falla].get("parche")                    # la falla que se puede tapar desde la configuración trae este mensaje
        if parche and _sigue_viva():
            raise SystemExit(f"\n✗ todavía no: las pruebas pasan, pero la causa sigue ahí. {parche}")
        corre_nueva = (RAIZ / "instalacion" / "actual").resolve() == (RAIZ / VERSION_NUEVA).resolve()
        if e.get("version") and corre_nueva and _version() != e["version"]:
            raise SystemExit("\n✗ todavía no: quedó, pero lo corregiste dentro de instalacion/. Mañana alguien instala otra vez y vuelve. Regresa a la versión buena con uv run correr.py instala --usa v2")
        if "pipeline/config.toml" not in FALLAS[falla]["toca"] and e.get("config") not in (None, _config()):
            raise SystemExit("\n✗ todavía no: la celda ya está bien, pero pipeline/config.toml quedó distinto de como estaba antes de la falla. Si lo cambiaste para probar, regrésalo.")
        print()
        return cerrar(FALLAS, e, falla, "✓ arreglado")
    cerrar(FALLAS, e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
