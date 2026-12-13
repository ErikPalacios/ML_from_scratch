#!/usr/bin/env python3
"""La banda sin cámara: un video (banda.mp4) con productos que pasan uno tras otro, hecho con las fotos de PRUEBA de las 13
clases (las que el modelo no vio), y su guion (guion.csv): qué producto pasa en cada momento, qué pide la orden y qué
veredicto se espera. Con la misma semilla y las mismas fotos sale idéntico (la huella de los cuadros va en el guion).

    ~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video          # ≈ 1 min; banda.mp4 (≈ 10 MB) y guion.csv

Corre en tu Mac con el venv de la estación 4 (Pillow y numpy) y ffmpeg (brew install ffmpeg). Lee <A4>/datos/manifest.csv
(parte,ruta,clase,label) y las fotos de <A4>/datos/GroceryStoreDataset-*/dataset/. Los números salen de caso.env:
VIDEO_PRODUCTOS, VIDEO_SEMILLA, VIDEO_OTRA_ORDEN, SEG_PRODUCTO, CAP_ANCHO × CAP_ALTO y CAP_FPS.

Cada producto tiene SEG_PRODUCTO segundos: entra por la izquierda (el primer 20 %), se queda en el centro (60 %) y sale por la
derecha (20 %), sobre una banda gris con rayas que avanzan. El video: H.264 (perfil main), yuv420p, sin audio: lo que
decodifica nvv4l2decoder en la Jetson (y avdec_h264 en el contenedor).
"""
import csv
import hashlib
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

KIT = Path(__file__).resolve().parent.parent
GRIS, RAYA = (118, 118, 112), (92, 92, 88)
LADO_MAX = 560             # el producto cabe en un cuadrado de 560 px: dentro del recorte del centro (630 px a 1280 × 720)


def caso():
    out = {}
    for linea in (KIT / "caso.env").read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def foto(ruta):
    im = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")
    k = LADO_MAX / max(im.size)
    return im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.Resampling.BILINEAR)


def fondo(ancho, alto, desplaza):
    a = np.empty((alto, ancho, 3), dtype=np.uint8)
    a[:] = GRIS
    for x in range(-80 + desplaza % 80, ancho, 80):           # una raya de 6 px cada 80 px, que avanza con la banda
        a[:, max(0, x):max(0, x + 6)] = RAYA
    a[: alto // 12], a[-alto // 12:] = (60, 60, 58), (60, 60, 58)   # los bordes de la banda
    return a


def main():
    if len(sys.argv) != 3:
        sys.exit("uso: python mac/hacer-video.py <carpeta de la estación 4> <carpeta de salida>")
    a4, sal = Path(sys.argv[1]).expanduser().resolve(), Path(sys.argv[2])
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("✗ no encuentro ffmpeg: brew install ffmpeg")
    c = caso()
    ancho, alto, fps = int(c["CAP_ANCHO"]), int(c["CAP_ALTO"]), int(c["CAP_FPS"])
    n, semilla, otra, seg = int(c["VIDEO_PRODUCTOS"]), int(c["VIDEO_SEMILLA"]), float(c["VIDEO_OTRA_ORDEN"]), float(c["SEG_PRODUCTO"])
    labels = json.loads((a4 / "modelo" / "labels.json").read_text())
    dataset = next((d for d in sorted((a4 / "datos").glob("GroceryStoreDataset-*/dataset")) if d.is_dir()), None)
    if dataset is None:
        sys.exit(f"✗ no están las fotos en {a4}/datos/: bash datos/bajar.sh en la estación 4")
    with open(a4 / "datos" / "manifest.csv") as f:
        prueba = [r for r in csv.DictReader(f) if r["parte"] == "test"]
    por_clase = {}
    for r in prueba:
        por_clase.setdefault(r["clase"], []).append(r)
    rng = random.Random(semilla)
    clases = sorted(por_clase, key=labels.index)
    elegidos = []
    for i in range(n):
        clase = clases[i % len(clases)] if i < len(clases) else rng.choice(clases)   # primero una de cada clase
        r = rng.choice(por_clase[clase])
        orden = rng.choice([x for x in labels if x != clase]) if rng.random() < otra else clase
        elegidos.append((r, orden))
    rng.shuffle(elegidos)

    sal.mkdir(parents=True, exist_ok=True)
    video, guion = sal / "banda.mp4", sal / "guion.csv"
    por_prod = round(seg * fps)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ancho}x{alto}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-g", str(fps), "-threads", "1",
           "-an", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", str(video)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    h, filas, cuadro_n = hashlib.sha256(), [], 0
    for k, (r, orden) in enumerate(elegidos, 1):
        im = foto(dataset / r["ruta"])
        w, hh = im.size
        y = (alto - hh) // 2
        centro = (ancho - w) // 2
        for j in range(por_prod):
            f = j / por_prod
            if f < 0.2:                                               # entra por la izquierda
                x = round(-w + (centro + w) * (f / 0.2))
            elif f < 0.8:                                             # en el centro
                x = centro
            else:                                                     # sale por la derecha
                x = round(centro + (ancho - centro) * ((f - 0.8) / 0.2))
            lienzo = Image.fromarray(fondo(ancho, alto, cuadro_n * 4))
            lienzo.paste(im, (x, y))
            b = lienzo.tobytes()
            h.update(b)
            p.stdin.write(b)
            cuadro_n += 1
        t_ini = (k - 1) * por_prod / fps
        filas.append([k, f"{t_ini:.3f}", f"{t_ini + por_prod / fps:.3f}", r["ruta"], r["clase"], r["label"], orden,
                      "ok" if orden == r["clase"] else "no"])
        if k % 10 == 0:
            print(f"  {k}/{len(elegidos)} productos", file=sys.stderr, flush=True)
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("✗ ffmpeg no terminó bien")
    with open(guion, "w", newline="") as f:
        f.write(f"# guion | hacer-video.py v1 | semilla {semilla} | productos {len(elegidos)} | seg_producto {seg} | fps {fps} | "
                f"{ancho}x{alto} | cuadros {cuadro_n}\n")
        f.write(f"# cuadros_sha256 {h.hexdigest()}\n")
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["n", "t_ini", "t_fin", "ruta", "clase", "label", "orden", "esperado"])
        w.writerows(filas)
    no = sum(1 for x in filas if x[-1] == "no")
    mb = video.stat().st_size / 2**20
    print(f"✓ {video} ({mb:.1f} MB, {cuadro_n} cuadros, {cuadro_n / fps:.0f} s) y {guion}: {len(filas)} productos, {no} con la orden "
          f"de otra clase · cuadros_sha256 {h.hexdigest()[:16]}…")


if __name__ == "__main__":
    main()
