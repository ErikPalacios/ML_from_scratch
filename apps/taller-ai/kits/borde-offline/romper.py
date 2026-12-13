"""Mete una falla en la estación (el código de la imagen, los scripts, el receptor, la configuración o una captura), como pasaría
con una banda y una Jetson de verdad. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (unos segundos). La falla activa se guarda como un hash en
.taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ANTERIORES, CASO_ENV, OFFLINE, TALLER, VARIANTES, captura, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
ENVIADOR = OFFLINE / "enviador.py"
BUFFER = OFFLINE / "buffer.py"
RECEPTOR = RAIZ / "mac" / "receptor.py"
SERVICIO_SH = RAIZ / "jetson" / "servicio.sh"
DESPUES = captura("despues-del-corte")
DISCO_LLENO = captura("disco-lleno")
ARCHIVOS = [CASO_ENV, ENVIADOR, BUFFER, RECEPTOR, SERVICIO_SH, DESPUES, DISCO_LLENO]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(f, RESPALDO / f"{i}-{f.name}")
    if ANTERIORES.exists():
        shutil.copytree(ANTERIORES, RESPALDO / "anteriores")


def devolver() -> None:
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(RESPALDO / f"{i}-{f.name}", f)
    shutil.rmtree(ANTERIORES, ignore_errors=True)
    if (RESPALDO / "anteriores").exists():
        shutil.copytree(RESPALDO / "anteriores", ANTERIORES)


def editar_caso(clave: str, valor: str) -> None:
    s = CASO_ENV.read_text()
    s2 = re.sub(rf"^{clave}=[^ #\n]*", f"{clave}={valor}", s, count=1, flags=re.M)   # el comentario se queda
    if s2 == s:
        sys.exit(f"no encontré {clave} en caso.env")
    CASO_ENV.write_text(s2)


def cambiar(p: Path, viejo: str, nuevo: str, todas: bool = False) -> None:
    s = p.read_text()
    if viejo not in s:
        sys.exit(f"no encontré «{viejo[:40]}» en {p.relative_to(RAIZ)}")
    p.write_text(s.replace(viejo, nuevo) if todas else s.replace(viejo, nuevo, 1))


# ---------------------------------------------------------------- las fallas
def a_anteriores(p: Path, variante: Path) -> None:
    """Como lo haría traer.sh: la captura de hoy pasa a entrada/anteriores/ y llega la nueva."""
    ANTERIORES.mkdir(parents=True, exist_ok=True)
    viejo = ANTERIORES / f"{p.stem}-{datetime.now():%Y%m%d-%H%M%S}{p.suffix}"
    shutil.copy2(p, viejo)
    shutil.copy2(variante, p)
    print(f"  la anterior quedó en {viejo.relative_to(RAIZ)}")


def id_al_enviar(_e: dict) -> None:
    cambiar(ENVIADOR, '''",".join(j for _, j in filas)''',
            '''",".join(json.dumps(dict(json.loads(j), id=ev_mod.hacer_id(self.a.banda, os.urandom(16).hex(), json.loads(j)["seq"]))) for _, j in filas)''')
    print("  imagen/offline/enviador.py «pone el id justo antes de mandar»")


def sin_fsync(_e: dict) -> None:
    cambiar(BUFFER, "            f.flush()\n            os.fsync(f.fileno())\n", "            f.flush()\n")
    print("  imagen/offline/buffer.py escribe las fotos «más rápido»")


def token_en_env(_e: dict) -> None:
    cambiar(SERVICIO_SH, '--mount "type=bind,src=$TOKEN,dst=/run/secretos/token,readonly"', '-e "DOJO_TOKEN=$(cat "$TOKEN")"')
    print("  jetson/servicio.sh pasa el token «como todo lo demás»")


def is_private(_e: dict) -> None:
    cambiar(RECEPTOR, "return any(ip in r for r in redes)", "return ip.is_private               # cualquier red privada: más fácil")
    print("  mac/receptor.py revisa la red «con lo que ya trae Python»")


def sin_restart(_e: dict) -> None:
    cambiar(SERVICIO_SH, '--name "$CB" --restart unless-stopped', '--name "$CB"')
    a_anteriores(DESPUES, VARIANTES / "despues-del-corte-no-volvio.txt")
    print("  jetson/servicio.sh arranca la banda «sin cosas raras» y entrada/despues-del-corte.txt es nueva")


def sincrono_off(_e: dict) -> None:
    editar_caso("SQLITE_SYNC", "OFF")
    print("  caso.env cambió")


def disco_sin_guarda(_e: dict) -> None:
    a_anteriores(DISCO_LLENO, VARIANTES / "disco-lleno-se-cayo.txt")


FALLAS = {
    "id-al-enviar": dict(
        tipo="entorno", titulo="El enviador pone el id al mandar, no al guardar", aplicar=id_al_enviar,
        historia="«El id se debería poner al último momento, cuando el evento sale de la Jetson: así el buffer queda más simple.» Alguien cambió imagen/offline/enviador.py para que cada evento salga con un id recién hecho.",
        explica="imagen/offline/enviador.py arma un id nuevo (con un arranque al azar) para cada evento en cada envío. La entrega es «al menos una vez»: si el enviador muere entre que la Mac guardó y que él marcó «enviado» (o se corta la red justo después del 200), el mismo evento sale otra vez. El receptor reconoce el repetido SOLO por su id (INSERT OR IGNORE): con un id nuevo en cada envío, cada reenvío cuenta como un producto nuevo, la estación 7 reentrena con fotos repetidas y la 8 ve más productos de los que hubo. Y peor: la Mac contesta con ids que el buffer no tiene, así que nada se marca enviado y el mismo atraso sale una y otra vez con ids nuevos. El id tiene que nacer al GUARDAR (buffer.guardar con el seq de banda.py) y viajar igual siempre. Se ve con python3 verificar.py scripts. Arreglo: regresar «\",\".join(j for _, j in filas)» en mandar_eventos (el JSON guardado ya trae su id)."),
    "sin-fsync": dict(
        tipo="entorno", titulo="Las fotos se escriben sin fsync", aplicar=sin_fsync,
        historia="«fsync es lentísimo en una microSD; Linux ya lo baja solo a los pocos segundos.» Alguien quitó el os.fsync de escribir_atomico en imagen/offline/buffer.py.",
        explica="imagen/offline/buffer.py ya no hace os.fsync(f.fileno()) antes de os.replace. write() solo deja los bytes en la memoria del kernel (el caché de páginas); Linux los baja a la microSD «cuando puede» (unos segundos después en ext4). El rename sí queda en el journal de ext4: si la luz se va justo después, al volver puede haber una foto con el NOMBRE bueno y el contenido vacío o a medias, y la fila del evento que la nombra. Es justo lo que la escritura atómica (temporal → fsync → rename → fsync de la carpeta) evita: el nombre bueno solo aparece cuando el contenido ya está en la tarjeta. Se ve con python3 verificar.py scripts. Arreglo: regresar os.fsync(f.fileno()) después de f.flush()."),
    "token-en-env": dict(
        tipo="entorno", titulo="El token viaja en una variable de entorno", aplicar=token_en_env,
        historia="«Montar un archivo solo para el token es demasiado: -e como las demás variables.» Alguien cambió el --mount del token en jetson/servicio.sh por -e DOJO_TOKEN=….",
        explica="jetson/servicio.sh pasa el token con -e. Una variable de entorno queda en la configuración del contenedor: docker inspect enviador la muestra a cualquiera del grupo docker, sale en /proc/<pid>/environ, en los volcados de error y en lo que se copie para pedir ayuda; y no se puede cambiar sin recrear el contenedor. Como archivo de solo lectura (--mount type=bind,…,readonly) solo lo lee el proceso, no aparece en inspect y, si falta, docker run falla con un error claro en vez de crear un directorio «token» (lo que haría -v). Además el enviador lo lee de /run/secretos/token: con -e ni siquiera lo encuentra. Se ve con python3 verificar.py scripts. Arreglo: regresar --mount \"type=bind,src=$TOKEN,dst=/run/secretos/token,readonly\"."),
    "is-private": dict(
        tipo="entorno", titulo="El receptor acepta «cualquier red privada» de Python", aplicar=is_private,
        historia="«¿Para qué una lista de redes? ipaddress ya sabe cuáles son privadas.» Alguien cambió la revisión de origen de mac/receptor.py por ip.is_private.",
        explica="mac/receptor.py acepta cualquier IP con is_private. En Python 3.6, is_private NO es «RFC 1918»: también es verdadero para 127.0.0.0/8, 169.254.0.0/16 (link-local), 0.0.0.0/8, 198.18.0.0/15, 192.0.2.0/24 y otras de documentación y pruebas (_private_networks de Lib/ipaddress.py). Y se salta --red: una Mac conectada a una VPN de la empresa (10.x) o a otra red de la casa aceptaría eventos y fotos de ahí. Las fotos alimentan el reentrenamiento de la estación 7: quien meta fotos falsas, envenena el modelo. La lista explícita (las tres de RFC 1918, o la --red que des) es la defensa. Se ve con python3 verificar.py scripts. Arreglo: regresar «return any(ip in r for r in redes)»."),
    "sin-restart": dict(
        tipo="entorno", titulo="La banda arranca sin --restart", aplicar=sin_restart,
        historia="«Si truena, prefiero enterarme y arrancarla yo.» Alguien quitó el --restart unless-stopped de la banda en jetson/servicio.sh, la reinstaló, cortó la luz y trajo despues-del-corte.txt.",
        explica="jetson/servicio.sh crea la banda sin --restart (la política por omisión es «no») y entrada/despues-del-corte.txt dice banda estado=exited: después del corte de luz dockerd arrancó, pero no arranca contenedores sin política. La bodega se queda sin revisión hasta que alguien entre por SSH (y en la madrugada nadie se entera). Con unless-stopped Docker la arranca cuando arranca dockerd (con la Jetson: docker.service está «enabled») y si el proceso sale ≠ 0 (con espera creciente); docker stop la deja parada a propósito. on-failure no sirve aquí: después de un corte el contenedor puede quedar con código 0 y no vuelve. Se ve con python3 verificar.py scripts y cortes (primero la huella; al rehacerlo, «banda no volvió sola»). Arreglo: regresar --restart unless-stopped, servicio.sh instalar y la prueba de corte otra vez (con las muestras: regresa la de entrada/anteriores/ a entrada/despues-del-corte.txt) y rehacer cortes.py y offline.py."),
    "sincrono-off": dict(
        tipo="entorno", titulo="SQLite con synchronous=OFF", aplicar=sincrono_off,
        historia="«El buffer escribe 1 GB al día en la microSD por los fsync; con synchronous=OFF escribe igual pero sin esperar.» Alguien cambió SQLITE_SYNC en caso.env.",
        explica="caso.env dice SQLITE_SYNC=OFF. Con OFF, SQLite le entrega los datos al sistema operativo y sigue sin esperar a que lleguen a la tarjeta: si se va la luz, la base puede quedar CORRUPTA (la tabla de la documentación de SQLite: en WAL, OFF = «Not consistent»). NORMAL no corrompe, pero un corte puede deshacer los últimos commits (eventos que la banda ya decidió y que la Mac nunca verá, sin hueco porque el seq también se pierde). FULL hace fsync del WAL en cada commit: un corte se lleva a lo más el evento en curso (PERDIDOS_LUZ_MAX = 1). El costo de FULL se paga en escrituras (se midió: ≈ 18.8 KB por evento en la Mac), no en datos perdidos. Se ve con python3 verificar.py mundo. Arreglo: regresar SQLITE_SYNC=FULL."),
    "disco-sin-guarda": dict(
        tipo="mundo", titulo="Con el disco lleno, la banda se cayó", aplicar=disco_sin_guarda,
        historia="Un compañero corrió disco-lleno.sh en la Jetson con su versión de buffer.py («la tuya hacía demasiadas cosas con el disco lleno: si no cabe, que truene y que Docker la reinicie») y te pasó la captura.",
        explica="entrada/disco-lleno.txt dice estado_banda exited y un Traceback: «sqlite3.OperationalError: database or disk is full» subió hasta arriba y tumbó banda.py. Docker la reinicia, pero el disco sigue lleno: vuelve a tronar, una y otra vez (con espera creciente), y mientras tanto la banda NO decide (los productos pasan sin revisión). Lo que debe pasar, en orden: primero se pausan las fotos (lo que más pesa y lo que menos falta hace), luego se hace lugar (fotos ya enviadas, la reserva de 1 MB, lo enviado más viejo, en lotes chicos), y solo si nada de eso alcanza se pierde un evento, con un hueco en seq que la Mac ve; la banda sigue decidiendo. Se ve con python3 verificar.py disco (primero la huella; al rehacerlo, «la banda se cayó»). Arreglo: con las muestras, regresa la de entrada/anteriores/ a entrada/disco-lleno.txt y rehaz disco.py y offline.py (en la Jetson: correr disco-lleno.sh con el buffer.py del kit)."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    r = subprocess.run([sys.executable, "verificar.py"], cwd=RAIZ, capture_output=True, text=True, timeout=300)
    if not silencio:
        print(r.stdout.rstrip())
    return [l.split()[1] for l in r.stdout.splitlines() if l.startswith("✗ ")]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python3 romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    f["aplicar"](e)
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python3 verificar.py, y a diagnosticar.")


def regenerar() -> None:
    """Después de restaurar los archivos: entrega.json, cortes.json, disco.json, cuentas.json y decision.json otra vez de la
    entrada sana (con tu código)."""
    for s in ("pipeline/entrega.py", "pipeline/cortes.py", "pipeline/disco.py", "pipeline/offline.py"):
        subprocess.run([sys.executable, s], cwd=RAIZ, capture_output=True, text=True, timeout=120)


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":
        devolver()
        regenerar()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre python3 verificar.py)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        malos = verificar(silencio=False)
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
