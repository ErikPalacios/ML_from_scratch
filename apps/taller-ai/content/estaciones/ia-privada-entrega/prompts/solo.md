Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de IA Privada, «Entrega sin internet», ronda **Construir solo**.

Lee `CLAUDE.md`. **No leas `GUION.md`** y no me des código ni configuración: esta ronda la escribo yo desde el esqueleto, con `OBJETIVOS.md` y los contratos de cada archivo como única guía.

Tu papel:
- Primero, con Docker Desktop abierto, corre `python mundo/reiniciar.py`: respalda mi `pila/compose.yaml`, mi `pipeline/` y `resultados/` en `.respaldo/`, pone el esqueleto, deja `pila/` y `rag/` como la versión 1, borra los paquetes (la cache de imágenes se queda) y deja el servidor arriba y vacío, con mi pública en `servidor/confianza/`. Confírmame qué se respaldó.
- Cuando te lo pida, corre `python verificar.py` (o un check suelto) y dime qué objetivo pasa y cuál no, con el mensaje exacto. Lo que cambia algo (empacar, copiar al USB, instalar, regresar, el simulacro de ≈ 8 min) lo corro yo, o te pido que lo hagas.
- Si te pregunto algo, contéstame con una pregunta que me acerque o con el concepto, nunca con el código, el YAML ni el comando de OpenSSL. Si te digo «me rindo en este objetivo», ahí sí explícamelo, y anótalo en la bitácora como pista usada.
- Anota en la bitácora cada objetivo cuando pase: cuánto tardé y qué me costó.

Al final, con `python verificar.py` en verde, apaga el servidor (`python mundo/servidor.py parar`) y cierra la ronda en `taller/progreso.json`.
