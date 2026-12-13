"""La ficha de tu Jetson: de lo que leyó leer-jetson.py (y lo que miraste en el JetBot) a jetson.json y jetson.md.

    python3 pipeline/ficha.py                      # entrada/ → jetson.json y jetson.md
    python3 pipeline/ficha.py --muestra jetbot-jp45  # una captura de mundo/muestras/jetson/, solo en pantalla

Contrato (lo que escribes tú, pasos 2 y 6):
- secciones(texto) → {"cabecera": [primera línea], "nombre": [líneas sin vacías], …}: una captura «### nombre» partida en
  secciones; lo que va después de «### fin» se ignora.
- l4t(sec) → (32, 7, 1): la versión de L4T de la sección «nv_tegra_release» («# R32 (release), REVISION: 7.1, …» → R32.7.1).
  Si no está, ValueError que diga «nv_tegra_release».
- jetpack(version, cat) → el renglón del catálogo para esa L4T ({"l4t": "32.7.1", "jetpack": "4.6.1", "tensorrt": …}).
  Una L4T que no es de la Nano (R33 en adelante es Orin o Xavier) → ValueError que diga «Nano». Una R32 que no está en el
  catálogo → el renglón con jetpack None.
- grabar(version, c) → True si hay que grabar JetPack 4.6.x: la L4T es menor que L4T_MIN de caso.env.
- memoria(sec) → {"total_mb", "disponible_mb", "swap_mb", "zram"}: de «memoria» (kB de /proc/meminfo, a MiB enteros hacia
  abajo) y de «swap» (zram es True si algún swap es /dev/zram*).
- ficha(jetson, antes, a_mano, cat, c, huellas) → el dict de jetson.json (esquema «borde/jetson v1», abajo). `antes` son las
  secciones de la captura con escritorio (o None): de ahí sale cuánto cuesta el escritorio.
Ya hechas: energia(), usuarios(), sshd(), arranque(), markdown() y main().
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (A_MANO, ANTES, JETSON, JETSON_CRUDO, MUESTRAS, catalogo, caso, escribir_json, escribir_texto,  # noqa: E402
                         leer_texto, sha256_de)

ESQUEMA = "borde/jetson v1"
# Qué a-mano.json de mundo/muestras/a-mano/ va con cada captura de muestra (lo que se miró en esa Jetson).
A_MANO_DE = {"a02-5w": "a02-micro-usb", "orin-nano": "orin-nano"}


# ---------------------------------------------------------------- lo tuyo
def secciones(texto: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    lineas = texto.split("\n")
    out["cabecera"] = [lineas[0]]
    actual = None
    for l in lineas[1:]:
        if l.startswith("### "):
            actual = l[4:].strip()
            if actual == "fin":
                break
            out[actual] = []
        elif actual and l.strip():
            out[actual].append(l)
    return out


def l4t(sec: dict) -> tuple[int, int, int]:
    lineas = sec.get("nv_tegra_release") or []
    m = re.search(r"#\s*R(\d+)\s*\(release\),\s*REVISION:\s*(\d+)\.(\d+)", lineas[0] if lineas else "")
    if not m:
        raise ValueError(f"no encuentro la versión en «nv_tegra_release»: {lineas[:1]} (¿/etc/nv_tegra_release existe?)")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def jetpack(version: tuple[int, int, int], cat: dict) -> dict:
    if version[0] != 32:
        raise ValueError(f"L4T R{version[0]}.{version[1]}.{version[2]} no es de una Jetson Nano: la Nano se quedó en R32 "
                         "(JetPack 4). R35 y R36 son de las Orin y las Xavier.")
    texto = ".".join(map(str, version))
    for r in cat["l4t"]:
        if r["l4t"] == texto:
            return r
    return {"l4t": texto, "jetpack": None, "tensorrt": None, "cuda": None, "fuente": None}


def grabar(version: tuple[int, int, int], c: dict) -> bool:
    minimo = tuple(int(x) for x in str(c["L4T_MIN"]).split("."))
    return version < minimo


def memoria(sec: dict) -> dict:
    kb = {}
    for l in sec.get("memoria", []):
        k, v = l.split(":", 1)
        kb[k.strip()] = int(v.split()[0])
    zram = any(l.split()[0].startswith("/dev/zram") for l in sec.get("swap", [])[1:])
    return {"total_mb": kb["MemTotal"] // 1024, "disponible_mb": kb["MemAvailable"] // 1024, "swap_mb": kb["SwapTotal"] // 1024,
            "zram": zram}


def ficha(jetson: dict, antes: dict | None, a_mano: dict, cat: dict, c: dict, huellas: dict) -> dict:
    v = l4t(jetson)
    jp = jetpack(v, cat)
    mem = memoria(jetson)
    if antes is not None:
        mem_antes = memoria(antes)
        mem["disponible_con_escritorio_mb"] = mem_antes["disponible_mb"]
        mem["escritorio_cuesta_mb"] = mem["disponible_mb"] - mem_antes["disponible_mb"]
    else:
        mem["disponible_con_escritorio_mb"] = None
        mem["escritorio_cuesta_mb"] = None
    disco = dict(kv.split("=") for kv in jetson["disco"][0].split())
    sis = {l.split(" ", 1)[0]: l.split(" ", 1)[1] for l in jetson["sistema"][1:]}
    muestra = any("MUESTRA" in s["cabecera"][0] for s in (jetson, antes) if s) or bool(a_mano.get("muestra"))
    return {
        "esquema": ESQUEMA,
        "muestra": muestra,
        "huellas": huellas,
        "equipo": {"modelo": jetson["modelo"][0], **{k: a_mano[k] for k in ("kit", "tarjeta", "etiqueta", "camara", "conectores_csi",
                                                                             "fuente", "jumper_j48", "microsd_gb")}},
        "software": {"l4t": ".".join(map(str, v)), "jetpack": jp["jetpack"], "tensorrt": jp["tensorrt"], "cuda": jp["cuda"],
                     "grabar": grabar(v, c), "ubuntu": jetson["sistema"][0].split("=", 1)[1].strip('"'),
                     "kernel": sis["kernel"], "python": sis["python"]},
        "memoria": mem,
        "disco": {"total_gb": round(int(disco["raiz_bytes"]) / 1e9, 1), "libre_gb": round(int(disco["libre_bytes"]) / 1e9, 1)},
        "energia": energia(jetson),
        "arranque": arranque(jetson),
        "usuarios": usuarios(jetson),
        "sshd": sshd(jetson),
        "camaras": [x for x in jetson.get("camaras", []) if x.startswith("/dev/")],
    }


# ---------------------------------------------------------------- ya hechas
def energia(sec: dict) -> dict:
    """El modo de nvpmodel («NV Power Mode: MAXN» y su número) y la entrada de 5 V en reposo (POM_5V_IN)."""
    nv = sec.get("nvpmodel", [])
    modo = next((l.split(":", 1)[1].strip() for l in nv if l.startswith("NV Power Mode")), None)
    num = next((int(l) for l in nv if l.strip().isdigit()), None)
    rieles = {}
    for l in sec.get("energia", []):
        if "=" in l:
            nombre, *kv = l.split()
            rieles[nombre] = {k: (int(v) if v.lstrip("-").isdigit() else None) for k, v in (x.split("=") for x in kv)}
    ent = rieles.get("POM_5V_IN", {})
    return {"modo": modo, "modo_id": num, "entrada_mv": ent.get("mV"), "entrada_mw": ent.get("mW"), "rieles": sorted(rieles)}


def arranque(sec: dict) -> dict:
    d = dict(l.split(" ", 1) for l in sec.get("arranque", []))
    return {"default": d.get("default"), "escritorio_activo": d.get("display-manager") == "active"}


def usuarios(sec: dict) -> list[dict]:
    out = []
    for l in sec.get("usuarios", []):
        nombre, *kv = l.split()
        d = dict(x.split("=", 1) for x in kv)
        out.append({"usuario": nombre, "contrasena": d["contrasena"], "llaves": int(d["llaves"]),
                    "sudo": "sudo" in d["grupos"].split(","), "video": "video" in d["grupos"].split(",")})
    return out


def sshd(sec: dict) -> dict:
    out = {}
    for l in sec.get("sshd", []):
        k, _, v = l.partition(" ")
        out[k] = v
    return out


def markdown(f: dict) -> str:
    e, s, m, en = f["equipo"], f["software"], f["memoria"], f["energia"]
    esc = (f"{m['disponible_con_escritorio_mb']:,} MiB con escritorio → {m['disponible_mb']:,} sin él (el escritorio cuesta "
           f"{m['escritorio_cuesta_mb']:,} MiB)") if m["escritorio_cuesta_mb"] is not None else f"{m['disponible_mb']:,} MiB (sin la captura con escritorio)"
    return "\n".join([
        f"# La ficha de tu Jetson{' · MUESTRA del kit' if f['muestra'] else ''}",
        "",
        f"- **Equipo:** {e['modelo']}, tarjeta {e['tarjeta']} ({e['etiqueta']}), en un {e['kit']}",
        f"- **Cámara:** {e['camara']} · {e['conectores_csi']} conector(es) CSI · microSD de {e['microsd_gb']} GB",
        f"- **Fuente:** {e['fuente']}{' con el jumper J48' if e['jumper_j48'] else ''}",
        f"- **Software:** L4T R{s['l4t']} = JetPack {s['jetpack'] or '¿?'} · TensorRT {s['tensorrt'] or '¿?'} · CUDA {s['cuda'] or '¿?'} · "
        f"Python {s['python']} · {s['ubuntu']}",
        f"- **¿Grabar JetPack 4.6.x?** {'sí: tu L4T es más vieja que la que pide la rama' if s['grabar'] else 'no: ya está'}",
        f"- **Memoria:** {m['total_mb']:,} MiB en total, compartida por CPU y GPU · disponible: {esc} · swap {m['swap_mb']:,} MiB"
        f"{' (zram)' if m['zram'] else ''}",
        f"- **Disco:** {f['disco']['libre_gb']} GB libres de {f['disco']['total_gb']} GB",
        f"- **Energía:** modo {en['modo']} ({en['modo_id']}) · entrada en reposo {en['entrada_mv']} mV, {en['entrada_mw']} mW",
        f"- **Arranque:** {f['arranque']['default']}{' · el escritorio está prendido' if f['arranque']['escritorio_activo'] else ''}",
        f"- **Usuarios:** " + ", ".join(f"{u['usuario']} ({u['contrasena']}, {u['llaves']} llave(s){', sudo' if u['sudo'] else ''})" for u in f["usuarios"]),
        f"- **Cámaras que ve Linux:** {', '.join(f['camaras']) or 'ninguna'}",
        "",
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una captura de mundo/muestras/jetson/ (con su a-mano de mundo/muestras/a-mano/)")
    a = ap.parse_args()
    c, cat = caso(), catalogo()
    if a.muestra:
        j = secciones(leer_texto(MUESTRAS / "jetson" / f"{a.muestra}.txt"))
        am = json.loads((MUESTRAS / "a-mano" / f"{A_MANO_DE.get(a.muestra, 'laboratorio')}.json").read_text())
        print(markdown(ficha(j, None, am, cat, c, {})))
        return
    j = secciones(leer_texto(JETSON_CRUDO))
    an = secciones(leer_texto(ANTES)) if ANTES.exists() else None
    am = json.loads(A_MANO.read_text())
    huellas = {"jetson": sha256_de(JETSON_CRUDO), "antes": sha256_de(ANTES) if ANTES.exists() else None, "a_mano": sha256_de(A_MANO)}
    f = ficha(j, an, am, cat, c, huellas)
    escribir_json(JETSON, f)
    escribir_texto(JETSON.with_suffix(".md"), markdown(f))
    print(markdown(f))
    print(f"✓ jetson.json y jetson.md{' (MUESTRA del kit)' if f['muestra'] else ''}")


if __name__ == "__main__":
    main()
