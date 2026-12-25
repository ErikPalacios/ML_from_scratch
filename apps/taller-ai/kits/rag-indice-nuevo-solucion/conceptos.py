"""Las tarjetas de conceptos de la estación 11 (las usa contenido.py). Cada una: definición de una línea, analogía,
por qué importa y la trampa. Los §…§ son cifras que contenido.py llena con las salidas reales."""

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("reembeber", "Reindexar con otro modelo", "re-embedding, reindexing",
    "Volver a calcular el vector de cada pedazo del corpus con otro modelo de embeddings. Cada modelo acomoda los significados a su manera, así que los vectores de dos modelos no se pueden comparar entre sí.",
    "Como cambiar el sistema con el que una biblioteca acomoda sus libros: no puedes tener medio estante por tema y medio por autor. O reacomodas todo, o no encuentras nada.",
    "Un modelo nuevo no se instala como una actualización: pide un índice completo nuevo (salvo familias entrenadas para compartir espacio, que no es el caso). En el dojo el vigente tiene 384 dimensiones (e5-small) y el nuevo 768 (e5-base). Con 152 chunks tarda §IDX§ s; en C11, ≈ 21 horas de GPU (con un ritmo supuesto).",
    "Ir metiendo vectores del modelo nuevo en el índice viejo «poco a poco». Si las dimensiones no coinciden, truena; si coinciden, es peor: nada avisa y la búsqueda devuelve cosas sin sentido.")
con("azul-verde", "Azul y verde", "blue/green",
    "Tener dos versiones completas a la vez: la azul, que atiende a las personas, y la verde, que se prepara y se prueba aparte. Publicar es cambiar cuál de las dos contesta.",
    "Como abrir la sucursal nueva antes de cerrar la vieja: la armas, la surtes y la pruebas con calma, y un día cambias el letrero de la esquina. Si algo sale mal, regresas el letrero.",
    "Aquí lo que cambia de color es el índice: la API de las personas es siempre la misma, y al publicar toma el nuevo. Nadie espera a que esté listo, y el viejo sigue entero por si hay que regresar. El costo es tener dos de todo por un rato: dos índices en disco y dos APIs en memoria.",
    "Borrar la azul en cuanto la verde empieza a contestar. Los problemas de un índice nuevo aparecen con las preguntas de verdad, a veces días después; sin la azul, regresar es volver a construir.")
con("alias", "Alias del índice", "index alias",
    "Un nombre fijo que apunta al índice de hoy. La API pide «c11» y el alias dice cuál es; cambiar de índice es cambiar a dónde apunta, sin tocar la API.",
    "Como el número de emergencias: siempre marcas el mismo, y quien contesta hoy puede no ser quien contestaba ayer.",
    "En el dojo hay dos: <code>c11</code>, el de las personas, y <code>c11-candidato</code>, el que lee la API verde. Moverlo es <b>atómico</b> (<i>atomic</i>): quien lee en ese instante ve el valor viejo o el nuevo, nunca uno a medias, porque <code>alias.json</code> se escribe aparte y entra con <code>os.replace</code>. Elasticsearch, OpenSearch o Qdrant traen lo mismo en su API de alias.",
    "Hacerlo en dos pasos, borrar el alias y luego crearlo: entre uno y otro, cada pregunta truena. En los motores de búsqueda, quitarlo de un índice y ponerlo en otro va en <b>una</b> petición.")
con("carril", "Carril de permisos", "permission sync lane",
    "Un proceso aparte que solo aplica cambios de permisos: lee los avisos que mandan las fuentes (Drive, la wiki) y actualiza quién puede ver cada documento, sin reconstruir nada.",
    "Como el portero que recibe la lista de quién ya no entra: no remodela el edificio, solo actualiza la lista de la puerta, y lo hace en minutos.",
    "En C11, un permiso revocado tiene que dejar de verse en 5 minutos o menos, y construir un índice tarda horas. Por eso los permisos van por su cuenta. Lo nuevo aquí: ahora hay más de un índice, y el aviso tiene que llegar a todos.",
    "Mandar los avisos solo al índice que hoy usan las personas. El nuevo nace con permisos de ayer, y el viejo, si regresas a él, también.")
con("cursor", "Cursor", "cursor, offset",
    "El número del último aviso de la cola que un índice ya revisó. Cada índice lleva el suyo.",
    "Como el separador de un libro: cada lector tiene el suyo, y al volver sigue desde ahí sin preguntarle a nadie.",
    "Con un cursor por índice, cualquiera se pone al día solo: aplica lo que hay después de su número y avanza. Si el carril se cae una hora, al volver nadie perdió ningún aviso.",
    "Un solo cursor para todos los índices. En cuanto aparece uno nuevo, o le aplicas avisos de más o le faltan.")
