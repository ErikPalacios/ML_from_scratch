"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C = "mundo/estado.json", "pipeline/config.toml"
FALLAS = {
    "lampara-vieja": dict(
        tipo="mundo", check="luz", toca=[E], titulo="La lámpara de atrás ya casi no alumbra", aplicar=lambda t: t.mundo(luz=0.1),
        historia="La celda lleva dos años sin mantenimiento. El medidor se fue poniendo delicado, y desde ayer contesta «no sé» en todo.",
        explica="A la foto le llega la décima parte de la luz: el contraste baja de 192 a menos de 30 niveles y bordes() prefiere decir nan. Se cambia la lámpara. Subir la exposición diez veces parece arreglarlo, pero trae borrón."),
    "vidrio-sucio": dict(
        tipo="mundo", check="placas", toca=[E], titulo="Una mancha en el vidrio de la lámpara", aplicar=lambda t: t.mundo(mugre=[[60, 30]]),
        historia="Ayer en la noche cambiaron un sensor de la banda. Hoy el medidor no da una sola medida, y nadie tocó el programa.",
        explica="La mancha es otra cosa oscura sobre fondo claro: cada renglón tiene cuatro orillas y bordes() no adivina cuáles son. Ni el bloque se deja medir, así que tampoco hay escala. La luz promedio no cambió, por eso el check «luz» no la ve; «orillas del bloque», en el medidor, sí: cruza cuatro veces. Se limpia el vidrio."),
    "foto-quemada": dict(
        tipo="config", check="luz", toca=[C], titulo="La exposición quedó en 1,000 µs", aplicar=lambda t: t.config("optica.exposicion", 1000),
        historia="Dos placas que calidad había aprobado con el calibrador, aquí salieron grandes. El de la noche dice que la pantalla «ya se ve mejor».",
        explica="Entra diez veces más luz: el fondo se llena y la mitad entre claro y oscuro ya no cae en la orilla de verdad. Todo se ve unos 3 píxeles más angosto. En el bloque de 40 mm eso pesa más que en una placa de 50: la escala sale grande de más, y las placas también, unas 50 µm. Además hay borrón. La exposición regresa a 100 µs en config.toml."),
    "exposicion-larga": dict(
        tipo="config", check="nitidez", toca=[E, C], titulo="Lámpara débil, y alguien la compensó con 2,000 µs de exposición", aplicar=lambda t: (t.mundo(luz=0.05), t.config("optica.exposicion", 2000)),
        historia="Los anchos salen bien y la foto tiene buen contraste. Pero en la misma foto ya nadie distingue el barreno más chico de la placa.",
        explica="La luz quedó igual que antes, pero ahora la placa avanza 0.2 mm durante la foto: 4.2 píxeles de borrón. A contraluz el ancho casi no cambia, porque se borran parejas las dos orillas; un barreno chico o una ranura angosta sí se pierden. Son dos arreglos: lámpara nueva y 100 µs."),
    "camara-movida": dict(
        tipo="mundo", check="camara", toca=[E], titulo="La cámara quedó más lejos", aplicar=lambda t: t.mundo(campo_real=70.0),
        historia="El sábado limpiaron la celda. El lunes todo mide bien, pero la foto de hoy y la del viernes no se ven iguales, y el cliente pidió saber por qué.",
        explica="Ahora caben 70 mm en la foto en vez de 68. Como la escala se saca con el bloque en cada arranque, las placas salen bien, pero la celda ya no es la que se diseñó. Se regresa la cámara a su marca. Con una escala guardada de ayer, todo saldría 2.9 % chico."),
    "otro-bloque": dict(
        tipo="mundo", check="placas", toca=[E], titulo="El bloque patrón no era el de 40 mm", aplicar=lambda t: t.mundo(bloque_real=38.0),
        historia="El cliente regresó un lote: dice que las placas vienen angostas. Aquí todas midieron 50 y fracción, y el medidor se calibró en la mañana, como siempre.",
        explica="El bloque mide 38 mm y el programa cree que mide 40: toda medida sale 5.3 % grande. El programa no tiene cómo notarlo solo; lo delatan las placas certificadas y la escala de diseño. Un patrón se usa con su número de serie y su certificado."),
}
