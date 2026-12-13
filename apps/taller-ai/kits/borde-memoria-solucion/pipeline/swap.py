"""El swap: las tres pruebas de presión (entrada/presion-zram.txt, presion-archivo.txt, presion-sin-swap.txt, cada una con la
pipeline de la estación 3 corriendo) y cómo quedó la Jetson al final (entrada/swap-ver.txt).

    python3 pipeline/swap.py        → swap.json y swap.md

Corre en tu Mac, solo con la biblioteca estándar. El contrato (lo revisa python3 verificar.py swap):
  leer_presion(texto) -> dict          la captura → {"config", "pide_mb", "paso_mb", "antes", "trozos", "alto", "despues", "camara", "muestra"}
  resumen_presion(p) -> dict           MiB pedidos, ms por trozo (p50, p99, máx), MiB que salieron a swap, MiB escritos a la microSD,
                                       FPS de la cámara antes, durante y después
  recomendar(resumenes, c) -> dict     el swap para la banda: el que deja pedir más sin bajar la cámara de FPS_META y sin escribir
                                       más de ESCRITO_MAX_MB en la microSD
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import PRESIONES, SWAP, captura, caso, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402

PAGINA_KB = 4   # pswpin/pswpout de /proc/vmstat cuentan páginas de 4 KiB


def _num(v: str):
    try:
        x = float(v)
        return int(x) if x.is_integer() and "." not in v else x
    except ValueError:
        return v if v else None


def leer_presion(texto: str) -> dict:
    """presion-<config>.txt → la cabecera (config, MiB pedidos, paso), cada sección como {clave: valor} y los trozos como filas."""
    primera = texto.splitlines()[0]
    cab = dict(re.findall(r"\| (config|pide|paso) (\S+)", primera))
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    sec = {n: [l for l in c.splitlines() if l.strip()] for n, c in zip(partes[1::2], partes[2::2])}

    def kv(nombre):
        return {k: _num(v) for k, _, v in (l.partition(" ") for l in sec.get(nombre, []) if not l.startswith("("))}

    filas = sec.get("trozos", [])
    trozos = [dict(zip(filas[0].split(","), (_num(x) for x in l.split(",")))) for l in filas[1:]] if filas else []
    antes = {k: _num(v) for k, _, v in (l.partition(" ") for l in sec.get("antes", [])) if k != "swaps"}
    antes["swaps"] = [l.split(" ", 1)[1] for l in sec.get("antes", []) if l.startswith("swaps ")]
    return {"config": cab.get("config"), "pide_mb": int(cab.get("pide", 0)), "paso_mb": int(cab.get("paso", 0)), "antes": antes,
            "trozos": trozos, "alto": {"motivo": " ".join(l.partition(" ")[2] for l in sec.get("alto", []) if l.startswith("motivo ")),
                                       **{k: v for k, v in kv("alto").items() if k != "motivo"}},
            "despues": kv("despues"), "camara": kv("camara"), "muestra": "MUESTRA" in primera}


def percentil(valores: list, q: float):
    """Interpolación lineal, como numpy: q en [0, 100]."""
    v = sorted(valores)
    if not v:
        return None
    pos = (len(v) - 1) * q / 100
    i = int(pos)
    return round(v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (pos - i), 2)


def resumen_presion(p: dict) -> dict:
    """Lo que dice una prueba de presión. a_swap_mb = páginas que salieron a swap × 4 KiB; escrito_mb = lo que se escribió a la
    microSD (sectores de 512 B de /proc/diskstats); la caída de FPS es la de «durante» contra «antes», en %."""
    ms = [t["ms"] for t in p["trozos"]]
    en_swap = [t["ms"] for t in p["trozos"] if t["pswpout"]]
    d, cam = p["despues"], p["camara"]
    fa, fd = cam.get("fps_antes"), cam.get("fps_durante")
    return {"config": p["config"], "config_vista": p["antes"].get("config_vista"), "pide_mb": p["pide_mb"],
            "pedidos_mb": p["alto"].get("pedidos_mb"), "guarda": p["alto"]["motivo"].startswith("guarda"),
            "ms_p50": percentil(ms, 50), "ms_p99": percentil(ms, 99), "ms_max": max(ms) if ms else None,
            "ms_p50_en_swap": percentil(en_swap, 50),
            "a_swap_mb": round((d.get("pswpout_total") or 0) * PAGINA_KB / 1024, 1), "escrito_mb": d.get("escrito_mb_total"),
            "fps_antes": fa, "fps_durante": fd, "fps_despues": cam.get("fps_despues"),
            "caida_fps_pct": round(100 * (fa - fd) / fa, 1) if fa and fd is not None else None}


def recomendar(resumenes: list, c: dict) -> dict:
    """Descarta la que bajó la cámara de FPS_META, la que escribió más de ESCRITO_MAX_MB en la microSD y la que no tenía el swap
    que dice su nombre; de las que quedan, la que dejó pedir más memoria antes de la guarda (más colchón para un pico)."""
    descartadas, validas = {}, []
    for r in resumenes:
        m = []
        if r["config_vista"] != r["config"]:
            m.append(f"el swap que se vio al empezar era «{r['config_vista']}», no «{r['config']}»: la prueba no midió lo que dice")
        if r["fps_durante"] is None or r["fps_durante"] < c["FPS_META"]:
            m.append(f"la cámara bajó a {r['fps_durante']} FPS durante la presión (meta {c['FPS_META']})")
        if (r["escrito_mb"] or 0) > c["ESCRITO_MAX_MB"]:
            m.append(f"escribió {r['escrito_mb']:,.0f} MB en la microSD (más de {c['ESCRITO_MAX_MB']}): lenta y se desgasta")
        if m:
            descartadas[r["config"]] = m
        else:
            validas.append(r)
    elegida = max(validas, key=lambda r: r["pedidos_mb"], default=None)
    return {"swap": elegida["config"] if elegida else None, "validas": [r["config"] for r in validas], "descartadas": descartadas}


# ---------------------------------------------------------------- plomería (dada)
def estado_final(texto: str, c: dict) -> dict:
    """swap-ver.txt, corrido al terminar: la Jetson tiene que quedar como de fábrica (zram prendido, sin el archivo de la
    prueba, nada de swap en /etc/fstab)."""
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    sec = {n: [l for l in cu.splitlines() if l.strip()] for n, cu in zip(partes[1::2], partes[2::2])}
    swaps = [l.split()[0] for l in sec.get("swapon", [])[1:]]
    archivo = c["SWAP_ARCHIVO"]
    out = {"swaps": swaps, "zram": any(s.startswith("/dev/zram") for s in swaps), "archivo_prendido": archivo in swaps,
           "archivo_existe": not any(l.startswith("(no existe") for l in sec.get("archivo", [])),
           "fstab": [l for l in sec.get("fstab", []) if not l.startswith("(")], "problemas": []}
    if out["archivo_prendido"] or out["archivo_existe"]:
        out["problemas"].append(f"{archivo} sigue {'prendido' if out['archivo_prendido'] else 'en la microSD'}: bash ~/dojo/memoria/swap.sh "
                                "quitar-archivo (y swap.sh ver otra vez)")
    if not out["zram"]:
        out["problemas"].append("zram no está prendido: bash ~/dojo/memoria/swap.sh zram-on (o reinicia)")
    if out["fstab"]:
        out["problemas"].append(f"/etc/fstab tiene swap ({out['fstab'][0]}): al reiniciar se prende solo en la microSD; quita esa línea")
    return out


def todo(c: dict, rutas: dict | None = None) -> dict:
    rutas = rutas or {**{p: captura(f"presion-{p}") for p in PRESIONES}, "swap-ver": captura("swap-ver")}
    pres = {p: leer_presion(leer_texto(rutas[p])) for p in PRESIONES}
    res = [resumen_presion(pres[p]) for p in PRESIONES]
    return {"esquema": "borde/memoria-swap v1", "muestra": any(x["muestra"] for x in pres.values()),
            "huellas": {f"{n if n == 'swap-ver' else 'presion-' + n}.txt": sha256_de(r) for n, r in rutas.items()},
            "presiones": res, "recomendacion": recomendar(res, c), "estado_final": estado_final(leer_texto(rutas["swap-ver"]), c)}


def markdown(r: dict) -> str:
    s = ["# El swap" + (" (MUESTRAS)" if r["muestra"] else ""), "",
         "| prueba | MiB pedidos | ms/trozo p50 | p99 | a swap (MiB) | escrito microSD (MB) | FPS antes → durante |",
         "|---|---:|---:|---:|---:|---:|---|"]
    s += [f"| {x['config']} | {x['pedidos_mb']:,} | {x['ms_p50']} | {x['ms_p99']} | {x['a_swap_mb']:,.0f} | {x['escrito_mb']} | "
          f"{x['fps_antes']} → {x['fps_durante']} |" for x in r["presiones"]]
    rec = r["recomendacion"]
    s += ["", f"Para la banda: **{rec['swap'] or 'ninguno cumple'}**."] + [f"- {k} fuera: {'; '.join(m)}" for k, m in rec["descartadas"].items()]
    e = r["estado_final"]
    s += ["", "Al terminar: " + ("la Jetson quedó como de fábrica." if not e["problemas"] else "; ".join(e["problemas"]))]
    return "\n".join(s) + "\n"


def main() -> None:
    r = todo(caso())
    escribir_json(SWAP, r)
    escribir_texto(SWAP.with_suffix(".md"), markdown(r))
    print(f"✓ swap.json: para la banda, {r['recomendacion']['swap']} · al terminar: "
          + ("como de fábrica" if not r["estado_final"]["problemas"] else "; ".join(r["estado_final"]["problemas"]))
          + (" (MUESTRAS)" if r["muestra"] else ""))


if __name__ == "__main__":
    main()
