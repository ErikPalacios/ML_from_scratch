"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C, H = "mundo/estado.json", "pipeline/config.toml", "pipeline/datos_generados/calibracion.json"
FALLAS = {
    "camara-golpeada": dict(
        tipo="mundo", check="bloque", toca=[E], titulo="Un golpe movió la cámara: medio grado de más y un grado de lado", aplicar=lambda t: t.mundo(angulo_extra=0.5, ladeo=1.0),
        parche="Calibraste, y hoy vuelve a medir bien, pero la cámara sigue fuera de su marca y con el soporte flojo. Regrésala con uv run correr.py manos camara y calibra otra vez, en ese orden.",
        historia="En el cambio de rollo de la banda alguien se apoyó en la celda. Nadie anotó nada. Las piezas siguen saliendo igual que ayer: las buenas pasan y las malas se apartan. Lo único raro es que el bloque de la mañana no dio lo de siempre.",
        explica="La cámara quedó medio grado más inclinada y un grado de lado, y la calibración guardada es de antes del golpe. Medio grado cambia lo que vale cada fila: el bloque de 3 mm mide 3.037. El grado de lado inclina todo lo que ve: una placa plana sale 1.8 mm más baja de un lado. Pero ningún veredicto cambia, porque enderezar() le quita la inclinación a cada placa antes de medir. Por eso las piezas no la delatan: la delatan el bloque y la nube chueca en el visor. Se regresa la cámara a su marca y se aprieta. En una celda de verdad, además, se vuelve a calibrar: nadie la regresa a la centésima de grado."),
    "calibracion-ajena": dict(
        tipo="infra", check="bloque", toca=[H], titulo="La calibración es de otra cámara", aplicar=lambda t: t.copia(H, "mundo/otra_celda.json"),
        historia="Se cambió la computadora de la celda. Copiaron los archivos y arrancó a la primera, sin un solo error. Los cordones de hoy salen un poco más altos que los de ayer. Nadie tocó la cámara.",
        explica="El archivo de calibración es de otra celda, donde la cámara está a 33 grados y no a 35. Es una matriz válida, así que nada truena; solo mide mal: el bloque de 3 mm sale de 3.157 y el cordón de 1.56, de 1.64. La propia matriz lo cuenta: de ella sale a qué ángulo estaba la cámara que se calibró. Se calibra otra vez, aquí. Para que no se repita, el archivo debería decir de qué cámara es, con su número de serie, y el programa negarse a usar el de otra."),
    "nivel-d": dict(
        tipo="config", check="plano", toca=[C], titulo="La norma quedó en nivel D", aplicar=lambda t: t.config("calidad.nivel", "D"),
        historia="El viernes había que sacar un pedido y se estaban apartando muchas piezas. Desde entonces casi no se aparta ninguna, y todos están contentos. El lunes llamó el cliente: recibió tres cordones mordidos.",
        explica="Alguien bajó el nivel de C a D en config.toml. D es el que más perdona: el socavado sube de 0.5 a 1.0 mm y el poro de 1.2 a 1.8. Tu programa mide igual de bien que antes; lo que cambió es contra qué compara. El nivel lo pide el plano de la pieza, no quien tiene prisa. Se regresa a C, y las piezas de esos días se vuelven a revisar."),
    "sin-guarda": dict(
        tipo="config", check="lote", toca=[C], titulo="Se quitó la guarda", aplicar=lambda t: t.config("calidad.incertidumbre", 0),
        historia="En producción se quejaron de que la máquina apartaba piezas que cumplen la norma. Al otro día ya no las apartaba. Con el cliente, una de ellas midió 0.51.",
        explica="La guarda es lo que se le resta al límite porque el medidor también se equivoca. Con ella, se rechaza el socavado que pasa de 0.45; con 0 mm, una pieza de 0.47 pasa, a tres centésimas del límite. Si tu medidor se equivoca 0.05, esa pieza puede ser de 0.52. No es ser exagerado: es saber que tu número también tiene duda. Se regresa a 0.05."),
    "placa-gruesa": dict(
        tipo="config", check="plano", toca=[C], titulo="El espesor quedó en 10 mm y la placa es de 6", aplicar=lambda t: t.config("pieza.espesor", 10.0),
        historia="Ayer se corrió otro producto y hoy regresó el de siempre. Las mordidas se siguen apartando. Pero en la revisión a mano alguien encontró un poro que se ve a simple vista, en una pieza que pasó.",
        explica="El espesor sigue en 10 mm, el del producto de ayer. El límite del poro es 0.2 veces el espesor: con 10 da 2.0 mm y el de 1.70 pasa; con 6 da 1.2. El socavado no se movió porque ya estaba en su tope de 0.5 con las dos placas: por eso solo fallan los poros, y confunde. Se regresa a 6. Lo que cambia con cada producto debería venir de la orden de trabajo, no de la memoria de alguien."),
    "ojos-cerrados": dict(
        tipo="config", check="lote", toca=[C], titulo="Se apagó el «no pude ver la orilla»", aplicar=lambda t: t.config("calidad.pie_max", 1.0),
        historia="Había piezas con humo pegado junto al cordón, y la máquina las mandaba a revisión a cada rato. Alguien encontró cómo hacer que dejara de molestar. Hoy no hubo una sola «sin medida».",
        explica="pie_max dice qué parte de la orilla puede quedar sin verse. En 1.0 se acepta no ver nada: la pieza del hollín trae una mordida de 0.9 mm justo debajo de la mancha, el programa no la vio, y salió OK. No mintió la medida: dijo 0.01 porque ahí no había puntos. «No la vi» y «está sana» no son lo mismo. Se regresa a 0.15, y se limpia el hollín antes de medir."),
}
