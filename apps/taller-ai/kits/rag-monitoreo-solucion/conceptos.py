"""Las tarjetas de conceptos de la estación 12 (las usa contenido.py). Cada una: definición de una línea, analogía,
por qué importa y la trampa. Los §…§ son cifras que contenido.py llena con las salidas reales."""

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("falla-callada", "Falla callada", "silent failure",
    "Un error que no se ve como error: el sistema contesta, rápido y con código 200 (el «todo bien» de HTTP), pero lo que contesta está mal, viejo o vacío.",
    "Como un reloj de pared parado a las 10:10. No hace ruido ni saca humo: se ve perfecto, y alguien llega tarde.",
    "Un RAG falla así casi siempre. Si la ingesta deja de traer documentos, el asistente contesta con los de ayer. Si la búsqueda no encuentra nada, dice «no encontré eso», que es una respuesta válida. Si alguien recibe un documento que no le toca, la respuesta sale impecable.",
    "Vigilar solo lo que se vigila en cualquier servicio: errores, latencia y CPU. Una pregunta sin pasajes ni siquiera llama al LLM: si todas quedan vacías, la API se ve más rápida que nunca y con cero errores.")
con("metrica", "Métrica y /metrics", "metric, exposition endpoint",
    "Un número con nombre que un programa publica en una dirección, casi siempre /metrics. Prometheus pasa cada pocos segundos, lo lee (<i>scrape</i>) y lo guarda con la hora.",
    "Como el medidor de luz de tu casa: el aparato solo enseña un número; alguien pasa a leerlo cada cierto tiempo, y con dos lecturas ya sabes cuánto gastaste.",
    "Aquí hay dos clases. Un <b>contador</b> (<i>counter</i>) solo sube: preguntas contestadas desde que arrancó la API. Un <b>gauge</b> sube y baja: segundos de atraso. El programa que mira algo ajeno, como tu <code>medidor.py</code> con los archivos de la ingesta, se llama <b>exporter</b>.",
    "Leer un contador directo. «22 vacías» no dice nada sin saber en cuánto tiempo; se usa <code>increase(...[10m])</code>: cuánto subió en los últimos 10 minutos.")
con("retrieval-vacio", "Retrieval vacío", "empty retrieval",
    "Una pregunta para la que la búsqueda no dejó ningún pasaje útil. La API contesta «no encontré eso» sin llamar al LLM.",
    "Como ir a la biblioteca y salir sin libro. Puede ser que no lo tengan, que no te lo puedan prestar o que el bibliotecario esté siendo demasiado exigente. Desde la calle, los tres casos se ven iguales.",
    "Por eso se cuenta con su <b>motivo</b>, el primer paso que dejó la lista en cero: <code>sin_candidatos</code> (nada que esta persona pueda ver), <code>apartados</code> (las guardas, los filtros que quitan pasajes sospechosos, se llevaron todo) o <code>umbral</code> (había pasajes y ninguno alcanzó el puntaje mínimo). Cada motivo manda a buscar a un lugar distinto.",
    "Creer que una vacía siempre es un error. En el dojo, §VACIAS§ de las preguntas de un día normal termina así. Lo raro no es que haya vacías, sino que de pronto haya muchas más.")
con("cardinalidad", "Cardinalidad de una etiqueta", "label cardinality",
    "Cuántos valores distintos toma una etiqueta. Prometheus guarda una serie aparte por cada combinación de valores, así que se multiplican.",
    "Como un archivero con un cajón por cada combinación de sucursal y mes: con 5 sucursales y 12 meses, 60 cajones. Si agregas «cliente», ya no cabe en el edificio.",
    "Con <code>quien</code> en dos valores (personas y sonda) y 11 finales posibles, son 22 series. Con el correo de cada empleado serían 33,000, y además el monitoreo guardaría quién preguntó.",
    "Poner en una etiqueta algo que crece solo: el correo, la pregunta, el nombre del índice. El dojo hace un índice nuevo con cada cambio de documentos; con su nombre en la etiqueta, cada uno dejaría una serie muerta.")
