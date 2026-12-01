"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee (y arma copias alteradas en .taller/ para
ver que tu instalador las rechace).

    python verificar.py                 # todos
    python verificar.py pila paquete    # algunos

Habla con la fábrica (tu Mac), con el servidor del despacho (el Docker sin internet, por el puente) y con la pila que
corre ahí. Corre con el Python del entorno (source .venv/bin/activate).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo import pila as pila_  # noqa: E402
from mundo.comun import (CONFIANZA, ESTADO, IMAGENES_YAML, LLAVE_PRIVADA, LLAVE_PUBLICA, PAQUETES, PILA, PROYECTO, RESULTADOS,  # noqa: E402
                         SALIDAS, SECRETOS, TALLER, USB, VERSIONES, contenedores, docker_vivo, en_zona, entorno_servidor,
                         entorno_zona, enlazar_o_copiar, fabrica, http_json, id_imagen, leer_json, modelos_faltantes,
                         preguntar_rag, servidor, servidor_vivo, sha256_archivo, url)

SERVICIOS = ["postgres", "motor", "gateway", "rag", "prometheus", "alertmanager"]
CON_PUERTO = {"gateway", "rag", "prometheus", "alertmanager"}
BAJAN = [r"(^|\s)-hf(\s|$)", r"--hf-repo", r"--model-url", r"-mu\b", r"huggingface\.co", r"pip install", r"curl\s", r"wget\s"]
FILTRADAS = TALLER / "filtradas.json"      # huellas de llaves que viajaron en un paquete (las anota romper.py)


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


# ---------------------------------------------------------------- utilidades
_SHA: dict = {}


def sha(p: Path) -> str:
    """sha256 con memoria por (inodo, tamaño, fecha): los paquetes comparten archivos por enlace duro."""
    s = p.stat()
    k = (s.st_ino, s.st_size, s.st_mtime_ns)
    if k not in _SHA:
        _SHA[k] = sha256_archivo(p)
    return _SHA[k]


def firma_ok(paquete: Path, llaves: list[Path]) -> Path | None:
    for pub in llaves:
        r = subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", str(pub), "-in", str(paquete / "MANIFIESTO.json"),
                            "-sigfile", str(paquete / "MANIFIESTO.sig")], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            return pub
    return None


def huella(pub: Path) -> str:
    import hashlib

    der = subprocess.run(["openssl", "pkey", "-pubin", "-in", str(pub), "-outform", "DER"], capture_output=True, timeout=30)
    return hashlib.sha256(der.stdout).hexdigest() if der.returncode == 0 else "?"


def revisar_paquete(p: Path, llaves: list[Path]) -> dict:
    """La revisión del propio check (independiente de tu instalador): Falla con el motivo, o el manifiesto."""
    exige((p / "MANIFIESTO.json").exists() and (p / "MANIFIESTO.sig").exists(), f"{p.name}: falta MANIFIESTO.json o .sig")
    exige(firma_ok(p, llaves), f"{p.name}: la firma no verifica con {', '.join(x.name for x in llaves) or 'ninguna llave'}")
    man = json.loads((p / "MANIFIESTO.json").read_text())
    hay = {f.relative_to(p).as_posix() for f in p.rglob("*") if f.is_file() and not f.name.startswith("MANIFIESTO.")}
    exige(hay == set(man["archivos"]), lambda: f"{p.name}: archivos de más {sorted(hay - set(man['archivos']))} o de menos {sorted(set(man['archivos']) - hay)}")
    for rel, a in man["archivos"].items():
        exige((p / rel).stat().st_size == a["bytes"] and sha(p / rel) == a["sha256"], f"{p.name}/{rel}: su sha256 no es el del manifiesto")
        exige(not rel.endswith((".key", ".pem")), f"{p.name}/{rel}: una llave viaja en el paquete")
        with open(p / rel, "rb") as f:
            exige(b"PRIVATE KEY" not in f.read(1 << 20), f"{p.name}/{rel}: trae una llave privada")
    env = (p / "imagenes.env").read_text()
    for s, im in man["imagenes"].items():
        with tarfile.open(p / im["archivo"]) as t:
            d = json.load(t.extractfile("index.json"))["manifests"]
        exige(len(d) == 1 and d[0]["digest"] == im["digest"], f"{p.name}/{im['archivo']}: su index.json no dice {im['digest'][:19]}…")
        exige(re.search(rf"^IMG_{s.upper()}=\S+@{re.escape(im['digest'])}$", env, re.M), f"{p.name}/imagenes.env: falta IMG_{s.upper()} con su digest")
    return man


