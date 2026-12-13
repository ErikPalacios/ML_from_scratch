"""Escribe las capturas de muestra del kit (kits/borde-ota/mundo/muestras/laboratorio/) y las copia a entrada/.

    python3 hacer_muestras.py --corrida ~/dojo-b7/corrida-jetson --reentreno-mac ~/dojo-b7/reentreno/reentreno.txt

- Las de la Mac (construir, mac-ranuras, mac-rollback, mac-py36, mac-reentreno) son REALES: se copian tal cual de entrada/
  (las dejaron mac/construir.sh, mac/probar-*.sh y laptop/reentrenar.py --dispositivo mps en la Mac donde se escribió el kit).
- Las de la Jetson y la de la laptop son MUESTRAS: salen de probar-jetson.sh (los MISMOS scripts de jetson/, en contenedores de
  la Mac con engines falsos), con la primera línea «… | MUESTRA del kit | … | host jetson-dojo» y con lo que en la Mac es
  falso cambiado por lo de la Jetson: los nombres de contenedores y volúmenes, los argumentos de la banda (los de la estación
  6), el bloque «### gpu» (el de la muestra de la estación 5), la hora de construir (S_CONSTRUIR_B5 = 446.53 s, medido en la
  estación 5 de este kit sobre su muestra) y el tamaño del engine (ENGINE_BYTES). Las esperas (construir-b, vigilancia) se
  reescriben al paso real de los scripts (5 s y 30 s). Los números de la sombra y del reentreno de la laptop son
  ILUSTRATIVOS: ninguna Jetson ni laptop los midió (lo dice mundo/muestras/LEEME.md).
"""
import argparse
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-ota"
LAB = KIT / "mundo" / "muestras" / "laboratorio"
B5_LAB = SOL.parent / "borde-contenedor" / "mundo" / "muestras" / "laboratorio"
B6_LAB = SOL.parent / "borde-offline" / "mundo" / "muestras" / "laboratorio"
JETSON = {"preparar": "preparar.sh", "servicio": "servicio.sh", "adoptar": "ota.sh", "instalar": "ota.sh", "construir-b": "construir.sh",
          "sombra-iniciar": "ota.sh", "evaluar": "ota.sh", "promover": "ota.sh", "vigilancia": "vigilar.sh", "historial": "ota.sh"}
MAC = ("construir", "mac-ranuras", "mac-rollback", "mac-py36", "mac-reentreno")
B6_ARGS = ("--init --network host --runtime nvidia -v dojo-motores:/motores -v /tmp:/tmp --ipc=host --cap-add SYS_PTRACE "
           "-v /etc/nv_tegra_release:/etc/nv_tegra_release:ro -e DOJO_TARJETA=NVIDIA Jetson Nano Developer Kit --memory 1152m")
TOKEN = "/home/dojo/dojo/offline/secretos/token"
LLAVE_B6 = "259eac7f49e3"       # la llave del engine de la estación 5 en las muestras de las estaciones 5 y 6
S_CONSTRUIR, ENGINE_BYTES, S_EXTRA = 446.53, 49208516, 34.67     # S_EXTRA: parar + arrancar la banda, ilustrativo (se mide en la Jetson)


# La corrida de la muestra, en segundos desde el primer comando (preparar): la Mac trabaja entre adoptar e instalar
# (juntar, etiquetar ≈ 40 min, el reentreno en la laptop, el paquete, llevar).
T0 = datetime(2026, 12, 14, 9, 40, 12, tzinfo=timezone(timedelta(hours=-6)))
EN = {"preparar": 0, "jalar": 64, "servicio": 131, "adoptar": 212, "reentreno": 4207, "instalar": 5431, "construir-b": 5520,
      "sombra-iniciar": 6071, "evaluar": 7652, "promover": 7690, "vigilancia": 7711, "historial": 8402}
# Cada evento del historial, en el orden en que pasa, con su segundo.
HIST = [("adoptar", 213), ("instalar", 5441), ("ventana_pedida", 5522), ("ventana_inicio", 5531), ("construir", 5978),
        ("ventana_fin", 5978), ("sana", 6019), ("sombra_iniciar", 6072), ("sana", 6118), ("evaluar", 7653), ("promover", 7691),
        ("arranque", 7694), ("sana", 7736), ("confirmar", 8345)]
