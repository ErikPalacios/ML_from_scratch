"""SPOILERS. Las seis fallas de la estación y las sorpresas del examen. Las usan romper.py y examen.py; léelas después de resolverlas."""
import re
from pathlib import Path

E, A = "mundo/estado.json", "instalacion/datos/arranque.json"
CAL, ACT = "pipeline/datos_generados/calibracion.json", "instalacion/actual"
UNIDAD = "despliegue/vision-soldadura.service"


def _sin_reinicio(t):
    """La versión nueva trae un archivo de servicio que ya no levanta al programa."""
    texto = (Path(__file__).resolve().parent.parent / "instalacion" / "actual" / UNIDAD).read_text()
    viejo = re.search(r"\nRestart\s*=[^\n]*\n", texto)[0]
    t.version(UNIDAD, viejo, "\nRestart=no\n")


def _no_arranca(t):
    t.version("planta.py", 'cfg["plc"]["host"]', 'cfg["plc"]["direccion"]')


FALLAS = {
    "ventana-sucia": dict(
        tipo="mundo", check="revision", toca=[E, A, CAL], titulo="La ventana de la cámara está llena de humo de soldadura", aplicar=lambda t: t.mundo(vidrio=0.1),
        historia="Desde ayer la máquina aparta casi todo. Producción dice que el programa se volvió loco, porque tres piezas que apartó estaban bien. Alguien propone aflojar los límites mientras tanto.",
        explica="A la cámara le llega una décima parte de la luz. La línea se ve tan débil que en las orillas del cordón ya no hay pico que encontrar: el socavado de la pieza maestra sale de 0.27 y su certificado dice 0.40. El programa hizo bien en no aprobar piezas que no vio. El láser da toda su luz, y eso lo dijo el medidor de potencia: entonces se queda en el camino, en la ventana. Se limpia y se vuelve a hacer la revisión. La habría avisado antes la métrica del brillo: baja un poco cada día."),
    "camara-movida": dict(
        tipo="mundo", check="revision", toca=[E, A, CAL], titulo="Alguien se recargó en la cámara y la giró medio grado", aplicar=lambda t: t.mundo(angulo_extra=0.5),
        parche="Calibraste, y hoy vuelve a medir bien, pero la cámara sigue fuera de su marca y con el soporte flojo. Regrésala con uv run correr.py manos camara, calibra otra vez y repite la revisión, en ese orden.",
        historia="Ayer hubo mantenimiento junto a la celda. Hoy todo trabaja: la banda anda, las piezas pasan y ninguna métrica se movió.",
        explica="La cámara quedó medio grado más inclinada. Las alturas salen 1.2 % más grandes: el bloque de 3 mm mide 3.037. Ninguna pieza cambió de lado, así que el día en verde no lo delata, y por eso existe la revisión: solo se descubre midiendo algo de medida conocida. Se regresa la cámara a su marca y se calibra otra vez, porque a mano nunca queda exactamente donde estaba. Lo habría evitado un soporte con pernos guía y una marca de pintura en los tornillos."),
    "laser-viejo": dict(
        tipo="mundo", check="deriva", toca=[E, A, CAL], titulo="El láser perdió la cuarta parte de su luz", aplicar=lambda t: t.mundo(luz=0.75),
        parche="La alarma se apagó, pero el láser sigue dando tres cuartas partes de su luz. Si moviste la referencia, ahora nadie va a ver cuando baje más.",  # lo que pasa con revision --entrega
        historia="Todo pasa. La revisión de la mañana salió bien, nadie se ha quejado y la máquina no aparta nada de más.",
        explica="El brillo bajó de 102 a 77. Todavía alcanza para medir bien, y por eso la revisión pasa: ella pregunta si hoy se puede medir, no si mañana se va a poder. Eso lo contesta la tendencia, contra el brillo del día de la entrega. La ventana está limpia y el medidor de potencia da 75 %: es el láser. Se cambia con la línea en descanso, con calma, y no el día que ya no se ve la línea."),
    "revision-vencida": dict(
        tipo="infra", check="lista", toca=[A], titulo="La revisión tiene 27 horas y nadie hizo la de hoy", aplicar=lambda t: t.dato(A, "hora", lambda h: h - 27 * 3600),
        historia="La banda no arranca. El programa está prendido, late, y nadie tocó nada desde ayer. La persona que hacía la revisión no vino hoy.",
        explica="La revisión vale 26 horas y ésta tiene 27. El programa sigue vivo y late, pero dice que no está listo, así que el PLC no le manda piezas. No es una avería: es tu regla, haciendo su trabajo. Nadie sabe hoy si el medidor mide bien. Se hace la revisión, con el bloque y la maestra, y queda lista sola. Cambiar la hora del archivo también la destraba, y es firmar algo que nadie midió."),
    "version-mala": dict(
        tipo="infra", check="version", toca=[ACT], titulo="Entró la v3, que truena al arrancar", aplicar=_no_arranca,
        historia="Anoche alguien instaló una versión nueva, «con un cambio chiquito». La banda no se mueve y la luz está roja.",
        explica="La v3 busca en la configuración un dato que se llama distinto, y muere con un KeyError al segundo de empezar. Linux la vuelve a levantar una y otra vez, y siempre muere igual: reintentar no arregla un error del programa. No se corrige en la línea, a las prisas. Se apunta el enlace a la v2, que ayer trabajaba, y la v3 se arregla en otro lado. Se habría evitado arrancándola una vez, contra un PLC de mentiras, antes de ponerla a correr: es justo lo que hace la revisión «version»."),
    "servicio-a-medias": dict(
        tipo="infra", check="version", toca=[ACT], titulo="La versión nueva no se levanta si muere", aplicar=_sin_reinicio,
        historia="La versión nueva mide bien; la probaron toda la mañana. Después de comer, la computadora se quedó sin memoria un instante y la banda se detuvo. Nadie volvió a tocar nada, y sigue detenida.",
        explica="En el archivo de servicio de la v3 dice Restart=no. El programa es el mismo y mide igual, así que probarlo un rato no enseña nada: el defecto solo se ve el día que muere. En la bitácora falta un renglón, el de «Scheduled restart job». Se regresa a la versión anterior. Se habría evitado matando el programa a propósito antes de entregarlo."),
}