def compose_config(archivo: Path, env: Path | None = None) -> dict:
    """docker compose config de un compose, con imagenes.env (o uno de mentira con digests de relleno)."""
    if env is None:
        env = TALLER / "imagenes-prueba.env"
        env.parent.mkdir(exist_ok=True)
        cfg = __import__("yaml").safe_load(IMAGENES_YAML.read_text())
        env.write_text("".join(f"IMG_{s.upper()}=prueba/{s}@sha256:{'0' * 64}\n" for s in cfg["imagenes"]))
    r = subprocess.run(["docker", "compose", "-f", str(archivo), "--env-file", str(env), "config", "--no-env-resolution", "--format", "json"],
                       capture_output=True, text=True, timeout=60, env={**entorno_servidor(), "SECRETOS": str(SECRETOS)})
    exige(r.returncode == 0, lambda: f"{archivo.relative_to(RAIZ)}: docker compose config no pasa: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
    return json.loads(r.stdout)


def instalador(*args: str, timeout: float = 900) -> subprocess.CompletedProcess:
    """Tu pipeline/instalar.py, dentro de la zona (como corre en el servidor)."""
    return subprocess.run(en_zona([sys.executable, "pipeline/instalar.py", *args]), cwd=RAIZ, capture_output=True, text=True,
                          timeout=timeout, env=entorno_zona())


def version_de(nombre: str) -> tuple:
    m = re.fullmatch(r"despacho-v(\d+)", nombre)
    return (int(m.group(1)),) if m else (-1,)


def estado() -> dict:
    return leer_json(ESTADO, {}) or {}


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo")
    try:
        import yaml  # noqa: F401
    except ImportError:
        raise Falla("falta pyyaml: source .venv/bin/activate && pip install -r requirements.txt")
    v = subprocess.run(["openssl", "version"], capture_output=True, text=True).stdout.strip()
    exige(re.match(r"OpenSSL [34]\.", v), f"{v or 'no hay openssl'}: el kit pide OpenSSL 3 o más nuevo (brew install openssl@3)")
    exige(docker_vivo(), "Docker no contesta: abre Docker Desktop")
    exige(servidor_vivo(), "el servidor del despacho no contesta: python mundo/servidor.py arrancar")
    r = servidor("run", "--rm", "--pull", "never", "--entrypoint", "true", "hello", timeout=30)   # algo que no existe: ¿lo busca afuera?
    exige(fabrica("network", "inspect", "dojo-entrega-lan", "--format", "{{.Internal}}").stdout.strip() == "true",
          "la red del servidor (dojo-entrega-lan) no es interna: python mundo/servidor.py borrar && arrancar")
    p = fabrica("exec", "dojo-entrega-servidor", "wget", "-q", "-T", "4", "-O", "/dev/null", "https://huggingface.co", timeout=30)
    exige(p.returncode != 0, "¡el servidor sale a internet! (python mundo/servidor.py probar)")
    faltan = modelos_faltantes()
    exige(not faltan, f"faltan modelos (o no son los del catálogo): {', '.join(faltan)}: python mundo/modelos.py")
    exige(LLAVE_PRIVADA.exists() and LLAVE_PUBLICA.exists(), "falta la llave del integrador: python mundo/llaves.py crear")
    exige(oct(LLAVE_PRIVADA.stat().st_mode)[-3:] == "600", "fabrica/llaves/integrador.key no es 0600: solo tú la lees")
    exige(list(CONFIANZA.glob("*.pub")), "el servidor no confía en ninguna llave: python mundo/llaves.py crear")
    del r
    sv = servidor("version", "--format", "{{.Server.Version}}").stdout.strip()
    return f"{v.split(' (')[0]} · Docker del servidor {sv} sin salida · 4 modelos con su sha256 · llave del integrador"


def check_pila() -> str:
    import yaml

    archivo = PILA / "compose.yaml"
    exige(archivo.exists(), "falta pila/compose.yaml (paso 1)")
    texto = archivo.read_text()
    llaves = [f.relative_to(RAIZ).as_posix() for f in PILA.rglob("*") if f.is_file() and (f.suffix in (".key", ".pem") or b"PRIVATE KEY" in f.read_bytes()[:1 << 20])]
    exige(not llaves, f"en pila/ hay una llave privada ({', '.join(llaves)}): todo lo de pila/ viaja en el paquete")
    for l in re.findall(r"^\s*image:\s*(\S+)", texto, re.M):
        exige(l.startswith("${IMG_"), f"pila/compose.yaml: «image: {l}» no sale de una variable ${{IMG_…}} (con su digest)")
    c = compose_config(archivo)
    servicios = c.get("services", {})
    pedidas = set(yaml.safe_load(IMAGENES_YAML.read_text())["imagenes"])
    exige(set(servicios) == pedidas, f"pila/compose.yaml tiene {sorted(servicios)} y pila/imagenes.yaml {sorted(pedidas)}")
    redes = c.get("networks", {})
    for n, s in servicios.items():
        exige("@sha256:" in s.get("image", ""), f"{n}: su imagen no va por digest ({s.get('image')})")
        exige(s.get("pull_policy") == "never", f"{n}: falta pull_policy: never (si no está la imagen, saldría a buscarla)")
        orden = " ".join((s.get("entrypoint") or []) + (s.get("command") or []))
        for pat in BAJAN:
            m = re.search(pat, orden)
            exige(not m, lambda: f"{n}: su comando baja algo al arrancar ({m.group(0).strip()}): en el servidor no hay internet")
        if s.get("ports"):
            exige(n in CON_PUERTO, f"{n} publica un puerto: solo el gateway, el RAG, Prometheus y Alertmanager se asoman a la oficina")
        for red in s.get("networks", {}):
            if n not in CON_PUERTO:
                exige(redes.get(red, {}).get("internal"), f"{n} está en la red «{red}», que no es interna")
    motor = servicios["motor"]
    exige(any(v.get("target", "").startswith("/modelos") and v.get("read_only") for v in motor.get("volumes", [])),
          "motor: los pesos no se montan del paquete (../modelos → /modelos, de solo lectura)")
    exige(any("rag.env" in v.get("target", "") for v in servicios["rag"].get("volumes", [])), "rag: falta montar rag.env de ${SECRETOS}")
    exige(str(SECRETOS) in json.dumps(c), "los secretos no salen de ${SECRETOS} (servidor/secretos/)")
    return f"{len(servicios)} servicios por digest, pull_policy never, nada se baja al arrancar, red pila interna"


def check_paquete() -> str:
    paquetes = sorted((p for p in PAQUETES.glob("despacho-v*") if version_de(p.name) >= (0,)), key=lambda p: version_de(p.name)) if PAQUETES.exists() else []
    exige(paquetes, "no hay paquetes en fabrica/paquetes/: python pipeline/empacar.py v1 (paso 2)")
    out = []
    for p in paquetes:
        man = revisar_paquete(p, [LLAVE_PUBLICA])
        exige(man.get("version") == p.name.removeprefix("despacho-"), f"{p.name}: el manifiesto dice version {man.get('version')}")
        cfg = __import__("yaml").safe_load(((RAIZ / "pila-rota" if man["version"] == "v3" and (RAIZ / "pila-rota").exists() else PILA) / "imagenes.yaml").read_text())
        exige(set(man["imagenes"]) == set(cfg["imagenes"]), f"{p.name}: trae las imágenes {sorted(man['imagenes'])}, la pila pide {sorted(cfg['imagenes'])}")
        modelos = [r for r in man["archivos"] if r.startswith("modelos/")]
        exige(len(modelos) >= 6, f"{p.name}: trae {len(modelos)} archivos de modelos/, faltan pesos")
        gb = sum(a["bytes"] for a in man["archivos"].values()) / 1e9
        out.append(f"{p.name.removeprefix('despacho-')} ({gb:.2f} GB)")
    return f"{', '.join(out)}: firmados por la fábrica, cada archivo con su sha256, imágenes por digest, sin llaves privadas"


def check_usb() -> str:
    actual = estado().get("actual")
    exige(actual, "nada instalado todavía: mundo/usb.py copiar y pipeline/instalar.py instalar (paso 3)")
    p = USB / f"despacho-{actual}"
    exige(p.is_dir(), f"no está servidor/usb/despacho-{actual}/ (el paquete de la versión que corre): python mundo/usb.py copiar despacho-{actual}")
    llaves = sorted(CONFIANZA.glob("*.pub"))
    filtradas = set(leer_json(FILTRADAS, []) or [])
    for pub in llaves:
        exige(huella(pub) not in filtradas, f"el servidor confía en servidor/confianza/{pub.name}, cuya privada viajó en un paquete: hay que rotarla (python mundo/llaves.py rotar)")
    try:
        revisar_paquete(p, llaves)
    except Falla as e:
        raise Falla(f"el USB no pasa: {e}")
    r = instalador("revisar", str(p), timeout=600)
    exige(r.returncode == 0, lambda: f"tu instalar.py revisar rechaza servidor/usb/despacho-{actual}/, que está bien: {(r.stdout + r.stderr).strip().splitlines()[-1:]}")
    return f"servidor/usb/despacho-{actual}/ pasa la revisión (firma de confianza, sha256, digests) y tu instalador está de acuerdo"


def _alterar(base: Path, caso: str) -> Path:
    """Una copia de base (enlaces duros) con una alteración. Lo que se cambia se escribe como archivo nuevo."""
    d = TALLER / "rechazos" / caso
    shutil.rmtree(d, ignore_errors=True)
    for f in base.rglob("*"):
        if f.is_file():
            enlazar_o_copiar(f, d / f.relative_to(base))

    def nuevo(rel: str, datos: bytes) -> None:
        (d / rel).unlink()
        (d / rel).write_bytes(datos)

    def refirmar(llave: Path) -> None:
        man = json.loads((d / "MANIFIESTO.json").read_text())
        man["archivos"] = {f.relative_to(d).as_posix(): {"bytes": f.stat().st_size, "sha256": sha256_archivo(f)}
                           for f in sorted(d.rglob("*")) if f.is_file() and not f.name.startswith("MANIFIESTO.")}
        nuevo("MANIFIESTO.json", (json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode())
        (d / "MANIFIESTO.sig").unlink()
        subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(llave), "-in", str(d / "MANIFIESTO.json"), "-out",
                        str(d / "MANIFIESTO.sig")], check=True, capture_output=True, timeout=60)

    if caso == "byte":                       # un byte distinto en el tokenizer (el USB se copió mal)
        b = bytearray((d / "modelos/tokenizer/tokenizer.json").read_bytes())
        b[len(b) // 2] ^= 0x01
        nuevo("modelos/tokenizer/tokenizer.json", bytes(b))
    elif caso == "editado":                  # alguien cambió el manifiesto después de firmar
        nuevo("MANIFIESTO.json", (d / "MANIFIESTO.json").read_bytes().replace(b'"version": "', b'"version": "9'))
    elif caso == "de-mas":                   # un archivo que el manifiesto no dice
        (d / "pila" / "notas.txt").write_text("cambios a mano del viernes\n")
    elif caso == "otra-llave":               # firmado con una llave en la que el servidor no confía
        k = TALLER / "rechazos" / "otra.key"
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(k)], check=True, capture_output=True)
        refirmar(k)
    elif caso == "latest":                   # firmado de verdad, pero con una imagen sin digest
        c = (d / "pila/compose.yaml").read_text()
        nuevo("pila/compose.yaml", re.sub(r"image:\s*\$\{IMG_PROMETHEUS[^}]*\}", "image: prom/prometheus:latest", c).encode())
        refirmar(LLAVE_PRIVADA)
    elif caso == "llave":                    # firmado de verdad, pero con la llave privada adentro
        (d / "pila" / "llaves").mkdir(parents=True, exist_ok=True)
        (d / "pila" / "llaves" / "integrador.key").write_bytes(LLAVE_PRIVADA.read_bytes())
        refirmar(LLAVE_PRIVADA)
    return d


