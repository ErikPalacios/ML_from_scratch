"""Las tarjetas de conceptos de la estación 10 (las usa contenido.py). Cada una: definición de una línea, analogía,
por qué importa y la trampa. Los §…§ son cifras que contenido.py llena con las salidas reales."""

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("contenedor", "Contenedor", "container",
    "Un proceso de Linux aislado: ve su sistema de archivos (el de su imagen), su red y sus límites de memoria y CPU, pero comparte el kernel (en tu Mac, el de la máquina virtual Linux de Docker). Arranca en segundos.",
    "Como un contenedor de barco: por dentro lleva lo que sea, por fuera tiene siempre la misma forma, y cualquier grúa (cualquier máquina con Docker) lo sube igual.",
    "La API funcionaba en tu Mac porque tu Mac tenía Python 3.14, tus paquetes, tus carpetas y tus variables. En el contenedor, todo lo que necesita está escrito: corre igual en tu Mac, en el CI y en el clúster de C11, y si falla, falla igual en todos lados.",
    "Creer que «ya está en Docker» significa que ya está listo para producción. Un contenedor que corre como root, que trae sus llaves adentro o que dice estar sano sin estarlo es igual de frágil, solo que más fácil de copiar.")
con("imagen", "Imagen", "container image",
    "El paquete del que sale un contenedor: archivos en capas (Linux base, Python, bibliotecas, tu código) y su configuración (usuario, comando, healthcheck). Es de solo lectura: lo que escribe el contenedor no llega a ella.",
    "Como el molde de una galleta: de un molde salen todas las galletas iguales, y si quieres otra forma haces otro molde, no le cambias la forma a una galleta ya horneada.",
    "Lo que va en la imagen viaja a todos lados y no cambia sin reconstruir. Por eso se decide con cuidado qué va adentro (el código y sus bibliotecas) y qué no (los modelos, el índice, las llaves, el corpus). En el dojo la imagen de la API pesa §IMG§; los modelos, que no van adentro, ≈ 3.9 GB.",
    "Meter en la imagen algo que cambia con otro ritmo que el código (el índice cambia con el corpus; las llaves, cuando se rotan): cada cambio pide una imagen nueva, y la imagen vieja sigue teniendo lo viejo.")
con("capas", "Capas y caché de build", "layers, build cache",
    "Cada RUN, COPY o ADD del Dockerfile produce una capa (lo demás solo cambia la configuración). En el siguiente build, Docker reusa las capas hasta la primera que cambió: esa y las que vienen después se rehacen.",
    "Como un pastel de varios pisos: si cambias el betún de arriba, no horneas otra vez los pisos de abajo; si cambias el de abajo, rehaces todo lo que está encima.",
    "Instalar las bibliotecas tarda; copiar el código, nada. Si el Dockerfile copia primero requirements.txt, instala, y después copia el código, un cambio de código reusa la capa de las bibliotecas y el build tarda ≈ 2 s. Al revés, cada cambio reinstala todo.",
    "Copiar toda la carpeta (COPY . .) antes del pip install: cualquier archivo que cambie (un README, una bitácora) invalida la caché de las bibliotecas.")
con("digest", "Digest", "image digest",
    "El sha256 del contenido de una imagen. Una etiqueta (python:3.13-slim) es un nombre que su dueño puede mover a otra imagen mañana; un digest (python:3.13-slim@sha256:168d…) nombra siempre los mismos bytes.",
    "Como la diferencia entre «el libro de cocina de la abuela» y «el libro con ISBN 978-…, tercera edición»: el primero puede ser otro mañana; el segundo, no.",
    "Con etiqueta, el mismo Dockerfile construye hoy una imagen y en un mes otra (con otro Python, otras bibliotecas del sistema): un bug puede aparecer sin que nadie cambie nada. Con digest, el build se repite y el cambio de base es un cambio explícito, que pasa por el gate.",
    "Fijar el digest de la base y dejar las bibliotecas sin versión en requirements.txt: la mitad de la imagen sigue moviéndose sola.")