con("atraso", "Atraso", "lag, staleness",
    "Cuánto tiempo lleva esperando el cambio más viejo que todavía no se aplica. Se mide en segundos, no en cuántos faltan.",
    "Como la bandeja de pendientes: «tengo 3 cartas» no dice si es grave; «la más vieja lleva 9 días» sí.",
    "Lo prometido en C11 está en tiempo: un documento nuevo en 15 minutos, un permiso quitado en 5. Se calcula comparando la bitácora de la fuente con el <b>cursor</b> (hasta dónde va el índice), sin preguntarle nada al proceso que hace el trabajo.",
    "El de los permisos tiene un límite: se mide contra los avisos que <b>llegaron</b>. Uno que la fuente nunca mandó no se ve; para eso se comparan los permisos completos cada cierto tiempo. La trampa más común es creerle al proceso. La ingesta del dojo puede correr cada 5 segundos, terminar bien y no traer nada porque su llave venció. Su latido dice «vivo»; el atraso dice la verdad. Y el atraso solo crece si hay algo pendiente: por eso la sonda se quita y se devuelve un permiso a cada rato.")
con("ausente", "Lo que no se sabe no es cero", "missing data, absent()",
    "Si una medida no se pudo hacer, no se publica, y algo avisa que falta. Un 0 inventado dice «todo bien» cuando nadie revisó.",
    "Como el detector de humo sin pila: no suena. También está callado cuando no hay fuego.",
    "En Prometheus, una regla sobre una serie que no existe no da error ni se prende: se queda muda. <code>absent(rag_sonda_fugas)</code> da 1 justo cuando la serie falta, y así la ausencia también es una señal. Tu medidor hace lo mismo con <code>rag_medidor_error</code>: 1 en el grupo que no pudo medir.",
    "Atrapar el error y publicar 0 «para que no se rompa el tablero». La alerta de fugas queda apagada para siempre, y se ve verde.")
con("sonda", "Sonda", "probe, synthetic monitoring",
    "Un programa que usa el sistema como una persona, cada cierto tiempo, con preguntas cuya respuesta correcta ya se conoce.",
    "Como el cliente misterioso de una tienda: entra por la puerta, compra lo de siempre y anota si lo trataron como debían.",
    "Los registros dicen qué hizo el sistema; la sonda dice <b>qué recibió alguien</b>. Pasa por la API, la llave, la cache, el índice y los permisos, todo junto. Si algo de en medio está mal, aunque nadie sepa qué, la sonda lo nota.",
    "Darle un camino especial, como una llave de administrador: prueba un sistema que nadie usa. Y olvidar que repite siempre lo mismo: si la API le contesta de su cache, cada ronda solo ve la respuesta de la primera.")
con("canario", "Documento canario", "canary document",
    "Un documento falso y sin nada valioso, puesto con los permisos de un grupo de verdad, que solo existe para saber si alguien de fuera lo recibe.",
    "Como el billete marcado en la caja: no vale nada, pero si aparece en otro bolsillo ya sabes que alguien abrió la caja.",
    "Los cuatro del dojo se comparten con legal, fraude, recursos humanos y operaciones. Si mañana alguien abre el grupo de fraude a toda la empresa, el canario de fraude queda tan abierto como los documentos reales. Por eso avisa.",
    "Ponerle un permiso inventado solo para él: nadie va a tocar nunca ese permiso, y la prueba saldrá bien siempre. El costo de hacerlo bien es que la gente de esos grupos lo puede encontrar, así que su texto dice que es de prueba.")