RECHAZOS = {"byte": ["tokenizer.json"], "editado": ["firma"], "de-mas": ["notas.txt"], "otra-llave": ["firma"],
            "latest": ["prometheus"], "llave": ["integrador.key"]}


def check_rechazos() -> str:
    base = next((USB / f"despacho-{v}" for v in [estado().get("actual")] if v and (USB / f"despacho-{v}").is_dir()), None) or \
        next(iter(sorted(USB.glob("despacho-v*"), key=lambda p: version_de(p.name))), None) if USB.exists() else None
    exige(base and (base / "MANIFIESTO.json").exists(), "no hay un paquete en servidor/usb/ para alterar: paso 3")
    imgs_antes = servidor("images", "-q", "--no-trunc").stdout.split()
    est_antes = ESTADO.read_text() if ESTADO.exists() else ""
    malos = []
    for caso, pistas in RECHAZOS.items():
        d = _alterar(base, caso)
        r = instalador("revisar", str(d), timeout=600)
        txt = (r.stdout + r.stderr).strip()
        if r.returncode == 0:
            malos.append(f"{caso} (lo aceptó)")
        elif not any(p.lower() in txt.lower() for p in pistas):
            malos.append(f"{caso} (lo rechazó, pero sin decir {' o '.join(pistas)}: «{txt.splitlines()[-1][:100] if txt else ''}»)")
        shutil.rmtree(d, ignore_errors=True)
    exige(servidor("images", "-q", "--no-trunc").stdout.split() == imgs_antes, "revisar cargó imágenes en el servidor: solo debe leer")
    exige((ESTADO.read_text() if ESTADO.exists() else "") == est_antes, "revisar cambió servidor/estado.json: solo debe leer")
    exige(not malos, lambda: "tu instalar.py revisar no rechaza bien: " + "; ".join(malos))
    return f"{len(RECHAZOS)} paquetes alterados, {len(RECHAZOS)} rechazados con su motivo (byte, manifiesto editado, archivo de más, otra llave, latest, llave privada)"


