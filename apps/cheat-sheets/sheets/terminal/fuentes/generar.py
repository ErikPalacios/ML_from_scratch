# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hoja rápida de la terminal para ML (Entreno, semanas 0 y 1: Terminal I y II).

Cada tarjeta trae su comando, y la salida que se ve en la hoja es la que dio ese comando al correrlo de verdad sobre
un `mundo/` chico de Alba que este mismo script genera: nada se escribe a mano. Cada comando corre dos veces:

- en la Mac: zsh limpio (`/bin/zsh -f`, sin tu configuración) con las herramientas BSD del sistema;
- en WSL2: bash en Ubuntu 24.04 (contenedor `hoja-terminal-gnu`, de `Dockerfile.gnu`), con las herramientas GNU.

Si las dos salidas son iguales, la hoja muestra una; si no, las dos. Para regenerarla (Mac con Docker, ffmpeg y uv):

    docker build -t hoja-terminal-gnu -f Dockerfile.gnu .      # una vez, desde esta carpeta
    uv run generar.py

Sale `../terminal.html` (se abre con doble clic, sin internet; se imprime en A3 horizontal). Regla de la hoja: las
tarjetas enseñan la herramienta con ejemplos de Alba, nunca la respuesta de un ejercicio de Entreno.
"""

from __future__ import annotations

import html
import io
import json
import keyword
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tokenize
from datetime import date, datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DESTINO = AQUI.parent / "terminal.html"
IMAGEN_GNU = "hoja-terminal-gnu"
PATH_MAC = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"

# ---------------------------------------------------------------------------------------------------------------
# El mundo: Alba en miniatura. Todas las tarjetas parten de una copia nueva de esta carpeta.
# ---------------------------------------------------------------------------------------------------------------

PUBLICACIONES_CSV = """\
publicacion_id,vendedor_id,categoria,titulo,precio_mxn,estado
P-1001,V-201,Bicicletas,Bicicleta de montaña R29,5400,activa
P-1002,V-202,Celulares,Moto G84 128 GB,3899,activa
P-1003,V-201,Bicicletas,"Bicicleta rodada 26, con canastilla",2100,pausada
P-1004,V-203,Guitarras,Guitarra acústica Yamaha,3200,activa
P-1005,V-204,Celulares,iPhone 13 usado,7999,vendida
P-1006,V-202,Joyería,Anillo de plata 925,650,activa
"""

# (hora, publicacion_id, modelo, top1, prob, latencia_ms, status): una línea por foto que clasificó el modelo
LOGS = {
    "2026-11-02": [
        ("09:14:03", "P-1001", "v3", "Bicicletas", 0.94, 182, 200),
        ("09:20:41", "P-1002", "v3", "Celulares", 0.88, 240, 200),
        ("09:41:10", "P-1003", "v3", None, None, 1250, 504),
        ("10:02:55", "P-1004", "v3", "Guitarras", 0.47, 310, 200),
        ("10:30:12", "P-1005", "v3", "Celulares", 0.91, 205, 200),
        ("11:05:37", "P-1006", "v3", None, None, 190, 429),
    ],
    "2026-11-03": [
        ("08:55:20", "P-1001", "v4", "Bicicletas", 0.97, 150, 200),
        ("09:12:08", "P-1002", "v4", "Celulares", 0.93, 160, 200),
        ("09:30:44", "P-1003", "v4", "Bicicletas", 0.72, 175, 200),
        ("10:15:31", "P-1004", "v4", "Guitarras", 0.66, 980, 200),
        ("10:48:02", "P-1005", "v4", None, None, 1300, 504),
        ("11:20:16", "P-1006", "v4", "Joyería", 0.89, 140, 200),
    ],
}

# subidas/<día>/<publicación>/: meta.json + videos de producto (y alguna foto)
SUBIDAS = [
    ("2026-11-02", "P-1001", "V-201", "2026-11-02T15:10:00Z", "Moto G84", [("video_1.mp4", 2)], []),
    ("2026-11-02", "P-1002", "V-202", "2026-11-02T16:42:00Z", "Pixel 8", [("video_1.mp4", 4)], ["miniatura.jpg"]),
    ("2026-11-03", "P-1003", "V-201", "2026-11-03T09:05:00Z", "Moto G84", [("video_1.mp4", 2), ("video_2.mp4", 3)], ["foto portada.jpg"]),
]

ETIQUETAS = ["Bicicletas", "Celulares", "Guitarras", "Joyería"]

# Fechas fijas (UTC) para que `ls -l` y `ls -t` den lo mismo cada vez que se regenera la hoja
FECHAS = {"etiquetas.json": "2026-10-28T10:00:00", "publicaciones.csv": "2026-11-01T08:00:00"}


def ffmpeg(*argumentos: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *argumentos], check=True)


def crear_mundo(raiz: Path) -> None:
    raiz.mkdir(parents=True)
    (raiz / "publicaciones.csv").write_text(PUBLICACIONES_CSV, encoding="utf-8")
    (raiz / "etiquetas.json").write_text(json.dumps(ETIQUETAS, ensure_ascii=False) + "\n", encoding="utf-8")
    (raiz / "logs").mkdir()
    for dia, lineas in LOGS.items():
        filas = []
        for hora, publicacion_id, modelo, top1, prob, latencia_ms, status in lineas:
            fila = {"ts": f"{dia}T{hora}Z", "publicacion_id": publicacion_id, "modelo": modelo, "top1": top1,
                    "prob": prob, "latencia_ms": latencia_ms, "status": status}
            filas.append(json.dumps(fila, ensure_ascii=False))
        (raiz / "logs" / f"predicciones-{dia}.jsonl").write_text("\n".join(filas) + "\n", encoding="utf-8")
    for dia, publicacion_id, vendedor_id, subida_utc, telefono, videos, fotos in SUBIDAS:
        carpeta = raiz / "subidas" / dia / publicacion_id
        carpeta.mkdir(parents=True)
        meta = {"publicacion_id": publicacion_id, "vendedor_id": vendedor_id, "subida_utc": subida_utc,
                "telefono": telefono, "videos": [{"archivo": archivo, "segundos": segundos} for archivo, segundos in videos]}
        (carpeta / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for archivo, segundos in videos:
            ffmpeg("-f", "lavfi", "-i", f"testsrc=size=320x240:rate=15:duration={segundos}", "-c:v", "libx264",
                   "-pix_fmt", "yuv420p", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-map_metadata", "-1",
                   str(carpeta / archivo))
        for foto in fotos:
            ffmpeg("-f", "lavfi", "-i", "testsrc=size=160x120", "-frames:v", "1", "-fflags", "+bitexact",
                   str(carpeta / foto))
    # lo que deja Finder en una carpeta que abriste: un archivo oculto (empieza con punto)
    (raiz / "subidas" / "2026-11-02" / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1" + bytes(6140))
    fechar(raiz)


def fechar(raiz: Path) -> None:
    """Le pone a cada archivo la fecha de su día en Alba, y a cada carpeta la de lo más nuevo que tiene adentro."""
    def segundos(texto: str) -> float:
        return datetime.fromisoformat(texto.rstrip("Z")).replace(tzinfo=timezone.utc).timestamp()

    for nombre, fecha in FECHAS.items():
        os.utime(raiz / nombre, (segundos(fecha), segundos(fecha)))
    for dia in LOGS:
        os.utime(raiz / "logs" / f"predicciones-{dia}.jsonl", (segundos(f"{dia}T23:59:00"),) * 2)
    for dia, publicacion_id, _vendedor, subida_utc, _telefono, videos, fotos in SUBIDAS:
        carpeta = raiz / "subidas" / dia / publicacion_id
        nombres = [archivo for archivo, _ in videos] + fotos + ["meta.json"]
        for minuto, nombre in enumerate(nombres):  # un minuto entre uno y otro: el meta.json es el último en llegar
            os.utime(carpeta / nombre, (segundos(subida_utc) + 60 * minuto,) * 2)
    os.utime(raiz / "subidas" / "2026-11-02" / ".DS_Store", (segundos("2026-11-02T17:00:00"),) * 2)
    carpetas = sorted((r for r in raiz.rglob("*") if r.is_dir()), key=lambda r: len(r.parts), reverse=True)
    for carpeta in carpetas:
        nueva = max(hijo.stat().st_mtime for hijo in carpeta.iterdir())
        os.utime(carpeta, (nueva, nueva))


# ---------------------------------------------------------------------------------------------------------------
# Tarjetas. cmd = lo que se teclea (bash/zsh); py = código de Python (corre con Path ya importado); fn = lo que
# enseña la tarjeta (chip y resaltado); params = (pieza, qué hace); ojo = la advertencia; bien = (solo Trampas) la
# forma correcta, que también corre; solo_mac = no corre en Ubuntu (lo dice la tarjeta).
# ---------------------------------------------------------------------------------------------------------------

SECCIONES = [
    {
        "id": "moverte",
        "titulo": "Moverte por las carpetas",
        "corto": "Moverte",
        "que": "La terminal siempre está parada en una carpeta. Aquí: saber cuál, cambiarte, ver qué hay, y crear, copiar, mover y borrar.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "¿Dónde estoy parada?",
                "fn": "pwd",
                "cmd": "cd /usr/bin\npwd",
                "params": [("pwd", "print working directory: la carpeta de trabajo, completa desde la raíz /")],
                "ojo": "Todo comando corre «desde» esa carpeta: ls sin nada lista esa, y una ruta como logs/ se busca ahí adentro.",
            },
            {
                "titulo": "Entrar a una carpeta y volver a subir",
                "fn": "cd",
                "cmd": "cd subidas/2026-11-03\nls\ncd ..\nls",
                "params": [("cd carpeta", "entra"), ("cd ..", "sube una carpeta"), ("cd ../..", "sube dos"),
                           ("cd -", "regresa a donde estabas antes"), ("cd", "solo, te lleva a tu carpeta personal")],
                "ojo": "cd no imprime nada cuando sale bien: comprueba con pwd o con ls. La tecla Tab completa el nombre.",
            },
            {
                "titulo": "Rutas: relativa, absoluta y ~",
                "fn": "..",
                "cmd": "cd logs\nls ../subidas\nls /",
                "params": [("../subidas", "relativa: se cuenta desde donde estás (.. es la carpeta de arriba)"),
                           ("/", "la raíz del disco: una ruta que empieza con / es absoluta y vale estés donde estés"),
                           (".", "esta misma carpeta"),
                           ("~", "tu carpeta personal: /Users/tu-usuario en la Mac, /home/tu-usuario en WSL2")],
                "ojo": "La raíz no trae lo mismo en la Mac que en Linux: una ruta absoluta escrita en un script deja de servir en otra máquina.",
            },
            {
                "titulo": "El detalle de cada archivo",
                "fn": "-ln",
                "cmd": "ls -ln subidas/2026-11-03/P-1003",
                "params": [("-l", "formato largo: permisos, enlaces, dueño, grupo, bytes, fecha y nombre"),
                           ("-n", "como -l, con dueño y grupo en número (aquí, para que la hoja no dependa de quién la corre)"),
                           ("-h", "con -l, los bytes en K y M"),
                           ("total", "bloques de disco que ocupa todo junto: de 512 bytes en la Mac, de 1 KB en Linux")],
                "ojo": "La primera letra dice qué es: - archivo, d carpeta. El número antes de la fecha son los bytes. La @ de la Mac avisa que el archivo trae atributos extra; no cambia nada.",
            },
            {
                "titulo": "También los ocultos",
                "fn": "-a",
                "cmd": "ls -a subidas/2026-11-02",
                "params": [("-a", "todo, también lo que empieza con punto"), ("-A", "igual, sin . ni .."),
                           (".", "esta carpeta"), ("..", "la de arriba")],
                "ojo": "Un nombre que empieza con punto está oculto: ls solo no lo enseña y el comodín * no lo agarra.",
            },
            {
                "titulo": "El más nuevo arriba",
                "fn": "-t",
                "cmd": "ls -t\nls -t subidas/2026-11-03/P-1003",
                "params": [("-t", "por fecha de cambio, el más nuevo primero"), ("-tr", "al revés: el más viejo primero"),
                           ("-lt", "con el detalle, para ver la fecha"), ("-S", "por tamaño (pestaña Mirar)")],
                "ojo": "La fecha de una carpeta es la última vez que se agregó o se quitó algo directo en ella, no adentro de sus subcarpetas.",
            },
            {
                "titulo": "Crear carpetas",
                "fn": "mkdir",
                "cmd": "mkdir -p nuevas/2026-11-04/P-1007\nls nuevas nuevas/2026-11-04",
                "params": [("-p", "crea también las carpetas de en medio, y no se queja si ya existen")],
                "ojo": "Sin -p, mkdir falla si falta la carpeta de arriba («No such file or directory») o si la carpeta ya existe («File exists»).",
            },
            {
                "titulo": "Copiar un archivo o una carpeta",
                "fn": "cp",
                "cmd": "cp etiquetas.json etiquetas-copia.json\ncp -R subidas/2026-11-02/P-1001 respaldo\nls respaldo",
                "params": [("cp a b", "copia el archivo a con el nombre b"), ("-R", "una carpeta con todo lo que tiene adentro"),
                           ("cp a b carpeta", "varios archivos, adentro de una carpeta que ya existe"),
                           ("-p", "conserva la fecha y los permisos"), ("-i", "pregunta antes de encimar")],
                "ojo": "Si respaldo ya existía, la copia cae adentro (respaldo/P-1001). Sin diagonal al final del origen: en la Mac, cp -R carpeta/ copia el contenido y no la carpeta.",
            },
            {
                "titulo": "Mover o renombrar",
                "fn": "mv",
                "cmd": "mv etiquetas.json clases.json\nmkdir archivo\nmv clases.json archivo\nls archivo",
                "params": [("mv a b", "renombra: a deja de existir"), ("mv a carpeta", "si el destino es una carpeta que ya existe, lo mete ahí"),
                           ("-n", "no encima si el destino ya existe"), ("-i", "pregunta antes de encimar")],
                "ojo": "mv encima sin avisar: si clases.json ya existía, se pierde el que había.",
            },
            {
                "titulo": "Borrar",
                "fn": "rm",
                "cmd": "rm logs/predicciones-2026-11-02.jsonl\nrm -r subidas/2026-11-02\nls logs subidas",
                "params": [("rm archivo", "borra un archivo"), ("-r", "una carpeta con todo lo que tiene adentro"),
                           ("-f", "no pregunta ni se queja si no existe"), ("-i", "pregunta antes de cada uno"),
                           ("rmdir carpeta", "borra la carpeta solo si está vacía")],
                "ojo": "No hay papelera: lo que borra rm no regresa. Antes de un rm con comodín, corre el mismo comodín con ls.",
            },
        ],
    },
    {
        "id": "mirar",
        "titulo": "Mirar un archivo sin abrirlo",
        "corto": "Mirar",
        "que": "Lo primero con un CSV o un log: las primeras líneas, las últimas, cuántas son y cuánto pesa.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "Las primeras líneas",
                "fn": "head",
                "cmd": "head -n 3 publicaciones.csv",
                "params": [("-n 3", "cuántas líneas (sin -n son 10)"), ("-c 100", "los primeros 100 bytes, no líneas")],
                "ojo": "La primera línea de un CSV es el encabezado: los datos empiezan en la segunda.",
            },
            {
                "titulo": "Las últimas líneas",
                "fn": "tail",
                "cmd": "tail -n 2 logs/predicciones-2026-11-03.jsonl",
                "params": [("-n 2", "las últimas 2"), ("-n +2", "desde la línea 2 hasta el final (quita el encabezado)"),
                           ("-f", "se queda esperando líneas nuevas; sales con Ctrl-C")],
                "ojo": "Un log nuevo se escribe al final: tail es lo más reciente.",
            },
            {
                "titulo": "Contar líneas",
                "fn": "wc",
                "cmd": "wc -l publicaciones.csv logs/*.jsonl",
                "params": [("-l", "líneas (en realidad, saltos de línea)"), ("-c", "bytes"), ("-w", "palabras"),
                           ("-m", "caracteres: con acentos, distinto de -c (la í pesa 2 bytes)")],
                "ojo": "En un CSV, filas de datos = líneas − 1 (el encabezado). La Mac rellena con espacios a la izquierda.",
            },
            {
                "titulo": "Un rango de líneas del medio",
                "fn": "sed",
                "cmd": "sed -n '3,4p' publicaciones.csv",
                "params": [("-n '3,4p'", "imprime solo de la línea 3 a la 4"), ("-n '$p'", "solo la última"),
                           ("'s/viejo/nuevo/'", "cambia la primera vez que aparece en cada línea (g al final: todas)"),
                           ("-i", "cambia el archivo en su lugar: en la Mac es sed -i '' …, en WSL2 sed -i …")],
                "ojo": "Corre sed sin -i primero y mira la salida: con -i el cambio ya no tiene vuelta.",
            },
            {
                "titulo": "Listar una carpeta, el más pesado arriba",
                "fn": "ls",
                "cmd": "ls -1S subidas/2026-11-03/P-1003",
                "params": [("-1", "uno por línea"), ("-S", "por tamaño, el más grande primero"), ("-t", "por fecha, el más nuevo primero"),
                           ("-r", "al revés"), ("-l", "detalle: permisos, dueño, tamaño y fecha"), ("-h", "con -l, tamaños en K y M"),
                           ("-a", "incluye los ocultos (.DS_Store)")],
                "ojo": "ls -l trae dueño y fecha: cambia en cada máquina. Para contar o comparar, mejor find y wc.",
            },
            {
                "titulo": "Cuánto ocupa una carpeta",
                "fn": "du",
                "cmd": "du -sh logs subidas",
                "params": [("-s", "un total por cada carpeta que nombras, no una línea por subcarpeta"), ("-h", "en K, M, G para leerlo rápido"),
                           ("-k", "en kilobytes, para comparar números")],
                "ojo": "du mide lo que ocupa en disco, no el tamaño del archivo: para bytes exactos, wc -c.",
            },
            {
                "titulo": "Leer un archivo largo, por pantallas",
                "fn": "less",
                "cmd": "less publicaciones.csv",
                "params": [("espacio", "la siguiente pantalla"), ("b", "la anterior"), ("/texto", "busca hacia abajo; n es la siguiente coincidencia"),
                           ("G", "al final del archivo; g al principio"), ("q", "salir"),
                           ("-S", "no dobla las líneas largas: útil con un CSV ancho"), ("-N", "con número de línea")],
                "ojo": "less no imprime y termina: abre el archivo en la pantalla y espera tus teclas. Aquí se ve completo porque la hoja no tiene pantalla. Sales con q.",
            },
            {
                "titulo": "Cuánto le queda al disco",
                "fn": "df",
                "cmd": "df -h . | head -n 1",
                "params": [("-h", "en G y M"), (".", "solo el disco donde está esta carpeta; sin nada, todos"),
                           ("-P", "formato fijo: las mismas columnas en Mac y en Linux"),
                           ("Avail", "lo que queda libre"), ("Mounted on", "la carpeta donde empieza ese disco (su punto de montaje)")],
                "ojo": "Aquí va solo el encabezado (| head -n 1): los números de abajo son los de tu disco. du dice qué carpeta pesa; df, cuánto queda.",
            },
        ],
    },
    {
        "id": "shell",
        "titulo": "Lo que hace la shell antes de correr",
        "corto": "Shell",
        "que": "La shell parte la línea en palabras y cambia los comodines por nombres de archivo antes de correr el comando.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Un nombre con espacio va entre comillas",
                "fn": "' '",
                "cmd": "wc -c 'subidas/2026-11-03/P-1003/foto portada.jpg'",
                "params": [("'...'", "todo tal cual, sin cambiar nada"), ('"..."', "junta en una palabra pero sí cambia $variables"),
                           ("foto\\ portada.jpg", "la diagonal invertida protege un solo espacio")],
                "ojo": "Sin comillas la shell parte en el espacio: wc buscaría «…/foto» y «portada.jpg».",
            },
            {
                "titulo": "Comodines: * y ?",
                "fn": "*",
                "cmd": "echo logs/*.jsonl\necho subidas/*/P-100?",
                "params": [("*", "cualquier texto, incluso vacío"), ("?", "exactamente un carácter"),
                           ("[23]", "un carácter de la lista"), ("{a,b}", "las dos palabras (no mira el disco)")],
                "ojo": "Los cambia la shell, no el comando: echo enseña en qué se convirtieron. * no trae ocultos (.DS_Store).",
            },
            {
                "titulo": "Un comodín que no encuentra nada",
                "fn": "*",
                "cmd": "ls logs/*.parquet",
                "ojo": "zsh se detiene (no matches found); bash pasa el texto tal cual y el comando dice que no existe.",
            },
            {
                "titulo": "** entra a todas las subcarpetas (en zsh)",
                "fn": "**",
                "cmd": "ls subidas/**/meta.json",
                "ojo": "En bash ** vale lo mismo que * hasta que corres shopt -s globstar. Para scripts que corren en los dos, usa find.",
            },
            {
                "titulo": "Un carácter de una lista: [ ]",
                "fn": "[13]",
                "cmd": "echo subidas/*/P-100[13]\necho logs/predicciones-2026-11-0[2-3].jsonl",
                "params": [("[13]", "un carácter: 1 o 3"), ("[2-3]", "un carácter del 2 al 3"), ("[0-9]", "un dígito cualquiera"),
                           ("[a-z]", "una letra minúscula"), ("[!0-9]", "un carácter que no sea dígito")],
                "ojo": "Cada [ ] vale por un solo carácter, igual que ?: para dos dígitos van dos, [0-9][0-9].",
            },
        ],
    },
    {
        "id": "find",
        "titulo": "find: buscar archivos",
        "corto": "find",
        "que": "Recorre carpetas y subcarpetas y dice qué archivos cumplen lo que pides: nombre, tipo, tamaño, profundidad.",
        "color": "#0C9C74",
        "tarjetas": [
            {
                "titulo": "Por nombre",
                "fn": "-name",
                "cmd": "find subidas -name '*.json' | sort",
                "params": [("subidas", "dónde empieza a buscar"), ("-name '*.json'", "el nombre, con comodín y entre comillas"),
                           ("-iname", "igual, sin distinguir mayúsculas")],
                "ojo": "find no ordena: el orden cambia entre Mac y Linux. Aquí va | sort para comparar.",
            },
            {
                "titulo": "Solo carpetas o solo archivos",
                "fn": "-type",
                "cmd": "find subidas -type d | sort",
                "params": [("-type d", "carpetas (directories)"), ("-type f", "archivos normales (files)")],
            },
            {
                "titulo": "Qué tan hondo",
                "fn": "-maxdepth",
                "cmd": "find . -maxdepth 1 | sort",
                "params": [("-maxdepth 1", "solo lo que está directo en la carpeta"), (".", "la carpeta donde estás")],
                "ojo": "Va antes de las pruebas (-name, -type). El propio «.» también sale.",
            },
            {
                "titulo": "Correr un comando con lo que encontró",
                "fn": "-exec",
                "cmd": "find logs -name '*.jsonl' -exec wc -l {} +",
                "params": [("{}", "donde van los nombres que encontró"), ("+", "todos los nombres en una sola corrida"),
                           ("\\;", "una corrida por archivo (más lenta)"),
                           ("-mtime -1", "otra prueba útil: cambiados en las últimas 24 horas")],
            },
            {
                "titulo": "Por tamaño",
                "fn": "-size",
                "cmd": "find subidas -type f -size -10k | sort",
                "params": [("-10k", "menos de 10 KB (k = 1024 bytes)"), ("+10k", "más de 10 KB"), ("+1M", "más de 1 MB; G para gigas"),
                           ("-size +1000c", "c cuenta bytes exactos")],
                "ojo": "Con k, M o G el tamaño se redondea hacia arriba antes de comparar, y la Mac y Linux no lo hacen igual: ver la trampa 9.",
            },
            {
                "titulo": "Por nombre, sin distinguir mayúsculas",
                "fn": "-iname",
                "cmd": "find subidas -iname 'VIDEO*' | sort",
                "params": [("-iname", "como -name, pero VIDEO, Video y video son lo mismo"), ("'VIDEO*'", "el patrón, siempre entre comillas")],
                "ojo": "Los teléfonos y las cámaras mezclan .mp4 con .MP4 y .jpg con .JPG: con -name se te quedan fuera sin ningún aviso.",
            },
            {
                "titulo": "Los que NO cumplen",
                "fn": "!",
                "cmd": "find subidas -type f ! -name '*.mp4' | sort",
                "params": [("! prueba", "niega la prueba que sigue; va separado por espacios"),
                           ("-name '*.jpg' -o -name '*.png'", "-o es «o»: una cosa o la otra"),
                           ("prueba prueba", "dos pruebas seguidas son «y»: tienen que cumplirse las dos")],
                "ojo": "También salen los ocultos (.DS_Store): find no los esconde como ls.",
            },
            {
                "titulo": "Vacíos, y borrar lo que encontró",
                "fn": "-empty -delete",
                "cmd": "touch logs/vacio.jsonl\nfind logs -type f -empty\nfind logs -type f -empty -delete\nls logs",
                "params": [("touch archivo", "crea un archivo vacío (o le pone la fecha de hoy si ya existe)"),
                           ("-empty", "archivos de 0 bytes o carpetas sin nada adentro"), ("-delete", "borra cada cosa que encontró")],
                "ojo": "-delete va al final: find lee de izquierda a derecha, y puesto antes de las pruebas borra todo. Corre primero el mismo find sin -delete.",
            },
        ],
    },
    {
        "id": "grep",
        "titulo": "grep: buscar texto en líneas",
        "corto": "grep",
        "que": "Lee línea por línea e imprime las que traen un texto. No entiende CSV ni JSON: solo busca letras en cada línea.",
        "color": "#B07A10",
        "tarjetas": [
            {
                "titulo": "Las líneas que traen un texto",
                "fn": "grep",
                "cmd": "grep 'Celulares' publicaciones.csv",
                "params": [("'Celulares'", "el patrón, entre comillas"), ("-E", "patrones extendidos: (a|b), [0-9]{4}")],
            },
            {
                "titulo": "Contar en vez de imprimir",
                "fn": "-c",
                "cmd": "grep -c 'activa' publicaciones.csv",
                "ojo": "Cuenta líneas, no apariciones: ver la trampa 4.",
            },
            {
                "titulo": "Sin mayúsculas, con número de línea",
                "fn": "-i",
                "cmd": "grep -n -i 'bicicleta' publicaciones.csv",
                "params": [("-i", "no distingue mayúsculas"), ("-n", "el número de línea"), ("-v", "al revés: las que NO lo traen"),
                           ("-w", "solo la palabra completa"), ("-o", "solo el pedazo que coincidió"),
                           ("-F", "el patrón es texto fijo: el punto de «v1.2» deja de ser «cualquier carácter»"),
                           ("-m 2", "se detiene en la segunda línea que coincide")],
            },
            {
                "titulo": "Las líneas de alrededor",
                "fn": "-A -B -C",
                "cmd": "grep -A 1 'Celulares' publicaciones.csv\ngrep -B 2 '\"segundos\": 3' subidas/2026-11-03/P-1003/meta.json",
                "params": [("-A 1", "también 1 línea después (after)"), ("-B 2", "también 2 líneas antes (before)"),
                           ("-C 1", "1 antes y 1 después (context)"), ("--", "separa dos grupos que no se tocan")],
                "ojo": "Sirve cuando el dato está en otra línea que la que buscas: en un JSON con sangría, un .lock o un YAML, el nombre suele ir arriba.",
            },
            {
                "titulo": "En todas las subcarpetas",
                "fn": "-r",
                "cmd": "grep -rl 'Moto G84' subidas | sort",
                "params": [("-r", "busca en toda la carpeta, hacia abajo"), ("-l", "solo el nombre de cada archivo que lo trae"),
                           ("-h", "sin el nombre del archivo al inicio de cada línea"),
                           ("--include='*.json'", "con -r, solo en esos archivos")],
            },
        ],
    },
    {
        "id": "tuberias",
        "titulo": "Tuberías: la salida de uno es la entrada del otro",
        "corto": "Tuberías",
        "que": "| conecta comandos chicos: cortar una columna, ordenar, contar repetidos. Se arma de a uno, mirando cada paso.",
        "color": "#E0602F",
        "tarjetas": [
            {
                "titulo": "Cortar columnas",
                "fn": "cut",
                "cmd": "cut -d, -f1,3 publicaciones.csv",
                "params": [("-d,", "el separador (aquí, coma)"), ("-f1,3", "las columnas 1 y 3; -f2-4 es de la 2 a la 4"),
                           ("-c1-6", "por posición: los primeros 6 caracteres (GNU cuenta bytes: ojo con los acentos)")],
                "ojo": "cut no sabe de comillas: si un texto trae comas, las columnas se recorren (trampa 6).",
            },
            {
                "titulo": "Cambiar o borrar caracteres",
                "fn": "tr",
                "cmd": "cut -d, -f3 publicaciones.csv | tr 'a-z' 'A-Z'",
                "params": [("tr 'a-z' 'A-Z'", "cada letra de la primera lista por la de la segunda"), ("-d '\\r'", "borra el retorno de carro que deja Windows al final de cada línea"),
                           ("-s ' '", "junta espacios repetidos en uno")],
                "ojo": "tr cambia carácter por carácter solo lo que listas: la í no está en a-z y se quedó igual.",
            },
            {
                "titulo": "Conectar con |, sin el encabezado",
                "fn": "|",
                "cmd": "tail -n +2 publicaciones.csv | cut -d, -f3",
                "params": [("|", "lo que imprime el de la izquierda entra al de la derecha"), ("tail -n +2", "desde la línea 2: quita el encabezado")],
            },
            {
                "titulo": "Ordenar",
                "fn": "sort",
                "cmd": "tail -n +2 publicaciones.csv | cut -d, -f3 | sort",
                "params": [("-n", "como números, no como texto"), ("-r", "al revés"), ("-u", "sin repetidos"),
                           ("-t, -k3", "por la columna 3, separada por comas"),
                           ("-h", "tamaños como los de du -h: 900K antes que 2M")],
                "ojo": "El orden del texto depende del idioma de la máquina: la Mac y Ubuntu ordenan distinto las mayúsculas.",
            },
            {
                "titulo": "Contar repetidos, el más común arriba",
                "fn": "uniq",
                "cmd": "tail -n +2 publicaciones.csv | cut -d, -f3 | sort | uniq -c | sort -rn",
                "params": [("uniq -c", "junta repetidos pegados y dice cuántos"), ("sort -rn", "de mayor a menor, como números"),
                           ("uniq -d", "solo los que se repiten"), ("uniq -u", "solo los que aparecen una vez")],
                "ojo": "Siempre sort antes de uniq (trampa 1).",
            },
        ],
    },
    {
        "id": "salida",
        "titulo": "Códigos de salida y a dónde va lo que imprime",
        "corto": "Salida",
        "que": "Cada comando termina con un número ($?) e imprime por dos canales: la salida normal y los errores.",
        "color": "#2C8A3E",
        "tarjetas": [
            {
                "titulo": "¿Salió bien? El código de salida",
                "fn": "$?",
                "cmd": "grep -q 'Drones' publicaciones.csv\necho \"código: $?\"",
                "params": [("0", "todo bien"), ("1 (en grep)", "no encontró nada; no es un error de verdad"),
                           ("2 (en grep)", "error de verdad: el archivo no existe"), ("-q", "grep sin imprimir: solo el código")],
            },
            {
                "titulo": "Guardar en un archivo",
                "fn": ">",
                "cmd": "cut -d, -f1 publicaciones.csv > ids.txt\ncut -d, -f1 publicaciones.csv >> ids.txt\nwc -l ids.txt",
                "params": [(">", "crea el archivo o lo borra y escribe de nuevo"), (">>", "agrega al final")],
                "ojo": "> sobre un archivo que querías conservar lo vacía sin preguntar.",
            },
            {
                "titulo": "Los errores van por otro canal",
                "fn": "2>",
                "cmd": "ls logs noexiste 2> errores.txt\necho ---\ncat errores.txt",
                "params": [("2>", "los errores a un archivo"), ("2>/dev/null", "los errores a la basura"),
                           ("> todo.txt 2>&1", "salida y errores al mismo archivo"),
                           ("| tee archivo", "guarda en el archivo y también lo enseña en pantalla")],
            },
            {
                "titulo": "Seguir solo si salió bien",
                "fn": "&&",
                "cmd": "grep -q 'Guitarras' publicaciones.csv && echo 'sí hay' || echo 'no hay'",
                "params": [("a && b", "b corre solo si a terminó en 0"), ("a || b", "b corre solo si a falló"),
                           ("a ; b", "b corre siempre")],
            },
        ],
    },
    {
        "id": "xargs",
        "titulo": "xargs: de líneas a argumentos",
        "corto": "xargs",
        "que": "Algunos comandos no leen nombres por la tubería: xargs toma lo que llega y lo pone al final del comando.",
        "color": "#5A6699",
        "tarjetas": [
            {
                "titulo": "Lista de archivos → un comando",
                "fn": "xargs",
                "cmd": "find logs -name '*.jsonl' | xargs wc -l",
                "params": [("xargs wc -l", "corre wc -l con todos los nombres al final"), ("-r", "si no llega nada, no corre (en GNU)")],
                "ojo": "Parte en espacios: un nombre con espacio se vuelve dos (trampa 7).",
            },
            {
                "titulo": "Uno por uno, donde tú digas",
                "fn": "-I",
                "cmd": "printf 'P-1002\\nP-1006\\n' | xargs -I {} find subidas -name {}",
                "params": [("-I {}", "una corrida por línea, con la línea donde está {}"), ("-n 1", "una corrida por palabra, al final"),
                           ("-P 4", "hasta 4 corridas a la vez (útil para procesar muchos videos)")],
                "ojo": "P-1006 no tiene subidas: find no imprime nada y no es error.",
            },
            {
                "titulo": "Nombres con espacio, sin romperse",
                "fn": "-print0",
                "cmd": "find subidas -name '* *' -print0 | xargs -0 wc -c",
                "params": [("-print0", "find separa los nombres con el byte cero, no con salto de línea"),
                           ("-0", "xargs parte solo en el byte cero")],
                "ojo": "Van juntos: -print0 sin -0 (o al revés) da un solo nombre gigante.",
            },
        ],
    },
    {
        "id": "jq",
        "titulo": "jq: leer JSON desde la terminal",
        "corto": "jq",
        "que": "Un filtro sobre JSON: saca campos, entra a listas y se queda con los registros que cumplen algo. Con JSONL va línea por línea.",
        "color": "#7A45CF",
        "tarjetas": [
            {
                "titulo": "Ver bonito",
                "fn": "jq",
                "cmd": "jq . subidas/2026-11-02/P-1001/meta.json",
                "params": [(".", "todo, tal cual, con sangría y colores en tu terminal"), ("-c", "cada resultado en una sola línea")],
            },
            {
                "titulo": "Un campo, sin comillas",
                "fn": "-r",
                "cmd": "jq -r '.telefono' subidas/*/*/meta.json",
                "params": [(".telefono", "el campo telefono"), ("-r", "texto pelón, sin comillas de JSON: listo para sort y uniq")],
            },
            {
                "titulo": "Entrar a una lista",
                "fn": "[]",
                "cmd": "jq -r '.videos[].archivo' subidas/2026-11-03/P-1003/meta.json",
                "params": [(".videos[]", "cada elemento de la lista, uno por uno"), (".videos[0]", "solo el primero"),
                           (".videos | length", "cuántos hay")],
            },
            {
                "titulo": "Quedarse con los que cumplen",
                "fn": "select",
                "cmd": "jq -c 'select(.latencia_ms > 900) | {publicacion_id, latencia_ms}' logs/*.jsonl",
                "params": [("select(prueba)", "deja pasar solo lo que cumple"), ("{a, b}", "un objeto nuevo con esos dos campos"),
                           ("and, or", "juntan pruebas")],
            },
            {
                "titulo": "Todo el archivo como una lista",
                "fn": "-s",
                "cmd": "jq -s 'length' logs/predicciones-2026-11-02.jsonl\njq -s 'map(.latencia_ms) | add / length' logs/predicciones-2026-11-02.jsonl",
                "params": [("-s", "junta todas las líneas en una sola lista (slurp)"), ("map(f)", "aplica f a cada elemento"),
                           ("add", "suma la lista"), ("keys", "los nombres de los campos de un objeto")],
                "ojo": "Con -s todo el archivo entra a memoria: para un log de millones de líneas, mejor sin -s.",
            },
            {
                "titulo": "Un valor de repuesto si viene null",
                "fn": "//",
                "cmd": "jq -r '.top1 // \"sin predicción\"' logs/predicciones-2026-11-03.jsonl",
                "params": [("a // b", "b si a es null (o false o no existe)")],
                "ojo": "Un campo mal escrito también da null, sin error: .top_1 imprime null en cada línea.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Comandos que corren sin error y dan una respuesta falsa. En cada una: ✖ así se ve el error, ✔ así sí se arregla.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "uniq sin sort cuenta mal",
                "fn": "uniq",
                "cmd": "jq -r '.telefono' subidas/*/*/meta.json | uniq -c",
                "bien": "jq -r '.telefono' subidas/*/*/meta.json | sort | uniq -c",
                "ojo": "uniq solo junta repetidos pegados: el mismo teléfono separado por otro cuenta dos veces.",
            },
            {
                "titulo": "sort sin -n ordena números como texto",
                "fn": "sort",
                "cmd": "grep -o '\"latencia_ms\": [0-9]*' logs/predicciones-2026-11-02.jsonl | cut -d' ' -f2 | sort | tail -n 1",
                "bien": "grep -o '\"latencia_ms\": [0-9]*' logs/predicciones-2026-11-02.jsonl | cut -d' ' -f2 | sort -n | tail -n 1",
                "ojo": "Como texto, «310» va después de «1250» (3 > 1): la latencia «más alta» salió mal.",
            },
            {
                "titulo": "find -name sin comillas",
                "fn": "-name",
                "cmd": "find . -name *.json | sort",
                "bien": "find . -name '*.json' | sort",
                "ojo": "Aquí hay un etiquetas.json: la shell cambió *.json por ese nombre antes de que find lo viera.",
            },
            {
                "titulo": "grep -c cuenta líneas, no apariciones",
                "fn": "-c",
                "cmd": "grep -c 'Bicicleta' publicaciones.csv",
                "bien": "grep -o 'Bicicleta' publicaciones.csv | wc -l",
                "ojo": "Cada línea trae la palabra dos veces (categoría y título): -c dice 2, son 4.",
            },
            {
                "titulo": "Una tubería esconde el error",
                "fn": "pipefail",
                "cmd": "cat logs/predicciones-2026-11-04.jsonl | wc -l\necho \"código: $?\"",
                "bien": "set -o pipefail\ncat logs/predicciones-2026-11-04.jsonl | wc -l\necho \"código: $?\"",
                "ojo": "El código de una tubería es el del último comando: wc salió bien con 0 líneas. En un script, set -o pipefail.",
            },
            {
                "titulo": "cut en un CSV con comas dentro de comillas",
                "fn": "cut",
                "cmd": "cut -d, -f5 publicaciones.csv",
                "bien": "python3 -c 'import csv; print([fila[\"precio_mxn\"] for fila in csv.DictReader(open(\"publicaciones.csv\"))])'",
                "ojo": "El título de P-1003 trae una coma: su «precio» salió del título. Un CSV de verdad se lee con un lector de CSV.",
            },
            {
                "titulo": "xargs parte el nombre con espacio",
                "fn": "xargs",
                "cmd": "find subidas -name '*.jpg' | xargs wc -c",
                "bien": "find subidas -name '*.jpg' -print0 | xargs -0 wc -c",
                "ojo": "Los avisos se pierden entre las líneas y el total deja fuera la foto con espacio: quien mira solo la última línea no se entera.",
            },
            {
                "titulo": "du no es el tamaño del archivo",
                "fn": "du",
                "cmd": "du -k etiquetas.json",
                "bien": "wc -c etiquetas.json",
                "ojo": "du cuenta los bloques que aparta el disco (4 KB mínimo); el archivo pesa 53 bytes.",
            },
            {
                "titulo": "find -size -1k no dice lo mismo en la Mac y en Linux",
                "fn": "-size",
                "cmd": "find . -type f -size -1k | sort",
                "bien": "find . -type f -size -1024c | sort",
                "ojo": "Linux redondea cada tamaño hacia arriba a KB enteros: un archivo de 53 bytes cuenta como 1k, y «menos de 1k» solo son los vacíos. La Mac compara los bytes. Con c (bytes) dan lo mismo.",
            },
        ],
    },
]

# ---------------------------------------------------------------------------------------------------------------
# Correr cada tarjeta: en la Mac (zsh limpio) y en Ubuntu (bash, Docker)
# ---------------------------------------------------------------------------------------------------------------

CORRER_PY = r'''
import ast, sys
from pathlib import Path
codigo = open(sys.argv[1], encoding="utf-8").read()
arbol = ast.parse(codigo)
ultima = None
if arbol.body and isinstance(arbol.body[-1], ast.Expr):
    ultima = ast.Expression(arbol.body.pop().value)
espacio = {"Path": Path}
try:
    exec(compile(arbol, "<tarjeta>", "exec"), espacio)
    if ultima is not None:
        valor = eval(compile(ultima, "<tarjeta>", "eval"), espacio)
        if valor is not None:
            print(repr(valor))
except Exception as error:
    print(f"{type(error).__name__}: {str(error).splitlines()[0]}")
    sys.exit(1)
'''

DRIVER_GNU = r'''
import json, os, shutil, subprocess
salidas = {}
for tarea in json.load(open("/mnt/w/tareas.json", encoding="utf-8")):
    shutil.rmtree("/tmp/a", ignore_errors=True)
    shutil.copytree("/mnt/w/mundo", "/tmp/a", symlinks=True)
    if tarea["tipo"] == "py":
        orden = ["python3", "/mnt/w/correr_py.py", "/mnt/w/" + tarea["archivo"]]
    else:
        orden = ["bash", "-c", tarea["codigo"]]
    r = subprocess.run(orden, cwd="/tmp/a", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env={"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8", "TZ": "UTC"})
    salidas[tarea["id"]] = {"out": r.stdout.decode("utf-8", "replace"), "code": r.returncode}
v = lambda orden: subprocess.run(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=True).stdout.decode().strip()
versiones = {
    "sistema": v(". /etc/os-release; echo $PRETTY_NAME"),
    "shell": v("bash --version | head -n 1"),
    "find": v("find --version | head -n 1"), "grep": v("grep --version | head -n 1"),
    "coreutils": v("sort --version | head -n 1"), "jq": v("jq --version"), "python": v("python3 --version"),
}
json.dump({"salidas": salidas, "versiones": versiones}, open("/mnt/w/salidas-gnu.json", "w", encoding="utf-8"), ensure_ascii=False)
'''


def tareas() -> list[dict]:
    """Cada código que hay que correr: id, tipo (sh o py), código, y si es solo de la Mac."""
    lista = []
    for seccion in SECCIONES:
        for numero, tarjeta in enumerate(seccion["tarjetas"], start=1):
            base = f"{seccion['id']}-{numero}"
            tipo = "py" if "py" in tarjeta else "sh"
            codigo = textwrap.dedent(tarjeta.get("py") or tarjeta["cmd"]).strip("\n")
            lista.append({"id": base, "tipo": tipo, "codigo": codigo, "solo_mac": tarjeta.get("solo_mac", False)})
            if "bien" in tarjeta:
                lista.append({"id": base + "-bien", "tipo": "sh", "codigo": textwrap.dedent(tarjeta["bien"]).strip("\n"),
                              "solo_mac": False})
    return lista


def correr_mac(lista: list[dict], mundo: Path, trabajo: Path) -> tuple[dict, dict]:
    entorno = {"PATH": PATH_MAC, "HOME": os.environ["HOME"], "LANG": "es_MX.UTF-8", "TERM": "dumb", "TZ": "UTC"}
    salidas = {}
    for tarea in lista:
        copia = trabajo / "mac"
        shutil.rmtree(copia, ignore_errors=True)
        shutil.copytree(mundo, copia, symlinks=True)
        if tarea["tipo"] == "py":
            orden = [sys.executable, str(trabajo / "correr_py.py"), str(trabajo / f"{tarea['id']}.py")]
        else:
            orden = ["/bin/zsh", "-f", "-c", tarea["codigo"]]
        r = subprocess.run(orden, cwd=copia, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=entorno)
        salidas[tarea["id"]] = {"out": r.stdout.decode("utf-8", "replace"), "code": r.returncode}

    def v(orden: str) -> str:
        r = subprocess.run(["/bin/zsh", "-f", "-c", orden], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=entorno)
        return r.stdout.decode().strip()

    versiones = {
        "sistema": "macOS " + v("sw_vers -productVersion"), "shell": v("zsh --version"),
        "grep": v("grep --version | head -n 1"), "jq": v("jq --version"),
        "python": f"Python {sys.version.split()[0]}",
    }
    return salidas, versiones


def correr_gnu(lista: list[dict], mundo: Path, trabajo: Path) -> tuple[dict, dict]:
    carpeta = trabajo / "gnu"
    carpeta.mkdir()
    shutil.copytree(mundo, carpeta / "mundo", symlinks=True)
    (carpeta / "correr_py.py").write_text(CORRER_PY, encoding="utf-8")
    (carpeta / "driver.py").write_text(DRIVER_GNU, encoding="utf-8")
    para_gnu = []
    for tarea in lista:
        if tarea["solo_mac"]:
            continue
        if tarea["tipo"] == "py":
            (carpeta / f"{tarea['id']}.py").write_text(tarea["codigo"], encoding="utf-8")
        para_gnu.append({**tarea, "archivo": f"{tarea['id']}.py"})
    (carpeta / "tareas.json").write_text(json.dumps(para_gnu, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["docker", "run", "--rm", "-v", f"{carpeta}:/mnt/w", IMAGEN_GNU, "python3", "/mnt/w/driver.py"], check=True)
    datos = json.loads((carpeta / "salidas-gnu.json").read_text(encoding="utf-8"))
    return datos["salidas"], datos["versiones"]


# ---------------------------------------------------------------------------------------------------------------
# Colorear el código: shell con un tokenizador chico, Python con tokenize
# ---------------------------------------------------------------------------------------------------------------

TOKENS_SH = re.compile(
    r"(?P<com>(?:(?<=\s)|^)#[^\n]*)|(?P<txt>'[^']*'|\"(?:\\.|[^\"\\])*\")|(?P<op>\|\||&&|2>&1|2>|>>|[|;>])"
    r"|(?P<pal>[^\s'\"|;>&]+)|(?P<esp>\s+|.)",
    re.M,
)


def colorear_sh(codigo: str, fn: str) -> str:
    resaltar = set(fn.split()) if fn else set()
    partes = []
    for m in TOKENS_SH.finditer(codigo):
        texto, tipo = m.group(), m.lastgroup
        clase = {"com": "com", "txt": "txt", "op": "op"}.get(tipo)
        if tipo == "pal" and texto in resaltar:
            clase = "fn"
        elif tipo == "txt" and texto in resaltar:
            clase = "fn"
        elif tipo == "op" and texto in resaltar:
            clase = "fn"
        elif tipo == "pal" and texto.startswith("-"):
            clase = "flag"
        partes.append(f'<span class="{clase}">{html.escape(texto)}</span>' if clase else html.escape(texto))
    return "".join(partes)


def colorear_py(codigo: str, fn: str) -> str:
    lineas = codigo.splitlines(keepends=True)
    inicio = [0]
    for linea in lineas:
        inicio.append(inicio[-1] + len(linea))
    partes, hasta = [], 0
    for token in tokenize.generate_tokens(io.StringIO(codigo).readline):
        desde = inicio[token.start[0] - 1] + token.start[1]
        fin = inicio[token.end[0] - 1] + token.end[1]
        if desde < hasta or desde == fin:
            continue
        partes.append(html.escape(codigo[hasta:desde]))
        texto = codigo[desde:fin]
        clase = None
        if token.type == tokenize.COMMENT:
            clase = "com"
        elif token.type == tokenize.STRING:
            clase = "txt"
        elif token.type == tokenize.NUMBER:
            clase = "num"
        elif token.type == tokenize.NAME and keyword.iskeyword(texto):
            clase = "kw"
        elif token.type == tokenize.NAME and texto == fn:
            clase = "fn"
        partes.append(f'<span class="{clase}">{html.escape(texto)}</span>' if clase else html.escape(texto))
        hasta = fin
    partes.append(html.escape(codigo[hasta:]))
    return "".join(partes).rstrip()


# ---------------------------------------------------------------------------------------------------------------
# Armar la página
# ---------------------------------------------------------------------------------------------------------------


def caja_salida(salida: dict, etiqueta: str) -> str:
    texto = salida["out"].rstrip("\n")
    cuerpo = html.escape(texto) if texto else '<span class="vacio">(no imprime nada)</span>'
    codigo = f'<span class="cod">código de salida {salida["code"]}</span>' if salida["code"] else ""
    return f'<div class="salida-caja"><div class="salida-k">{etiqueta}{codigo}</div><pre class="salida">{cuerpo}</pre></div>'


def mostrar_salidas(id_tarea: str, mac: dict, gnu: dict) -> str:
    m = mac[id_tarea]
    if id_tarea not in gnu:
        return caja_salida(m, "en la Mac · zsh")
    g = gnu[id_tarea]
    if m == g:
        return caja_salida(m, "igual en Mac y WSL2")
    return '<div class="dos">' + caja_salida(m, "Mac · zsh") + caja_salida(g, "WSL2 · bash") + "</div>"


def bloque_codigo(codigo: str, tipo: str, fn: str) -> str:
    if tipo == "py":
        return f'<pre class="codigo py">{colorear_py(codigo, fn)}</pre>'
    lineas = "\n".join('<span class="pr">$ </span>' + colorear_sh(linea, fn) for linea in codigo.split("\n"))
    return f'<pre class="codigo">{lineas}</pre>'


def tarjeta_html(seccion: dict, numero: int, tarjeta: dict, mac: dict, gnu: dict) -> str:
    base = f"{seccion['id']}-{numero}"
    tipo = "py" if "py" in tarjeta else "sh"
    codigo = textwrap.dedent(tarjeta.get("py") or tarjeta["cmd"]).strip("\n")
    es_trampa = "bien" in tarjeta
    piezas = [
        f'<article class="tarjeta" id="{base}">',
        f'<header class="tarjeta-cab"><a class="numero" href="#{base}">{numero}</a><h3>{html.escape(tarjeta["titulo"])}</h3>',
    ]
    if tarjeta["fn"]:
        piezas.append(f'<span class="fn-chip">{html.escape(tarjeta["fn"])}</span>')
    piezas.append("</header>")
    if es_trampa:
        piezas.append('<div class="marca mal">✖ así</div>')
    piezas.append(bloque_codigo(codigo, tipo, tarjeta["fn"]))
    piezas.append(mostrar_salidas(base, mac, gnu))
    if es_trampa:
        codigo_bien = textwrap.dedent(tarjeta["bien"]).strip("\n")
        piezas.append('<div class="marca bien">✔ así sí</div>')
        piezas.append(bloque_codigo(codigo_bien, "sh", tarjeta["fn"]))
        piezas.append(mostrar_salidas(base + "-bien", mac, gnu))
    if tarjeta.get("params"):
        filas = "".join(f"<tr><td><span class=\"pz\">{html.escape(nombre)}</span></td><td>{html.escape(explicacion)}</td></tr>"
                        for nombre, explicacion in tarjeta["params"])
        piezas.append(f'<table class="params">{filas}</table>')
    if tarjeta.get("ojo"):
        piezas.append(f'<div class="ojo">{html.escape(tarjeta["ojo"])}</div>')
    piezas.append("</article>")
    return "".join(piezas)


def arbol(raiz: Path) -> str:
    """El árbol del mundo, como lo dibujaría tree (sin .venv ni cachés)."""
    lineas = ["mundo/"]

    def bajar(carpeta: Path, prefijo: str) -> None:
        hijos = sorted(carpeta.iterdir(), key=lambda p: p.name)
        for i, hijo in enumerate(hijos):
            ultimo = i == len(hijos) - 1
            tam = "" if hijo.is_dir() else f"  ({hijo.stat().st_size:,} B)".replace(",", " ")
            lineas.append(f"{prefijo}{'└── ' if ultimo else '├── '}{hijo.name}{'/' if hijo.is_dir() else ''}{tam}")
            if hijo.is_dir():
                bajar(hijo, prefijo + ("    " if ultimo else "│   "))

    bajar(raiz, "")
    return "\n".join(lineas)


def datos_html(mundo: Path) -> str:
    archivos = [
        ("publicaciones.csv", "publicaciones.csv"),
        ("logs/predicciones-2026-11-02.jsonl", "logs/predicciones-2026-11-02.jsonl"),
        ("logs/predicciones-2026-11-03.jsonl", "logs/predicciones-2026-11-03.jsonl"),
        ("subidas/2026-11-03/P-1003/meta.json", "subidas/2026-11-03/P-1003/meta.json"),
        ("etiquetas.json", "etiquetas.json"),
    ]
    piezas = [f'<div class="dato dato-arbol"><div class="dato-nombre">el árbol</div><pre class="salida">{html.escape(arbol(mundo))}</pre></div>']
    for ruta, nombre in archivos:
        texto = (mundo / ruta).read_text(encoding="utf-8").rstrip("\n")
        piezas.append(f'<div class="dato"><div class="dato-nombre">{html.escape(nombre)}</div><pre class="salida">{html.escape(texto)}</pre></div>')
    return "".join(piezas)


def pagina(mundo: Path, mac: dict, gnu: dict, versiones: dict) -> str:
    pestanas, paneles = [], []
    for posicion, seccion in enumerate(SECCIONES, start=1):
        fns = " · ".join(dict.fromkeys(t["fn"] for t in seccion["tarjetas"] if t["fn"]))
        pestanas.append(
            f'<a class="pestana" role="tab" href="#{seccion["id"]}" data-panel="{seccion["id"]}" style="--c:{seccion["color"]}">'
            f'<span class="pestana-num">{posicion}</span><span class="pestana-texto"><b>{html.escape(seccion["corto"])}</b>'
            f'<small>{html.escape(fns)}</small></span></a>'
        )
        tarjetas = "".join(tarjeta_html(seccion, n, t, mac, gnu) for n, t in enumerate(seccion["tarjetas"], start=1))
        atajos = "".join(f'<a href="#{seccion["id"]}-{n}"><span class="numero">{n}</span>{html.escape(t["titulo"])}</a>'
                         for n, t in enumerate(seccion["tarjetas"], start=1))
        paneles.append(
            f'<section class="panel" id="{seccion["id"]}" role="tabpanel" style="--c:{seccion["color"]}">'
            f'<div class="panel-cab"><div class="panel-tit"><span class="panel-num">{posicion}</span><h2>{html.escape(seccion["titulo"])}</h2></div>'
            f'<p class="panel-que">{html.escape(seccion["que"])}</p><nav class="atajos">{atajos}</nav></div>'
            f'<div class="rejilla">{tarjetas}</div></section>'
        )
    vm, vg = versiones["mac"], versiones["gnu"]
    pie = (f'Mac: {html.escape(vm["sistema"])} · {html.escape(vm["shell"])} · {html.escape(vm["grep"])} · {html.escape(vm["jq"])} · '
           f'{html.escape(vm["python"])}<br>WSL2: {html.escape(vg["sistema"])} · {html.escape(vg["shell"])} · '
           f'{html.escape(vg["find"])} · {html.escape(vg["grep"])} · {html.escape(vg["coreutils"])} · {html.escape(vg["jq"])} · '
           f'{html.escape(vg["python"])}')
    n_tarjetas = sum(len(s["tarjetas"]) for s in SECCIONES)
    return (PLANTILLA.replace("%%PESTANAS%%", "".join(pestanas)).replace("%%DATOS%%", datos_html(mundo))
            .replace("%%PANELES%%", "".join(paneles)).replace("%%PRIMERA%%", SECCIONES[0]["id"])
            .replace("%%PIE%%", pie).replace("%%FECHA%%", date.today().isoformat())
            .replace("%%N%%", str(n_tarjetas)).replace("%%S%%", str(len(SECCIONES))))


PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>La terminal para ML: find, grep, pipes, jq y xargs</title>
<meta name="description" content="Hoja rápida de la terminal para ML: moverte entre carpetas, head, wc, find, grep, tuberías, xargs y jq, con la salida real de cada comando en la Mac y en WSL2.">
<style>
:root { --tinta:#1c2233; --gris:#5f6780; --linea:#dde1ee; --fondo:#edeff7; --papel:#fff; --suave:#f4f6fc; --c:#3D5AFE;
  --codigo:#0e1530; --codigo-tinta:#e6eafb; --codigo-gris:#8f9bc9; --sans:-apple-system, "Segoe UI", system-ui, sans-serif;
  --mono:ui-monospace, "SF Mono", Menlo, Consolas, monospace; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --tinta:#e8ebf8; --gris:#a3add6; --linea:#2a3360; --fondo:#0a0f22; --papel:#121a38; --suave:#0e1530; } }
:root[data-theme="dark"] { --tinta:#e8ebf8; --gris:#a3add6; --linea:#2a3360; --fondo:#0a0f22; --papel:#121a38; --suave:#0e1530; }
* { box-sizing:border-box; }
html { scroll-padding-top:84px; }
body { margin:0; font:13.5px/1.45 var(--sans); color:var(--tinta); }
.wrap { max-width:1600px; margin:0 auto; padding:0 20px 30px; }
.hero { display:flex; flex-direction:column; gap:8px; }
.hero h1 { margin:0; font-size:clamp(26px, 4vw, 38px); letter-spacing:-.02em; line-height:1.05; }
.hero .lead { margin:0; max-width:900px; color:var(--gris); font-size:14px; }

/* ---------- cabecera fija: pestañas ---------- */
.arriba { position:sticky; top:0; z-index:5; background:var(--fondo); border-bottom:1px solid var(--linea); margin:12px -20px 0; padding:8px 20px 0; }
.pestanas { display:grid; grid-template-columns:repeat(10, minmax(0, 1fr)); gap:3px; }
.pestana { display:flex; align-items:center; gap:7px; text-decoration:none; color:var(--gris); min-width:0;
  border:1px solid transparent; border-bottom:none; border-radius:10px 10px 0 0; padding:7px 8px 8px; }
.pestana:hover { background:var(--suave); }
.pestana-num { width:20px; height:20px; border-radius:50%; display:grid; place-items:center; font:700 11px/1 var(--sans);
  background:var(--linea); color:var(--tinta); flex:none; }
.pestana-texto { display:flex; flex-direction:column; min-width:0; }
.pestana-texto b { font-size:13px; color:var(--tinta); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.pestana-texto small { font:10.5px var(--mono); color:var(--gris); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.pestana.activa { background:var(--papel); border-color:var(--linea); box-shadow:inset 0 3px 0 var(--c); margin-bottom:-1px; }
.pestana.activa .pestana-num { background:var(--c); color:#fff; }
.pestana.activa b { color:var(--c); }
@media (max-width: 1100px) {
  .pestanas { display:flex; overflow-x:auto; scrollbar-width:none; }
  .pestanas::-webkit-scrollbar { display:none; }
  .pestana { flex:none; }
  .pestana-texto small { display:none; }
}

/* ---------- datos de partida ---------- */
.datos { margin:14px 0 0; background:var(--papel); border:1px solid var(--linea); border-radius:14px; }
.datos summary { cursor:pointer; padding:10px 14px; font-size:13px; color:var(--gris); list-style:none; display:flex; gap:8px; align-items:baseline; flex-wrap:wrap; }
.datos summary::-webkit-details-marker { display:none; }
.datos summary::before { content:"▸"; font-size:11px; }
.datos[open] summary::before { content:"▾"; }
.datos summary b { color:var(--tinta); }
.datos-cuerpo { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(330px, 100%), 1fr)); gap:12px; padding:2px 14px 14px; }
.dato { min-width:0; }
.dato-arbol { grid-row:span 2; }
.dato-nombre { font:600 12px var(--mono); margin-bottom:4px; }

/* ---------- paneles ---------- */
main { padding:14px 0 10px; }
.panel { display:none; }
.panel.activo { display:block; }
.panel-cab { background:var(--papel); border:1px solid var(--linea); border-left:6px solid var(--c); border-radius:14px; padding:12px 16px 12px; margin-bottom:14px; }
.panel-tit { display:flex; align-items:center; gap:10px; }
.panel-num { width:28px; height:28px; border-radius:50%; background:var(--c); color:#fff; display:grid; place-items:center; font-weight:800; font-size:14px; flex:none; }
.panel-cab h2 { margin:0; font-size:20px; color:var(--c); }
.panel-que { margin:6px 0 8px 38px; color:var(--gris); max-width:950px; }
.atajos { display:flex; flex-wrap:wrap; gap:5px; margin-left:38px; }
.atajos a { display:inline-flex; align-items:center; gap:5px; text-decoration:none; color:var(--tinta); font-size:12px;
  background:var(--suave); border:1px solid var(--linea); border-radius:14px; padding:2px 9px 2px 3px; }
.atajos a:hover { border-color:var(--c); }
.numero { width:18px; height:18px; border-radius:50%; background:var(--c); color:#fff; display:inline-grid; place-items:center;
  font-size:10.5px; font-weight:700; flex:none; text-decoration:none; }

.rejilla { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(380px, 100%), 1fr)); gap:12px; align-items:start; }
.tarjeta { background:var(--papel); border:1px solid var(--linea); border-top:3px solid var(--c); border-radius:14px; padding:10px 12px 12px; min-width:0; }
.tarjeta:target { box-shadow:0 0 0 3px color-mix(in srgb, var(--c) 35%, transparent); }
.tarjeta-cab { display:flex; align-items:center; gap:8px; margin-bottom:8px; }
.tarjeta-cab h3 { margin:0; font-size:14px; flex:1; }
.fn-chip { font:600 11.5px var(--mono); background:color-mix(in srgb, var(--c) 14%, transparent); color:var(--c); border-radius:6px; padding:2px 7px; white-space:nowrap; }
pre { margin:0; white-space:pre-wrap; word-break:break-word; font:12px/1.5 var(--mono); }
.codigo { background:var(--codigo); color:var(--codigo-tinta); border-radius:9px; padding:8px 10px; }
.codigo .pr { color:var(--codigo-gris); user-select:none; }
.codigo .txt { color:#9be7cc; } .codigo .op { color:#ffc857; font-weight:700; } .codigo .flag { color:#a9b7ff; }
.codigo .com { color:var(--codigo-gris); font-style:italic; } .codigo .kw { color:#ff9ec4; } .codigo .num { color:#ffc857; }
.codigo .fn { color:#0e1530; background:#ffc857; border-radius:3px; padding:0 2px; font-weight:700; }
.salida-caja { margin-top:6px; }
.salida-k { display:flex; flex-wrap:wrap; align-items:center; gap:6px; font:700 10px/1.3 var(--mono); letter-spacing:.06em; text-transform:uppercase; color:var(--gris); margin-bottom:2px; }
.salida { background:var(--suave); border:1px dashed var(--linea); border-radius:8px; padding:5px 9px; overflow-x:auto; }
.vacio { color:var(--gris); font-style:italic; }
.cod { text-transform:none; letter-spacing:0; color:#c2441d; background:color-mix(in srgb, #c2441d 12%, transparent); border-radius:5px; padding:1px 6px; }
.dos { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
.dos .salida-caja { min-width:0; }
@media (max-width: 520px) { .dos { grid-template-columns:1fr; } }
.params { width:100%; border-collapse:collapse; margin-top:9px; font-size:12.5px; }
.params td { padding:4px 0; vertical-align:top; border-top:1px solid var(--linea); }
.params td:first-child { padding-right:10px; width:40%; }
.pz { font:600 11.5px var(--mono); color:var(--c); word-break:break-word; }
.ojo { margin-top:9px; font-size:12.5px; background:color-mix(in srgb, #e8ae36 16%, transparent); border-left:3px solid #e8ae36; padding:5px 9px; border-radius:6px; }
.ojo::before { content:"Ojo: "; font-weight:800; }
.marca { font-size:12px; font-weight:800; margin:2px 0 4px; }
.marca.mal { color:#c2441d; } .marca.bien { color:#2c8a3e; margin-top:12px; }
.creditos { color:var(--gris); font-size:11.5px; line-height:1.6; margin-top:6px; }

/* sin JavaScript (o impreso): todo visible, una sección tras otra */
.sin-js .panel, .imprimir .panel { display:block; margin-bottom:26px; }
@page { size:A3 landscape; margin:8mm; }
@media print {
  body { font-size:10px; background:#fff !important; }
  .wrap { max-width:none; padding:0; }
  .arriba { display:none; }
  .datos summary::before { content:""; }
  .datos-cuerpo { grid-template-columns:repeat(4, 1fr); }
  .panel { display:block !important; break-before:page; margin-bottom:10px; }
  .rejilla { grid-template-columns:repeat(4, 1fr); gap:7px; }
  .tarjeta { break-inside:avoid; }
  .atajos { display:none; }
  pre { font-size:9px; } .params, .ojo { font-size:9.5px; }
  .codigo { background:#f1f3fa; color:#0e1530; }
  .codigo .pr, .codigo .com { color:#5f6780; } .codigo .txt { color:#0c7a5b; } .codigo .op { color:#8f6210; } .codigo .flag { color:#3d5afe; } .codigo .kw { color:#a2307c; } .codigo .num { color:#8f6210; }
}
</style>
</head>
<body class="sin-js">
<div class="wrap">
<header class="hero">
  <p class="kicker">Entreno · semanas 0 y 1 · hoja rápida</p>
  <h1>La terminal para ML</h1>
  <p class="lead">%%N%% tarjetas en %%S%% pestañas. Cada salida es real: el comando corrió sobre el <b>mundo</b> de abajo en una Mac (zsh) y en Ubuntu como el de WSL2 (bash); si cambian, ves las dos. Lo resaltado en amarillo es lo que enseña la tarjeta, «Ojo» es lo que falla sin avisar y ← → cambian de pestaña. Las tarjetas no traen las respuestas de los ejercicios.</p>
</header>
<div id="antes-de-pestanas"></div><div class="arriba"><nav class="pestanas" role="tablist" aria-label="Secciones">%%PESTANAS%%</nav></div>
<details class="datos" open>
  <summary><b>El mundo de partida</b> Alba en miniatura: todas las tarjetas corren en una copia nueva de esta carpeta. Se cierra solo al cambiar de pestaña.</summary>
  <div class="datos-cuerpo">%%DATOS%%</div>
</details>
<main>%%PANELES%%</main>
<p class="creditos">Salidas del %%FECHA%%.<br>%%PIE%%<br>Regenerar: <span class="pz">uv run sheets/terminal/fuentes/generar.py</span></p>
</div>
<script>
(() => {
  document.body.classList.remove("sin-js");
  const pestanas = [...document.querySelectorAll(".pestana")];
  const paneles = [...document.querySelectorAll(".panel")];
  const ids = paneles.map(p => p.id);
  const datos = document.querySelector(".datos");
  let primeraVez = true;

  function mostrar(id, arriba) {
    if (!ids.includes(id)) id = "%%PRIMERA%%";
    pestanas.forEach(p => {
      const activa = p.dataset.panel === id;
      p.classList.toggle("activa", activa);
      p.setAttribute("aria-selected", activa);
      if (activa) p.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
    paneles.forEach(p => p.classList.toggle("activo", p.id === id));
    if (!primeraVez) datos.open = false;   // ya lo vio: que no estorbe
    primeraVez = false;
    if (arriba) window.scrollTo({ top: document.getElementById("antes-de-pestanas").getBoundingClientRect().top + window.scrollY });
  }
  const idDelHash = () => location.hash.slice(1).split("-")[0];
  function irATarjeta() {
    const tarjeta = document.getElementById(location.hash.slice(1));
    if (tarjeta && tarjeta.classList.contains("tarjeta")) tarjeta.scrollIntoView({ block: "start" });
  }
  pestanas.forEach(p => p.addEventListener("click", e => {
    e.preventDefault();
    history.replaceState(null, "", "#" + p.dataset.panel);
    mostrar(p.dataset.panel, true);
  }));
  window.addEventListener("hashchange", () => { mostrar(idDelHash(), false); irATarjeta(); });
  document.addEventListener("keydown", e => {
    if (e.target.closest("input, textarea, select") || e.altKey || e.metaKey || e.ctrlKey) return;
    const paso = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!paso) return;
    const actual = ids.indexOf(document.querySelector(".panel.activo")?.id);
    const siguiente = ids[(actual + paso + ids.length) % ids.length];
    history.replaceState(null, "", "#" + siguiente);
    mostrar(siguiente, true);
  });
  window.addEventListener("beforeprint", () => { document.body.classList.add("imprimir"); datos.open = true; });
  window.addEventListener("afterprint", () => document.body.classList.remove("imprimir"));
  mostrar(idDelHash(), false);
  irATarjeta();
})();
</script>
</body>
</html>
"""


