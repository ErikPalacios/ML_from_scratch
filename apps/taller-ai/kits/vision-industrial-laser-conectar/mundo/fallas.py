"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C = "mundo/estado.json", "pipeline/config.toml"
FALLAS = {
    "por-reloj": dict(
        tipo="mundo", check="disparo", toca=[E], titulo="La cámara dispara por tiempo y la banda va más rápido", aplicar=lambda t: t.mundo(reloj=True, velocidad=120.0),
        parche="La pieza vuelve a medir 300, pero la cámara sigue tomando 1,000 fotos por segundo, vaya como vaya la banda. Compruébalo: uv run correr.py banda --velocidad 120. El día que la banda cambie, vuelve la falla.",
        historia="Ayer vino alguien a cambiar la cámara y dejó todo andando. Hoy producción subió un poco la banda, dentro de lo que la cámara aguanta. Desde entonces ninguna pieza sale con medida, y las tres que revisaron a mano estaban bien.",
        explica="La cámara nueva venía de fábrica en modo libre: toma 1,000 fotos por segundo, vaya como vaya la banda. A 100 mm/s nadie lo notaba, porque tocaba justo una cada 0.1 mm. A 120, cada foto vale 0.12 mm y tu programa sigue creyendo que vale 0.1: la pieza de 300 le mide 250. No se perdió ni un disparo, y por eso el contador de perdidos no dice nada. La pista está en las fotos por segundo: con encoder habrían subido a 1,200. Se conecta el disparo al encoder. Bajar la banda a 100 también daría 300 mm, pero escondería la falla hasta el próximo cambio de velocidad."),
    "banda-rapida": dict(
        tipo="mundo", check="disparo", toca=[E], titulo="La banda va a 150 mm/s y la cámara no alcanza", aplicar=lambda t: t.mundo(velocidad=150.0),
        historia="Hay un pedido urgente y producción quiere sacar más piezas por hora. Desde ese cambio, la máquina las aparta todas.",
        explica="A 150 mm/s llega un pulso cada 0.67 milisegundos, y la cámara necesita 0.82 para tomar una foto y quedar libre. El pulso que llega antes de tiempo se ignora: hay foto de uno sí y uno no, y la pieza mide la mitad. Aquí los perdidos sí lo cuentan, 1,500, y van parejos. La banda regresa a 100. Si de verdad hace falta ir a 150, el camino es otro: programar el encoder a un pulso cada 0.15 mm, decírselo al programa y también al PLC, que con ese encoder sabe cuándo empujar, y aceptar que un poro chico se verá con menos fotos."),
    "rueda-gastada": dict(
        tipo="mundo", check="disparo", toca=[E], titulo="La rueda del encoder se gastó 1.5 %", aplicar=lambda t: t.mundo(rueda=0.985),
        historia="Nadie movió nada. Hace meses el largo salía en 300, luego en 301, y esta semana ya no pasa ninguna. Las piezas miden lo mismo que siempre.",
        explica="La rueda mide el avance de la banda girando sobre ella. Con el roce se hizo más chica: ahora da una vuelta en 295.5 mm y no en 300. Cada pulso vale 0.0985 mm, tu programa cree que vale 0.1, y la pieza sale de 304.6. No se perdió nada: hay fotos de más, no de menos. Se cambia la rueda. Lo que la delata a tiempo es la métrica largo_mm: subió poquito a poquito durante meses. Una pieza corta la esconde: con 60 mm el error es de 0.9 y cabe en la tolerancia."),
    "cable-de-red": dict(
        tipo="mundo", check="disparo", toca=[E], titulo="El cable de red de la cámara pierde fotos", aplicar=lambda t: t.mundo(se_pierden=0.02),
        historia="Pusieron una soldadora nueva y su cable de corriente pasa junto a los de la celda. Todas las piezas se apartan. El largo sale cerca del bueno, pero cambia de una pieza a otra.",
        explica="Dos de cada cien fotos se pierden entre la cámara y la computadora. Las que faltan no llevan orden: caen donde cae el ruido. Por eso el largo queda corto por poco, unos 294, y no a la mitad. La cámara sí disparó todas; se perdieron en el camino. Se cambia el cable por uno blindado y se aleja del de la soldadora. El programa hizo bien en no medir: si falta una foto, todo lo que sigue está corrido, y nadie sabe si en ese pedazo había un poro."),
    "puerto-ajeno": dict(
        tipo="config", check="conexion", toca=[C], titulo="El puerto del PLC quedó en 5503", aplicar=lambda t: t.config("plc.puerto", 5503),
        historia="Se copió la configuración de la celda de al lado. El programa está prendido, no se queja de la cámara ni del láser, y la banda no se mueve. En la pantalla de la máquina hay una luz roja.",
        explica="El PLC contesta en el 5502 y tu programa toca en el 5503, donde no hay nadie. Como nunca llegó un latido, el PLC da a la visión por muerta y no suelta la banda: hizo lo que debe. Reintentar no lo arregla, porque la dirección está mal y mañana estará igual de mal. Se corrige plc.puerto en config.toml. En la bitácora se distingue rápido: una red que se corta conecta a ratos; una dirección equivocada, nunca."),
    "plazo-corto": dict(
        tipo="mundo", check="turno", toca=[E], titulo="El PLC espera solo 0.3 segundos", aplicar=lambda t: t.mundo(plazo=0.3),
        historia="Vinieron a cambiarle algo al programa del PLC. En la tanda de prueba, ninguna de las cuatro piezas pasó. En tu archivo dice que dos eran buenas.",
        explica="La pieza de prueba tarda 0.6 segundos nada más en pasar bajo el láser, y el PLC ya no espera ni eso: cierra el trato, anota que nadie contestó y la aparta. Tu respuesta llega después, correcta y sin nadie que la lea. Cada programa, por su lado, trabaja bien. Lo que se rompió es el trato entre los dos, y por eso hay que ver las dos bitácoras juntas. El plazo se calcula con la banda: 550 mm a 100 mm/s son 5.5 segundos."),
}