def check_instalada() -> str:
    e = estado()
    v = e.get("actual")
    exige(v, "nada instalado todavía: paso 3")
    carpeta = VERSIONES / v
    man = leer_json(carpeta / "MANIFIESTO.json")
    exige(man, f"no está servidor/versiones/{v}/MANIFIESTO.json")
    for rel, a in man["archivos"].items():
        if rel.startswith("imagenes/"):
            continue
        f = carpeta / rel
        exige(f.exists(), f"versiones/{v}/{rel} no está (se instaló incompleta)")
        exige(f.stat().st_size == a["bytes"] and sha(f) == a["sha256"], f"versiones/{v}/{rel} ya no es la del paquete firmado: alguien la cambió en el servidor")
    cs = {c["servicio"]: c for c in contenedores()}
    s = pila_.salud()
    for n in SERVICIOS:
        exige(n in cs, f"{n} no está corriendo en el servidor")
        exige(s.get(n) in ("healthy", "running"), f"{n} no está sano: {s.get(n)} (python mundo/pila.py log {n})")
        quiere = man["imagenes"][n]["digest"]
        tiene = servidor("inspect", "--format", "{{.Image}}", cs[n]["nombre"]).stdout.strip()
        exige(tiene == quiere, f"{n} corre la imagen {tiene[:19]}…, y {v} dice {quiere[:19]}…")
        exige(cs[n]["nombre"].startswith(f"{PROYECTO}-"), f"{n} no es del proyecto {PROYECTO}")
    fin = preguntar_rag()
    exige(fin.get("evento") == "fin" and fin.get("citas"), lambda: f"el RAG no contesta con cita: {fin.get('error') or fin.get('mensaje') or fin.get('respuesta', '')[:100]}")
    st, d = http_json(f"{url('prometheus')}/api/v1/query?query=up", timeout=10)
    ups = {x["metric"]["job"]: x["value"][1] for x in d.get("data", {}).get("result", [])} if st == 200 else {}
    exige(ups.get("motor") == "1", f"Prometheus no lee al motor: {ups or st}")
    return (f"{v}: {len(SERVICIOS)} servicios sanos con las imágenes del manifiesto, archivos sin cambios, el RAG contesta "
            f"en {fin['segundos']} s con {len(fin['citas'])} cita(s) (modelo {fin.get('modelo')})")


