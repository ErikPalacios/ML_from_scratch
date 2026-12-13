"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/ (y una carpeta
temporal para la prueba del receptor).

    python3 verificar.py                       # todos
    python3 verificar.py entrega cortes        # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). No corre Docker: revisa lo que dejaron tus scripts. Lo que
corre en la Jetson y en el contenedor (imagen/offline/, jetson/) no lo corre ahí: revisa que esté escrito para el Python 3.6 de
JetPack y que no haya perdido sus guardas (el id al guardar, fsync + rename, synchronous=FULL, la reserva, el token como
archivo de solo lectura, --restart unless-stopped…). El receptor sí lo corre: lo levanta en 127.0.0.1 con un token de prueba
y le manda eventos repetidos, un token malo y un cuerpo enorme. Prueba tu código con las muestras de mundo/muestras/ (el
laboratorio y 3 variantes que salen mal a propósito) y revisa que entrega.json, cortes.json, disco.json, cuentas.json y
decision.json salgan de lo que tienes hoy en entrada/.
"""
from __future__ import annotations

import ast
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAPTURAS_JETSON, CAPTURAS_MAC, CORTES, CUENTAS, DECISION, DISCO, ENTRADA, ENTREGA, ESTACION5,  # noqa: E402
                         IMAGEN_DIR, LABORATORIO, OFFLINE, SCRIPTS_PY36, SCRIPTS_SH, VARIANTES, captura, caso, es_muestra, json_de,
                         kv, leer_texto, secciones, sha256_de)

CASO = {"SQLITE_SYNC": "FULL", "PERDIDOS_MAX": 0, "PERDIDOS_LUZ_MAX": 1, "RESERVA_ARCHIVO_MB": 1, "PURGA_LOTE": 200,
        "SEG_PRODUCTO": 1.5, "HORAS_DIA": 24, "VIDEO_MBPS": 4}
POR_QUE = {
    "SQLITE_SYNC": "FULL: cada commit hace fsync del WAL y sobrevive a un corte de luz; NORMAL no corrompe, pero puede perder los "
                   "últimos commits; OFF puede corromper la base",
    "PERDIDOS_MAX": "el criterio del caso: un corte de red no pierde ningún evento",
    "PERDIDOS_LUZ_MAX": "un commit por evento: un corte de luz se lleva a lo más el evento en curso",
    "RESERVA_ARCHIVO_MB": "la reserva que se suelta al primer «no cabe» (con el disco lleno, borrar también escribe)",
    "PURGA_LOTE": "la purga en lotes chicos (con un DELETE grande, el borrado no cupo)",
    "SEG_PRODUCTO": "un producto cada 1.5 s (estación 3)",
    "HORAS_DIA": "la banda corre 24 h en las cuentas del laboratorio",
    "VIDEO_MBPS": "el de stream.sh y el de fábrica de nvv4l2h264enc",
}
# Lo que dan las muestras del laboratorio (las de la Jetson son MUESTRA; las mac-* son REALES de la Mac donde se escribió el kit).
ESPERADO = json.loads((RAIZ / "mundo" / "muestras" / "esperado.json").read_text()) if (RAIZ / "mundo" / "muestras" / "esperado.json").exists() else {}
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "process_time_ns": "3.7", "fromisoformat": "3.7",
             "breakpoint": "3.7", "isascii": "3.7", "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}
# Lo que cada archivo no puede perder (se busca en el código sin comentarios), y por qué.
GUARDAS = {
    "imagen/offline/buffer.py": (
        ("ev_mod.hacer_id(self.banda, self.arranque, seq)", "el id se pone AL GUARDAR, con el seq de banda.py: el mismo evento sale con el mismo id en cada reenvío"),
        ("os.fsync(f.fileno())", "la foto se baja a la microSD antes de renombrarla"),
        ("os.replace(", "y se renombra de un jalón: un corte no deja una foto a medias con el nombre bueno"),
        ("PRAGMA synchronous=", "synchronous viene de caso.env (FULL): cada commit hace fsync del WAL"),
        ("PRAGMA journal_mode=WAL", "WAL: la banda escribe y el enviador lee a la vez sin bloquearse"),
        ("PRAGMA max_page_count=", "el tope del buffer: SQLite no lo guarda en el archivo, se pone en cada abrir()"),
        ("def soltar_reserva(", "con el disco lleno, borrar también escribe: la reserva se suelta para poder purgar"),
        ("PURGA_LOTE", "la purga va en lotes chicos")),
    "imagen/offline/banda.py": (
        ("self.seq += 1", "seq es el contador de banda.py (1, 2, 3… por arranque), asignado antes de guardar: un evento que no cupo deja un hueco que la Mac ve"),),
    "imagen/offline/enviador.py": (
        ("except urllib.error.HTTPError", "primero HTTPError (401/403: alto; 413: lote a la mitad)…"),
        ("socket.timeout", "…y el timeout de lectura, que en 3.6 NO es URLError: sin él, el enviador muere en el primer timeout"),
        ("self.buf.confirmar(", "marca enviado SOLO lo que la Mac confirmó (después del 200)")),
    "imagen/offline/servicio.py": (
        ("S_ISSOCK", "espera a que /tmp/argus_socket sea un socket (después de un corte, nvargus-daemon puede llegar tarde)"),
        ("/run/banda.lista", "la marca del healthcheck va en /run, no en /tmp (con -v /tmp:/tmp quedaría en el /tmp de la Jetson)")),
    "mac/receptor.py": (
        ("return any(ip in r for r in redes)", "solo las redes de --red (o las tres de RFC 1918), una por una"),
        ("INSERT OR IGNORE", "un evento repetido se ignora (SQLite 3.22 no tiene UPSERT): al menos una vez + id = efectivamente una vez"),
        ("hmac.compare_digest(", "el token se compara en tiempo constante…"),
        (".encode(\"latin-1\")", "…y como bytes (con str no ASCII, compare_digest truena: un cliente tumbaría la petición con 500)"),
        ("10.0.0.0/8", "las redes privadas, una por una (RFC 1918)"),
        ("172.16.0.0/12", "las redes privadas, una por una (RFC 1918)"),
        ("192.168.0.0/16", "las redes privadas, una por una (RFC 1918)")),
    "jetson/servicio.sh": (
        ('--name "$CB" --restart unless-stopped', "la banda: Docker la vuelve a arrancar si truena y después de un corte de luz"),
        ('--name "$CE" --restart unless-stopped', "el enviador: igual"),
        ("--restart unless-stopped", "Docker la vuelve a arrancar si truena y cuando arranca dockerd (después de un corte de luz)"),
        ("dst=/run/secretos/token,readonly", "el token como archivo de solo lectura (--mount: si falta, falla en vez de crear un directorio)"),
        ("/tmp:/tmp", "el socket de la cámara se monta con su carpeta, no como archivo"),
        ("max-size=", "los logs de Docker con tope: también se escriben en la microSD")),
}
NO_DEBE = {
    "imagen/offline/buffer.py": (("PRIMARY KEY AUTOINCREMENT", "AUTOINCREMENT no garantiza seq seguidos y escribe más (≈ 14 KB contra 9.9 KB por evento)"),
                                 ("ON CONFLICT", "UPSERT no existe en el SQLite 3.22 de la Jetson")),
    "imagen/offline/enviador.py": (("hacer_id(", "el enviador NO inventa ids: si lo hiciera al mandar, un reenvío tendría otro id y la Mac lo contaría dos veces"),),
    "mac/receptor.py": (("is_private", "is_private de Python 3.6 también acepta 127/8, 169.254/16, 0/8… no es «RFC 1918»"),
                        ("ON CONFLICT", "UPSERT: el receptor también se prueba con Python 3.6")),
    "jetson/servicio.sh": (("DOJO_TOKEN=", "el token NUNCA en una variable de entorno: sale en docker inspect y en /proc/<pid>/environ"),
                           ("-e TOKEN", "el token NUNCA en una variable de entorno"),
                           ("/tmp/argus_socket:/tmp/argus_socket", "montar el socket como archivo: después de un corte Docker crea un DIRECTORIO con ese nombre")),
}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        return importlib.reload(importlib.import_module(nombre))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{str(e).split(': ', 1)[-1]}() todavía es el esqueleto ({e})")


def cerca(a, b, tol=0.15) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def py36(p: Path) -> list[str]:
    """Lo que en p no corre en Python 3.6: sintaxis de 3.8+ y las llamadas, imports, funciones y futuros de 3.7+."""
    src = p.read_text()
    malos = []
    try:
        arbol = ast.parse(src, feature_version=(3, 7))
    except SyntaxError as e:
        return [f"línea {e.lineno}: sintaxis de Python 3.8 o más nuevo ({e.msg})"]
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module == "__future__" and any(a.name == "annotations" for a in n.names):
            malos.append(f"línea {n.lineno}: «from __future__ import annotations» es de 3.7")
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for nombre in ([n.module] if isinstance(n, ast.ImportFrom) else [a.name for a in n.names]):
                if nombre in PY37_IMPORT:
                    malos.append(f"línea {n.lineno}: «{nombre}» llegó en Python {PY37_IMPORT[nombre]}")
        if isinstance(n, ast.Attribute) and n.attr in PY37_ATTR:
            malos.append(f"línea {n.lineno}: .{n.attr} llegó en Python {PY37_ATTR[n.attr]}: en 3.6 truena con AttributeError")
        if isinstance(n, ast.Call):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            for kw in n.keywords:
                if (fn, kw.arg) in PY37_KW:
                    malos.append(f"línea {n.lineno}: {fn}(…, {kw.arg}=…) es de Python {PY37_KW[(fn, kw.arg)]}: en 3.6 usa stdout=subprocess.PIPE "
                                 "y universal_newlines=True")
            if fn == "isoformat" and any(kw.arg == "timespec" for kw in n.keywords):
                pass   # timespec existe desde 3.6
        if isinstance(n, ast.JoinedStr) and re.search(r"\{[^{}]*[^=!<>]=\s*(![rsa])?(:[^{}]*)?\}", ast.get_source_segment(src, n) or ""):
            malos.append(f"línea {n.lineno}: f\"{{x=}}\" es de Python 3.8")
    return malos


def sin_comentarios(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))


def esperado(nombre: str) -> dict:
    exige(nombre in ESPERADO, f"mundo/muestras/esperado.json no tiene «{nombre}»: el kit cambió")
    return ESPERADO[nombre]


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    lab = sorted(p.name for p in LABORATORIO.glob("*") if p.is_file())
    var = sorted(p.name for p in VARIANTES.glob("*") if p.is_file())
    n_lab = len(CAPTURAS_MAC) + len(CAPTURAS_JETSON) + 1          # + mac-resumen.json
    exige(len(lab) == n_lab and (LABORATORIO / "estacion5" / "decision.json").exists() and len(var) == 3,
          f"mundo/muestras/ cambió: {len(lab)} archivos en el laboratorio y {len(var)} variantes (el kit trae {n_lab}, la decisión "
          "de la estación 5 y 3 variantes)")
    exige(ESPERADO, "falta mundo/muestras/esperado.json (lo que dan las muestras): el kit está incompleto")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    exige(sha256_de(OFFLINE / "sintetica" / "correr-video-vic.txt") == c["SINTETICA_SHA256"],
          "imagen/offline/sintetica/correr-video-vic.txt no es la copia byte por byte de la muestra de la estación 3 (SINTETICA_SHA256)")
    p = ESTACION5 / "decision.json"
    exige(p.exists(), "falta entrada/estacion5/decision.json: cópiala de la estación 5 (~/dojo-b5/borde-contenedor/decision.json)")
    d = json.loads(p.read_text())
    exige(d.get("esquema") == "borde/contenedor v1", f"entrada/estacion5/decision.json no es la de la estación 5 (esquema {d.get('esquema')})")
    return (f"Python {sys.version.split()[0]} · {n_lab} muestras ({len(CAPTURAS_MAC) + 1} REALES de la Mac, {len(CAPTURAS_JETSON)} MUESTRAS de la Jetson) y 3 variantes · la fuente "
            f"sintética byte por byte · la decisión de la estación 5 ({d['imagen']})")


def check_scripts() -> str:
    for p in SCRIPTS_PY36:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)}: saltos de Windows (CRLF); la Jetson quiere los de Linux (LF)")
        exige(b.startswith(b"#!/usr/bin/env python3\n") or p.parent == OFFLINE, f"{p.relative_to(RAIZ)}: empieza con «#!/usr/bin/env python3»")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de JetPack:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and (b.startswith(b"#!/usr/bin/env bash\n") or p.name == "comun.sh"),   # comun.sh se lee con source
              f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
        r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
        exige(r.returncode == 0, f"{p.relative_to(RAIZ)}: bash -n dice {r.stderr.strip()[:200]}")
    for rel, guardas in GUARDAS.items():
        codigo = sin_comentarios((RAIZ / rel).read_text())
        for g, porque in guardas:
            exige(g in codigo, f"{rel} perdió «{g}»: {porque}")
    for rel, malos in NO_DEBE.items():
        codigo = sin_comentarios((RAIZ / rel).read_text())
        for g, porque in malos:
            exige(g not in codigo, f"{rel} tiene «{g}»: {porque}")
    df = sin_comentarios((IMAGEN_DIR / "Dockerfile").read_text())
    exige(re.search(r"^FROM \$\{BASE_B5\}\s*$", df, re.M) and len(re.findall(r"^(?:COPY|ADD)\s", df, re.M)) == 1,
          "imagen/Dockerfile: FROM ${BASE_B5} (la imagen de la estación 5) y UNA sola COPY (una capa nueva: la Jetson baja solo esa)")
    exige("--start-interval" not in df, "imagen/Dockerfile: HEALTHCHECK --start-interval pide Docker 25+; la Jetson tiene 20.10")
    ign = (IMAGEN_DIR / ".dockerignore").read_text()
    exige("secretos" in ign and "token" in ign, "imagen/.dockerignore ya no deja fuera secretos/ y el token: el token NUNCA va dentro de la imagen")
    gi = (RAIZ / ".gitignore").read_text()
    exige("secretos/" in gi, ".gitignore ya no deja fuera secretos/")
    return (f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash · el id al guardar, fsync + rename, synchronous, "
            "la reserva y max_page_count · INSERT OR IGNORE, compare_digest con bytes y RFC 1918 · --restart, el token de solo lectura y /tmp")


def _receptor(tmp: Path):
    """Levanta mac/receptor.py en 127.0.0.1 (un puerto libre) con un token de prueba; devuelve (proceso, url, token)."""
    token = secrets.token_urlsafe(32)
    (tmp / "token").write_text(token + "\n")
    os.chmod(tmp / "token", 0o600)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()
    p = subprocess.Popen([sys.executable, str(RAIZ / "mac" / "receptor.py"), "--escuchar", f"127.0.0.1:{puerto}", "--token-archivo",
                          str(tmp / "token"), "--datos", str(tmp / "recibido"), "--red", "127.0.0.0/8"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    url = f"http://127.0.0.1:{puerto}"
    for _ in range(50):
        try:
            urllib.request.urlopen(url + "/salud", timeout=1).read()
            return p, url, token
        except OSError:
            time.sleep(0.1)
    p.kill()
    raise Falla(f"mac/receptor.py no levantó en 5 s: {p.stdout.read()[-300:] if p.stdout else ''}")


def _pedir(url, ruta, cuerpo=None, token=None, metodo=None):
    h = {"Content-Type": "application/json"} if cuerpo is not None else {}
    if token is not None:
        h["Authorization"] = "Bearer " + token
    try:
        with urllib.request.urlopen(urllib.request.Request(url + ruta, data=cuerpo, headers=h, method=metodo), timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}


def _grande(url, token, n) -> int:
    """Anuncia un cuerpo de n bytes (Content-Length) y no lo manda: el receptor tiene que decir 413 sin leerlo."""
    import http.client

    host, puerto = url.split("//")[1].split(":")
    c = http.client.HTTPConnection(host, int(puerto), timeout=10)
    c.putrequest("POST", "/eventos")
    c.putheader("Authorization", "Bearer " + token)
    c.putheader("Content-Type", "application/json")
    c.putheader("Content-Length", str(n))
    c.endheaders()
    try:
        return c.getresponse().status
    finally:
        c.close()


def check_receptor() -> str:
    sys.path.insert(0, str(OFFLINE))
    import evento as ev_mod   # imagen/offline/evento.py (Python 3.6; aquí corre con el de tu Mac)

    arr = secrets.token_hex(16)
    evs = []
    for seq in (1, 2, 3, 5):   # el 4 no llega: un hueco
        e = {"banda": "b1", "arranque": arr, "seq": seq, "hora": "2026-12-13T10:00:00.000-06:00", "hora_mono": 100.0 + seq,
             "producto": seq, "orden": "A-1", "veredicto": "ok", "top1": "leche", "confianza": 0.9, "p_min": 0.8, "cuadros": 12,
             "modelo": "x" * 12, "engine": "y" * 12, "foto": None, "fuente": "sintetica"}
        e["id"] = ev_mod.hacer_id("b1", arr, seq)
        exige(not ev_mod.validar(e), f"evento.validar() rechaza un evento bueno: {ev_mod.validar(e)}")
        evs.append(e)
    with tempfile.TemporaryDirectory() as t:
        p, url, token = _receptor(Path(t))
        try:
            lote = json.dumps({"banda": "b1", "eventos": evs}).encode()
            c1, r1 = _pedir(url, "/eventos", lote, token)
            c2, r2 = _pedir(url, "/eventos", lote, token)          # el reenvío: el enviador murió antes de marcar
            c3, _ = _pedir(url, "/eventos", lote, "x" * 43)
            c4, _ = _pedir(url, "/eventos", lote, "ñ" * 10)
            c5 = _grande(url, token, caso()["MAX_CUERPO"] + 10)
            c6, _ = _pedir(url, "/resumen")
            c7, res = _pedir(url, "/resumen", token=token)
        finally:
            p.terminate()
            p.wait(5)
    exige(c1 == 200 and len(r1.get("aceptados", [])) == 4, f"el primer lote: {c1} {r1}; se esperaba 200 con 4 aceptados")
    exige(c2 == 200 and not r2.get("aceptados") and len(r2.get("duplicados", [])) == 4,
          f"el mismo lote otra vez: {c2} {r2}; se esperaba 200, 0 aceptados y 4 duplicados (el id es la llave: INSERT OR IGNORE)")
    exige(c3 == 401 and c4 == 401, f"token equivocado → {c3}, token con «ñ» → {c4}; se esperaba 401 en los dos (no 500)")
    exige(c5 == 413, f"un cuerpo más grande que MAX_CUERPO → {c5}; se esperaba 413 (sin leerlo entero)")
    exige(c6 == 401, f"/resumen sin token → {c6}; se esperaba 401")
    a = next((x for x in res.get("arranques", []) if x["arranque"] == arr), {})
    exige(c7 == 200 and res.get("eventos") == 4 and a.get("huecos") == [[4, 4]] and a.get("n_huecos") == 1,
          f"/resumen: eventos {res.get('eventos')}, huecos {a.get('huecos')}; se esperaba 4 eventos y el hueco [[4, 4]] (del 4 al 4)")
    return "4 eventos → 4 aceptados; el mismo lote → 4 duplicados ignorados · token malo y con «ñ» → 401 · cuerpo enorme → 413 · el hueco del seq 4"


def check_py36() -> str:
    p = captura("mac-py36")
    exige(p.exists(), "falta entrada/mac-py36.txt: bash mac/probar-py36.sh (≈ 10 min, Docker Desktop prendido)")
    t = leer_texto(p)
    s = secciones(t)
    lados = kv(s.get("lados", []))
    exige("sqlite 3.22.0" in lados.get("jetson_imagen", "") and "python 3.6.9" in lados.get("jetson_imagen", ""),
          f"mac-py36.txt: del lado de la Jetson (la imagen) dice «{lados.get('jetson_imagen')}»; se esperaba Python 3.6.9 y SQLite 3.22.0 "
          "(python:3.6-slim trae SQLite 3.34: ahí UPSERT funciona y en la Jetson no)")
    r = s.get("resultado", [])
    m = re.match(r"ok (\d+)/(\d+)", r[0] if r else "")
    exige(m and m.group(1) == m.group(2) and kv(r).get("codigo") == "0", f"mac-py36.txt: resultado {r}; se esperaba «ok N/N» y código 0")
    exige(any("near \"ON\": syntax error" in l for l in s.get("version", [])), "mac-py36.txt: falta la prueba de que UPSERT no existe en 3.22")
    e = kv(s.get("escrituras", []))
    return (f"Python 3.6.9 + SQLite 3.22.0 del lado de la Jetson · {m.group(0)} · {e.get('bytes_por_evento')} B escritos por evento de "
            f"{e.get('json_bytes')} B (REAL, tu Mac)")


def check_mac() -> str:
    reales = 0
    for n, cab in CAPTURAS_MAC.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: bash mac/probar-py36.sh (o mac/construir.sh)")
        t = leer_texto(p)
        exige(t.startswith(cab) and "\n### fin" in t, f"entrada/{n}.txt no empieza con «{cab}» o no tiene «### fin»")
        exige(not es_muestra(t), f"entrada/{n}.txt dice MUESTRA: las de la Mac son REALES")
        reales += sha256_de(p) != sha256_de(LABORATORIO / f"{n}.txt")
    s = secciones(leer_texto(captura("construir")))
    exige(s.get("codigo") == ["0"] and kv(s.get("capas", [])).get("capas_nuevas") == "1",
          f"construir.txt: código {s.get('codigo')}, capas nuevas {kv(s.get('capas', [])).get('capas_nuevas')}; se esperaba 0 y 1 (solo offline/)")
    # Las dos pruebas traen su propio «### alto» adentro: se parte por «### socket_falso», no por secciones.
    t = leer_texto(captura("mac-arranque"))
    sin_socket, _, falso = t.partition("\n### socket_falso\n")
    exige("\n### sin_socket\n" in sin_socket and "\ncodigo 8" in sin_socket.split("\n### sin_socket\n", 1)[-1]
          and "\ncodigo 3" in falso,
          "mac-arranque.txt: sin el socket de la cámara servicio.py sale con 8; con un socket falso, arranque.py para con 3 (sin GPU)")
    s = secciones(leer_texto(captura("mac-kill")))
    k = "\n".join(sum(s.values(), []))
    exige("reinicio_enviador si" in k and "reinicio_banda si" in k, "mac-kill.txt: Docker no reinició el enviador o la banda después de kill -9")
    exige("duplicados ignorados" in "\n".join(s.get("morir", [])), "mac-kill.txt: el reenvío después de morir no salió como duplicados")
    exige(all("integrity_check ok" in l for l in s.get("kill_escrituras", []) if l.startswith("ronda")),
          "mac-kill.txt: alguna ronda de docker kill a media escritura no pasó integrity_check")
    exige(kv(s.get("docker_kill", [])).get("despues_de_docker_kill", "").startswith("exited"),
          "mac-kill.txt: después de docker kill el contenedor debió quedarse parado (docker kill = «parado a mano»)")
    s = secciones(leer_texto(captura("mac-seguridad")))
    codigos = {l.split()[0]: l.split()[1] for l in s.get("red_permitida", []) + s.get("otra_red", []) if len(l.split()) > 1}
    quiero = {"salud_sin_token": "200", "resumen_sin_token": "401", "token_equivocado": "401", "token_no_ascii": "401",
              "cuerpo_enorme": "413", "json_roto": "400", "otra_red_salud": "403", "otra_red_con_token": "403"}
    malos = {k: codigos.get(k) for k, v in quiero.items() if codigos.get(k) != v}
    exige(not malos, f"mac-seguridad.txt: {malos}; se esperaba {quiero}")
    tk = kv(s.get("token", []))
    exige(tk.get("token_en_env") == "0" and "rw=false" in tk.get("montaje", ""), "mac-seguridad.txt: el token salió en el entorno o se monta con escritura")
    return (f"construir (1 capa nueva) · sin socket → 8, sin GPU → 3 · kill -9 → Docker reinicia, docker kill no · 5 kills a media "
            f"escritura con integrity_check ok · 401/403/413/400 · {reales} de {len(CAPTURAS_MAC)} capturas son tuyas, las demás las REALES del kit")


def check_capturas() -> str:
    muestras = 0
    for n, cab in CAPTURAS_JETSON.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo (la hoja de corrida de la página) y bash mac/traer.sh")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += es_muestra(t)
    s = secciones(leer_texto(captura("preparar")))
    dk = "\n".join(s.get("docker", []))
    exige("docker 20.10" in dk and "systemd docker enabled" in dk,
          f"preparar.txt: {s.get('docker')}; se esperaba Docker 20.10 y docker.service «enabled» (sin eso, nada arranca después de un corte)")
    exige("permisos 600" in "\n".join(s.get("token", [])), "preparar.txt: el token no tiene permisos 600 (chmod 600 ~/dojo/offline/secretos/token)")
    exige(kv(s.get("receptor", [])).get("salud") == "ok", f"preparar.txt: la Jetson no llega al receptor ({kv(s.get('receptor', [])).get('salud')})")
    s = secciones(leer_texto(captura("servicio")))
    cmds = [l for l in s.get("comandos", []) if l.startswith("docker run")]
    exige(len(cmds) == 2 and all("--restart unless-stopped" in c for c in cmds), "servicio.txt: no son dos docker run con --restart unless-stopped")
    exige("--runtime nvidia" in cmds[0], "servicio.txt: la banda de la Jetson corre sin --runtime nvidia")
    de = "con MUESTRAS" if muestras else "de tu Jetson"
    return f"{len(CAPTURAS_JETSON)} capturas {de} ({muestras} MUESTRA) · Docker 20.10 que arranca con la Jetson, el token 600 y el receptor a la vista · banda y enviador con --restart"


def _igual(hecho: dict, nuevo: dict, nombre: str, script: str) -> None:
    exige(json.loads(json.dumps(nuevo)) == hecho, f"{nombre} no es lo que da {script} con las capturas de hoy: python3 {script}")


def check_entrega() -> str:
    c = caso()
    en = modulo("entrega")
    r = sin_hacer(en.entrega, leer_texto(LABORATORIO / "sin-red.txt"), c)
    e = esperado("entrega")
    exige(not r["problemas"] and r["perdidos"] == 0 and r["recibidos"] == e["recibidos"] and cerca(r["vaciar_s"], e["vaciar_s"], 0.01)
          and r["atraso_max"] == e["atraso_max"],
          f"entrega() de la muestra sin-red: { {k: r.get(k) for k in ('perdidos', 'recibidos', 'vaciar_s', 'atraso_max', 'problemas')} }; "
          f"se esperaba {e}")
    m = sin_hacer(en.entrega, leer_texto(LABORATORIO / "mac-red.txt"), c)
    exige(not m["problemas"] and m["perdidos"] == 0, f"entrega() de mac-red (REAL): {m['problemas']}")
    v = sin_hacer(en.entrega, leer_texto(VARIANTES / "sin-red-huecos.txt"), c)
    exige(v["perdidos"] and v["perdidos"] > 0 and any("perd" in p for p in v["problemas"]),
          f"entrega() de la variante con huecos: perdidos {v['perdidos']}, {v['problemas']}; se esperaba el problema de los perdidos")
    exige(ENTREGA.exists(), "falta entrega.json: python3 pipeline/entrega.py")
    hecho = json.loads(ENTREGA.read_text())
    nuevo = {n: (sin_hacer(en.entrega, leer_texto(captura(n)), c) if captura(n).exists() else None) for n in ("sin-red", "mac-red")}
    _igual(hecho, nuevo, "entrega.json", "pipeline/entrega.py")
    malos = [f"{k}: {r['problemas'][0]}" for k, r in hecho.items() if r and r["problemas"]]
    exige(not malos, lambda: "la entrega tiene problemas: " + "; ".join(malos))
    j = hecho["sin-red"]
    return (f"muestras y la variante con huecos · la tuya: corte de {j['corte_s']} s, atraso hasta {j['atraso_max']}, vaciado en "
            f"{j['vaciar_s']} s, {j['perdidos']} perdidos" + (" (MUESTRA)" if j["muestra"] else ""))


def _antes(nombre: str, carpeta: Path) -> dict:
    p = carpeta / f"{nombre}.txt"
    return json_de(secciones(leer_texto(p)).get("antes", [])) if p.exists() else {}


def check_cortes() -> str:
    c = caso()
    co = modulo("cortes")
    r = sin_hacer(co.cortes, leer_texto(LABORATORIO / "despues-del-corte.txt"), _antes("antes-del-corte", LABORATORIO), c, True)
    e = esperado("cortes")
    exige(not r["problemas"] and r["banda"] == "running" and r["perdidos_confirmados"] == 0 and cerca(r["desde_boot_s"], e["desde_boot_s"], 0.01)
          and r["arranque_nuevo"] == e["arranque_nuevo"],
          f"cortes() de la muestra: { {k: r.get(k) for k in ('banda', 'desde_boot_s', 'perdidos_confirmados', 'arranque_nuevo', 'problemas')} }; "
          f"se esperaba {e}")
    m = sin_hacer(co.cortes, leer_texto(LABORATORIO / "mac-corte.txt"), json_de(secciones(leer_texto(LABORATORIO / "mac-corte.txt")).get("antes", [])), c, False)
    exige(not m["problemas"], f"cortes() de mac-corte (REAL, docker kill + docker start): {m['problemas']}")
    v = sin_hacer(co.cortes, leer_texto(VARIANTES / "despues-del-corte-no-volvio.txt"), _antes("antes-del-corte", LABORATORIO), c, True)
    exige(v["banda"] != "running" and any("no volvió" in p for p in v["problemas"]),
          f"cortes() de la variante: banda {v['banda']}, {v['problemas']}; se esperaba «banda no volvió sola»")
    exige(CORTES.exists(), "falta cortes.json: python3 pipeline/cortes.py")
    hecho = json.loads(CORTES.read_text())
    nuevo = {"despues-del-corte": sin_hacer(co.cortes, leer_texto(captura("despues-del-corte")), _antes("antes-del-corte", ENTRADA), c, True),
             "mac-corte": (sin_hacer(co.cortes, leer_texto(captura("mac-corte")), json_de(secciones(leer_texto(captura("mac-corte"))).get("antes", [])), c, False)
                           if captura("mac-corte").exists() else None)}
    _igual(hecho, nuevo, "cortes.json", "pipeline/cortes.py")
    malos = [f"{k}: {r['problemas'][0]}" for k, r in hecho.items() if r and r["problemas"]]
    exige(not malos, lambda: "el corte de luz tiene problemas: " + "; ".join(malos))
    j = hecho["despues-del-corte"]
    return (f"muestras y la variante «no volvió» · la tuya: arriba a los {j['desde_boot_s']} s del boot, integrity_check {j['integrity']}, "
            f"{j['perdidos_confirmados']} perdidos ya guardados" + (" (MUESTRA)" if j["muestra"] else ""))


def check_disco() -> str:
    di = modulo("disco")
    r = sin_hacer(di.disco, leer_texto(LABORATORIO / "disco-lleno.txt"))
    e = esperado("disco")
    exige(not r["problemas"] and r["orden"][:2] == e["orden"][:2] and r["perdidos_al_llenarse"] == e["perdidos_al_llenarse"],
          f"disco() de la muestra: { {k: r.get(k) for k in ('orden', 'perdidos_al_llenarse', 'guardados_lleno', 'guardados_final', 'problemas')} }; "
          f"se esperaba {e}")
    m = sin_hacer(di.disco, leer_texto(LABORATORIO / "mac-disco.txt"))
    exige(not m["problemas"], f"disco() de mac-disco (REAL): {m['problemas']}")
    v = sin_hacer(di.disco, leer_texto(VARIANTES / "disco-lleno-se-cayo.txt"))
    exige(any("se cayó" in p for p in v["problemas"]), f"disco() de la variante: {v['problemas']}; se esperaba «la banda se cayó»")
    exige(DISCO.exists(), "falta disco.json: python3 pipeline/disco.py")
    hecho = json.loads(DISCO.read_text())
    nuevo = {n: (sin_hacer(di.disco, leer_texto(captura(n))) if captura(n).exists() else None) for n in ("disco-lleno", "mac-disco")}
    _igual(hecho, nuevo, "disco.json", "pipeline/disco.py")
    malos = [f"{k}: {r['problemas'][0]}" for k, r in hecho.items() if r and r["problemas"]]
    exige(not malos, lambda: "el disco lleno tiene problemas: " + "; ".join(malos))
    j = hecho["disco-lleno"]
    return (f"muestras y la variante que se cayó · la tuya: {' → '.join(j['orden'])}, {j['perdidos_al_llenarse']:.0f} perdidos al llenarse, "
            "no se cayó" + (" (MUESTRA)" if j["muestra"] else ""))


def check_listo() -> str:
    c = caso()
    of = modulo("offline")
    e = esperado("cuentas")
    cu = sin_hacer(of.cuentas, c, e["medido"])
    for k, v in e["cuentas"].items():
        exige(cu.get(k) == v or cerca(cu.get(k), v, 0.11), f"cuentas() con lo medido del laboratorio: {k} = {cu.get(k)}; se esperaba {v}")
    exige(CUENTAS.exists() and DECISION.exists(), "falta cuentas.json o decision.json: python3 pipeline/offline.py (después de entrega, cortes y disco)")
    d = json.loads(DECISION.read_text())
    exige(d.get("esquema") == "borde/offline v1", f"decision.json: esquema {d.get('esquema')}")
    hu = {p.name: sha256_de(p) for p in (CUENTAS, ENTREGA, CORTES, DISCO) if p.exists()}
    exige(d["huellas"] == hu, "decision.json es de otros cuentas.json, entrega.json, cortes.json o disco.json: python3 pipeline/offline.py")
    hecho = json.loads(CUENTAS.read_text())
    _igual(hecho["cuentas"], sin_hacer(of.cuentas, c, hecho["medido"]), "cuentas.json", "pipeline/offline.py")
    exige(not hecho["problemas"], lambda: "offline.py encontró problemas: " + "; ".join(hecho["problemas"]))
    cu = d["cuentas"]
    exige(cu["alcanza"], f"el buffer aguanta {cu['dias_buffer']} días: menos que DIAS_MIN")
    de = "con MUESTRAS" if d["muestra"] else "tu Jetson"
    return (f"{de}: {cu['eventos_mb_dia']} MB/día de eventos contra {cu['video_mb_dia']:,} MB de video ({cu['veces']:,}×) · el buffer aguanta "
            f"{cu['dias_buffer']} días · la microSD recibe ≈ {cu.get('escritura_mb_dia_jetson', cu['escritura_mb_dia_mac'])} MB/día → lista para las estaciones 7 y 8")


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "receptor": check_receptor, "py36": check_py36, "mac": check_mac,
          "capturas": check_capturas, "entrega": check_entrega, "cortes": check_cortes, "disco": check_disco, "listo": check_listo}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<9} {msg}", flush=True)
    return out


if __name__ == "__main__":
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
