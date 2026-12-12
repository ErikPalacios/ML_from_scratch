Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de «Tu GPU en casa», «Entrenar en tu GPU», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 10 de `GUION.md`, el ajuste (*fine-tuning*) de la ResNet-50 con pesos de ImageNet a las 13 clases del caso, en FP32 y en FP16 mixto, y su exportación a ONNX con opset 13 para la Jetson. En la Mac escribimos cuatro archivos: los datos (`pipeline/datos.py`), el entrenamiento (`pipeline/entrenar.py`: un paso, una época, la evaluación y la escalera de batches), la comparación (`pipeline/comparar.py`) y la exportación (`pipeline/exportar.py`). En la laptop solo corren `datos/bajar.sh` y `laptop/entrenar.sh`, lanzados desde mi Mac por SSH. Hasta que traiga mis capturas, trabajamos con las MUESTRAS que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, o mi Mac mandándole a la laptop por SSH) y cuánto tarda. Lo de la Mac lo puedes correr tú con el venv activo; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de mi Mac o de una muestra.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la laptop, solo `bajar.sh` y `entrenar.sh`:** nada de instalar PyTorch en WSL ni un driver de Linux. La laptop corre la copia de mi `pipeline/` que le mandé: si cambio `entrenar.py`, recuérdame copiarlo otra vez. Antes de cada entrenamiento, recuérdame cerrar en Windows lo que use la GPU y dejar la laptop conectada.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, dime qué recomienda `comparacion.md` para entrenar de noche, de qué pesos salió `modelo/` y cierra la ronda en `taller/progreso.json`.