def main() -> None:
    lista = tareas()
    with tempfile.TemporaryDirectory(prefix="hoja-terminal-") as temporal:
        trabajo = Path(temporal)
        mundo = trabajo / "mundo"
        print("· creando el mundo")
        crear_mundo(mundo)
        (trabajo / "correr_py.py").write_text(CORRER_PY, encoding="utf-8")
        for tarea in lista:
            if tarea["tipo"] == "py":
                (trabajo / f"{tarea['id']}.py").write_text(tarea["codigo"], encoding="utf-8")
        print(f"· corriendo {len(lista)} códigos en la Mac")
        mac, version_mac = correr_mac(lista, mundo, trabajo)
        print("· corriendo en Ubuntu (Docker)")
        gnu, version_gnu = correr_gnu(lista, mundo, trabajo)
        avisos = []
        for tarea in lista:
            for donde, salidas in (("Mac", mac), ("WSL2", gnu)):
                if tarea["id"] not in salidas:
                    continue
                out = salidas[tarea["id"]]["out"]
                if temporal in out or "/tmp/a" in out or "/private/var" in out:
                    avisos.append(f"{tarea['id']} ({donde}): la salida trae una ruta temporal")
                if not out.strip():
                    avisos.append(f"{tarea['id']} ({donde}): no imprimió nada")
        DESTINO.write_text(pagina(mundo, mac, gnu, {"mac": version_mac, "gnu": version_gnu}), encoding="utf-8")
        distintas = sum(1 for t in lista if t["id"] in gnu and mac[t["id"]] != gnu[t["id"]])
    if "--mostrar" in sys.argv:
        for tarea in lista:
            print(f"\n=== {tarea['id']}\n{tarea['codigo']}\n--- Mac (código {mac[tarea['id']]['code']})\n{mac[tarea['id']]['out']}", end="")
            if tarea["id"] in gnu and gnu[tarea["id"]] != mac[tarea["id"]]:
                print(f"--- WSL2 (código {gnu[tarea['id']]['code']})\n{gnu[tarea['id']]['out']}", end="")
    for aviso in avisos:
        print("  aviso:", aviso)
    n = sum(len(s["tarjetas"]) for s in SECCIONES)
    print(f"listo: {DESTINO} · {len(SECCIONES)} secciones · {n} tarjetas · {len(lista)} códigos · {distintas} distintos en Mac y WSL2")


if __name__ == "__main__":
    main()