con("controles", "Control negativo y control positivo", "negative and positive control",
    "El negativo comprueba que no pasa lo que no debe: la cuenta sin permiso no recibe el canario. El positivo, que sí pasa lo que debe: la cuenta con permiso sí lo recibe.",
    "Como una prueba de embarazo: trae una rayita de control que siempre tiene que salir. Si no sale, el resultado no vale, diga lo que diga.",
    "Si nadie puede encontrar el canario, que <code>sonda.sin</code> no lo reciba no prueba nada. Un índice vacío pasa el control negativo con calificación perfecta. En el dojo hay un tercero: <code>sonda.sin</code> tiene que recibir algo público, porque una cuenta muerta tampoco encuentra fugas.",
    "Celebrar «0 fugas» sin mirar el control positivo. Cero fugas y cero vistas se ven igual en un tablero.")
con("revocacion", "Revocación de punta a punta", "end-to-end revocation time",
    "Quitar de verdad un permiso de prueba y contar los segundos hasta que la persona deja de recibir el documento por la API.",
    "Como cancelar una tarjeta y luego intentar pagar con ella: el banco dice «cancelada»; la terminal de la tienda dice si es cierto.",
    "Mide el camino desde que llega el aviso: el carril, el índice, la cache. En el dojo se nota en uno o dos segundos. Mientras no se note, la medida <b>sigue creciendo</b> con cada ronda, igual que un atraso, y por eso una alerta puede sonar antes de los 5 minutos.",
    "Empezar una prueba nueva en cada ronda. Si la anterior no ha terminado, el reloj vuelve a cero cada 15 segundos y nunca llega al límite, aunque la revocación lleve horas sin aplicarse.")
con("fidelidad", "Fidelidad a las fuentes", "groundedness, faithfulness",
    "Qué parte de las respuestas dice solo cosas que están en los pasajes que recibió el modelo. Se revisa dato por dato.",
    "Como el verificador de una revista: no opina si la nota es buena; toma cada cifra y busca de dónde salió.",
    "Nadie se queja de una respuesta inventada que suena bien. Así que se mide: unas preguntas fijas cada cierto tiempo, y otro modelo (el <b>juez</b>) que parte cada respuesta en afirmaciones y las busca en los pasajes. No hace falta una respuesta correcta de referencia, y por eso se puede hacer en operación. Aquí una respuesta cuenta como fiel solo si lo están todos sus datos; herramientas como Ragas dan la proporción de datos apoyados en cada respuesta.",
    "Confundirla con estar en lo cierto. Si el documento dice 48 horas y ya son 24, contestar 48 es fiel y está mal. Eso lo atrapa el examen de la estación 9, o la frescura de la ingesta.")
con("juez-control", "Casos de control para el juez", "calibration set, gold examples",
    "Respuestas de las que ya se sabe el veredicto, unas buenas y otras con un dato inventado, que el juez califica en cada medición antes de creerle.",
    "Como pesar una pesa de un kilo antes de abrir el puesto: si la báscula marca 1.3, no importa cuánto diga que pesan los tomates.",
    "Un juez que aprueba todo da el mejor número de tu vida. Los 8 pares del dojo lo delatan: cada par es una respuesta buena y otra con un dato cambiado o inventado. Si falla uno solo, la medida no cuenta y suena <code>FidelidadSinMedir</code>.",
    "Correrlos una vez, el día que eliges al juez. Lo que cambia es lo de después: alguien apunta a otro modelo, o el proveedor actualiza el suyo.")
con("intervalo", "Intervalo de confianza", "confidence interval (Wilson)",
    "El rango en el que cabe el valor real, con 95 % de confianza, cuando solo mediste unos cuantos casos. Con pocos casos es ancho; con muchos, angosto.",
    "Como probar una cucharada de sopa: te dice bastante, pero no pondrías la mano al fuego por toda la olla.",
    "Con §FIEL§ respuestas fieles, el valor real puede estar entre §BAJA§ y §ALTA§. Por eso <code>FidelidadBaja</code> compara el extremo <b>alto</b> con el mínimo: suena cuando ni en el mejor de los casos se cumple.",
    "Avisar con el porcentaje a secas. Con 16 preguntas, una respuesta más o menos mueve seis puntos. Si ese cambio basta para avisar, la alerta suena por casi nada, y a la tercera nadie le hace caso.")