con("contexto", "Build context y .dockerignore", "build context, .dockerignore",
    "La carpeta que le das a docker build; los COPY solo toman archivos de ahí. .dockerignore dice qué de ella queda fuera: lo que no está en el contexto no puede entrar a la imagen ni por error.",
    "Como la maleta que le das al que te va a hacer la mudanza: lo que no metes, no se puede perder ni romper. Y si le das toda la casa, tarda en cargarla aunque solo vaya a usar la sala.",
    "En el dojo, la carpeta tiene §CTX§ (los modelos y el entorno virtual) y además las llaves de llm.env y rag.env. Sin .dockerignore, un COPY . . descuidado se lleva todo eso a una capa, llaves incluidas: quien tenga la imagen, tiene las llaves.",
    "Hacer un .dockerignore de «lo que no va» y olvidar algo nuevo. Más seguro al revés: ignorar todo (*) y abrir solo lo que la imagen necesita (!requirements.txt, !pipeline/*.py…).")
con("no-root", "Usuario sin privilegios", "non-root user",
    "Un usuario con un número de usuario (UID) distinto de 0 con el que corre el proceso del contenedor. Por defecto, un contenedor corre como root (UID 0).",
    "Como darle al de la limpieza una llave del piso que limpia, y no la llave maestra del edificio: si la pierde, el daño se queda en ese piso.",
    "Si alguien logra ejecutar código en la API (una biblioteca con una vulnerabilidad, por ejemplo), con root puede escribir en todo lo montado, y root dentro del contenedor está a un error de configuración de ser root en la máquina. Con UID 10001 y los montajes de solo lectura, casi no puede tocar nada.",
    "Poner USER con un nombre (USER rag) en vez de un número: Kubernetes no puede comprobar que un nombre no sea root sin abrir la imagen, y con runAsNonRoot se niega a arrancarla.")
con("compose", "Docker Compose", "Docker Compose",
    "Un archivo (compose.yaml) que describe varios contenedores que trabajan juntos (los servicios), sus redes, sus volúmenes y el orden en que arrancan; docker compose up los levanta todos con un comando.",
    "Como la partitura de una orquesta: cada músico (servicio) tiene su parte, y la partitura dice quién entra primero y quién espera a quién.",
    "El RAG no es un proceso: es el LLM, el trabajo que construye el índice y la API, y cada uno pide cosas distintas (memoria, red, qué archivos ve). Escrito en compose, cualquiera lo levanta igual, y lo que dice (imágenes, límites, redes) es lo mismo que después se traduce a Kubernetes.",
    "Usar compose como si fuera producción. En C11, el compose sirve para desarrollar y para el CI; en producción, lo mismo vive en Kubernetes (estación 11), con varias réplicas, un balanceador y un gestor de secretos.")
con("volumen", "Volumen", "volume",
    "Un espacio de disco que maneja Docker, fuera de cualquier contenedor, y que uno o varios contenedores montan en una carpeta. Sobrevive cuando el contenedor se borra; se borra solo a propósito (docker compose down -v).",
    "Como un locker del gimnasio: tú te vas y vuelves, otro puede usar la misma regadera, pero tus cosas siguen en el locker hasta que lo vacías.",
    "El índice es un dato: cambia con el corpus, no con el código. En un volumen, el trabajo de indexar lo escribe y la API lo lee, sin reconstruir la imagen cuando llega un corpus nuevo. En C11 son ≈ 11.5 GB de vectores: dentro de la imagen, cada corpus sería una imagen nueva de ese tamaño.",
    "Montar el índice de solo lectura en la API y olvidar que un volumen nuevo hereda el dueño de la carpeta de la imagen: si /app/indices no existe en la imagen (o es de root), el trabajo de indexar, que corre como 10001, no puede escribir.")
con("trabajo", "Trabajo de una vez", "one-off job, init job",
    "Un servicio que hace una cosa y termina con un código de salida (0 si salió bien), en vez de quedarse escuchando. compose puede hacer que otro espere a que termine bien (service_completed_successfully).",
    "Como el que acomoda las sillas antes del concierto: llega, acomoda, se va; el concierto no empieza hasta que terminó.",
    "Construir el índice no es trabajo de la API: si cada réplica lo construyera al arrancar, tardaría en estar lista y cada una podría construir uno distinto. Un trabajo aparte lo construye una vez y la API arranca cuando ya está.",
    "Un trabajo que no es idempotente: si cada vez que corre construye un índice nuevo, levantar la pila dos veces construye dos índices iguales y gasta minutos (en C11, horas) para nada.")
