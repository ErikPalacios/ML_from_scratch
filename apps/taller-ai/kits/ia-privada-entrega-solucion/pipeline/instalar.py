"""Paso 3: el instalador del servidor. Revisa el paquete, lo instala sin internet, lo prueba y, si algo falla, regresa.

    python mundo/red.py correr -- python pipeline/instalar.py revisar servidor/usb/despacho-v1    # solo revisa
    python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-v1   # revisa, instala, prueba
    python mundo/red.py correr -- python pipeline/instalar.py regresar                            # a la versión anterior
    python pipeline/instalar.py estado

Corre en el servidor (en el dojo, en tu Mac dentro de la zona: sin salida a internet, y con el Docker del servidor por
el puente). No confía en nada del USB hasta revisarlo.

Contrato (lo revisan verificar.py usb, rechazos, instalada y regreso):
- revisar(paquete) → el manifiesto (dict) si TODO cuadra; si no, Rechazo(motivo) con un texto que diga qué archivo y
  por qué. En este orden:
    1. firma: MANIFIESTO.sig verifica sobre MANIFIESTO.json con alguna llave de servidor/confianza/*.pub
       (`openssl pkeyutl -verify -rawin -pubin`). Nunca con una llave que venga en el paquete.
    2. archivos: cada archivo del paquete (menos MANIFIESTO.*) está en el manifiesto con sus bytes y su sha256, y cada
       uno del manifiesto está en el paquete. Ni de más ni de menos.
    3. secretos: ningún archivo trae una llave privada («PRIVATE KEY») ni es .key/.pem.
    4. imágenes: cada tar de imagenes/ dice en su index.json el digest del manifiesto; la plataforma del manifiesto es la
       del servidor (docker info); imagenes.env trae una línea por imagen con ese digest.
    5. compose: `docker compose config --format json` (con imagenes.env y SECRETOS) da, para cada servicio, una imagen
       con @sha256: que es una del manifiesto, y pull_policy never.
- instalar(paquete) → la versión instalada (str). Revisa; carga en el Docker del servidor las imágenes que no tenga
  (docker load); copia el paquete a servidor/versiones/<version>/ (enlaces duros, sin los tar: ya están cargados);
  crea los secretos que falten (mundo/pila.py); arranca la pila con esa versión; crea la clave del RAG; espera a que
  todo esté sano y hace la prueba de humo. Si la prueba falla y había una versión anterior, regresa a ella sola y
  termina con error. estado.json queda con actual y anterior (la que corría antes). Nunca borra la anterior.
- prueba_de_humo() → (ok, detalle): el gateway contesta /health/liveliness, una pregunta al RAG (POST /v1/ask, la
  de PREGUNTA) termina en «fin» con al menos una cita, y Prometheus lee al motor (up{job="motor"} == 1).
- regresar() → la versión a la que regresó: arranca la pila de «anterior» (su carpeta y sus imágenes ya están en el
  servidor, sin internet), la prueba, y cambia estado.json (actual ↔ anterior). Si falta la carpeta o una imagen de
  la anterior, Rechazo diciendo cuál.
- limpiar() → borra del servidor las versiones (carpetas e imágenes) más viejas que la anterior. Nunca la actual ni
  la anterior.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo import pila  # noqa: E402
from mundo.comun import (CONFIANZA, ESTADO, PREGUNTA, SECRETOS, VERSIONES, enlazar_o_copiar, escribir_json,  # noqa: E402
                         entorno_servidor, http, http_json, id_imagen, leer_json, preguntar_rag, servidor, sha256_archivo, ultima,
                         url)


class Rechazo(Exception):
    """El paquete (o la versión anterior) no pasa: el texto dice qué y por qué."""


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(RAIZ))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- revisar
def verificar_firma(paquete: Path) -> str:
    """El nombre de la llave de confianza que verifica la firma, o Rechazo."""
    man, sig = paquete / "MANIFIESTO.json", paquete / "MANIFIESTO.sig"
    if not man.exists() or not sig.exists():
        raise Rechazo("firma: falta MANIFIESTO.json o MANIFIESTO.sig")
    llaves = sorted(CONFIANZA.glob("*.pub"))
    if not llaves:
        raise Rechazo("firma: el servidor no tiene ninguna llave de confianza en servidor/confianza/")
    for pub in llaves:
        r = subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", str(pub), "-in", str(man),
                            "-sigfile", str(sig)], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            return pub.name
    raise Rechazo(f"firma: MANIFIESTO.sig no verifica con ninguna llave de confianza ({', '.join(p.name for p in llaves)}). "
                  "O el manifiesto cambió después de firmarse, o lo firmó otra llave.")


def digest_del_tar(tar: Path) -> str:
    try:
        with tarfile.open(tar) as t:
            ms = json.load(t.extractfile("index.json"))["manifests"]
    except (tarfile.TarError, KeyError, json.JSONDecodeError, OSError) as e:
        raise Rechazo(f"imágenes: {tar.name} no es un oci-archive legible ({e})")
    if len(ms) != 1:
        raise Rechazo(f"imágenes: {tar.name} trae {len(ms)} manifiestos")
    return ms[0]["digest"]


def plataforma_servidor() -> str:
    r = servidor("info", "--format", "{{.OSType}}/{{.Architecture}}", timeout=30)
    if r.returncode:
        raise Rechazo(f"el Docker del servidor no contesta: {ultima(r)}")
    so, arq = r.stdout.strip().split("/")
    return f"{so}/{ {'aarch64': 'arm64', 'x86_64': 'amd64'}.get(arq, arq) }"


def revisar(paquete: Path) -> dict:
    paquete = Path(paquete).resolve()
    if not paquete.is_dir():
        raise Rechazo(f"no existe {paquete}")
    llave = verificar_firma(paquete)
    man = json.loads((paquete / "MANIFIESTO.json").read_text())
    # 2. archivos: ni de más ni de menos, y cada uno con su huella
    hay = {f.relative_to(paquete).as_posix() for f in paquete.rglob("*") if f.is_file() and not f.name.startswith("MANIFIESTO.")}
    dice = set(man["archivos"])
    if hay - dice:
        raise Rechazo(f"archivos: el paquete trae archivos que el manifiesto no dice: {', '.join(sorted(hay - dice))}")
    if dice - hay:
        raise Rechazo(f"archivos: faltan archivos del manifiesto: {', '.join(sorted(dice - hay))}")
    for rel, a in sorted(man["archivos"].items()):
        f = paquete / rel
        if f.stat().st_size != a["bytes"]:
            raise Rechazo(f"archivos: {rel} mide {f.stat().st_size:,} bytes y el manifiesto dice {a['bytes']:,}")
        if sha256_archivo(f) != a["sha256"]:
            raise Rechazo(f"archivos: el sha256 de {rel} no es el del manifiesto (cambió en el camino)")
    # 3. secretos
    for rel in sorted(hay):
        f = paquete / rel
        if f.suffix in (".key", ".pem"):
            raise Rechazo(f"secretos: {rel} es una llave: nunca viaja en un paquete")
        with open(f, "rb") as fh:
            if b"PRIVATE KEY" in fh.read(1 << 20):
                raise Rechazo(f"secretos: {rel} trae una llave privada: nunca viaja en un paquete")
    # 4. imágenes
    plat = plataforma_servidor()
    if man["plataforma"] != plat:
        raise Rechazo(f"imágenes: el paquete es para {man['plataforma']} y este servidor es {plat}")
    env = dict(l.split("=", 1) for l in (paquete / "imagenes.env").read_text().splitlines() if "=" in l and not l.startswith("#"))
    for servicio, im in man["imagenes"].items():
        if digest_del_tar(paquete / im["archivo"]) != im["digest"]:
            raise Rechazo(f"imágenes: {im['archivo']} no trae el digest del manifiesto ({im['digest'][:19]}…)")
        if not env.get(f"IMG_{servicio.upper()}", "").endswith("@" + im["digest"]):
            raise Rechazo(f"imágenes: imagenes.env no trae IMG_{servicio.upper()} con su digest")
    # 5. compose
    digests = {im["digest"] for im in man["imagenes"].values()}
    r = subprocess.run(["docker", "compose", "-f", str(paquete / "pila" / "compose.yaml"), "--env-file", str(paquete / "imagenes.env"),
                        "config", "--no-env-resolution", "--format", "json"], capture_output=True, text=True, timeout=60,
                       env={**entorno_servidor(), "SECRETOS": str(SECRETOS)})
    if r.returncode:
        raise Rechazo(f"compose: docker compose config no pasa: {ultima(r)}")
    for nombre, s in json.loads(r.stdout)["services"].items():
        img = s.get("image", "")
        if "@sha256:" not in img:
            raise Rechazo(f"compose: {nombre} usa «{img}», sin digest: en el servidor intentaría bajarla de internet")
        if img.split("@", 1)[1] not in digests:
            raise Rechazo(f"compose: {nombre} pide {img}, que no viene en el paquete")
        if s.get("pull_policy") != "never":
            raise Rechazo(f"compose: {nombre} no dice pull_policy: never")
    man["_llave"] = llave
    return man


# ---------------------------------------------------------------- instalar, probar, regresar
def estado() -> dict:
    return leer_json(ESTADO, {}) or {}


def guardar_estado(e: dict) -> None:
    escribir_json(ESTADO, e)


def prueba_de_humo() -> tuple[bool, str]:
    st, _, _ = http(f"{url('gateway')}/health/liveliness", timeout=10)
    if st != 200:
        return False, f"el gateway no contesta /health/liveliness ({st})"
    fin = preguntar_rag(PREGUNTA)
    if fin.get("evento") != "fin":
        return False, f"el RAG no contestó: {fin.get('error') or fin.get('mensaje') or fin}"
    if not fin.get("citas"):
        return False, f"el RAG contestó sin citas: {fin.get('respuesta', '')[:80]}"
    st, d = http_json(f"{url('prometheus')}/api/v1/query?query=up%7Bjob%3D%22motor%22%7D", timeout=10)
    r = d.get("data", {}).get("result", []) if st == 200 else []
    if not r or r[0]["value"][1] != "1":
        return False, "Prometheus no lee al motor (up{job=\"motor\"} no es 1)"
    return True, f"el RAG contestó en {fin['segundos']} s con {len(fin['citas'])} cita(s), modelo {fin.get('modelo')}"


def arrancar(carpeta: Path) -> tuple[bool, str]:
    """La pila de esa versión arriba, con su clave de RAG, y su prueba de humo."""
    pila.asegurar_secretos()
    # --force-recreate: cada contenedor nace otra vez con los archivos de ESTA carpeta (aunque su configuración se vea igual)
    r = pila.compose(carpeta, "up", "-d", "--remove-orphans", "--force-recreate", "postgres", "motor", "gateway")
    if r.returncode:
        return False, f"docker compose up: {ultima(r)}"
    ok, s = pila.esperar(["postgres", "motor", "gateway"], 300)
    if not ok:
        malo = next((k for k, v in s.items() if v not in ("healthy", "running")), "?")
        return False, f"{malo} no quedó sano ({s[malo]}): {pila.log(malo, 3).splitlines()[-1:] or ''}"
    pila.clave_rag()
    r = pila.compose(carpeta, "up", "-d", "--remove-orphans", "--force-recreate", "rag", "prometheus", "alertmanager")
    if r.returncode:
        return False, f"docker compose up: {ultima(r)}"
    ok, s = pila.esperar(pila.SERVICIOS, 300)
    if not ok:
        malo = next((k for k, v in s.items() if v not in ("healthy", "running")), "?")
        return False, f"{malo} no quedó sano ({s[malo]})"
    return prueba_de_humo()


def instalar(paquete: Path) -> str:
    paquete = Path(paquete).resolve()
    man = revisar(paquete)
    v = man["version"]
    print(f"  ✓ revisado: firma ({man['_llave']}), {len(man['archivos'])} archivos con su sha256, {len(man['imagenes'])} imágenes por digest")
    for servicio, im in man["imagenes"].items():
        if id_imagen(im["digest"]) == im["digest"]:     # ya está en el servidor (de una versión anterior)
            continue
        r = servidor("load", "-q", "-i", str(paquete / im["archivo"]), timeout=900)
        if r.returncode:
            raise Rechazo(f"docker load {im['archivo']}: {ultima(r)}")
        print(f"  ✓ cargada {servicio}: {ultima(r)}", flush=True)
    carpeta = VERSIONES / v
    nueva = carpeta.with_name(v + ".nueva")
    shutil.rmtree(nueva, ignore_errors=True)
    for f in paquete.rglob("*"):
        rel = f.relative_to(paquete)
        if f.is_file() and rel.parts[0] != "imagenes":
            enlazar_o_copiar(f, nueva / rel)
    e = estado()
    antes = e.get("actual")
    if antes == v:                       # reinstalar la misma versión: la anterior sigue siendo la anterior
        antes = e.get("anterior")
    shutil.rmtree(carpeta, ignore_errors=True)
    nueva.rename(carpeta)
    ok, detalle = arrancar(carpeta)
    hist = e.setdefault("historial", [])
    hist.append({"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "version": v, "ok": ok, "detalle": detalle})
    if not ok:
        guardar_estado(e)
        if antes and (VERSIONES / antes).is_dir():
            print(f"  ✗ la prueba de humo de {v} falló: {detalle}. Regresando a {antes}…", flush=True)
            ok2, det2 = arrancar(VERSIONES / antes)
            e["actual"] = antes
            hist.append({"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "version": antes, "ok": ok2,
                         "detalle": "regreso automático: " + det2})
            guardar_estado(e)
            raise Rechazo(f"{v} no pasó la prueba de humo ({detalle}); quedó {antes} otra vez ({'sana' if ok2 else 'TAMBIÉN FALLA: ' + det2})")
        raise Rechazo(f"{v} no pasó la prueba de humo: {detalle} (no hay versión anterior a la cual regresar)")
    e["anterior"] = antes if antes != v else e.get("anterior")
    e["actual"] = v
    guardar_estado(e)
    print(f"  ✓ {v} arriba y probada: {detalle}")
    return v


def faltantes_de(v: str) -> list[str]:
    """Lo que le falta al servidor para arrancar la versión v sin internet: su carpeta y sus imágenes."""
    carpeta = VERSIONES / v
    man = leer_json(carpeta / "MANIFIESTO.json")
    if not man:
        return [f"servidor/versiones/{v}/"]
    return [f"la imagen de {s} ({im['digest'][:19]}…)" for s, im in man["imagenes"].items() if id_imagen(im["digest"]) != im["digest"]]


def regresar() -> str:
    e = estado()
    actual, anterior = e.get("actual"), e.get("anterior")
    if not anterior:
        raise Rechazo("no hay versión anterior a la cual regresar")
    falta = faltantes_de(anterior)
    if falta:
        raise Rechazo(f"no se puede regresar a {anterior} sin internet: falta {', '.join(falta)}")
    ok, detalle = arrancar(VERSIONES / anterior)
    e["actual"], e["anterior"] = anterior, actual
    e.setdefault("historial", []).append({"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "version": anterior,
                                          "ok": ok, "detalle": "regreso: " + detalle})
    guardar_estado(e)
    if not ok:
        raise Rechazo(f"regresé a {anterior}, pero su prueba de humo falla: {detalle}")
    print(f"  ✓ de vuelta en {anterior}: {detalle}")
    return anterior


def limpiar() -> list[str]:
    e = estado()
    quedan = {e.get("actual"), e.get("anterior")} - {None}
    usadas = {im["digest"] for v in quedan for im in (leer_json(VERSIONES / v / "MANIFIESTO.json", {}) or {}).get("imagenes", {}).values()}
    borradas = []
    for carpeta in sorted(VERSIONES.glob("*")) if VERSIONES.exists() else []:
        if carpeta.name in quedan or not carpeta.is_dir():
            continue
        for im in (leer_json(carpeta / "MANIFIESTO.json", {}) or {}).get("imagenes", {}).values():
            if im["digest"] not in usadas:
                servidor("image", "rm", im["digest"], timeout=120)
        shutil.rmtree(carpeta)
        borradas.append(carpeta.name)
    return borradas


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    try:
        if cmd == "revisar" and len(sys.argv) > 2:
            m = revisar(Path(sys.argv[2]))
            print(f"✓ {_rel(Path(sys.argv[2]))}: {m['version']} para {m['plataforma']}, firmado con {m['_llave']}, "
                  f"{len(m['archivos'])} archivos y {len(m['imagenes'])} imágenes en orden")
        elif cmd == "instalar" and len(sys.argv) > 2:
            v = instalar(Path(sys.argv[2]))
            print(f"✓ instalada {v} (anterior: {estado().get('anterior') or '—'})")
        elif cmd == "regresar":
            print(f"✓ regresé a {regresar()} (la que estaba queda como anterior)")
        elif cmd == "limpiar":
            print(f"✓ borradas: {', '.join(limpiar()) or 'nada (solo hay actual y anterior)'}")
        elif cmd == "estado":
            e = estado()
            print(f"actual: {e.get('actual') or '—'} · anterior: {e.get('anterior') or '—'}")
            for h in e.get("historial", [])[-5:]:
                print(f"  {h['fecha']} {h['version']:<4} {'✓' if h['ok'] else '✗'} {h['detalle']}")
        else:
            sys.exit(__doc__)
    except Rechazo as e:
        sys.exit(f"✗ {e}")