def check_sin_salida() -> str:
    r = leer_json(RESULTADOS / "sin_salida.json")
    exige(r, "falta resultados/sin_salida.json: python pipeline/sin_salida.py (paso 4)")
    exige(r.get("ok"), "resultados/sin_salida.json dice que algo sale (o algo intentó salir): python pipeline/sin_salida.py")
    exige(r.get("version") == estado().get("actual"), f"resultados/sin_salida.json es de {r.get('version')}; corre de nuevo con la versión actual ({estado().get('actual')})")
    exige(any(i.get("adentro", {}).get("salio") for i in r.get("intentos", {}).values()), "la prueba no llegó ni al gateway por adentro: no probó nada")
    redes = servidor("network", "ls", "--filter", f"label=com.docker.compose.project={PROYECTO}", "--format", "{{.Name}}").stdout.split()
    pila_red = next((n for n in redes if n.endswith("_pila")), None)
    exige(pila_red, "no está la red despacho_pila en el servidor")
    exige(json.loads(servidor("network", "inspect", pila_red).stdout)[0]["Internal"], f"{pila_red} no es interna")
    log = pila_.log("gateway", 3000)
    exige("Failed to fetch" not in log, "el gateway intentó bajar algo al arrancar (su log dice «Failed to fetch»)")
    exige(not (SALIDAS.exists() and SALIDAS.read_text().strip()), lambda: f"la zona anotó intentos de salir: {SALIDAS.read_text().strip().splitlines()[-1]}")
    avisos = r.get("avisos", {})
    return f"{len(r['intentos'])} redes probadas desde adentro: nada sale, el gateway sí se alcanza; registros limpios" + \
        (f" (avisos de telemetría: {', '.join(avisos)})" if avisos else "")