con("foto-y-cola", "Foto y cola", "snapshot and replay",
    "Construir algo mientras los datos cambian: tomas una foto y anotas en qué punto de la cola de cambios la tomaste; construyes con ella y después aplicas todo lo que llegó desde ese punto.",
    "Como llegar tarde a una serie: ves el resumen hasta el capítulo 2 (la foto) y luego los capítulos del 3 en adelante (la cola). Si el resumen llegaba al 2 y empiezas en el 5, te perdiste dos.",
    "En el dojo la foto del corpus llega al aviso 2 y la cola ya va en el 3 cuando empiezas; durante la construcción llegan el 4 y el 5. El índice nuevo tiene que aplicar los tres antes de que alguien lo use.",
    "Empezar a contar desde el último aviso de la cola en vez del de la foto. El aviso 3 se pierde para siempre y nada truena: solo hay alguien que ve un documento que ya no debería.")
con("mas-nuevo", "Gana el más nuevo", "last write wins",
    "La regla para avisos que llegan en desorden: si el que llega ocurrió antes que el que ya está aplicado, se ignora.",
    "Como dos recados sobre la misma junta: «es a las 4» (escrito a las 9) y «es a las 5» (escrito a las 10). No importa cuál encuentres primero, vale el que se escribió después.",
    "Las redes reintentan y los avisos se cruzan. Comparar por la hora en que ocurrió el cambio, y no por el orden de llegada, evita que un permiso viejo le gane a una revocación.",
    "Olvidar la hora de lo que ya venía en la foto: si el índice nuevo no la guarda, un aviso viejo que llegue tarde parece el más nuevo y devuelve un acceso ya quitado. Y confiar en relojes distintos: si cada fuente pone su hora, un reloj adelantado gana siempre; cuando la fuente da un número de versión, es mejor usar ese.")
con("mismo-modelo", "El mismo modelo en la pregunta y en el índice", "query–index model match",
    "La pregunta se tiene que convertir en vector con el mismo modelo (y la misma revisión) que los documentos del índice que la va a contestar.",
    "Como medir la puerta en pulgadas y el mueble en centímetros: los dos números son correctos, y el mueble no pasa.",
    "Al cambiar de índice hay que cambiar también con qué se embebe la pregunta, en el mismo instante. En el dojo el modelo sale del manifiesto del índice (<code>modelo_consulta: del-indice</code>): los dos viajan juntos y no se pueden separar.",
    "Dejar el modelo de la pregunta en una variable de configuración aparte. El día del cambio alguien mueve uno y olvida el otro.")
con("en-caliente", "Cambio en caliente", "hot swap",
    "Cambiar una pieza de un programa sin apagarlo: la nueva se carga aparte, se <b>calienta</b> con una petición de prueba (<i>warm-up</i>) y al final se cambia una sola referencia.",
    "Como el relevo en una carrera: el segundo corredor ya va a toda velocidad cuando recibe la estafeta; nadie se detiene en la pista.",
    "Abrir un índice y cargar su modelo tarda (§ABRIR§ ms en el dojo; en C11, bastante más). Si la API lo hiciera con el viejo ya cerrado, todas las preguntas de ese rato fallarían. En el dojo, §PREG§ preguntas pasaron durante el cambio y ninguna falló.",
    "Saltarse el calentamiento: la primera búsqueda es la más lenta, y un índice que abre puede fallar justo ahí. Si esa pregunta de prueba truena, no se cambia y el viejo sigue.")
con("una-por-peticion", "Un índice por petición", "request pinning",
    "Cada petición toma el índice una vez, al llegar, y usa ese mismo hasta el final, aunque a la mitad la API cambie a otro.",
    "Como pedir en un restaurante el día que cambian el menú: si ya ordenaste, te sirven lo del menú viejo completo, no la sopa de uno y el postre del otro.",
    "Una respuesta toca el índice varias veces: busca, revisa permisos, arma las citas. Si a la mitad cambia, la cita [3] apunta a otro documento. Tomarlo una vez lo evita sin candados.",
    "Guardar el índice en una variable global y leerla en cada función. Funciona siempre, menos en el segundo del cambio.")
con("sombra", "Tráfico en sombra", "shadow traffic, mirroring",
    "Mandarle a la versión nueva una copia de las peticiones reales y comparar lo que contesta, sin enseñárselo a nadie.",
    "Como el piloto en entrenamiento que va en el asiento de atrás y dice qué haría: se compara con lo que hizo el capitán, pero no toca los controles.",
    "El examen tiene 51 preguntas escritas con cuidado; la gente escribe «el cupón no jala». La sombra enseña qué pasa con las preguntas de verdad, y si la versión nueva aguanta. No dice cuál contestó mejor: dice dónde difieren.",
    "Que la sombra le cueste algo a la persona: esperar a la verde, o fallar si la verde falla. Y olvidar que las dos comparten la máquina: en el dojo la mediana pasó de §P50_SOLA§ a §P50_SOMBRA§ ms con la sombra prendida.")
