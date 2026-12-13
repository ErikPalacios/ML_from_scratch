#!/usr/bin/env python3
"""Las pruebas del buffer y del enviador con el Python y el SQLite de la Jetson (3.6.9 y 3.22.0), dentro de un contenedor
dojo-camara-py36:jp46 en tu Mac. Las corre mac/probar-py36.sh; no se corren a mano. No se toca.

    docker run --rm -v <kit>:/kit:ro -v dojo-b6-prueba:/datos --tmpfs /chico:size=8m dojo-camara-py36:jp46 \\
        python3 /kit/mac/pruebas_py36.py [--receptor http://dojo-b6-receptor:8765 --token-archivo /run/secretos/token]

Cada prueba imprime «### <nombre>» y sus líneas; al final «### resultado» con «ok N/M». Lo que mide (los bytes escritos por
evento, de /proc/self/io) es de la VM de Docker Desktop en tu Mac, no de la microSD de la Jetson.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time

sys.path.insert(0, "/kit/imagen/offline")
import buffer as buf_mod  # noqa: E402
import evento as ev_mod  # noqa: E402

RESULTADOS = []


def seccion(nombre):
    print("### " + nombre)
    sys.stdout.flush()


def check(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, bool(ok)))
    print("{} {}{}".format("ok" if ok else "FALLA", nombre, " · " + detalle if detalle else ""))


def ev_base(i=1):
    return {"hora": ev_mod.hora_iso(), "hora_mono": round(time.monotonic(), 3), "producto": i, "orden": "Milk", "veredicto": "ok",
            "top1": "Milk", "confianza": 0.81, "p_min": 0.2, "cuadros": 45, "modelo": "prueba", "engine": "prueba",
            "fuente": "sintetica"}


def caso(**cambios):
    c = buf_mod.leer_caso()
    for k, v in cambios.items():
        c[k] = str(v)
    return c


def limpiar(d):
    if os.path.isdir(d):
        for n in os.listdir(d):
            p = os.path.join(d, n)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


def escritos():
    with open("/proc/self/io") as f:
        return dict(l.split(": ") for l in f.read().split("\n") if l)["write_bytes"]


def prueba_version():
    seccion("version")
    print("python {}".format(sys.version.split()[0]))
    print("sqlite {}".format(sqlite3.sqlite_version))
    check("sqlite 3.22 (el de la Jetson)", sqlite3.sqlite_version.startswith("3.22."), sqlite3.sqlite_version)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE t (k TEXT PRIMARY KEY, v INT)")
    try:
        db.execute("INSERT INTO t VALUES ('a', 1) ON CONFLICT(k) DO UPDATE SET v = v + 1")
        upsert = "funciona"
    except sqlite3.OperationalError as e:
        upsert = "no existe ({})".format(e)
    print("upsert {}".format(upsert))
    check("UPSERT no existe en 3.22 (por eso INSERT OR IGNORE)", upsert.startswith("no existe"))


def prueba_guardar(d):
    seccion("guardar")
    limpiar(d)
    b = buf_mod.abrir(d, banda="b1", caso=caso())
    print("limpiados {}".format(b.limpiar()))
    arr = b.nuevo_arranque()
    jpg = b"\xff\xd8" + b"x" * 5000 + b"\xff\xd9"
    rs = [b.guardar(ev_base(i), i, jpg if i % 3 == 0 else None) for i in range(1, 11)]
    print("ids {} … {}".format(rs[0]["id"], rs[-1]["id"]))
    check("ids «<banda>-<arranque8>-<seq>»", rs[0]["id"] == "b1-{}-1".format(arr[:8]) and rs[-1]["id"] == "b1-{}-10".format(arr[:8]))
    check("los 10 se guardaron y 3 con foto", all(r["guardado"] for r in rs) and sum(r["foto"] for r in rs) == 3)
    rev = b.revisar()
    print("revisar " + json.dumps(rev, sort_keys=True))
    check("WAL + synchronous FULL + integrity ok", rev["journal_mode"] == "wal" and rev["synchronous"] == "FULL" and rev["integrity_check"] == "ok")
    check("validar() acepta lo guardado", not ev_mod.validar(json.loads(b.pendientes(1)[0][1])))
    b.confirmar([i for i, _ in b.pendientes(4)])
    c = b.contar()
    print("contar " + json.dumps({k: c[k] for k in ("guardados", "pendientes", "enviados", "fotos", "reserva")}, sort_keys=True))
    check("confirmar marca 4 y quedan 6", c["pendientes"] == 6 and c["enviados"] == 4)
    check("la reserva está", c["reserva"] and os.path.getsize(os.path.join(d, "reserva")) == 1048576)
    # Un corte entre la foto y su fila: una foto suelta y un temporal a medias. limpiar() los borra al abrir.
    open(os.path.join(d, "fotos", "b1-deadbeef-9.jpg"), "wb").write(b"\xff\xd8 suelta")
    open(os.path.join(d, "fotos", "b1-deadbeef-10.jpg.tmp-77"), "wb").write(b"\xff\xd8 a med")
    b.cerrar()
    b2 = buf_mod.abrir(d, banda="b1", caso=caso())
    l = b2.limpiar()
    print("limpiados_al_reabrir {}".format(l))
    check("al reabrir borra la foto sin fila y el temporal", l == {"temporales": 1, "fotos_sin_fila": 1})
    print("max_page_count {}".format(b2.revisar()["max_page_count"]))
    check("max_page_count se pone en cada abrir", b2.revisar()["max_page_count"] == int(500 * 1048576 / 4096))
    b2.cerrar()


def prueba_bytes_por_evento(d):
    seccion("escrituras")
    limpiar(d)
    b = buf_mod.abrir(d, banda="b1", caso=caso())
    b.nuevo_arranque()
    n = 2000
    w0, t0 = int(escritos()), time.time()
    for i in range(1, n + 1):
        b.guardar(ev_base(i), i)
    w1, t1 = int(escritos()), time.time()
    json_b = len(ev_mod.a_json(json.loads(b.pendientes(1)[0][1])).encode())
    print("eventos {}".format(n))
    print("json_bytes {}".format(json_b))
    print("escritos_bytes {}".format(w1 - w0))
    print("bytes_por_evento {:.0f}".format((w1 - w0) / n))
    print("commits_por_s {:.0f}".format(n / (t1 - t0)))
    print("dia_mb {:.0f} (a 57600 eventos/día)".format((w1 - w0) / n * 57600 / 1e6))
    b.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    paginas = b.db.execute("PRAGMA page_count").fetchone()[0] * b.db.execute("PRAGMA page_size").fetchone()[0]
    print("base_bytes {}".format(paginas))
    print("base_bytes_por_evento {:.0f}".format(paginas / n))
    check("escribe más que el JSON (WAL + páginas + fsync)", (w1 - w0) / n > json_b)
    b.cerrar()


def prueba_disco_lleno(d):
    """En un tmpfs de 8 MB: llenar sin enviar nada, confirmar la mitad, y ver que vuelve a aceptar."""
    seccion("disco_lleno")
    limpiar(d)
    b = buf_mod.abrir(d, banda="b1", caso=caso(DISCO_RESERVA_MB=3, FOTOS_MAX_MB=100, BUFFER_MAX_MB=1000))
    b.nuevo_arranque()
    print("libre_mb_al_empezar {:.2f} · reserva {}".format(buf_mod.libre_mb(d), os.path.exists(os.path.join(d, "reserva"))))
    jpg = b"\xff\xd8" + os.urandom(6000) + b"\xff\xd9"
    seq, primero_sin_foto, perdidos, err = 0, None, 0, None
    while perdidos < 5 and seq < 100000:
        seq += 1
        try:
            r = b.guardar(ev_base(seq), seq, jpg)
        except Exception as e:                    # noqa: BLE001 (lo que buscamos es que NO pase)
            err = "{}: {}".format(type(e).__name__, e)
            break
        if not r["guardado"]:
            perdidos += 1
            if perdidos == 1:
                print("primer_perdido seq {} · purgados {}".format(seq, json.dumps(r.get("purgados"), sort_keys=True)))
        elif primero_sin_foto is None and not r["foto"]:
            primero_sin_foto = seq
            print("fotos_pausadas seq {} · {}".format(seq, r["motivo"]))
    c = b.contar()
    print("guardados {} perdidos {} fotos {} libre_mb {} reserva {}".format(c["guardados"], b.perdidos_disco, c["fotos"],
                                                                         c["libre_mb"], c["reserva"]))
    check("guardar nunca truena con el disco lleno", err is None, err or "")
    check("primero se pausan las fotos, luego se pierden eventos", primero_sin_foto is not None and perdidos == 5)
    check("la reserva se soltó", not c["reserva"])
    # Llega la red: el enviador confirma la mitad; el siguiente guardar purga lo enviado (en lotes) y vuelve a caber.
    ids = [i for i, _ in b.pendientes(c["pendientes"] // 2)]
    confirmo = "ok"
    for k in range(0, len(ids), 50):                 # como el enviador: un lote (LOTE=50) por transacción
        try:
            b.confirmar(ids[k:k + 50])
        except sqlite3.OperationalError as e:
            confirmo = "lote {}: {}".format(k // 50, e)
            break
    print("confirmar_con_disco_lleno {} ({} ids)".format(confirmo, len(ids)))
    check("confirmar cabe con el disco lleno (gracias a la reserva soltada)", confirmo == "ok")
    aceptados, dichos = 0, 0
    for _ in range(200):
        seq += 1
        r = b.guardar(ev_base(seq), seq)
        aceptados += r["guardado"]
        if r.get("purgados") and dichos < 3:
            dichos += 1
            print("hizo_lugar seq {} · {} · guardado {}".format(seq, json.dumps(r["purgados"], sort_keys=True), r["guardado"]))
    c2 = b.contar()
    print("despues guardados {} pendientes {} purgados {} aceptados_de_200 {}".format(c2["guardados"], c2["pendientes"],
                                                                                    c2["purgados"], aceptados))
    rev = b.revisar()
    print("integrity_check {}".format(rev["integrity_check"]))
    check("después de confirmar, vuelve a aceptar", aceptados >= 150, "{} de 200".format(aceptados))
    check("integrity_check ok después de llenarse", rev["integrity_check"] == "ok")
    check("ningún pendiente se borró", c2["pendientes"] + c2["enviados"] == c2["guardados"] and c2["pendientes"] >= c["pendientes"] - len(ids))
    b.cerrar()


def prueba_envio(d, receptor, token_archivo):
    seccion("envio")
    limpiar(d)
    import subprocess
    b = buf_mod.abrir(d, banda="py36", caso=caso())
    arr = b.nuevo_arranque()
    for i in range(1, 121):
        b.guardar(ev_base(i), i, (b"\xff\xd8" + b"f" * 3000 + b"\xff\xd9") if i % 40 == 0 else None)
    b.cerrar()
    cmd = [sys.executable, "/kit/imagen/offline/enviador.py", "--datos", d, "--receptor", receptor, "--token-archivo",
           token_archivo, "--banda", "py36", "--una-vez"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    print("\n".join(l for l in p.stdout.splitlines() if "### " not in l)[-600:])
    check("el enviador manda los 120 y sale con 0", p.returncode == 0 and "aceptados=120" in p.stdout, "código {}".format(p.returncode))
    # Reenviar lo mismo (como si el enviador hubiera muerto antes de marcar): la Mac dice «duplicados» y no lo guarda dos veces.
    db = sqlite3.connect(os.path.join(d, "buffer.db"))
    db.execute("UPDATE eventos SET enviado = NULL WHERE seq <= 30")
    db.commit()
    db.close()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    print([l for l in p.stdout.splitlines() if "duplicados" in l][-1:])
    check("el reenvío de 30 vuelve como duplicados", "duplicados=30" in p.stdout)
    # Receptor que no existe: timeout de conexión → código 2 (sin red), sin morir.
    p = subprocess.run(cmd[:6] + ["http://10.255.255.1:9", "--token-archivo", token_archivo, "--una-vez"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    print([l for l in p.stdout.splitlines() if "sin envío" in l][-1:])
    check("sin red: sale con 2 y lo dice (no truena)", p.returncode == 2, "código {}".format(p.returncode))
    print("arranque {}".format(arr[:8]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="/datos/pruebas")
    ap.add_argument("--chico", default="/chico")
    ap.add_argument("--receptor")
    ap.add_argument("--token-archivo", default="/run/secretos/token")
    a = ap.parse_args()
    for d in (a.datos,):
        if not os.path.isdir(d):
            os.makedirs(d)
    prueba_version()
    prueba_guardar(a.datos)
    prueba_bytes_por_evento(a.datos)
    if os.path.isdir(a.chico):
        prueba_disco_lleno(a.chico)
    if a.receptor:
        prueba_envio(a.datos, a.receptor, a.token_archivo)
    seccion("resultado")
    for n, ok in RESULTADOS:
        if not ok:
            print("falla " + n)
    print("ok {}/{}".format(sum(ok for _, ok in RESULTADOS), len(RESULTADOS)))
    sys.exit(0 if all(ok for _, ok in RESULTADOS) else 1)


if __name__ == "__main__":
    main()
