"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C = "mundo/estado.json", "pipeline/config.toml"
FALLAS = {
    "lampara-vieja": dict(
        tipo="mundo", check="luz", toca=[E], titulo="La lámpara de atrás ya casi no alumbra", aplicar=lambda t: t.mundo(luz=0.1),
        historia="La celda lleva dos años sin mantenimiento. Desde ayer el medidor contesta «no sé» en casi todo.",
        explica="A la foto le llega la décima parte de la luz: el contraste baja de 192 a menos de 30 niveles y bordes() prefiere decir nan. Se cambia la lámpara. Subir la exposición diez veces parece arreglarlo, pero trae borrón."),
    "vidrio-sucio": dict(
        tipo="mundo", check="placas", toca=[E], titulo="Una mancha en el vidrio de la lámpara", aplicar=lambda t: t.mundo(mugre=[[60, 30]]),
        historia="Alguien puso la mano donde no debía. La luz se ve bien, y aun así no sale ninguna medida.",
        explica="La mancha es otra cosa oscura sobre fondo claro: cada renglón tiene cuatro orillas y bordes() no adivina cuáles son. La luz promedio no cambió, por eso el check «luz» no la ve. Se limpia el vidrio."),
    "foto-quemada": dict(
        tipo="config", check="luz", toca=[C], titulo="La exposición quedó en 1,000 µs", aplicar=lambda t: t.config("optica.exposicion", 1000),
        historia="«Se veía oscuro en la pantalla», dijo el del turno de la noche, y le subió a la exposición.",
        explica="Entra diez veces más luz de la que cabe: el fondo se llena y la mitad entre claro y oscuro ya no cae en la orilla de verdad. La medida sale, pero corrida, y además con borrón. La exposición regresa a 100 µs en config.toml."),
    "exposicion-larga": dict(
        tipo="config", check="nitidez", toca=[E, C], titulo="Lámpara débil, y alguien la compensó con 2,000 µs de exposición", aplicar=lambda t: (t.mundo(luz=0.05), t.config("optica.exposicion", 2000)),
        historia="La lámpara estaba fallando y alguien lo resolvió desde la computadora. La foto se ve perfecta.",
        explica="La luz quedó igual que antes, pero ahora la placa avanza 0.2 mm durante la foto: 4.2 píxeles de borrón. A contraluz el ancho casi no cambia, porque se borran parejas las dos orillas; en cualquier otra medida sí. Son dos arreglos: lámpara nueva y 100 µs."),
    "camara-movida": dict(
        tipo="mundo", check="camara", toca=[E], titulo="La cámara quedó más lejos", aplicar=lambda t: t.mundo(campo_real=70.0),
        historia="El sábado limpiaron la celda y movieron «tantito» el soporte. El medidor sigue dando buenas medidas.",
        explica="Ahora caben 70 mm en la foto en vez de 68. Como la escala se saca con el bloque en cada arranque, las placas salen bien, pero la celda ya no es la que se diseñó. Se regresa la cámara a su marca. Con una escala guardada de ayer, todo saldría 2.9 % chico."),
    "otro-bloque": dict(
        tipo="mundo", check="placas", toca=[E], titulo="El bloque patrón no era el de 40 mm", aplicar=lambda t: t.mundo(bloque_real=38.0),
        historia="El bloque no estaba en su lugar. Alguien encontró otro igualito en el cajón y calibró con él.",
        explica="El bloque mide 38 mm y el programa cree que mide 40: toda medida sale 5.3 % grande. El programa no tiene cómo notarlo solo; lo delatan las placas certificadas y la escala de diseño. Un patrón se usa con su número de serie y su certificado."),
}