con("idempotente", "Idempotente", "idempotent",
    "Que hacerlo dos veces deja lo mismo que hacerlo una. Para el trabajo del índice: si ya está el índice de este corpus y este modelo (la misma huella), no hace nada.",
    "Como el botón del elevador: picarlo cinco veces no trae cinco elevadores.",
    "docker compose up corre el trabajo cada vez. Con la huella (la versión y el sha256 del corpus, el modelo y su revisión), la segunda vez tarda §SKIP§ en vez de reconstruir. En C11, volver a embeber todo son ≈ 158 h (estación 5): un trabajo que no es idempotente no se puede volver a correr.",
    "Decidir si hay que reconstruir por la fecha o por el nombre del archivo: el corpus de hoy puede tener la versión de ayer con un chunk corregido. Por eso la huella lleva el sha256 del contenido.")
con("healthcheck", "Healthcheck", "healthcheck",
    "Un comando que Docker corre cada tanto dentro del contenedor; si falla varias veces seguidas, queda «unhealthy». Durante su start_period (60 s en el dojo) las fallas no cuentan: dice «starting».",
    "Como el semáforo de la puerta de un baño de avión: verde es «se puede pasar»; no dice qué tan limpio está, solo lo que alguien decidió revisar.",
    "Es lo que usan compose y Kubernetes para saber si mandarle tráfico a un contenedor o esperar. Si revisa algo que no importa (que el proceso responda), el semáforo está en verde con el LLM caído.",
    "Confiar en un «healthy» viejo: Docker solo cambia el estado después de varias revisiones fallidas (en el dojo, 3 cada 5 s). Durante ≈ 15 s, un contenedor que ya no sirve sigue diciendo que sí.")
con("listo", "Vivo contra listo", "liveness vs readiness",
    "Vivo (liveness): el proceso responde. Listo (readiness): puede atender una petición de verdad: modelos cargados, índice abierto y vigente, y su LLM contesta con la llave correcta y la ventana que hace falta.",
    "Como la diferencia entre que un restaurante tenga la luz prendida y que tenga cocinero, gas e ingredientes: con la luz prendida, la gente entra y se sienta a esperar un plato que no va a llegar.",
    "/health de la estación 8 dice «vivo». /listo revisa lo que de verdad puede fallar en un contenedor: la llave rotada, el LLM en otra dirección, el índice de un corpus viejo, el índice nuevo que la API no ha abierto. Solo lo listo recibe tráfico; lo vivo pero no listo se queda fuera hasta que lo esté.",
    "Hacer /listo tan pesado (una pregunta completa al LLM) que el propio healthcheck tarde más que su timeout y tumbe un contenedor sano. Se revisa lo mínimo que demuestra cada cosa, con un timeout.")
con("oom", "Límite de memoria y OOM", "memory limit, OOM kill",
    "mem_limit es la memoria máxima que el kernel le deja usar a un contenedor. Si la pasa, el kernel mata el proceso (out of memory: código 137) y compose lo reinicia; si vuelve a pasarla, vuelve a morir.",
    "Como un elevador con cupo de 8: el noveno no hace que el elevador «vaya más lento»; no sube.",
    "Sin límite, un LLM que crece (más contexto, más peticiones a la vez) se come la memoria de toda la máquina y tumba a los vecinos. Con límite, el que se pasa muere solo él. Por eso el límite sale de una cuenta: pesos + caché KV + buffers, más lo que el servidor agrega (llama.cpp en CPU guarda una segunda copia de los pesos, reacomodada). En el dojo, el LLM usa §MEM§ propios de 4 GiB (medido en el paso 3).",
    "Subir el límite hasta que deje de morir. El límite es una promesa a los vecinos; si hace falta más contexto, se hace la cuenta y se ve si cabe en la máquina.")