S_COPIAR = 9.8          # ≈ 99 MB a la microSD A1 (10 MB/s garantizados): ilustrativo, lo mide instalar


def hora(seg: float, utc: bool = False) -> str:
    t = T0 + timedelta(seconds=seg)
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00") if utc else t.strftime("%Y-%m-%dT%H:%M:%S%z")


def horas_historial(t: str) -> str:
    """Las horas del historial al ritmo de la muestra (en la Mac falsa todo pasó en un minuto)."""
    salida, i = [], 0
    for l in t.splitlines():
        if l.startswith("{") and '"tipo": ' in l and i < len(HIST):
            d = json.loads(l)
            assert d["tipo"] == HIST[i][0], (d["tipo"], HIST[i])
            d["t"] = hora(HIST[i][1], utc=True)
            if "s_copiar" in d:
                d["s_copiar"] = S_COPIAR
            l = json.dumps(d, sort_keys=True, ensure_ascii=False)
            i += 1
        salida.append(l)
    return "\n".join(salida) + "\n"


def fechas_estado(t: str) -> str:
    """Las horas que estado.json guarda de la sombra y de la vigilancia («desde» y «t»), al ritmo de la muestra: en la Mac falsa
    salieron con la hora de esa corrida (otro día que los encabezados)."""
    cuando = {k: s for k, s in HIST if k in ("sombra_iniciar", "promover")}
    salida = []
    for l in t.splitlines():
        if l.startswith("{") and '"esquema": "borde/ota-estado v1"' in l:
            d = json.loads(l)
            for clave, evento in (("sombra", "sombra_iniciar"), ("vigilancia", "promover")):
                if isinstance(d.get(clave), dict) and "desde" in d[clave]:
                    seg = cuando[evento] + (d[clave]["t"] % 1)
                    d[clave]["desde"] = hora(seg, utc=True)
                    d[clave]["t"] = round((T0 + timedelta(seconds=seg)).timestamp(), 1)
            l = json.dumps(d, sort_keys=True, ensure_ascii=False)
        salida.append(l)
    return "\n".join(salida) + ("\n" if t.endswith("\n") else "")


def evaluar_ilustrativo(t: str) -> str:
    """En la Mac los dos engines falsos dan lo mismo (diferencia 0.0 ± 0.0): la muestra pone una sombra plausible."""
    m = json.loads(re.search(r"^metricas (\{.*\})$", t, re.M).group(1))
    m.update({"tasa_dudosos_campeon": 0.087, "tasa_dudosos_candidato": 0.073, "dif_dudosos_pt": -1.4, "ee_dif_pt": 0.93,
              "acuerdo_ok": 0.9863, "desacuerdos_donde_campeon_no": 41, "p99_campeon_ms": 31.2, "p99_candidato_ms": 33.0,
              "p99_razon": 1.058})
    t = re.sub(r"^metricas \{.*\}$", "metricas " + json.dumps(m, sort_keys=True), t, flags=re.M)
    return re.sub(r"^razon .*$", "razon {} pares sin caídas; dudosos -1.4 pt (± 0.9); acuerdo 0.986 en {} ok firmes; p99 1.06×".format(
        m["pares"], m["ok_firmes"]), t, flags=re.M)


def caso() -> dict:
    out = {}
    for l in (KIT / "caso.env").read_text().splitlines():
        l = l.split("#", 1)[0].strip()
        if "=" in l:
            k, v = l.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def real(t: str) -> str:
    """Las REALES de la Mac, tal cual salvo dos cosas (como en la estación 6): el nombre de esa Mac (`tu-mac`) y sus carpetas
    temporales (las de la estación 4 se escriben `~/dojo-a4`; las de mktemp, `$TMPDIR/tmp.XXXXXXXXXX`)."""
    t = re.sub(r"\| host 192(\.168\.\d+\.\d+)?\n", "| host tu-mac\n", t)
    t = re.sub(r'"host": "192\.168\.\d+\.\d+"', '"host": "tu-mac"', t)
    t = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad/p1/", "~/dojo-a4/", t)
    t = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad/b7/", "~/dojo-b7/", t)
    return re.sub(r"/var/folders/[^ \n]+?/T/tmp\.\w+", "$TMPDIR/tmp.XXXXXXXXXX", t)


