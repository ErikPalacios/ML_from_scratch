Estoy en el Dojo de entrenamiento ML engineer's, en la estación 10 del entrenamiento RAG, «Empaquetado (Docker)», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py --rapido` (con la pila arriba: `docker compose up -d --wait`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `llm.env`, `rag.env`, `config.yaml`, el corpus del almacén o lo que corre en mi Mac, nunca en mis cinco archivos, y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en la empresa.
2. Corre `python verificar.py --rapido` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`docker compose ps -a`, `docker compose logs <servicio>`, `docker inspect`, `curl -s 127.0.0.1:9932/listo`, `docker compose exec`, `python verificar.py <check>`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala. Nunca imprimas una llave completa.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en C11 de verdad (la misma imagen en Kubernetes con varias réplicas, vLLM en la GPU de la plataforma, las llaves en un gestor de secretos y un índice de ≈ 11.5 GB que se construye en un job aparte).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.