def check_regreso() -> str:
    s = leer_json(RESULTADOS / "simulacro.json")
    exige(s, "falta resultados/simulacro.json: python mundo/red.py correr -- python pipeline/simulacro.py (paso 5)")
    exige(s.get("ok"), "el simulacro no salió como debe (resultados/simulacro.json): v2 → regresar → v2 → v3 rota que regresa sola")
    e = estado()
    a = e.get("anterior")
    exige(a, "no hay versión anterior en servidor/estado.json: no habría a dónde regresar")
    man = leer_json(VERSIONES / a / "MANIFIESTO.json")
    exige(man, f"no se puede regresar a {a} sin internet: falta servidor/versiones/{a}/")
    faltan = [s_ for s_, im in man["imagenes"].items() if id_imagen(im["digest"]) != im["digest"]]
    exige(not faltan, f"no se puede regresar a {a} sin internet: el servidor ya no tiene la imagen de {', '.join(faltan)}")
    hist = e.get("historial", [])
    exige(any("regreso automático" in h.get("detalle", "") for h in hist), "estado.json no registra ningún regreso automático (el paso 4 del simulacro)")
    p = {x["paso"]: x for x in s["pasos"]}
    sube, baja = s["pasos"][0], s["pasos"][1]
    return (f"actual {e['actual']}, anterior {a} lista sin internet · subir: {sube['segundos']} s ({sube['corte_s']} s sin gateway) · "
            f"regresar: {baja['segundos']} s ({baja['corte_s']} s) · la v3 rota regresó sola") if p else "?"


