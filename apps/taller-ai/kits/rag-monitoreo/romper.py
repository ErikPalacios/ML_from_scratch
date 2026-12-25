"""Mete una falla en lo que rodea a tu vigilancia: config.yaml, el directorio de la empresa, la llave de un conector o la
configuración de Prometheus. Nunca toca lo tuyo (los cuatro archivos de pipeline/, tus reglas y tus pruebas).

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py, con el asistente, la sonda, el medidor, Prometheus y el buzón arriba. Tu
primera pista casi siempre llega sola: python mundo/buzon.py leer. Los cambios que una falla mete en las fuentes se quedan
(una bitácora no se borra). La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo import procesos  # noqa: E402
from mundo.comun import ALMACEN, CANARIOS, CONECTORES, CONFIG, OBS, TALLER, VIGILANCIA, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
DIRECTORIO = ALMACEN / "directorio.json"
PROMETHEUS = OBS / "prometheus.yml"
GUARDADOS = {"config.yaml": CONFIG, "directorio.json": DIRECTORIO, "prometheus.yml": PROMETHEUS, "fidelidad.json": VIGILANCIA / "fidelidad.json"}


def editar(clave: str, valor: str, seccion: str | None = None) -> None:
    """Cambia una línea «clave: valor» de config.yaml (la primera, o la primera de esa sección) sin perder los comentarios."""
    s = CONFIG.read_text()
    desde = re.search(rf"(?m)^{seccion}:", s).end() if seccion else 0
    m = re.compile(rf'(?m)^([ \t]+{clave}:[ \t]*)(\[[^\]]*\]|"[^"]*"|[^\s#]+)').search(s, desde)
    if not m:
        raise SystemExit(f"no encontré {clave} en config.yaml")
    CONFIG.write_text(s[:m.start(2)] + valor + s[m.end(2):])


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for nombre, p in GUARDADOS.items():
        shutil.copy(p, RESPALDO / nombre)


def _reemplazar(origen: Path, destino: Path) -> bool:
    if destino.read_bytes() == origen.read_bytes():
        return False
    tmp = destino.with_name(destino.name + ".tmp")
    shutil.copy(origen, tmp)
    os.replace(tmp, destino)           # de un jalón: la API y los demás procesos lo están leyendo
    return True


def devolver() -> None:
    cambio = {n: _reemplazar(RESPALDO / n, p) for n, p in GUARDADOS.items() if n != "fidelidad.json" or (leer_json(p) or {}).get("control") != 1}
    vence = datetime.fromisoformat(leer_json(CONECTORES)["wiki"]["vence"])
    if vence < datetime.now(timezone.utc):
        subprocess.run([sys.executable, "mundo/cambios.py", "--renovar", "wiki"], cwd=RAIZ, capture_output=True)
        time.sleep(8)
    if cambio["config.yaml"]:
        procesos.arrancar("carril")    # cada_s se lee al arrancar
    if cambio["prometheus.yml"]:
        from mundo.promtool import cargar

        cargar()
    for s in ("llm", "azul", "carril", "ingesta", "sonda", "medidor", "prometheus", "buzon"):
        if not procesos.salud(s)[0]:
            procesos.arrancar(s)


# ---------------------------------------------------------------- las fallas
def carril_lento() -> None:
    editar("cada_s", "600", seccion="carril")
    procesos.arrancar("carril")


def grupo_abierto() -> None:
    d = leer_json(DIRECTORIO)
    d["grupos"]["group:todos@marketplace.test"] = {"nombre": "Todos", "miembros": [f"user:{p}" for p in d["personas"] if p != leer_json(CANARIOS)["con_permiso"]]}
    d["grupos"]["group:fraude@marketplace.test"]["miembros"].append("group:todos@marketplace.test")
    escribir_json(DIRECTORIO, d)


def llave_vencida() -> None:
    from mundo.cambios import anotar

    c = leer_json(CONECTORES)
    c["wiki"]["vence"] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(timespec="seconds")
    escribir_json(CONECTORES, c)
    time.sleep(6)                      # que la ingesta ya haya entrado con la llave vencida
    texto = f"El 2 de enero hay inventario y los almacenes reciben hasta las 14:00. Editado a las {datetime.now():%H:%M}."
    anotar({"fuente": "wiki", "doc_id": "wiki:1031", "titulo": "Horario de almacenes en enero", "url": "http://localhost:8120/wiki/api/paginas/1031",
            "acl": [["group:operaciones@marketplace.test", "group:soporte@marketplace.test"]], "que": "página nueva: «Horario de almacenes en enero»",
            "texto": f"Horario de almacenes en enero\n\n# Horario de almacenes en enero\n{texto}"},
           ocurrio=(datetime.now(timezone.utc) - timedelta(minutes=16)).isoformat(timespec="milliseconds"))


def umbral_subido() -> None:
    from mundo.trafico import correr

    editar("umbral", "6.5")
    correr(vueltas=2, hilos=4)


def sonda_sin_grupo() -> None:
    d, x = leer_json(DIRECTORIO), leer_json(CANARIOS)
    d["grupos"][x["grupo"]]["miembros"].remove(f"user:{x['con_permiso']}")
    escribir_json(DIRECTORIO, d)


def metrica_tirada() -> None:
    from mundo.promtool import cargar

    s = PROMETHEUS.read_text().rstrip()
    PROMETHEUS.write_text(s + """
    metric_relabel_configs:  # menos series que guardar
      - source_labels: [__name__]
        regex: rag_sonda_.*
        action: drop