def gpu_b5() -> str:
    t = (B5_LAB / "arranque-1.txt").read_text()
    return t[t.index("### gpu\n"):t.index("### contrato")]


def comun(t: str, nombre: str, script: str, fecha: str) -> str:
    lineas = t.splitlines()
    lineas[0] = f"# {nombre} | {script} v1 | MUESTRA del kit | {fecha} | host jetson-dojo"
    t = "\n".join(lineas) + "\n"
    t = re.sub(r"^(# ota \| ranuras.py v1 \| )\S+", lambda x: x.group(1) + hora(EN[nombre] + 1, utc=True), t, flags=re.M)
    t = re.sub(r"^s_copiar [0-9.]+", f"s_copiar {S_COPIAR}", t, flags=re.M)
    t = re.sub(r"^s_instalar [0-9.]+", f"s_instalar {S_COPIAR + 1.4:.1f}", t, flags=re.M)
    t = t.replace(" | FALSO\n", "\n")
    t = t.replace("dojo-prueba-j-banda", "banda").replace("dojo-prueba-j-enviador", "enviador").replace("dojo-prueba-j-", "dojo-")
    t = re.sub(r"--init --memory 1152m -v dojo-motores:/motores (-e DOJO_OTA_[A-Z_]+=[0-9.]+ ?)+", B6_ARGS + " ", t)
    t = t.replace("banda --fuente sintetica --ritmo 40", "banda").replace("--network bridge", "--network host")
    t = t.replace("DOJO_RECEPTOR=http://127.0.0.1:9", "DOJO_RECEPTOR=http://192.168.1.7:8765")
    t = re.sub(r"src=/var/folders/\S+?/offline/secretos/token", f"src={TOKEN}", t)
    t = re.sub(r"/var/folders/\S+?/offline", "/home/dojo/dojo/offline", t)
    t = t.replace("### gpu\nfalso si (DOJO_OTA_FALSO=1: sin GPU ni TensorRT; engines falsos)\n", gpu_b5())
    t = t.replace("fuente sintetica\n", "fuente camara\n")
    t = re.sub(r"desde /opt/dojo/offline/sintetica/\S+ \(40 productos por vuelta\)\nritmo x40.0\n", "cadena nvarguscamerasrc sensor-id=0 → nvvidconv → tubo (1280×720 @ 30)\n", t)
    t = re.sub(r"engine_bytes \d{2,4}\b", f"engine_bytes {ENGINE_BYTES}", t)
    t = re.sub(r"(\"engine_bytes\": )\d{2,4}\b", rf"\g<1>{ENGINE_BYTES}", t)
    return t


def tiempos_ventana(t: str) -> str:
    """La ventana al ritmo de la Jetson: construir 446.53 s (estación 5) y la espera de construir.sh cada 5 s."""
    s_parada = round(S_CONSTRUIR + S_EXTRA, 1)
    t = re.sub(r"s_construir [0-9.]+", f"s_construir {S_CONSTRUIR}", t)
    t = re.sub(r"\"s_construir\": [0-9.]+", f"\"s_construir\": {S_CONSTRUIR}", t)
    t = re.sub(r"s_parada [0-9.]+", f"s_parada {s_parada}", t)
    t = re.sub(r"\"s_parada\": [0-9.]+", f"\"s_parada\": {s_parada}", t)
    t = re.sub(r"s_ventana [0-9.]+", f"s_ventana {round(S_CONSTRUIR + 0.6, 1)}", t)
    t = re.sub(r"\"s_ventana\": [0-9.]+", f"\"s_ventana\": {round(S_CONSTRUIR + 0.6, 1)}", t)
    # construir.sh escribe una fila solo cuando algo cambia (como en la corrida de la Mac: 3 filas).
    filas = ["t,fase,banda,salud", "0.3,construir,restarting,unhealthy", "5.4,construir,running,starting",
             f"{s_parada + 3.6:.1f},normal,running,starting"]
    return re.sub(r"### espera\nt,fase,banda,salud\n(?:[0-9.]+,[^\n]*\n)+", "### espera\n" + "\n".join(filas) + "\n", t)


