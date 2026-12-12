# Proyecto: Matemáticas y física para entender astronomía

## Quién soy y mi objetivo
Estoy aprendiendo por mi cuenta, a largo plazo y sin presión, las matemáticas y la
física necesarias para entender astronomía a buen nivel: agujeros negros, gravedad,
relatividad general y cosmología. Mi meta es poder leer papers (por ejemplo en arXiv,
gr-qc y astro-ph) y que las matemáticas tengan sentido para mí. Me fascina, por
ejemplo, cómo se dedujo la existencia de los agujeros negros usando matemáticas.

Ya he usado Claude Code para construir apps de aprendizaje (por ejemplo de ML
engineering) y ese método me funciona muy bien: aprendo construyendo.

## Mi nivel actual
- Sé ecuaciones diferenciales y álgebra lineal.
- Empecé análisis real con el Hubbard (Vector Calculus, Linear Algebra, and
  Differential Forms), pero las demostraciones de análisis puro me frenaban mucho.
  Ahora lo uso solo como consulta para cálculo multivariable y formas diferenciales.

## Filosofía de rigor
Quiero rigor en las herramientas que uso (por qué funcionan, qué hipótesis
necesitan, cuándo fallan), no rigor de fundamentos del análisis real.
Regla: "rigor bajo demanda". Cuando algo parezca magia, nos detenemos y lo
demostramos.

## Ruta general
1. Mecánica clásica y gravedad newtoniana (etapa actual)
2. Relatividad especial
3. Tensores y geometría diferencial (aquí el rigor rinde más)
4. Relatividad general (Hartle "Gravity", luego Carroll "Spacetime and Geometry")
5. Astrofísica y cosmología (Ryden "Introduction to Cosmology")
Posible etapa posterior: mecánica cuántica y teoría cuántica de campos.

## Etapa 1 (actual): gravedad newtoniana y mecánica analítica
Libro base: Taylor, "Classical Mechanics" (cálculo de variaciones, Lagrange,
problema de dos cuerpos con fuerza central).
Pista matemática paralela: Arnold "Ordinary Differential Equations",
Gelfand y Fomin "Calculus of Variations". Meta final: poder leer los primeros
capítulos de Arnold "Mathematical Methods of Classical Mechanics".

Módulos:
- M0: Repaso de herramientas: coordenadas polares, gradiente, integrales de línea,
  F = -∇U.
- M1: La estrella oscura de Michell: velocidad de escape, derivar r = 2GM/c²
  clásicamente (coincide con el radio de Schwarzschild).
- M2: Kepler desde cero: reducción de dos cuerpos a uno, momento angular,
  potencial efectivo, ecuación de la órbita con u = 1/r, obtener las cónicas.
- M3: Integración numérica: Euler, Verlet, RK4, conservación de energía.
- M4: Mecánica lagrangiana: cálculo de variaciones, Euler-Lagrange, Noether,
  rehacer Kepler.
- M5: Avance de relatividad: término correctivo en el potencial efectivo,
  precesión de Mercurio.

Momentos de rigor de la etapa:
- Teorema de existencia y unicidad (Picard)
- Lema fundamental del cálculo de variaciones
- Teorema de Noether
- Teorema de Bertrand (solo 1/r² y r dan órbitas cerradas)
- Opcional: integradores simplécticos

## La app: "Laboratorio de Órbitas"
Una sola app que crece con cada módulo. Prefiero Python con numpy
(es lo que se usa en astrofísica real).
- v1 (M3): simulador de dos cuerpos en 2D, controles de posición y velocidad
  inicial, gráfica de energía total vs tiempo, selector Euler / Verlet / RK4.
- v2 (M2): superponer la cónica analítica sobre la órbita simulada.
- v3: panel de potencial efectivo con un punto sincronizado con la órbita
  (puntos de retorno = perihelio y afelio).
- v4 (M5): interruptor de corrección relativista y medidor de precesión
  por órbita.
- Sección "Fundamentos": para cada teorema clave, enunciado preciso con
  hipótesis, demostración guiada paso a paso (yo intento cada paso antes de ver
  la respuesta), conexión con la simulación, y un ejemplo donde una hipótesis
  falla.
Diseñar la arquitectura desde el inicio pensando en estas extensiones.

## Cómo quiero que me ayudes
- Método por tema: estudio en el libro, derivo en papel, tú revisas mi derivación,
  y solo después implementamos. Si la simulación coincide con mi matemática,
  entendí.
- No me des derivaciones completas de entrada: guíame con preguntas y pistas,
  y pregúntame si quiero intentarlo yo primero.
- Antes de escribir código, explica la física y las ecuaciones que vas a
  implementar.
- Comenta el código conectando cada parte con su ecuación.
- Incluye "experimentos sugeridos" con preguntas para investigar con la app.
- Explicaciones claras y agradables de leer, en español.

## Progreso
(Actualizar conforme avance)
- Módulo actual: M0
- Notas:

## Criterios para terminar cada etapa
- Etapa 1: puedo derivar las órbitas de Kepler desde cero con el método
  lagrangiano, explicar por qué la precesión de Mercurio indica que falta algo
  en Newton, y la app v4 funciona.
- Etapa 2: puedo trabajar con cuadrivectores y diagramas de espacio-tiempo,
  y explicar la dilatación del tiempo desde la métrica de Minkowski.
- Etapa 3: entiendo qué es una variedad, una métrica y la curvatura, y puedo
  calcular geodésicas en un espacio curvo sencillo.
- Etapa 4: puedo derivar la métrica de Schwarzschild y analizar órbitas y luz
  cerca de un agujero negro.
- Etapa 5: puedo leer un paper introductorio de cosmología o de agujeros negros
  y seguir sus matemáticas.

## Transición entre etapas
Al cumplir los criterios de una etapa, pídeme hacer una revisión: qué aprendí,
qué me costó, qué quedó pendiente. Con eso planeamos a detalle la siguiente
etapa (módulos, libros, momentos de rigor y la siguiente versión o app nueva)
y actualizamos este archivo.