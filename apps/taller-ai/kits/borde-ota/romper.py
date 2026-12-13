"""Mete una falla en la estación (el código de la imagen, los scripts de la Mac y de la laptop o la configuración), como pasaría
con una banda, una Jetson y un equipo de verdad. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 20 s). La falla activa se guarda como un hash en .taller/: ni tú ni
Claude la pueden leer ahí. Si la falla toca imagen/ota/, la imagen de tu Mac queda vieja: después de arreglar, otra vez
mac/contexto.sh y mac/construir.sh antes de llevarla a la Jetson.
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
from mundo.comun import CASO_ENV, OTA, TALLER, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
RANURAS = OTA / "ranuras.py"
SERVICIO = OTA / "servicio_ota.py"
ETIQUETAR = RAIZ / "mac" / "etiquetar.py"
REENTRENAR = RAIZ / "laptop" / "reentrenar.py"
ARCHIVOS = [CASO_ENV, RANURAS, SERVICIO, ETIQUETAR, REENTRENAR]


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(f, RESPALDO / f"{i}-{f.name}")


def devolver() -> None:
    for i, f in enumerate(ARCHIVOS):
        shutil.copy2(RESPALDO / f"{i}-{f.name}", f)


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
def etiqueta_del_modelo(_e: dict) -> None:
    cambiar(ETIQUETAR, '"sugerida": ev["orden"], "etiqueta": "",', '"sugerida": ev["top1"], "etiqueta": ev["top1"],')
    print("  mac/etiquetar.py ahora «ahorra trabajo»")


def fuga_campo(_e: dict) -> None:
    cambiar(REENTRENAR, 'for f in filas if f["parte"] == "campo-train"]', "for f in filas]")
    print("  laptop/reentrenar.py usa «todas las fotos que hay»")


def pisar_activa(_e: dict) -> None:
    cambiar(RANURAS, 'destino = otra(e["activa"])', 'destino = e["activa"]')
    cambiar(RANURAS, 'if destino == e["activa"]:', 'if destino != e["activa"] and destino not in RANURAS:')
    print("  imagen/ota/ranuras.py instala «donde ya está todo»")


def sin_hash(_e: dict) -> None:
    cambiar(RANURAS, "elif sha256_de(ruta) != sha:", "elif os.path.getsize(ruta) == 0:")
    print("  imagen/ota/ranuras.py revisa el paquete «más rápido»")


def cambiar_antes(_e: dict) -> None:
    cambiar(RANURAS, 'r = exigir_lista(x, "promoverla")', "r = leer_ranura(x) or {}")
    print("  imagen/ota/ranuras.py promueve «sin trámites»")


def promover_sin_evaluar(_e: dict) -> None:
    cambiar(RANURAS, "        if not a.forzar:\n            if ev.get(\"version\")", "        if not a.forzar and ev:\n            if ev.get(\"version\")")
    print("  imagen/ota/ranuras.py ya no se traba «cuando todavía no hay evaluación»")


def criterio_despues(_e: dict) -> None:
    cambiar(RANURAS, 'if sha != e.get("criterio_sha256"):', "if sha is None:")
    print("  imagen/ota/ranuras.py deja «afinar» el criterio durante la sombra")


def sin_contador(_e: dict) -> None:
    cambiar(SERVICIO, 'e["intentos"] = previos + 1', 'e["intentos"] = previos')
    print("  imagen/ota/servicio_ota.py escribe «menos» en la microSD")


def ventana_sin_tope(_e: dict) -> None:
    editar_caso("MEMORIA_VENTANA_MB", "1152")
    print("  caso.env cambió")


FALLAS = {
    "etiqueta-del-modelo": dict(
        tipo="entorno", titulo="La hoja de etiquetas viene prellenada con lo que dijo el modelo", aplicar=etiqueta_del_modelo,
        historia="«Etiquetar 400 fotos a mano es eterno; si la hoja ya trae lo que dijo el modelo, solo corriges las malas.» Alguien cambió mac/etiquetar.py para que la etiqueta y la sugerencia salgan con el top-1.",
        explica="mac/etiquetar.py llena la columna etiqueta (y la sugerencia) con el top-1 del modelo. Quien revisa 400 fotos con la respuesta ya puesta le da «sí» a casi todo (sesgo de automatización), y las dudosas son justo donde el modelo se equivoca: el reentreno aprende sus propios errores como verdad. Es el sesgo de confirmación del pseudo-etiquetado (Arazo et al., 2020): el modelo se refuerza en lo que ya creía. La etiqueta la pone una persona mirando la foto; la sugerencia es la ORDEN de la banda (lo que debía venir), que casi siempre es la verdad y no sale del modelo. Se ve con python3 verificar.py lazo. Arreglo: regresar «\"sugerida\": ev[\"orden\"], \"etiqueta\": \"\"» en fila_nueva (y si ya etiquetaste con la hoja rota, revisa esas filas)."),
    "fuga-campo": dict(
        tipo="entorno", titulo="El reentreno usa también las fotos de campo-test", aplicar=fuga_campo,
        historia="«Tenemos pocas fotos de la banda: tirar el 30 % para medir es un desperdicio. Que entrene con todas.» Alguien quitó el filtro de campo-train en laptop/reentrenar.py.",
        explica="laptop/reentrenar.py entrena con TODAS las fotos del campo, campo-test incluidas. Entonces la exactitud en campo-test mide fotos que el modelo ya vio: sube mucho (memorizar no es aprender) y el gate deja pasar un modelo que en la banda no mejora. Es fuga de datos (data leakage: Kaufman et al., 2012; la guía de scikit-learn). La separación por hash del id existe para que esas fotos NUNCA entren al entrenamiento y la misma foto caiga siempre del mismo lado. Se ve con python3 verificar.py lazo. Arreglo: regresar «if f[\"parte\"] == \"campo-train\"» en filas_campo, y reentrenar otra vez (el reentreno de antes está contaminado)."),
    "pisar-activa": dict(
        tipo="entorno", titulo="instalar escribe encima de la ranura que está corriendo", aplicar=pisar_activa,
        historia="«¿Para qué dos ranuras? Ocupan el doble de microSD. Que instalar reemplace el modelo activo y listo.» Alguien cambió el destino de instalar en imagen/ota/ranuras.py.",
        explica="imagen/ota/ranuras.py instala en la ranura ACTIVA. Mientras copia, la banda sigue leyendo esa carpeta (al reiniciarse, el engine se reconstruye o se valida contra archivos a medias); si la copia se corta, no queda ni el modelo viejo ni el nuevo, y ya no hay a dónde regresar: se perdió la vuelta atrás, que es lo único que hace seguro actualizar en campo. Es el esquema A/B (U-Boot bootcount, Mender, RAUC, Android A/B): se escribe SIEMPRE en la que no corre, se verifica, y solo entonces se cambia un puntero. Se ve con python3 verificar.py ranuras (instalar no fue a la ranura b). Arreglo: regresar «destino = otra(e[\"activa\"])» y la guarda «if destino == e[\"activa\"]»; reconstruye la imagen."),
    "sin-hash": dict(
        tipo="entorno", titulo="instalar ya no revisa el sha256 de cada archivo", aplicar=sin_hash,
        historia="«Calcular el sha256 de 99 MB en la Jetson tarda; basta con que el archivo exista y no esté vacío.» Alguien cambió la revisión del paquete en imagen/ota/ranuras.py.",
        explica="imagen/ota/ranuras.py ya no compara el sha256 de cada archivo con el manifiesto: solo revisa que no esté vacío. Un ONNX que llegó cortado por la red, una microSD que devolvió un bloque malo o un archivo cambiado a mano pasan como buenos, y TensorRT construye un engine de algo que nadie probó (o truena en la ventana, con la banda parada). El manifiesto existe para eso: el sha256 de cada archivo, revisado al llegar y otra vez después de copiar a la ranura. (El sha256 dice QUÉ llegó, no QUIÉN lo hizo: firmarlo es lo que cambia en una flota.) Se ve con python3 verificar.py paquete y ranuras. Arreglo: regresar «elif sha256_de(ruta) != sha:»; reconstruye la imagen."),
    "cambiar-antes": dict(
        tipo="entorno", titulo="promover cambia el puntero aunque la ranura no tenga engine verificado", aplicar=cambiar_antes,
        historia="«exigir_lista es un trámite: si la ventana ya corrió, el engine está.» Alguien quitó exigir_lista de promover en imagen/ota/ranuras.py.",
        explica="imagen/ota/ranuras.py promueve una ranura sin revisar que esté «lista» (engine construido Y verificado contra los logits del paquete). Si la ventana falló o no se corrió, la banda arranca con una ranura sin engine: arranque.py intenta construirlo en caliente con la banda corriendo, no cabe (2106 MiB libres contra 2324 que pide TensorRT) y truena en cada arranque; si se construye, nadie comparó sus logits. El orden es el que hace seguro el cambio: construir y verificar ANTES, cambiar el puntero DESPUÉS (estado.json, de un jalón). Se ve con python3 verificar.py ranuras (código 14 que no salió). Arreglo: regresar «r = exigir_lista(x, \"promoverla\")»; reconstruye la imagen."),
    "promover-sin-evaluar": dict(
        tipo="entorno", titulo="Sin evaluación, promover deja pasar", aplicar=promover_sin_evaluar,
        historia="«Cuando todavía no hay evaluacion.json, promover se traba sin razón: si no hay evaluación, que no estorbe.» Alguien cambió la condición de promover en imagen/ota/ranuras.py.",
        explica="imagen/ota/ranuras.py solo exige la evaluación si existe evaluacion.json: en la primera sombra (o si alguien la borra) promover pasa sin que el criterio diga nada. La sombra entonces no decide nada: es un adorno. La regla es al revés: sin una evaluación de ESTA versión con ESTE criterio que diga «promover», no se promueve (salvo --forzar, que queda anotado en el historial y sin base para la vigilancia). Se ve con python3 verificar.py ranuras (código 13 que no salió). Arreglo: regresar «if not a.forzar:»; reconstruye la imagen."),
    "criterio-despues": dict(
        tipo="entorno", titulo="El criterio se puede cambiar después de iniciar la sombra", aplicar=criterio_despues,
        historia="«Si a media sombra vemos que el margen era muy estricto, lo afinamos y listo.» Alguien cambió la revisión del criterio en evaluar (imagen/ota/ranuras.py).",
        explica="imagen/ota/ranuras.py evalúa con el criterio.json que haya en ese momento, aunque no sea el que estaba al iniciar la sombra. Con eso cualquier candidato pasa: se mira el resultado y se mueve la vara hasta que cruza (es mover la portería después del tiro). Por eso el criterio se escribe ANTES, viaja en el paquete y su sha256 queda en estado.json al iniciar la sombra; si cambia, evaluar se niega (código 12) y hay que empezar otra sombra con el criterio nuevo. Se ve con python3 verificar.py ranuras. Arreglo: regresar «if sha != e.get(\"criterio_sha256\"):»; reconstruye la imagen."),
    "sin-contador": dict(
        tipo="entorno", titulo="El supervisor ya no cuenta los arranques del modelo nuevo", aplicar=sin_contador,
        historia="«Escribir estado.json en cada arranque gasta la microSD; Docker ya lleva la cuenta en RestartCount.» Alguien quitó el +1 de los intentos en imagen/ota/servicio_ota.py.",
        explica="imagen/ota/servicio_ota.py ya no suma los arranques en vigilancia: un modelo nuevo que truena al arrancar se reinicia para siempre (Docker con unless-stopped lo levanta una y otra vez) y nunca regresa solo al anterior. RestartCount de Docker no sirve: no sabe de modelos, se reinicia con docker start y el supervisor no lo ve desde dentro. El contador vive en estado.json, se escribe ANTES de arrancar (si el arranque mata el proceso, ya quedó contado) y al llegar a intentos_max el supervisor regresa al anterior antes de arrancar la banda. Es la idea del bootcount de U-Boot. Se ve con python3 verificar.py rollback. Arreglo: regresar «e[\"intentos\"] = previos + 1»; reconstruye la imagen."),
    "ventana-sin-tope": dict(
        tipo="entorno", titulo="La ventana construye con el tope de memoria de la banda", aplicar=ventana_sin_tope,
        historia="«Subir el tope de memoria para la ventana es otra cosa que puede fallar; que construya con el mismo de siempre.» Alguien cambió MEMORIA_VENTANA_MB en caso.env.",
        explica="caso.env dice MEMORIA_VENTANA_MB=1152, el tope de la banda. En la ventana, la banda construye el engine DENTRO de su contenedor: TensorRT pide el workspace (1024 MiB) más su reserva (≈ 1300), y con un tope de 1152 MB el kernel mata el proceso por memoria (OOM, código 137) a media construcción. Docker la reinicia, vuelve a intentar, vuelve a morir: la ventana se alarga hasta que el supervisor se rinde (3 intentos) y la banda estuvo parada todo ese tiempo para nada. construir.sh sube el tope en caliente a MEMORIA_VENTANA_MB (docker update) antes de pedir la ventana y lo regresa después. Se ve con python3 verificar.py mundo. Arreglo: regresar MEMORIA_VENTANA_MB=3072."),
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


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":
        devolver()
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