def tiempos_vigilancia(t: str) -> str:
    """La vigilancia al paso de vigilar.sh (30 s): un producto cada 1.5 s (≈ 20 por paso), ≈ 8 % dudosos."""
    # vigilar.sh escribe una fila cada 30 s. La primera todavía lee el contador del proceso anterior (≈ 1,040 productos de la
    # sombra: así salió también en la Mac); luego la banda arranca con el modelo nuevo, llega a sana (intentos vuelve a 0) y
    # cuenta un producto cada 1.5 s. La decisión (confirmar) llega a los 421; la última fila ya dice normal.
    filas = ["t,fase,activa,intentos,productos,dudoso,fps,salud", "0.3,vigilancia,b,0,1043,77,18.8,healthy"]
    for i in range(1, 23):
        p = 11 + 20 * (i - 1)
        fase = "vigilancia" if i < 22 else "normal"
        filas.append(f"{30.1 * i + 0.3:.1f},{fase},b,0,{p},{round(p * 0.0736)},18.7,{'starting' if i == 1 else 'healthy'}")
    return re.sub(r"### espera\nt,fase,activa[^\n]*\n(?:[0-9.]+,[^\n]*\n)+", "### espera\n" + "\n".join(filas) + "\n", t)


def preparar(c: dict, fecha: str, imagen: str) -> str:
    return f"""# preparar | preparar.sh v1 | MUESTRA del kit | {fecha} | host jetson-dojo

### estacion6
ok /home/dojo/dojo/offline/decision-b5.json
ok /home/dojo/dojo/offline/caso.env
ok /home/dojo/dojo/offline/receptor.url
ok /home/dojo/dojo/offline/secretos/token
ok /home/dojo/dojo/offline/imagen.txt
imagen_b6 dojo/banda-offline:22e4df348ecc
### imagen
imagen {imagen}
id sha256:{'5c2e8a41d7f09b3e6a1c4d8f2b7e0a9c3d6f1e4b8a2c5d7f0e3b6a9c1d4e7f2a'}
arquitectura linux/arm64
bytes 851767303
ota ranuras.py v1 · criterio con evaluar_sombra
### volumenes
volumen dojo-motores /var/lib/docker/volumes/dojo-motores/_data
volumen dojo-datos /var/lib/docker/volumes/dojo-datos/_data
volumen dojo-modelos no existe (lo crea el primer uso)
### banda
contenedor /banda running salud=healthy imagen=dojo/banda-offline:22e4df348ecc memoria=1207959552 restart=unless-stopped
### memoria
MemTotal:        4050944 kB
MemAvailable:    2156544 kB
SwapTotal:       2025472 kB
SwapFree:        2025472 kB
necesita_construir_mb {int(c['WORKSPACE_MIB']) + int(c['RESERVA_CONSTRUIR_MIB'])}
cgroup tmpfs · docker cgroupfs cgroup v1
### disco
/dev/mmcblk0p1   59G   21G   36G  37% /
libre_mb 36864
### fin
"""


def jalar(fecha: str, imagen: str) -> str:
    t = (B6_LAB / "jalar.txt").read_text()
    tag = imagen.split(":")[1]
    t = t.replace("# jalar | jalar.sh v1 | MUESTRA del kit | 2026-12-14T09:28:40-0600", f"# jalar | jalar.sh v1 | MUESTRA del kit | {fecha}")
    t = t.replace("dojo/banda-offline:22e4df348ecc", f"dojo/banda-ota:{tag}").replace("22e4df348ecc: Pulling from dojo/banda-offline", f"{tag}: Pulling from dojo/banda-ota")
    t = t.replace("d2e1f0a9b8c7: Pull complete", "d2e1f0a9b8c7: Already exists\n4a7c1e9b2d05: Pull complete")
    t = t.replace("segundos 3.4", "segundos 2.1").replace("bytes 851733018", "bytes 851767303")
    return t


