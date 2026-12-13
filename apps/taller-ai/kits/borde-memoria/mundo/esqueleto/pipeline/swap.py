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
    raise NotImplementedError("paso 4: leer_presion")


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
    raise NotImplementedError("paso 4: resumen_presion")


def recomendar(resumenes: list, c: dict) -> dict:
    """Descarta la que bajó la cámara de FPS_META, la que escribió más de ESCRITO_MAX_MB en la microSD y la que no tenía el swap
    que dice su nombre; de las que quedan, la que dejó pedir más memoria antes de la guarda (más colchón para un pico)."""
    raise NotImplementedError("paso 4: recomendar")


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