con("cola-con-tope", "Cola con tope", "bounded queue",
    "Una fila de trabajo con un máximo de lugares. Cuando se llena, lo que llega se descarta (o se hace esperar) en vez de crecer sin fin.",
    "Como la sala de espera con 50 sillas: cuando se llenan, al siguiente se le dice que vuelva luego; no se sientan en las escaleras hasta tapar la salida.",
    "Si la verde va lenta, las copias se acumulan. Con tope, se pierde una copia, que no le importa a nadie; sin tope, la memoria crece hasta tirar la API de las personas.",
    "Una cola sin límite «porque nunca se va a llenar». Se llena justo el día que algo va mal.")
con("solape", "Solape del top-8", "top-k overlap",
    "Qué parte de los 8 pasajes que devuelve un índice también la devuelve el otro. Con 6 en común, 75 %.",
    "Como comparar las listas de los diez mejores tacos de dos amigos: si comparten ocho, tienen gustos parecidos; si comparten uno, están hablando de ciudades distintas.",
    "En el dojo coinciden en ≈ §SOLAPE§. Es una alarma, no una calificación: si casi no coinciden, algo está roto (otro corpus, otro modelo en la pregunta); si coinciden en todo, llegan los mismos pasajes, a lo más en otro orden.",
    "Leerlo como «entre más alto, mejor». El índice nuevo se hizo para que algo cambie; si mejoró o empeoró lo dice el examen.")
con("gate", "Gate de no inferioridad", "non-inferiority gate",
    "La regla de la estación 9: se comparan las dos versiones con las mismas preguntas, y el cambio pasa solo si, en conjunto, no es peor que la vigente por más de un margen que se decidió antes.",
    "Como el examen para renovar la licencia: no tienes que manejar mejor que hace cinco años, tienes que demostrar que no manejas peor.",
    "Aquí el examen lo contesta la API verde, con el índice nuevo, y se compara con la base que contestó la azul. En el dojo: §EXACT§ correctas.",
    "Hacerle el examen a quien no es. Si las preguntas llegan a la azul, la «candidata» es la vigente comparada con ella misma, y siempre pasa. Por eso la corrida guarda qué índice contestó.")
con("cache-version", "La versión en la llave de la cache", "versioned cache key",
    "Poner en la llave con la que se guarda un resultado qué versión lo calculó. Al cambiar de versión, las entradas viejas dejan de encontrarse solas.",
    "Como guardar las sobras con la fecha en la tapa: no hace falta vaciar el refrigerador, simplemente no agarras la que dice martes.",
    "La cache de la API guarda el top-8 de cada pregunta por 5 minutos. Sin el índice en la llave, después de publicar seguiría dando pasajes del índice viejo, y después de regresar, del nuevo.",
    "Vaciar la cache al publicar. Hay que acordarse, hay que hacerlo en todas las réplicas, y una petición que iba a la mitad puede volver a guardar un resultado viejo justo después de vaciarla.")
con("humo", "Prueba de humo", "smoke test",
    "Unas pocas preguntas con respuesta conocida, hechas justo después de publicar y por el mismo camino que usan las personas.",
    "Como prender el coche al salir del taller: no revisas el motor entero, pero si echa humo te das cuenta antes de llegar a la carretera.",
    "El examen se hizo contra la verde. La prueba de humo revisa que la azul, la de verdad, ya contesta con el índice nuevo y encuentra lo que debe: 5 preguntas, en unos segundos.",
    "Conformarse con que <code>/health</code> diga ok. El proceso puede estar vivo y contestando con el índice de antes.")
con("regreso", "Regresar", "rollback",
    "Volver a la versión anterior cuando la nueva sale mal. Tiene que ser rápido, estar probado y no pedir permiso a nadie.",
    "Como la salida de emergencia: tiene que estar abierta, señalada, y alguien la tiene que haber usado en un simulacro.",
    "Es mover el alias al anterior, que sigue abierto en la API: §VOLVER§ s en el dojo. Y puede ser automático: si la prueba de humo falla, <code>publicar.py</code> regresa solo. Lo que casi todos olvidan: el índice viejo también necesita las revocaciones de estos días.",
    "Tener el regreso escrito y nunca haberlo corrido. Se descubre que falta el índice viejo, o que tiene permisos de la semana pasada, el día que más prisa hay.")
con("retencion", "Retener el índice anterior", "retention",
    "Guardar la versión anterior un tiempo definido después de publicar, y borrarla solo con un comando que revisa que ningún alias la use.",
    "Como guardar la caja de la tele el primer mes: estorba, pero si hay que devolverla, sin caja no te la aceptan.",
    "En C11 son ≈ 11.5 GB más de vectores durante unos días: barato contra ≈ 21 horas de GPU para rehacerlo (y si el modelo viejo ya no está en ningún lado, ni eso). <code>retirar</code> se niega si el índice es el actual o el anterior de algún alias.",
    "Borrarlo a mano porque «el disco está lleno». Nadie nota nada hasta que hay que regresar.")