def reentreno_laptop(mac: str, fecha: str, lazo: dict) -> str:
    """La forma exacta de la captura de reentrenar.py (la REAL de la Mac), con lo de la laptop: CUDA, FP16, la corrida completa."""
    t = mac
    t = re.sub(r"^# reentreno \| reentrenar.py v1 \| [^\n]*", f"# reentreno | reentrenar.py v1 | MUESTRA del kit | {fecha} | host laptop-dojo", t)
    t = re.sub(r"dispositivo=mps precision=fp32 batch=\d+ epocas=\d+ lr=([0-9.e-]+) subconjunto=\d+",
               r"dispositivo=cuda precision=fp16 batch=96 epocas=2 lr=\1 subconjunto=no", t)
    t = re.sub(r"pesos=\S+ sha256=[0-9a-f]+", "pesos=/a4/corridas/laptop-fp16/pesos.pt sha256=7c3e91a0d4f2b85e6a1c9d3f0b7e24a8c5d1f6e9b3a07c2d8e4f1a6b9c0d3e5f", t)
    t = re.sub(r"fotos a4_train=\d+ campo_train=\d+ prueba=\d+ campo_test=\d+",
               f"fotos a4_train=1710 campo_train={lazo['campo_train']} prueba=1601 campo_test={lazo['campo_test']}", t)
    t = re.sub(r"versiones python=\S+ torch=\S+ torchvision=\S+", "versiones python=3.12.12 torch=2.15.0 torchvision=0.29.2", t)
    t = re.sub(r"### antes\nprueba=[0-9.]+ campo_test=[0-9.]+", "### antes\nprueba=0.9238 campo_test=0.5833", t)
    t = re.sub(r"### epocas\n[^\n]+\n(?:\d+,[^\n]*\n)+", "### epocas\nepoca,perdida,fotos_s,segundos,pasos,saltados\n1,0.4127,186.3,9.8,19,0\n2,0.3318,191.0,9.6,19,0\n", t)
    t = re.sub(r"### despues\nprueba=[0-9.]+ campo_test=[0-9.]+", "### despues\nprueba=0.9219 campo_test=0.7333", t)
    t = re.sub(r"minutos=[0-9.]+", "minutos=1.9", t)
    j = json.loads(re.search(r"### reentreno_json\n([^\n]*)\n", t).group(1))
    # La prueba de la estación 4 por clase: la de su muestra fp16 (1,479/1,601) y, después, −3 (0.9219).
    a4 = {"Juice": [208, 219], "Yoghurt": [160, 172], "Milk": [154, 164], "Soy-Milk": [54, 58], "Soyghurt": [44, 47],
          "Apple": [255, 276], "Melon": [149, 153], "Pear": [96, 108], "Satsumas": [51, 68], "Orange": [45, 56],
          "Pepper": [106, 110], "Tomato": [93, 100], "Potato": [64, 70]}
    a4_despues = dict(a4, Satsumas=[53, 68], Orange=[46, 56], Apple=[252, 276], **{"Soy-Milk": [52, 58], "Milk": [153, 164]})
    campo_antes = dict(j["antes"]["campo_test"]["por_clase"], Melon=[1, 5], Yoghurt=[1, 7])
    campo_despues = dict(j["despues"]["campo_test"]["por_clase"], Yoghurt=[3, 7], Pear=[1, 2])
    def bloque(pc_prueba, pc_campo):
        def ex(pc):
            return round(sum(v[0] for v in pc.values()) / float(sum(v[1] for v in pc.values())), 4)
        return {"campo_test": {"exactitud": ex(pc_campo), "fotos": 60, "por_clase": pc_campo},
                "prueba": {"exactitud": ex(pc_prueba), "fotos": 1601, "por_clase": pc_prueba}}
    j.update({"antes": bloque(a4, campo_antes), "despues": bloque(a4_despues, campo_despues), "batch": 96, "dispositivo": "cuda",
              "epocas": 2, "fotos": {"a4_train": 1710, "campo_test": lazo["campo_test"], "campo_train": lazo["campo_train"], "prueba": 1601},
              "host": "laptop-dojo", "minutos": 1.9, "precision": "fp16", "subconjunto": None})
    assert j["antes"]["prueba"]["exactitud"] == 0.9238 and j["despues"]["prueba"]["exactitud"] == 0.9219, j["despues"]["prueba"]
    assert j["antes"]["campo_test"]["exactitud"] == 0.5833 and j["despues"]["campo_test"]["exactitud"] == 0.7333
    t = re.sub(r"### reentreno_json\n[^\n]*\n", lambda _: "### reentreno_json\n" + json.dumps(j, sort_keys=True) + "\n", t)
    return t


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corrida", required=True, type=Path)
    ap.add_argument("--reentreno-mac", required=True, type=Path)
    a = ap.parse_args()
    c = caso()
    LAB.mkdir(parents=True, exist_ok=True)
    llave_falsa = re.search(r"^a lista \S+ engine=\w+ llave=(\w+)", (a.corrida / "instalar.txt").read_text(), re.M).group(1)
    imagen = (a.corrida / "servicio.txt").read_text().split("imagen ", 1)[1].split("\n", 1)[0]
    shutil.copy2(a.reentreno_mac, KIT / "entrada" / "mac-reentreno.txt")
    for n in MAC:
        p = KIT / "entrada" / f"{n}.txt"
        assert p.exists(), f"falta la captura REAL entrada/{n}.txt"
        (LAB / p.name).write_text(real(p.read_text()))
    for n, script in JETSON.items():
        fecha = hora(EN[n])
        if n == "preparar":
            t = preparar(c, fecha, imagen)
        else:
            t = comun((a.corrida / f"{n}.txt").read_text(), n, script, fecha)
            if n in ("construir-b", "historial", "promover", "sombra-iniciar", "evaluar", "vigilancia"):
                t = tiempos_ventana(t)
            if n == "vigilancia":
                t = tiempos_vigilancia(t)
            if n == "adoptar":       # en la Jetson, adoptar reusa el engine de la estación 5 (en la Mac se construyó aparte)
                eng = re.search(r"^a lista \S+ engine=(\w+)", (a.corrida / "instalar.txt").read_text(), re.M).group(1)
                t = re.sub(r"^a copiada (\S+) engine=- llave=(\w+)", rf"a lista \1 engine={eng} llave=\2", t, flags=re.M)
                llave = re.search(r"^a lista \S+ engine=\w+ llave=(\w+)", t, re.M).group(1)
                t = t.replace("engine falta: construir a", f"engine el de la estación 5 (misma llave): /motores/resnet50-fp16-{llave}.engine")
            if n == "evaluar":
                t = evaluar_ilustrativo(t)
            if n == "vigilancia":    # el último evento del historial (confirmar), con su hora de la muestra
                t = re.sub(r'"t": "[^"]+", "tipo": "confirmar"', '"t": "{}", "tipo": "confirmar"'.format(hora(HIST[-1][1], utc=True)), t)
            if n == "historial":
                t = "\n".join(l for l in t.splitlines() if not ('"tipo": "construir"' in l and '"ranura": "a"' in l)) + "\n"
                t = t.replace('"engine": "copiada"', '"engine": "lista"')
        t = t.replace(llave_falsa, LLAVE_B6)
        if n == "historial":
            t = horas_historial(t)
        if n in ("sombra-iniciar", "promover", "vigilancia"):
            t = fechas_estado(t)
        (LAB / f"{n}.txt").write_text(t)
    (LAB / "jalar.txt").write_text(jalar(hora(EN["jalar"]), imagen))
    lazo = json.loads((KIT / "lazo.json").read_text()) if (KIT / "lazo.json").exists() else {"campo_train": 115, "campo_test": 60}
    (LAB / "reentreno.txt").write_text(reentreno_laptop((KIT / "entrada" / "mac-reentreno.txt").read_text(), hora(EN["reentreno"]), lazo))
    for p in sorted(LAB.glob("*.txt")):
        shutil.copy2(p, KIT / "entrada" / p.name)
    print(f"✓ {len(list(LAB.glob('*.txt')))} capturas en {LAB.relative_to(SOL.parent)} (y en entrada/): "
          f"{len(MAC)} REALES de la Mac, {len(JETSON) + 2} MUESTRAS (Jetson y laptop)")


if __name__ == "__main__":
    main()
