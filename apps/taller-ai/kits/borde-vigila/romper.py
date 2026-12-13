"""Mete una falla en la estación (el código de la imagen, el puente, la configuración de la vigilancia o caso.env), como pasaría
con una banda, una Jetson y un equipo de verdad. Nunca toca tu código (pipeline/).

    python3 romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python3 romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python3 romper.py --mostrar --falla X   # una falla concreta
    python3 romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y la cierra
    python3 romper.py --revelar             # me rindo: explica la falla y restaura
    python3 romper.py --restaurar           # deshace la falla activa y deja todo como estaba

Antes de romper, todo tiene que pasar verificar.py (≈ 20 s). La falla activa se guarda como un hash en .taller/: ni tú ni
Claude la pueden leer ahí. Si la falla toca imagen/vigila/, la imagen de tu Mac queda vieja: después de arreglar, otra vez
mac/contexto.sh y mac/construir.sh antes de llevarla a la Jetson. Si toca mac/vigilancia/: bash mac/vigilancia.sh recargar.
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
from mundo.comun import CASO_ENV, TALLER, VIGILA, VIGILANCIA, escribir_json, leer_json  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
PROMETHEUS = VIGILANCIA / "prometheus.yml"
ALERTMANAGER = VIGILANCIA / "alertmanager.yml"
MEDIDAS = VIGILA / "medidas.py"
VIGIA = VIGILA / "vigia.py"
ENVIADOR = VIGILA / "enviador_vigila.py"
PUENTE = RAIZ / "mac" / "puente.py"
ARCHIVOS = [CASO_ENV, PROMETHEUS, ALERTMANAGER, MEDIDAS, VIGIA, ENVIADOR, PUENTE]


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
def hora_de_llegada(_e: dict) -> None:
    cambiar(PUENTE, 'f["hora_real"] = hora.hora_real(f, dm, "boot_id")', 'f["hora_real"] = f["recibido"]')
    print("  mac/puente.py ahora manda «la hora de verdad, la del reloj de la Mac»")


def pull_a_la_jetson(_e: dict) -> None:
    cambiar(PROMETHEUS, "scrape_configs:\n", 'scrape_configs:\n  - job_name: jetson\n    static_configs:\n      - targets: ["192.168.1.50:9100"]\n')
    print("  mac/vigilancia/prometheus.yml tiene un job nuevo")


def sin_inhibir(_e: dict) -> None:
    s = ALERTMANAGER.read_text()
    i = s.index("# La segunda capa")
    ALERTMANAGER.write_text(s[:i].rstrip() + "\n")
    print("  mac/vigilancia/alertmanager.yml quedó «más simple»")


def sin_minimo(_e: dict) -> None:
    editar_caso("DRIFT_MIN_N", "3")
    print("  caso.env cambió")


def medidas_distintas(_e: dict) -> None:
    cambiar(MEDIDAS, "g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])", "g += (x[c] * desv[c] + media[c]) / 3.0")
    print("  imagen/vigila/medidas.py calcula el gris «más parejo»")


def metricas_antes(_e: dict) -> None:
    cambiar(ENVIADOR, """        n, mas = Base.vuelta(self)
        try:
            filas = self.tabla.pendientes(self.lote_metricas)
            m = self.mandar_metricas(filas) if filas else 0
        except enviador.buf_mod.sqlite3.OperationalError as e:
            raise enviador.Falla("buffer", None, "el buffer no pudo escribir: {}".format(e))""", """        try:
            filas = self.tabla.pendientes(self.lote_metricas)
            m = self.mandar_metricas(filas) if filas else 0
        except enviador.buf_mod.sqlite3.OperationalError as e:
            raise enviador.Falla("buffer", None, "el buffer no pudo escribir: {}".format(e))
        n, mas = Base.vuelta(self)""")
    print("  imagen/vigila/enviador_vigila.py manda «lo chiquito primero»")


def sin_ooo(_e: dict) -> None:
    s = PROMETHEUS.read_text()
    s2 = re.sub(r"^\s*out_of_order_time_window:.*\n", "", s, count=1, flags=re.M)
    if s2 == s:
        sys.exit("no encontré out_of_order_time_window en prometheus.yml")
    PROMETHEUS.write_text(s2)
    print("  mac/vigilancia/prometheus.yml quedó «con lo de fábrica»")


def fsync_por_muestra(_e: dict) -> None:
    cambiar(VIGIA, "if t >= self.proxima_ventana and self.muestras:", "if self.muestras:")
    print("  imagen/vigila/vigia.py guarda «sin esperar»")


FALLAS = {
    "hora-de-llegada": dict(
        tipo="entorno", titulo="El puente manda cada registro con la hora a la que LLEGÓ", aplicar=hora_de_llegada,
        historia="«La hora de la Jetson no es confiable (sin NTP, sin pila); la de la Mac sí. Que el puente use la hora de llegada y listo.» Alguien cambió una línea de mac/puente.py.",
        explica="mac/puente.py manda cada registro con «recibido» (cuando llegó a tu Mac) en lugar de hora_real (cuándo se midió). Con la red bien casi no se nota (llega a los segundos); con un corte de 2 h, las 120 muestras de esas 2 h se amontonan en el minuto en que volvió la red: la gráfica muestra un hueco y luego un pico que nunca pasó, el drift de esa hora sale con la hora equivocada, y si los datos son más viejos que la ventana del TSDB se rechazan. La hora de origen se reconstruye con el reloj monotónico de la Jetson (hora_mono) más el desfase de su arranque: el mínimo de recibido − hora_mono (lo que llegó más rápido). Se ve con python3 verificar.py hora. Arreglo: regresar «f[\"hora_real\"] = hora.hora_real(f, dm, \"boot_id\")» en Puente.vuelta, y reiniciar el puente."),
    "pull-a-la-jetson": dict(
        tipo="entorno", titulo="Prometheus hace scrape directo a la Jetson", aplicar=pull_a_la_jetson,
        historia="«¿Para qué el puente y el buffer? Prometheus sabe jalar las métricas de donde estén: que le pregunte a la Jetson cada 15 s.» Alguien agregó un job a mac/vigilancia/prometheus.yml.",
        explica="mac/vigilancia/prometheus.yml tiene un scrape_config a la IP de la Jetson. El modelo pull de Prometheus supone que el objetivo está siempre alcanzable: con la red caída, cada scrape falla y lo de ese rato NO EXISTE (nadie lo guardó: un scrape fallido es un hueco para siempre). Además la Jetson no tiene IP fija ni puertos abiertos hacia la Mac en la red de la bodega. Por eso aquí todo EMPUJA: la Jetson guarda cada registro en buffer.db (sobrevive a cortes de red y de luz), el enviador lo manda cuando puede, y el puente lo escribe en Prometheus con su hora de origen (remote write + out_of_order_time_window). Se ve con python3 verificar.py scripts. Arreglo: quitar el job jetson y bash mac/vigilancia.sh recargar."),
    "sin-inhibir": dict(
        tipo="entorno", titulo="Alertmanager ya no calla las alertas de modelo cuando la banda está en silencio", aplicar=sin_inhibir,
        historia="«La regla de inhibición es otra cosa que mantener; si algo falla, mejor que avise todo.» Alguien borró inhibit_rules de mac/vigilancia/alertmanager.yml.",
        explica="mac/vigilancia/alertmanager.yml perdió la inhibición: Silencio de una banda calla las alertas de familia modelo y equipo de ESA banda. Tus reglas ya traen la compuerta en PromQL («unless on(banda) …»), y promtool la prueba; la inhibición es la segunda capa: cubre las alertas que alguien agregue mañana sin compuerta, y las que llegan de otra fuente. Sin ella, cuando se cae la red llegan juntas Silencio + ImagenesCambiaron + RelojMal…: quien está de turno ve 5 alertas y busca 5 problemas, cuando es UNO (la red). Es la fatiga de alertas: las que gritan de más se dejan de leer. Se ve con python3 verificar.py reglas. Arreglo: regresar el bloque inhibit_rules (source_matchers alertname=\"Silencio\", target_matchers familia=~\"modelo|equipo\", equal [banda]) y bash mac/vigilancia.sh recargar."),
    "sin-minimo": dict(
        tipo="entorno", titulo="El drift se calcula con cualquier número de productos", aplicar=sin_minimo,
        historia="«Esperar 400 productos para decir algo es lento; con unos cuantos ya se ve si cambió.» Alguien bajó DRIFT_MIN_N en caso.env.",
        explica="caso.env dice DRIFT_MIN_N=3. El PSI con 16 bins y pocos productos sale alto por puro azar: sin ningún cambio vale en promedio ≈ (B − 1)(1/n + 1/m) (la aproximación chi-cuadrada de la divergencia), ≈ 0.5 con 30 productos y ≈ 0.04 con 400; con 3 productos casi todos los bins quedan vacíos y el PSI sale enorme. Con 3 productos, cada hora de poco movimiento (el arranque del turno, la comida) dispara ImagenesCambiaron: una falsa alarma que enseña a ignorar la alerta. Con menos de DRIFT_MIN_N el estado es «sin datos», nunca «sin drift» y nunca «alerta». Se ve con python3 verificar.py mundo (y drift). Arreglo: regresar DRIFT_MIN_N=400."),
    "medidas-distintas": dict(
        tipo="entorno", titulo="La Jetson calcula el gris con otros pesos que la referencia", aplicar=medidas_distintas,
        historia="«Los pesos 0.299/0.587/0.114 son de la tele de los años 50; un promedio simple es más honesto.» Alguien cambió el gris en imagen/vigila/medidas.py.",
        explica="imagen/vigila/medidas.py ahora promedia R, G y B por igual. La referencia (la de la estación 4 y la de campo) se midió con BT.601: el brillo de la Jetson ya no es el mismo número que el de la referencia, y el PSI de brillo sube SIN que cambie nada en la banda (un producto verde da otro brillo). Las dos medidas tienen que ser EXACTAMENTE el mismo código: por eso medidas.py vive en la imagen y tu referencia.py la importa, y referencia.json guarda su sha256. Es el «training-serving skew» (Google, Rules of ML, regla 29): el preprocesado del entrenamiento y el de producción divergen y el modelo (o el monitor) ve otra cosa. Se ve con python3 verificar.py referencia. Arreglo: regresar «g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])»; reconstruye la imagen."),
    "metricas-antes": dict(
        tipo="entorno", titulo="El enviador manda las métricas antes que los eventos", aplicar=metricas_antes,
        historia="«Las métricas son chiquitas (1 KB por minuto); que salgan primero y el tablero siempre está al día.» Alguien movió una línea en imagen/vigila/enviador_vigila.py.",
        explica="imagen/vigila/enviador_vigila.py manda las métricas ANTES que los eventos y las fotos. Al volver la red con un día de atraso son 8 lotes de métricas contra 1,152 de eventos: con una red mala (la de la bodega), el tiempo se va en lo que menos importa, y si se vuelve a caer, lo que quedó sin mandar son las decisiones de la banda (lo que la estación 6 promete no perder). Las métricas sirven para vigilar; los eventos SON el trabajo. Mismo orden en el disco: con el disco lleno se sacrifican métricas (primero adelgazando), nunca eventos sin mandar. Se ve con python3 verificar.py registro. Arreglo: regresar «n, mas = Base.vuelta(self)» al principio de vuelta(); reconstruye la imagen."),
    "sin-ooo": dict(
        tipo="entorno", titulo="Prometheus ya no acepta datos atrasados", aplicar=sin_ooo,
        historia="«out_of_order_time_window es una opción experimental; mejor Prometheus como viene de fábrica.» Alguien la quitó de mac/vigilancia/prometheus.yml.",
        explica="mac/vigilancia/prometheus.yml perdió storage.tsdb.out_of_order_time_window. Sin ella, Prometheus solo acepta muestras más nuevas que la última de cada serie (y no más viejas que ≈ 1 h de la cabeza del TSDB): lo que llega tarde después de un corte de red se rechaza entero (remote write responde 400 «out of bounds» y el puente lo cuenta en dojo_puente_rechazadas_total). El hueco del corte queda para siempre, aunque los datos estuvieron a salvo en buffer.db todo el tiempo. Con la ventana (7 d: OOO_VENTANA de caso.env) se aceptan con su hora de origen. Se ve con python3 verificar.py vigila. Arreglo: regresar «out_of_order_time_window: 7d» bajo storage.tsdb y bash mac/vigilancia.sh recargar (y revisar /api/v1/status/config)."),
    "fsync-por-muestra": dict(
        tipo="entorno", titulo="El vigía guarda cada muestra en lugar de un registro por minuto", aplicar=fsync_por_muestra,
        historia="«Si el vigía junta 6 muestras antes de guardar y se va la luz, se pierden hasta 59 s. Que guarde cada muestra al momento.» Alguien cambió la condición de guardar en imagen/vigila/vigia.py.",
        explica="imagen/vigila/vigia.py guarda en buffer.db en CADA muestra (cada 10 s) en vez de un registro por ventana (60 s). Cada guardado es un commit con synchronous=FULL: WAL + fsync. Medido en la Mac: ≈ 19 KB escritos por commit; 8,640 al día son ≈ 166 MB/día contra 27.7, y la microSD de la Jetson tiene ciclos de escritura contados (la estación 6 ya escribe ≈ 1 GB/día de eventos). Perder hasta 59 s de métricas en un corte de luz es aceptable: el registro siguiente dice que hubo un corte (otro boot_id) y huecos.py lo explica. Se ve con python3 verificar.py registro. Arreglo: regresar «if t >= self.proxima_ventana and self.muestras:»; reconstruye la imagen."),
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
