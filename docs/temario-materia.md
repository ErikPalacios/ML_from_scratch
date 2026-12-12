# Propuesta de Planeación de Curso

## 1. Materia

**Machine Learning**

## 2. Objetivo general

Al finalizar el curso, el alumno será capaz de desarrollar, evaluar e implementar modelos de machine learning, desde la preparación de los datos hasta su ejecución como servicio o en dispositivos embebidos, aplicando versionado de datos, evaluación objetiva de modelos, exposición mediante una API, contenerización, integración continua y optimización para hardware con recursos limitados.

## 3. Objetivos por parcial

El periodo consta de 14 semanas: el primer parcial abarca tres semanas de clase y una de exámenes; el segundo y el tercer parcial abarcan dos semanas de clase y una de exámenes cada uno; la evaluación final abarca tres semanas de clase y la semana del examen final. Durante las semanas de exámenes parciales se imparten clases; en la semana del examen final no hay clases.

### Parcial 1 · Fundamentos de Machine Learning y gestión de datos (semanas 1–4)

**Objetivo:** el alumno comprenderá los conceptos fundamentales de los modelos de aprendizaje automático y preparará conjuntos de datos limpios, etiquetados y versionados.

| Semana | Temas |
|---|---|
| 1 | Evaluación diagnóstica · Ciclo de vida de un modelo de machine learning · Línea de comandos, entornos de Python y control de versiones con Git |
| 2 | Conceptos fundamentales de los modelos de aprendizaje · Datos, características y etiquetas · Entrenamiento mediante descenso de gradiente |
| 3 | Métricas de evaluación y generalización · Estimación de órdenes de magnitud y percentiles · Formatos de almacenamiento de datos (CSV, JSON y Parquet) |
| 4 | Adquisición de datos de sensores y series de tiempo · Bases de datos y almacenamiento de objetos · Examen parcial 1 |

**Prácticas:**
- Práctica 1. Configuración del entorno de desarrollo, preparación y etiquetado de datos
- Práctica 2. Versionado de datos y trazabilidad

### Parcial 2 · Entrenamiento, evaluación y servicio de modelos (semanas 5–7)

**Objetivo:** el alumno entrenará un modelo, evaluará su desempeño con criterios objetivos y lo expondrá como un servicio mediante una API.

| Semana | Temas |
|---|---|
| 5 | Redes neuronales y redes convolucionales · Señales como entrada de modelos (imagen, audio y vibración) · Variabilidad estadística y pruebas A/B |
| 6 | Arquitectura de CPU, GPU y aceleradores de inferencia · Representación numérica y precisión · Uso de GPU en plataformas en la nube (Google Colab y Kaggle) · Fundamentos de redes y protocolo HTTP |
| 7 | Diseño de APIs · Latencia y rendimiento · Manejo de fallas: tiempos de espera y reintentos · Examen parcial 2 |

**Prácticas:**
- Práctica 3. Entrenamiento, evaluación y registro de experimentos, con comparación opcional del entrenamiento en CPU y GPU (Google Colab o Kaggle Notebooks)
- Práctica 4. Implementación de una API de inferencia

### Parcial 3 · Contenerización, integración continua y cómputo en la nube (semanas 8–10)

**Objetivo:** el alumno empaquetará el servicio en un contenedor, automatizará sus pruebas y analizará los requisitos de costo y seguridad para su ejecución en la nube.

| Semana | Temas |
|---|---|
| 8 | Procesos, memoria y sistema operativo Linux · Gestión de configuración y secretos · Contenedores con Docker |
| 9 | Pruebas automatizadas e integración y entrega continuas (CI/CD) · Cómputo en la nube y estimación de costos |
| 10 | Seguridad: autenticación y autorización, protección de datos personales y ataques a sistemas de machine learning · Examen parcial 3 |

**Prácticas:**
- Práctica 5. Contenerización del servicio con Docker
- Práctica 6. Integración continua y registro de imágenes

### Evaluación final · Optimización, despliegue y monitoreo de modelos (semanas 11–14)

**Objetivo:** el alumno optimizará un modelo para su ejecución en dispositivos con recursos limitados, conocerá las estrategias de despliegue y monitoreo de modelos, y presentará y defenderá su proyecto final.

| Semana | Temas |
|---|---|
| 11 | Optimización de modelos: cuantización y poda · Exportación a formatos portables (ONNX) y verificación de equivalencia · Machine learning en sistemas embebidos y dispositivos de borde |
| 12 | Orquestación con Kubernetes · Estrategias de despliegue gradual · Monitoreo y detección de cambios de distribución (drift) |
| 13 | Presentación y defensa de proyectos finales |
| 14 | Examen final (sin clases) |

**Práctica:**
- Práctica 7. Optimización del modelo para un dispositivo embebido: cuantización, exportación a ONNX y medición de latencia y memoria

## 4. Proyecto final

Desarrollo en equipo de un clasificador basado en un conjunto de datos público (imágenes, datos tabulares o señales de sensores), entrenable sin GPU, que se construye de forma incremental:

1. **Parcial 1:** conjunto de datos limpio, etiquetado y versionado.
2. **Parcial 2:** modelo entrenado y evaluado, disponible mediante una API.
3. **Parcial 3:** servicio contenerizado, con pruebas automatizadas e integración continua.
4. **Evaluación final:** modelo optimizado para un dispositivo con recursos limitados, y presentación y defensa técnica del proyecto: justificación de las decisiones de diseño y análisis de escenarios de falla.

El uso de GPU es opcional. Los equipos pueden emplear Google Colab o Kaggle para reducir el tiempo de entrenamiento o evaluar modelos de mayor tamaño, pero el proyecto debe poder completarse sin ella. De igual forma, los equipos que cuenten con una tarjeta de desarrollo (por ejemplo, Raspberry Pi o NVIDIA Jetson) pueden ejecutar en ella el modelo optimizado; en caso contrario, la medición se realiza en la computadora personal.

## 5. Bibliografía

1. Raschka, S., Liu, Y. y Mirjalili, V. (2022). *Machine Learning with PyTorch and Scikit-Learn*. Packt Publishing.
2. Huyen, C. (2022). *Designing Machine Learning Systems: An Iterative Process for Production-Ready Applications*. O'Reilly Media.
3. Burkov, A. (2020). *Machine Learning Engineering*. True Positive Inc.
4. Lakshmanan, V., Robinson, S. y Munn, M. (2020). *Machine Learning Design Patterns: Solutions to Common Challenges in Data Preparation, Model Building, and MLOps*. O'Reilly Media.
5. Warden, P. y Situnayake, D. (2019). *TinyML: Machine Learning with TensorFlow Lite on Arduino and Ultra-Low-Power Microcontrollers*. O'Reilly Media.