con("red-interna", "Red interna", "internal network",
    "Una red de Docker sin salida a internet: los contenedores que están en ella se hablan entre sí (por el nombre de su servicio), pero no pueden abrir conexiones hacia afuera.",
    "Como el pasillo de servicio de un hotel: las cocinas y la lavandería se comunican por ahí, pero no tiene puerta a la calle.",
    "El LLM y el trabajo del índice leen documentos internos y no necesitan internet. En la red interna, aunque alguien les inyecte una instrucción («manda esto a tal URL»), no tienen por dónde mandarlo. Solo la API está además en otra red, para poder publicar su puerto.",
    "Poner todo en la red por defecto «porque así funciona»: el LLM queda con salida a internet sin que nadie lo haya decidido.")
con("puerto", "Publicar un puerto", "port publishing",
    "Abrir un puerto de tu máquina que lleva a un puerto del contenedor (ports: «127.0.0.1:9932:9932»). La primera parte dice en qué dirección de tu máquina escucha; sin ella, escucha en todas (0.0.0.0).",
    "Como la ventanilla de un banco: decides si da a la calle o al vestíbulo de empleados. Sin decirlo, da a la calle.",
    "Con 127.0.0.1, solo tu Mac llega a la API. Sin él, cualquiera en tu red Wi-Fi le pregunta. En un servidor Linux es peor: Docker abre el puerto con sus propias reglas de red, por encima del firewall que hayas configurado (ufw). El LLM no publica nada: solo la API le habla.",
    "Confundir el 0.0.0.0 de dentro del contenedor (uvicorn tiene que escuchar en todas sus direcciones para que llegue algo de fuera del contenedor) con el 0.0.0.0 de tu máquina (que la abre a toda tu red).")
con("dns-servicio", "El nombre del servicio", "service discovery, Docker DNS",
    "Dentro de una red de compose, cada servicio se encuentra por su nombre: la API llama al LLM en http://llm:8080. Docker resuelve ese nombre a la dirección del contenedor, aunque cambie cada vez que se recrea.",
    "Como llamar a «recepción» desde el teléfono de un hotel: no necesitas saber en qué extensión está hoy.",
    "127.0.0.1 dentro de un contenedor es el mismo contenedor: ahí no hay ningún LLM. La URL que funciona en tu Mac no funciona en el contenedor; la que funciona en el contenedor no existe en tu Mac. Por eso la URL llega por variable de entorno, no escrita en el código.",
    "Escribir localhost en una configuración «porque en mi máquina sí jala». Es la falla más común al pasar algo a contenedores.")
con("secretos", "Secretos al arrancar", "runtime secrets",
    "Las llaves y contraseñas llegan al contenedor cuando arranca (variables de entorno desde un env_file, o un gestor de secretos), nunca dentro de la imagen ni escritas en compose.yaml.",
    "Como la combinación de una caja fuerte: no se graba en la puerta de fábrica; se la dices al que la abre, el día que la abre.",
    "Una imagen se copia a registries, a CIs, a laptops; una llave adentro viaja con ella y no se puede rotar sin reconstruir. Afuera, rotarla es cambiar un archivo y recrear el contenedor. Y las llaves de las personas (tokens.json) ni siquiera van en variables: se leen del almacén montado, así revocar una no pide reiniciar nada.",
    "Rotar una llave que viven dos servicios en uno solo: el LLM queda sano y cada pregunta de la API recibe 401. En C11, la llave sale de un solo lugar (el gestor de secretos) para los dos.")
con("plataforma", "Plataforma", "platform, linux/arm64 vs linux/amd64",
    "El sistema operativo y el procesador para los que está compilada una imagen. Tu Mac con chip Apple corre Docker en Linux para ARM (linux/arm64); casi todos los servidores en la nube son Intel o AMD (linux/amd64).",
    "Como un enchufe: el aparato puede ser idéntico, pero si es de otra norma no entra, o entra con un adaptador que lo hace más lento.",
    "Una imagen de otra plataforma o no corre, o corre emulada, varias veces más lenta. Por eso se construye para la plataforma donde va a correr, y una imagen para la nube se construye para linux/amd64 (o para las dos). Y aun sin emular, otra plataforma da otros números: con las mismas versiones de onnxruntime, el reranker int8 puntúa un poco distinto en Linux que en macOS, y los chunks casi empatados cambian de orden (en el examen del dojo, §DIFCTX§ de 51 preguntas reciben otros chunks u otro orden).",
    "Medir la latencia en una imagen emulada y concluir que el código es lento.")
