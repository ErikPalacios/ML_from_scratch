"""SPOILERS. Las seis fallas de la estación. Las usa romper.py; léelas después de resolverlas."""
E, C = "mundo/estado.json", "pipeline/config.toml"
FALLAS = {
    "laser-cansado": dict(
        tipo="mundo", check="luz", toca=[E], titulo="El láser ya casi no alumbra", aplicar=lambda t: t.mundo(luz=0.1),
        parche="La foto se ve bien porque le das más tiempo, y a la línea le sigue llegando la décima parte de la luz. El día que baje otro poco ya no tendrás a dónde subir. Regresa exposicion a 100 y arregla la causa con las manos: uv run correr.py manos",
        historia="La celda lleva tres años trabajando. La ventana de la cámara se limpia cada mañana; lo demás, nadie lo ha tocado. Primero se perdían puntos sueltos; hoy a la nube le falta más de la mitad, y los agujeros cambian de lugar en cada foto.",
        explica="Llega la décima parte de la luz: la línea brilla unos 12 niveles y extraer() pide 14 para creerle. Donde el grano ayuda, la columna se salva; donde no, sale nan. Por eso los huecos están regados y cambian de una foto a otra. Una ventana sucia pareja se vería igual: primero se limpia, que es lo barato, y aquí ya la limpian a diario. Se cambia el láser. Subir la exposición lo tapa: con 1,000 µs la cámara ya no alcanza el ritmo de la banda, y con 400 nada se pone en rojo, que es peor, porque nadie se entera de que el láser se acaba."),
    "linea-llena": dict(
        tipo="config", check="luz", toca=[C], titulo="La exposición quedó en 600 µs", aplicar=lambda t: t.config("optica.exposicion", 600),
        historia="Alguien subió un número «para que la línea se vea bonita» en la pantalla. Las alturas salen bien y nadie se ha quejado. Mañana entra un lote de acero más brillante.",
        explica="Entra seis veces más luz y casi todas las columnas llegan a 255. El centro de gravedad aguanta, así que las medidas siguen bien. Lo que se perdió es el aviso: con todo en 255 ya no sabes si sobra poca luz o mucha, y no vas a notar cuando el láser se debilite. La exposición regresa a 100 µs en config.toml."),
    "reflejo": dict(
        tipo="mundo", check="huecos", toca=[E], titulo="Un metal brillante mete una segunda línea", aplicar=lambda t: t.mundo(reflejo=[30, 600, 760]),
        historia="El fin de semana cambiaron una guía de la banda por una nueva, de acero inoxidable. Desde el lunes a todas las piezas les falta el mismo pedazo, justo sobre el cordón.",
        explica="La guía nueva refleja el láser y en la foto aparece otra luz, en la fila 30, más fuerte que la línea. extraer() ve dos y casi nunca adivina: marca dudoso y regresa nan. Pero donde la línea es débil (la franja oscura junto al cordón) no llega a la cuarta parte del reflejo, y ahí sí le cree: salen puntos falsos a 4 mm de alto. Por eso no basta con el código. Se tapa el reflejo con pintura mate, o se mueve la guía."),
    "salpicadura": dict(
        tipo="mundo", check="huecos", toca=[E], titulo="Una gota de metal pegada en la ventana de la cámara", aplicar=lambda t: t.mundo(tapadas=[620, 740]),
        historia="A la nube de puntos le falta una franja recta de punta a punta. Cambiaron de lote, de operador y hasta de banda, y la franja sigue en el mismo lugar.",
        explica="La soldadura avienta gotitas de metal, y una se pegó en la ventana que protege a la cámara. Tapa siempre las mismas columnas, 620 a 739, sin importar la pieza. Ahí no hay otra luz: hay fondo y nada más; así se distingue de un reflejo. Se limpia la ventana, y se revisa cada día antes de empezar."),
    "camara-girada": dict(
        tipo="mundo", check="altura", toca=[E], titulo="La cámara se giró 5 grados", aplicar=lambda t: t.mundo(angulo_fijo=30.0),
        parche="Con 30 en config.toml el bloque vuelve a medir bien, y eso confirma qué pasó. Pero la cámara está floja y se va a volver a mover. Regresa angulo a 35 y arregla la causa con las manos: uv run correr.py manos",
        historia="Un montacargas rozó la celda el jueves. La foto se ve limpia, no falta un solo punto, y todos los cordones salen un poco más bajos que la semana pasada.",
        explica="La cámara quedó a 30° y la configuración dice 35. Con menos ángulo la línea sube menos filas por cada milímetro, y tu cuenta la convierte con el ángulo viejo: 3 mm salen 2.64. Aquí la cámara sigue apuntando a la línea, así que la foto está perfecta y el número está mal: la delata una pieza que ya conoces. Si solo se hubiera torcido en su soporte, la línea habría brincado de fila. Se regresa la cámara a su marca."),
    "franja-ancha": dict(
        tipo="config", check="ritmo", toca=[C], titulo="Alguien pidió 400 filas en vez de 160", aplicar=lambda t: t.config("optica.filas", 400),
        historia="Pidieron ver más alto por si llega una pieza doblada, y alguien lo cambió en la configuración. La foto se ve muy bien. Pero el encoder, el sensor que cuenta cuánto avanzó la banda, contó 3,000 disparos y del otro lado llegaron menos fotos.",
        explica="Leer cada fila toma tiempo: con 400 la cámara da 569 perfiles por segundo y la banda pide 1,000. Los disparos que llegan mientras todavía lee se pierden, y la pieza saldría más corta de lo que es. El visor no lo enseña, porque ver pasa la pieza a cámara lenta: se ve en placa. Las filas regresan a 160. Si de verdad hace falta más rango, se baja la velocidad de la banda o se cambia el diseño."),
}
