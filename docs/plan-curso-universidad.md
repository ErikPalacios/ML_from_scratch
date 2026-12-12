# Plan: la materia «Del dato a producción» en la universidad

Borrador del 1 de diciembre de 2026. Hay que ajustarlo cuando se sepa el calendario oficial, la carrera y el semestre de los alumnos, y cómo pide evaluar la universidad.

## 1. Las cuentas

| Dato | Valor |
|---|---|
| Duración | 3 meses ≈ 13 semanas |
| Clases | Lunes a viernes, 1.5 h |
| Total | ≈ 65 sesiones ≈ 97 h (menos días feriados y de examen, quedan ≈ 55–60 sesiones de clase) |
| Evaluaciones | 3 parciales y 1 final |

97 horas es mucho más que una materia típica de 3 horas por semana (≈ 48 h). Da tiempo para que **cada semana combine teoría, laboratorio y proyecto**, en lugar de solo exponer.

## 2. Cómo manejar que no se sabe el nivel

1. **Semana 1 = diagnóstico.** Sirve para medir, no para calificar.
   - Una encuesta: carrera, semestre, materias que ya llevaron, si saben programar, qué computadora tienen (sistema operativo, RAM, GPU) y si la universidad tiene laboratorio.
   - Un quiz corto de 20 min: Python, terminal, git, estadística básica (promedio, mediana, percentil) y qué es un modelo.
   - Una tarea práctica de 30 min en clase: leer un CSV, sacar 3 números y subirlo a un repo.
2. **Con eso se elige uno de tres perfiles de grupo** (sección 4). El temario de la sección 3 es el perfil «medio».
3. **Hay un núcleo y un reto.** Todos hacen el Guiado y Romper con ayuda de cada estación del Dojo. Los que van adelantados hacen además Solo y Romper solo, que valen puntos extra. Así nadie se aburre y nadie se queda atrás.
4. **Los equipos mezclan niveles.** Son de 3 o 4 personas y se arman en la semana 2 con el diagnóstico en la mano: en cada equipo va al menos una persona que ya programa.
5. **Clase invertida.** Las lecciones de Sensei son largas (8–11 mil palabras). Se leen **antes** de clase y la clase es para dudas, la calculadora de la lección y un ejercicio. Se pueden checar con 3 preguntas rápidas al inicio.

## 3. Ritmo de una semana normal

| Día | Qué pasa |
|---|---|
| Lunes | Teoría: la lección de Sensei leída, dudas y calculadora |
| Martes | Teoría: segunda lección o ejercicios de números |
| Miércoles | Laboratorio: Dojo, ronda Guiado |
| Jueves | Laboratorio: Dojo, Romper con ayuda (se meten fallas y se arreglan) |
| Viernes | Proyecto en equipo: avance, revisión entre equipos y dudas |

## 4. Temario semana por semana (perfil medio)

### Parcial 1 · Del dato al dataset (semanas 1–4)

| Semana | Teoría (Sensei) | Laboratorio (Dojo) | Proyecto |
|---|---|---|---|
| 1 | Diagnóstico · El camino completo · La terminal · Python y entornos · Git | Instalar el entorno (Python, git, Docker) en cada máquina | — |
| 2 | Qué es un modelo · Una foto vista por un modelo · Datos, ejemplos y etiquetas · Cómo aprende un modelo | — (se termina la instalación de los rezagados) | Armar equipos y elegir el problema |
| 3 | ¿Aprendió de verdad? · Números grandes y estimaciones · Promedios, medianas y percentiles · Formatos de archivo | Estación 1 · Datos y etiquetas | Conseguir y limpiar el dataset |
| 4 | Bases de datos · Object storage · Repaso | Estación 2 · Versionado y linaje | **Avance 1:** dataset versionado · **Examen parcial 1** (jueves) |

### Parcial 2 · Del dataset al modelo que responde (semanas 5–8)

| Semana | Teoría (Sensei) | Laboratorio (Dojo) | Proyecto |
|---|---|---|---|
| 5 | Redes neuronales y CNNs · Ruido, muestras y pruebas A/B | Estación 3 · Entrenamiento y experimentos | Primer entrenamiento |
| 6 | Comparar distribuciones · Cómo guarda números una computadora · FLOPs y GPU · CPU y GPU | Estación 4 · Gate de evaluación y registry · Estación 5 · Export y paridad · Práctica GPU: el mismo entrenamiento en CPU y en la GPU gratis de Google Colab o Kaggle Notebooks (sin tarjeta), midiendo tiempo y costo equivalente | Gate del modelo (GPU opcional, nunca requisito) |
| 7 | Cómo viaja un mensaje · HTTP · APIs · Latencia y throughput · Timeouts y reintentos | Estación 6 · Código de serving | API que responde |
| 8 | Repaso | — | **Avance 2:** modelo con gate y API · **Examen parcial 2** |