# ---------------------------------------------------------------- el examen: uv run correr.py examen
CAUSAS = {
    "ventana": "la ventana de la cámara está sucia",
    "laser": "el láser está perdiendo su luz",
    "camara": "la cámara se movió",
    "banda": "la banda va más rápido de lo que la cámara alcanza",
    "cable": "se pierden fotos entre la cámara y la computadora",
    "revision": "la revisión de la mañana ya no vale",
    "version": "la versión instalada truena al arrancar",
    "servicio": "la versión instalada no se levanta sola si muere",
}
SORPRESAS = {
    "ventana-mucho": dict(causa="ventana", aplicar=lambda t: t.mundo(vidrio=0.12), explica=FALLAS["ventana-sucia"]["explica"]),
    "ventana-poco": dict(causa="ventana", aplicar=lambda t: t.mundo(vidrio=0.7),
                         explica="El brillo bajó casi una tercera parte y todo sigue pasando. En la foto, una ventana sucia y un láser cansado se ven igual: solo los separa medir la luz a la salida del láser. Daba el 100 %, así que se quedaba en el vidrio. Quien cambia el láser sin medir gasta en uno nuevo y se queda con el mismo problema."),
    "laser": dict(causa="laser", aplicar=lambda t: t.mundo(luz=0.72), explica="El brillo bajó más de una cuarta parte y todo sigue pasando. El medidor de potencia dice que el láser ya da solo el 72 %. La ventana no tenía la culpa. Se cambia con la línea en descanso."),
    "camara-abajo": dict(causa="camara", aplicar=lambda t: t.mundo(angulo_extra=-0.6), explica="Todo pasaba y ninguna métrica se movió. Solo el bloque de 3 mm lo dijo: midió de menos. Por eso la revisión se hace todos los días, aunque nada se vea mal."),
    "camara-arriba": dict(causa="camara", aplicar=lambda t: t.mundo(angulo_extra=0.7), explica="Todo pasaba y ninguna métrica se movió. Solo el bloque de 3 mm lo dijo: midió de más. Por eso la revisión se hace todos los días, aunque nada se vea mal."),
    "banda": dict(causa="banda", aplicar=lambda t: t.mundo(velocidad=150.0),
                  explica="A 150 mm/s la cámara pierde un disparo sí y uno no: 1,500 por pieza, y la pieza mide la mitad. El brillo también bajó, y era un engaño: la mitad de las fotos de la pieza no llegó, y en la mediana ganó la banda vacía. Cuando varias métricas se mueven juntas, busca la causa que las explica a todas."),
    "cable": dict(causa="cable", aplicar=lambda t: t.mundo(se_pierden=0.02), explica="Faltan unas dos fotos de cada cien. La pieza sale corta por poco, y no a la mitad: por eso no es la banda. Alguna luz llega, el láser está bien y la versión es la de siempre. Se cambia el cable y se aleja de los de corriente."),
    "revision": dict(causa="revision", aplicar=lambda t: t.dato(A, "hora", lambda h: h - 30 * 3600), explica=FALLAS["revision-vencida"]["explica"].replace("tiene 27", "tiene más de 30")),
    "version": dict(causa="version", aplicar=_no_arranca, explica=FALLAS["version-mala"]["explica"]),
    "servicio": dict(causa="servicio", aplicar=_sin_reinicio, explica=FALLAS["servicio-a-medias"]["explica"]),
}