con("regla", "Regla de alerta", "alerting rule",
    "Una pregunta que Prometheus se hace cada pocos segundos. Si la respuesta es «sí» durante todo el tiempo del <code>for</code>, la alerta se prende y se manda.",
    "Como la alarma del refrigerador: no suena al abrirlo, suena si lleva un minuto abierto.",
    "Tiene cuatro partes: <code>expr</code> (la condición, en PromQL, el lenguaje de consultas de Prometheus), <code>for</code> (cuánto tiene que durar), <code>labels</code> (aquí, el nivel) y <code>annotations</code> (qué pasa y qué hacer primero). Una fuga no lleva <code>for</code>: con una basta.",
    "Poner el umbral en el plazo. Si prometiste 5 minutos y avisas a los 5, te enteras cuando ya no cumpliste. Aquí avisa a los 2 y queda tiempo para actuar.")
con("linea-base", "Línea base", "baseline",
    "Cómo se ve el sistema en un día normal. El umbral se pone a partir de ahí, sumando cuánto se mueve el número por puro azar.",
    "Como la fiebre: 37.8 °C es alarma porque sabes que lo normal es 36.5 °C. Sin lo normal, es solo un número.",
    "En el dojo lo normal es que 35 % de las preguntas quede vacío. Con 60 preguntas, el azar lo mueve unos 6 puntos; tres veces eso da 53 %, y la alerta va en 55 %.",
    "Copiar el umbral de un artículo. Con «más de 10 % de vacías es grave», esta alerta estaría prendida desde el primer día, y nadie la leería el día que importa.")
con("nivel", "Ahora o mañana", "paging vs. ticket, severity",
    "Cada alerta dice si despierta a alguien (<code>ahora</code>) o si se revisa al llegar (<code>manana</code>). Lo decide qué pasa si nadie la mira en 8 horas.",
    "Como el hospital: urgencias para lo que no puede esperar, consulta para lo demás. Si todo va a urgencias, nadie sale a tiempo.",
    "En el dojo solo tres despiertan: una fuga, un permiso atrasado y la sonda ciega. Un documento nuevo que tarda molesta, pero no le hace daño a nadie a las 3 de la mañana. Cada aviso trae qué revisar primero.",
    "Marcar todo como urgente «por si acaso». Eso se llama <b>fatiga de alertas</b> (<i>alert fatigue</i>): al segundo mes, alguien silencia el canal completo.")
con("promtool", "Pruebas de reglas", "rule unit tests (promtool)",
    "Le das a <code>promtool</code> una historia inventada de cada métrica y le dices qué alertas tienen que estar prendidas en cada minuto. Simula horas en segundos.",
    "Como el simulador de vuelo: practicas la falla de un motor sin apagar ninguno.",
    "Una alerta se usa muy pocas veces, y justo el día que importa. Cada una necesita al menos dos pruebas: una donde se prende y una donde se calla. <code>verificar.py</code> revisa que tus pruebas <b>muerdan</b>: cambia cada regla por una que nunca suena y por una que suena siempre, y tus pruebas tienen que fallar.",
    "Probar solo que se prende. Una regla que suena siempre pasa esa prueba, y es la que hace que la gente deje de leer.")
con("simulacro", "Simulacro", "fire drill, game day",
    "Provocar a propósito una falla conocida, con alguien mirando, y medir cuánto tarda el aviso en llegar a una persona.",
    "Como el simulacro de sismo: nadie duda de la salida de emergencia hasta que la abren y hay cajas del otro lado.",
    "Las pruebas de <code>promtool</code> revisan la regla. El simulacro revisa la cadena completa: el archivo, el medidor, Prometheus, la regla cargada, el buzón. En el dojo, parar el carril de permisos avisó a los §AVISO§ s de un plazo de 300.",
    "Hacerlo una vez y guardarlo. Un cambio en las reglas puede romper lo que ya funcionaba, así que <code>verificar.py</code> pide uno nuevo cuando cambias <code>reglas.yml</code>.")
