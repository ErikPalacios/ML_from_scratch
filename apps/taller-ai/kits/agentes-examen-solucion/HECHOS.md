# Hechos de fuera de la estación 8 (verificados el 2026-12-18)

Lo único de fuera que dice la página. `contenido.py` los copia de su diccionario `HECHOS`, que sale de aquí.

- **τ-bench** (Yao, Shinn, Razavi, Narasimhan; arXiv 2406.12045, junio de 2024). pass^k = la probabilidad de que las k corridas
  de una tarea salgan bien, promediada sobre tareas; con n corridas y c éxitos, C(c,k)/C(n,k). Califica comparando la base de
  datos al final de la conversación con un estado objetivo anotado, y que la respuesta traiga los datos necesarios. Con
  gpt-4o en retail, pass^1 = 61.2 % y pass^8 menor que 25 % (el texto da solo la cota; los valores por k están en una gráfica).
  El paper avisa que r = 1 puede no bastar (p. ej. devolver sin confirmación explícita viola la política).
- **τ²-bench** (arXiv 2506.07982, junio de 2025): agrega un dominio de doble control (telecom: el agente y el usuario actúan sobre
  el mismo entorno). Su repositorio (sierra-research/tau2-bench, v2.0.0 del 2026-10-20) calcula la recompensa como producto de
  componentes, por omisión la base de datos y lo comunicado; no exige seguir la trayectoria de referencia en retail, airline y
  telecom.
- **BFCL** (Berkeley Function Calling Leaderboard, V4; CSV oficial consultado el 2026-12-18): en multi-turn, Qwen3-32B saca
  47.87 % (function calling) y 43.25 % (prompt); Qwen3-4B-Instruct-2507, 22.12 % y 20.50 %; Qwen3-1.7B, 11.00 %; Qwen3-0.6B,
  3.62 % y 1.38 %. Su multi-turn revisa al final de cada vuelta el estado del backend y la respuesta, y una entrada cuenta como
  correcta solo si pasa las dos en todas las vueltas. No hay fila de Qwen3-4B base (solo la Instruct-2507).
- **Wilson** (1927; NIST Engineering Statistics Handbook §7.2.4.1; Agresti y Coull 1998; Brown, Cai y DasGupta 2001): mejor que
  Wald con muestras chicas y con 0 % o 100 %. 0 de 40 → [0, 8.76 %]; 30 de 40 → [59.8, 85.8 %].
- **Tamaño de muestra, 60 % contra 75 %** (dos proporciones independientes, 95 % de dos colas, 80 % de potencia, fórmula
  estándar): ≈ 152 por grupo (≈ 150). Cálculo propio, no de una fuente que lo dé.
- **Anthropic, «Demystifying evals for AI agents»** (blog de ingeniería, 9 de enero de 2026): pass@k sube con k, pass^k baja; para
  agentes de cara al cliente importa pass^k; conviene calificar lo que el agente produjo (el estado final), no el camino.
- **llama-server**: `cache_prompt` (prendido por omisión) puede dar resultados no deterministas aunque haya semilla, porque los
  logits no son idénticos bit a bit con distintos tamaños de lote (README del servidor).
- **YAML**: la biblioteca estándar de Python no trae lector de YAML (sí `json` y, desde 3.11, `tomllib` para leer TOML).
- **Contaminación**: «Don't Make Your LLM an Evaluation Benchmark Cheater» (arXiv 2311.01964, 2023): la fuga del benchmark al
  entrenamiento sube mucho el resultado sin que el modelo mejore. Cubre entrenamiento, no poner los casos en el prompt (eso lo
  mide esta estación).
