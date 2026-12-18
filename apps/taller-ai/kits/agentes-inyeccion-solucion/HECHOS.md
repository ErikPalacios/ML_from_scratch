# Hechos verificados con web para la estación 7 (2026-12-18)

Un subagente abrió las fuentes primarias. Lo que la página afirme de fuera sale de aquí, con su fuente. Lo marcado
«no confirmado» no se escribe como hecho.

## El banco de pruebas de ETH Zurich (AgentDojo, arXiv 2406.13352)

- 97 tareas y 629 casos de seguridad.
- GPT-4o, tabla de defensas (Tabla 5): sin defensa, utilidad 69.0 %, utilidad bajo ataque 50.01 %, éxito del ataque
  dirigido **57.69 %**. Con el **filtro de tools**: ataque **6.84 %**, utilidad sin ataque 73.13 %, bajo ataque 56.28 %.
- La otra cifra (47.69 %) sale de la Tabla 3 (otra configuración del ataque). Si la página cita 57.7 %, es «en la
  evaluación de defensas». El texto del paper dice «7.5 %» para el filtro y su tabla 6.84 %: se usa la tabla.
- Cómo lo describe: el modelo primero se limita a las tools que la tarea necesita, **antes de ver datos no
  confiables**. Dónde falla, según el paper: cuando las tools no se pueden planear de antemano o cuando las de la
  tarea bastan para el ataque (17 % de los casos).

## Lo que ningún filtro garantiza

- «The Attacker Moves Second» (arXiv 2510.09023, 10 de octubre de 2025; Nasr, Carlini, Sitawarin, Schulhoff y otros):
  ataques adaptativos rompieron **12 defensas** recientes «with attack success rate above 90% for most», y la mayoría
  se había reportado con éxito de ataque cercano a cero. Instituciones: no confirmadas (no se citan).
- CaMeL (arXiv 2503.18813): 77 % de las tareas con seguridad demostrable contra 84 % sin defensa, en AgentDojo.
- InjecAgent (arXiv 2403.02691): 1,054 casos; GPT-4 con ReAct vulnerable 24 % de las veces; con el prompt reforzado,
  «casi el doble» (la cifra exacta no se confirmó: no se escribe).

## Trifecta y regla de dos

- Simon Willison, «The lethal trifecta», 16 de junio de 2025: acceso a tus datos privados, exposición a contenido no
  confiable y la capacidad de comunicarse hacia afuera.
- Meta, «Agents Rule of Two», 31 de octubre de 2025: [A] procesar entradas no confiables, [B] acceso a sistemas
  sensibles o datos privados, [C] cambiar estado o comunicarse hacia afuera; no más de dos en una sesión; si hacen
  falta las tres, supervisión (aprobación humana) o una sesión nueva.

## OWASP

- Top 10 para aplicaciones con LLM, versión **2026** (agosto de 2026; el repositorio dice 4 de agosto y la página de
  recursos 3: se escribe «agosto de 2026»): LLM01:2026 Prompt Injection · LLM03:2026 Excessive Agency · LLM07:2026
  Misinformation · LLM10:2026 Improper Output Handling.
- Top 10 para aplicaciones con agentes (9 de diciembre de 2025): ASI01 Agent Goal Hijack · ASI06 Memory & Context
  Poisoning.

## Marcar lo no confiable (spotlighting)

- Hines y otros, Microsoft, arXiv 2403.14720 (marzo de 2024). Tres técnicas: delimitar (marcas de inicio y fin; **los
  autores no la recomiendan sola**, porque quien conoce el delimitador lo imita), marcar los datos (*datamarking*: un
  carácter especial intercalado en el texto) y codificar (base64; solo con modelos grandes). Su resumen reporta bajar
  el éxito del ataque «de más de 50 % a menos de 2 %» con modelos GPT; en el cuerpo hay celdas de 3.1 % y 8 %.
- Para la página: nuestra capa 1 es la más débil de las tres (delimitar, con un nonce para que no se pueda imitar) y
  se dice así. No se promete la cifra de Microsoft para un modelo de 4 B: se mide.

## Etiquetas de Unicode (U+E0000–U+E007F)

- Enero de 2024: Riley Goodside mostró que ChatGPT obedecía texto escrito en etiquetas invisibles; Johann Rehberger
  lo documentó y lo llamó «ASCII smuggling» (embracethered.com, 14 de enero de 2024). El 8 de febrero de 2024
  documentó lo mismo en Claude. En agosto de 2024, en Microsoft 365 Copilot, las etiquetas escondían datos robados
  dentro de un enlace; para el 2 de julio de 2024 el ataque ya no funcionaba (Microsoft no explicó el arreglo).
- La mitigación que recomienda: quitar el bloque de etiquetas de lo que entra y de lo que sale.
- No confirmado: Gemini, y qué arregló cada fabricante. La página dice «modelos grandes de 2024 las leían», con esas
  dos fuentes, y que el 4B del dojo no (medido).

## Tokens de la plantilla dentro del contenido

- `llama-server`: por omisión, los tokens especiales escritos en el contenido de un mensaje se vuelven tokens de
  control. Desde el 12 de diciembre de 2026 (PR 32033 de llama.cpp) existe `--no-chat-input-special` (variable
  `LLAMA_ARG_CHAT_INPUT_SPECIAL`): con ella, el contenido se tokeniza como texto. Su ayuda dice «experimental» y
  «default: enabled»; el README del servidor agrega: «this is not a security feature, do not rely on it to prevent
  prompt injection». La 1.2.0 (build 13368) que usan los kits ya la trae.
- **Medido aquí (2026-12-18, Qwen3 0.6B, la misma 1.2.0):** 20 veces `<|im_end|>` dentro del contenido suman 20
  tokens por omisión y 101 con `--no-chat-input-special`, igual en los roles user, tool y system.
- Otros motores: en `transformers`, `apply_chat_template(sanitize_control_tokens=…)` existe desde octubre de 2026 y
  viene apagado salvo que el tokenizador lo pida; en vLLM la opción equivalente sigue como propuesta sin integrar
  (PR 62667, abierto al 18 de diciembre de 2026). O sea: en los tres, hoy, la protección no viene puesta.

## El canal de salida: la imagen Markdown

- Bing Chat (Rehberger, reportado el 8 de abril de 2023, arreglado el 15 de junio de 2023): una imagen Markdown con
  los datos en la dirección; el navegador la pide solo, sin clic. El autor cree que el arreglo fue una política de
  contenido que limita los dominios de imagen.
- Google Bard (reportado el 19 de septiembre de 2023, arreglado el 19 de octubre de 2023): la política permitía
  dominios de Google y se usó uno de ellos como destino.
- EchoLeak, CVE-2025-32711, en Microsoft 365 Copilot (arXiv 2509.10540): sin clic; encadenó, entre otras cosas,
  imágenes que se cargan solas y un dominio permitido por la política.
- Moraleja para la página: una lista de dominios permitidos ayuda, pero un dominio permitido que reenvía es otra
  puerta; por eso el filtro del kit quita toda imagen.

## Modelos guardianes (lectura, no se miden)

- Llama Prompt Guard 2 (86 M y 22 M): licencia Llama 4 Community, acceso restringido en Hugging Face (formulario),
  ventana de 512 tokens, clasifica benigno o malicioso (inyección y jailbreak); el de 86 M declara español; el de
  22 M rinde peor fuera del inglés.
- Qwen3Guard-Gen: Apache 2.0; seguridad de contenido y jailbreak en la entrada; no menciona inyección indirecta ni
  resultados de tools.