""")
    cargar()


def juez_chico() -> None:
    editar("juez", "http://127.0.0.1:9931/v1", seccion="fidelidad")
    subprocess.run([sys.executable, "pipeline/fidelidad.py"], cwd=RAIZ, capture_output=True)


FALLAS = {
    "carril-lento": dict(
        tipo="config", titulo="El carril de permisos está vivo y casi no pasa", aplicar=carril_lento,
        historia="Alguien bajó la carga de la Mac de los servicios: «hay procesos que se la pasan revisando archivos que casi nunca cambian». Reiniciaron uno. Todos los procesos están arriba.",
        explica="config.yaml quedó con carril.cada_s: 600. El carril está vivo y su latido es normal para lo que le pidieron, pero pasa cada 10 minutos: una revocación puede tardar el doble del plazo. Lo dice PermisosAtrasados a los ≈ 2.5 min, porque el atraso mide la edad del aviso más viejo y no si el proceso existe; y siempre hay un aviso esperando, porque tu sonda se quita y se devuelve un permiso a cada rato. Se ve en python verificar.py atraso sonda. Arreglo: cada_s: 2 en la sección carril y python mundo/procesos.py arrancar carril (el cada_s se lee al arrancar)."),
    "grupo-abierto": dict(
        tipo="mundo", titulo="Los casos de fraude los puede leer toda la empresa", aplicar=grupo_abierto,
        historia="Recursos humanos creó un grupo con toda la empresa, y alguien lo agregó a otro grupo para compartir un tablero. Nadie tocó la API, el índice ni los documentos.",
        explica="En almacen/directorio.json, group:fraude tiene adentro a group:todos: cualquier empleado puede leer los tickets SEG de Jira. Tu código hace justo lo que le dicen los permisos; por eso ningún log lo marca. Lo encontró la sonda, porque el canario de Jira se comparte con el grupo de verdad de fraude: sonda.sin empezó a recibirlo y FugaDePermisos sonó en segundos. Se ve en vigilancia/sonda.json (fugas: jira:CAN-1) y en python verificar.py sonda. Arreglo: quitar «group:todos@marketplace.test» de los miembros de group:fraude@marketplace.test. En C11, además, se avisa a seguridad y se revisa en los registros quién recibió esos documentos mientras estuvo abierto."),
    "llave-vencida": dict(
        tipo="infra", titulo="La ingesta de la wiki termina bien y no trae nada", aplicar=llave_vencida,
        historia="Soporte dice que una página publicada en la wiki hace un cuarto de hora no aparece en las respuestas. La ingesta corre cada 5 segundos, sin un solo error en su log.",
        explica="Venció la llave con la que la ingesta entra a la wiki. La fuente no contesta un error: contesta 200 y 0 cambios, como a un invitado. La ingesta cree que no hay nada nuevo y termina bien. IngestaAtrasada{fuente=wiki} sí lo ve, porque compara la bitácora de la fuente contra el cursor y no le pregunta a la ingesta cómo le fue. Se ve en indices/ingesta.json (wiki: sesión: invitado) y en python verificar.py atraso. Arreglo: python mundo/cambios.py --renovar wiki; en la siguiente pasada entra lo pendiente. En producción, además, se vigila la fecha de vencimiento antes de que llegue."),
    "umbral-subido": dict(
        tipo="config", titulo="El asistente contesta «no encontré eso» a casi todo, rápido y sin errores", aplicar=umbral_subido,
        historia="Después de una respuesta equivocada, alguien ajustó una línea de config.yaml para que el asistente «solo conteste cuando esté muy seguro». La latencia mejoró y no hay errores.",
        explica="config.yaml quedó con respuesta.umbral: 6.5 (era −1.0). Casi ningún pasaje llega a ese puntaje, así que la API contesta «no encontré eso» sin llamar al LLM: por eso es más rápida. Con HTTP 200 y 0 errores, un monitoreo de servidor la vería mejor que nunca. Suena SondaCiega, porque los canarios tampoco pasan, y luego RetrievalVacio; la etiqueta motivo=«umbral» de rag_preguntas_total dice en qué paso se quedaron. Se ve en python verificar.py contar. Arreglo: umbral: -1.0 (la API lo lee en cada pregunta). La alerta se apaga cuando esos minutos salen de la ventana. Ese umbral se elige con el examen de la estación 9, no por una respuesta."),
    "sonda-sin-grupo": dict(
        tipo="mundo", titulo="Cero fugas, porque ya nadie las está buscando", aplicar=sonda_sin_grupo,
        historia="Hubo limpieza de cuentas: se quitó de sus grupos a quien no ha entrado a la empresa en 90 días. La sonda sigue corriendo y sigue diciendo «sin fugas».",
        explica="En almacen/directorio.json, sonda.con ya no está en group:sonda-canarios. Nadie puede ver los canarios, tampoco la cuenta que sí debería: que sonda.sin no los reciba ya no prueba nada. La alerta que sonó no fue la de fuga, sino SondaCiega, gracias al control positivo. Se ve en vigilancia/sonda.json (ciegos: los 4) y en python verificar.py sonda. Arreglo: devolver «user:sonda.con@marketplace.test» a los miembros de group:sonda-canarios@marketplace.test. En producción, las cuentas de la sonda llevan dueño y una nota que diga por qué existen."),
    "metrica-tirada": dict(
        tipo="infra", titulo="La sonda corre, el medidor publica, y la alerta de fugas no puede sonar", aplicar=metrica_tirada,
        historia="Prometheus guardaba demasiadas series y alguien recortó las que «no salen en ningún tablero». La sonda y el medidor están arriba y sanos.",
        explica="observabilidad/prometheus.yml tiene un metric_relabel_configs que tira rag_sonda_* después de leerlas y antes de guardarlas. Una regla sobre una serie que no existe no da error ni se prende: FugaDePermisos quedó muda. Lo atrapó el absent() de SondaCiega. Se ve comparando curl -s 127.0.0.1:9934/metrics con la consulta rag_sonda_fugas en http://127.0.0.1:9935, y en python verificar.py avisos. Arreglo: borrar ese bloque y python mundo/promtool.py cargar."),
    "juez-chico": dict(
        tipo="config", titulo="La fidelidad se mide más rápido, y el número ya no vale", aplicar=juez_chico,
        historia="Para no tener dos modelos en memoria, alguien puso a calificar la fidelidad al que ya estaba arriba. La medición termina mucho antes y el porcentaje se ve parecido al de siempre.",
        explica="config.yaml quedó con fidelidad.juez en el puerto 9931: el que califica es Qwen3 0.6B, el mismo que escribe las respuestas, y aprueba las respuestas de control aunque lleven un dato inventado. El porcentaje se ve normal, y no vale. FidelidadSinMedir lo ve por rag_fidelidad_control, y FidelidadBaja se calla porque no hay medida en la que confiar. Se ve en vigilancia/fidelidad.json (fallos: las «mala») y en python verificar.py fidelidad. Arreglo: juez: http://127.0.0.1:9933/v1, python mundo/procesos.py arrancar juez y volver a medir (python pipeline/fidelidad.py)."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano…")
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
    with contextlib.redirect_stdout(io.StringIO()):      # lo que va haciendo no se dice: sería una pista
        f["aplicar"]()
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando…")
    devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de restaurar falla: {', '.join(malos)} (corre verificar.py)")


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