### Parcial 3 · Al contenedor y a la nube (semanas 9–11)

| Semana | Teoría (Sensei) | Laboratorio (Dojo) | Proyecto |
|---|---|---|---|
| 9 | Programa, proceso e hilo · Memoria y disco · Linux, archivos y permisos · Configuración y secretos | Estación 7 · Empaquetado con Docker | La API en un contenedor |
| 10 | Pruebas y CI/CD · Qué es la nube · Máquinas, GPUs y cómo se cobran · Servicios gestionados | Estación 8 · CI/CD y registro de imágenes | Pruebas y CI en el repo |
| 11 | Autenticación y permisos · Datos personales y la ley · Ataques y cadena de suministro | — | **Avance 3:** contenedor con CI · **Examen parcial 3** |

### Final · En producción (semanas 12–13)

| Semana | Teoría (Sensei) | Laboratorio (Dojo) | Proyecto |
|---|---|---|---|
| 12 | Kubernetes · Rollout seguro · La request en vivo · Monitoreo y drift | Demostración en clase de las estaciones 9–12 (opcional hacerlas para los equipos de reto) | Preparar la defensa |
| 13 | — | — | **Presentación y defensa** de cada equipo (estilo ronda de diseño: por qué así y qué pasa si falla) · **Examen final** |

Si el semestre resulta de 12 semanas, se juntan las semanas 11 y 12.

## 5. Los tres perfiles de grupo

| Perfil | Señal en el diagnóstico | Qué cambia |
|---|---|---|
| Inicial | La mayoría no ha usado terminal ni git, o programa poco | El parcial 1 se estira una semana con más Python y terminal. El proyecto termina en «API dentro de un contenedor». Kubernetes y monitoreo se ven solo como teoría. |
| Medio | Programan, pero no han hecho ML ni Docker | El temario de la sección 4 tal cual |
| Avanzado | Ya llevaron ML o tienen proyectos propios | Las estaciones 9–12 entran al parcial 3 y al final. Los equipos pueden hacer como proyecto final una rama: RAG o IA privada. Embeddings y Transformers/LLMs entran en el parcial 2. |

## 6. El proyecto

- **Qué:** un clasificador pequeño con un dataset público que entrene en una laptop sin GPU (por ejemplo Fashion-MNIST, CIFAR-10 o un dataset tabular). Cada equipo lo lleva por el mismo camino que el Dojo: dato → modelo → API → contenedor → CI, y en el final, rollout y monitoreo si les da.
- **Para qué conviene:** cada avance coincide con un parcial, así el proyecto se califica en cuatro partes y no todo al final.
- **Seguimiento:** cada equipo tiene un repo y se le da seguimiento en el tablero de proyectos.

## 7. Evaluación (propuesta, sujeta a las reglas de la universidad)

| Parte | Peso en la materia | Cómo se reparte |
|---|---|---|
| Parcial 1 | 20 % | Examen 40 % · Laboratorios 30 % · Avance del proyecto 30 % |
| Parcial 2 | 20 % | Igual |
| Parcial 3 | 20 % | Igual |
| Final | 40 % | Proyecto y defensa 60 % · Examen 40 % |

Los puntos extra (Solo y Romper solo del Dojo) suman hasta 10 % sobre los laboratorios.

## 8. Pendientes antes de empezar

- [ ] Preguntar a la universidad: fechas, carrera y semestre, cupo, si hay laboratorio con computadoras, el formato oficial del programa y los pesos de evaluación obligatorios.
- [ ] Dejar claro (de preferencia por escrito) que TrueML ya existía, es tuyo y se usa como apoyo de la materia.
- [ ] Probar las estaciones 1–8 del Dojo en Windows (Docker Desktop con WSL2): hoy están probadas solo en Mac.
- [ ] Ver cómo se sigue el Dojo sin Claude Code: los alumnos probablemente no lo tienen. La app ya muestra el código y los comandos de cada paso, así que se puede hacer a mano (y se aprende más), pero hay que confirmarlo estación por estación.
- [ ] Armar el quiz y la encuesta del diagnóstico.
- [ ] Armar los 3 exámenes parciales y el final con las tarjetas de repaso y los ejercicios de Sensei.
- [ ] Escribir la rúbrica del proyecto y de la defensa.
- [ ] Tu propia preparación: ir una semana adelante (rehacer la estación y releer las lecciones de la semana siguiente).