def check_gpu() -> str:
    import yaml

    r = leer_json(RESULTADOS / "gpu.json")
    exige(r, "falta resultados/gpu.json: python pipeline/variante_gpu.py --muestra rtx-2060 (paso 6)")
    d = RAIZ / "pila-gpu"
    exige((d / "compose.yaml").exists() and (d / "imagenes.yaml").exists(), "falta pila-gpu/ (paso 6)")
    img = yaml.safe_load((d / "imagenes.yaml").read_text())
    exige(img.get("plataforma") == "linux/amd64", f"pila-gpu/imagenes.yaml: plataforma {img.get('plataforma')}; una GPU NVIDIA va en linux/amd64")
    exige(str(img["imagenes"].get("motor", "")).endswith("vllm-openai:v0.34.0"), "pila-gpu: el motor no es vllm/vllm-openai:v0.34.0")
    c = compose_config(d / "compose.yaml")
    m = c["services"]["motor"]
    cmd = m.get("command") or []
    exige(cmd and cmd[0].startswith("/"), f"pila-gpu motor: el modelo va por ruta local (/modelos/…), no «{cmd[:1]}»: un nombre de repo se baja de Hugging Face al arrancar")
    exige("--revision" not in cmd, "pila-gpu motor: --revision es para bajar de Hugging Face; aquí el modelo ya viene en el paquete")
    env = m.get("environment") or {}
    exige(str(env.get("HF_HUB_OFFLINE")) == "1", "pila-gpu motor: falta HF_HUB_OFFLINE=1")
    exige(str(env.get("VLLM_NO_USAGE_STATS")) == "1" or str(env.get("DO_NOT_TRACK")) == "1", "pila-gpu motor: vLLM manda estadísticas de uso por omisión (VLLM_NO_USAGE_STATS=1)")
    gpus = m.get("gpus") or (m.get("deploy", {}).get("resources", {}).get("reservations", {}).get("devices"))
    exige(gpus, "pila-gpu motor: no pide la GPU (gpus: all)")
    exige(m.get("pull_policy") == "never" and "@sha256:" in m.get("image", ""), "pila-gpu motor: imagen por digest y pull_policy never, como las demás")
    mods = leer_json(d / "modelos.json", {}) or {}
    arch = next(iter(mods.values()), {}).get("archivos", {})
    pesos = [n for n, a in arch.items() if n.endswith(".safetensors")]
    exige(pesos and all(arch[n].get("sha256") for n in pesos), "pila-gpu/modelos.json: cada .safetensors con su sha256")
    e = r["eleccion"]
    return (f"{r['gpu']['nombre']}: {e['modelo']} (--dtype {e['dtype']}) en vLLM 0.34.0 sin internet · paquete ≈ {r['tamano']['total_gb']} GB "
            f"(vLLM {r['tamano']['imagenes'].get('motor'):,} MB) · empacarlo y probarlo en la GPU: ruta GPU")


CHECKS = {"mundo": check_mundo, "pila": check_pila, "paquete": check_paquete, "usb": check_usb, "rechazos": check_rechazos,
          "instalada": check_instalada, "sin-salida": check_sin_salida, "regreso": check_regreso, "gpu": check_gpu}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except OSError as e:
            ok, msg = False, f"no contesta: {e}"
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<10} {msg}", flush=True)
    return out


if __name__ == "__main__":
    os.chdir(RAIZ)
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
