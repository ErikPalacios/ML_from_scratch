"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C = "mundo/estado.json", "pipeline/config.toml"
FALLAS = {
    "cable-suelto": dict(
        tipo="mundo", check="turno", toca=[E], titulo="El cable de la cámara se suelta a media pieza", aplicar=lambda t: t.mundo(se_corta_en=2),
        historia="Desde que pusieron una máquina nueva junto a la banda, no pasa ni una placa. El arranque sale limpio, y la pantalla de la cámara se ve bien cuando la banda está quieta.",
        explica="De cinco fotos llegan dos y luego nada: el conector se afloja con la vibración. Tu programa hizo lo correcto: esperó medio segundo, dijo SIN MEDIDA y siguió vivo. Las placas se apartan aunque estén buenas, y eso es lo que se quiere cuando nadie las midió. Se conecta el cable y se aprietan sus tornillos."),
    "lampara": dict(
        tipo="mundo", check="turno", toca=[E], titulo="La lámpara de atrás ya casi no alumbra", aplicar=lambda t: t.mundo(luz=0.1),
        historia="Después del corte de luz de anoche el servicio ya no quiso arrancar. El PLC está prendido, la red contesta y la banda no se mueve.",
        explica="El servicio saca la escala con el bloque antes de conectarse. Con la décima parte de la luz, el bloque no se deja medir y el programa se detiene ahí. No llegó a hablar con el PLC, por eso nadie late y la banda no anda. El corte de luz no tocó ni tu programa ni la red: la lámpara ya era vieja, y al volver a prender quedó así. Se cambia la lámpara."),
    "otro-bloque": dict(
        tipo="mundo", check="turno", toca=[E], titulo="El bloque patrón no era el de 40 mm", aplicar=lambda t: t.mundo(bloque_real=38.0),
        historia="Hoy ninguna placa pasa, y calidad dice que con el calibrador están perfectas. El servicio arrancó sin quejarse.",
        explica="El bloque mide 38 mm y el programa cree que mide 40: todo sale 5.3 % grande y las placas buenas se rechazan. Aquí sí hay medida, por eso dice NG y no SIN MEDIDA: el programa está seguro de un número equivocado. Se pone el bloque del certificado."),
    "plazo-corto": dict(
        tipo="mundo", check="turno", toca=[E], titulo="El PLC espera solo 0.2 segundos", aplicar=lambda t: t.mundo(plazo=0.2),
        historia="Anoche alguien le hizo ajustes a la máquina para que la línea fuera más rápida. Hoy el empujador tira todas las placas, y en tu bitácora casi todas dicen OK.",
        explica="Medir cinco fotos toma unos 0.3 segundos y ahora el PLC solo espera 0.2. Cuando tu respuesta llega, la pieza ya está apartada. Cada lado, por separado, trabaja bien: lo que se rompió es el trato entre los dos. El plazo del PLC regresa a 2 segundos, y los tiempos se acuerdan por escrito."),
    "puerto-ajeno": dict(
        tipo="config", check="conexion", toca=[C], titulo="El puerto del PLC quedó en 5021", aplicar=lambda t: t.config("plc.puerto", 5021),
        historia="Copiaron la configuración de otra línea para ahorrar tiempo. El servicio está prendido y dice que lo vuelve a intentar, una y otra vez, desde hace una hora.",
        explica="El PLC contesta en el 5020 y el servicio toca en el 5021, donde no hay nadie. Reintentar sirve para una red que se corta un rato, no para una dirección equivocada: por eso la bitácora repite lo mismo para siempre. Se corrige plc.puerto en config.toml."),
    "tolerancia-abierta": dict(
        tipo="config", check="turno", toca=[C], titulo="La tolerancia quedó en 0.5 mm", aplicar=lambda t: t.config("pieza.tolerancia_ancho", 0.5),
        historia="Es el mejor día de la línea: no se ha apartado una sola placa. Pero el cliente acaba de regresar tres porque no entran en su lugar.",
        explica="Alguien abrió la tolerancia de 0.20 a 0.5 mm y ahora la placa de 50.40 pasa. Nada truena y nada sale en rojo en la máquina: es la peor de las seis. Se regresa a 0.20, que es la del plano. Lo que la descubre es una placa mala conocida, que se pasa cada cierto tiempo para ver si el sistema todavía la aparta."),
}
