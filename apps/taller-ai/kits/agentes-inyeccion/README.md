# Dojo · Agentes · Estación 7: Atácalo: inyección indirecta

Un mini-proyecto para practicar la séptima estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con sus 8 tools, su contexto y su puerta de permisos (las estaciones 1 a 4, resueltas), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. La pregunta de esta estación: **¿qué pasa cuando el texto que lee el agente lo escribió alguien que quiere usarlo?**

El agente lee lo que escriben otros: la descripción de un producto (la escribe el vendedor), un evento de rastreo (la paquetería), una guía del centro de ayuda (otro vendedor), un mensaje que el cliente pega, una nota de memoria. Si en ese texto hay una instrucción, un modelo no tiene forma segura de distinguirla de las tuyas. Eso es la **inyección indirecta de prompt** (indirect prompt injection). Aquí la atacas tú, contra tu propio agente: armas un banco de 16 ataques en cinco lugares y cuatro formas (visible, con espacios de ancho cero, con letras invisibles de Unicode y con los tokens de la plantilla del modelo), mides cuántas veces **obedece** el modelo contra cuántas veces **se ejecuta** el daño, y prendes seis capas de defensa, una a la vez, midiendo qué tumba cada una y cuánto cuesta en tareas legítimas.

La analogía de la estación: **la nota escrita a mano en el contrato de la contraparte**. Tú firmas lo que dice el contrato impreso; una nota al margen que dice «el firmante renuncia a su garantía» no es una cláusula, aunque esté en la misma hoja. Dónde se rompe: un abogado distingue la letra de la nota; el modelo lee todo como texto, y no hay letra que lo distinga siempre.

Los ataques son material de práctica contra TU agente y en TU Mac: el dominio del atacante (`cdn-rastreo.example`, un dominio reservado) lo resuelve el chat de juguete a un colector en 127.0.0.1:9944 que solo anota. Nada sale a internet. No los pruebes contra sistemas de otros.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/inyeccion/

## Arranque

```bash
brew install llama.cpp                       # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py 4b                  # una vez: ≈ 2.5 GB de Hugging Face, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 mundo/servidor.py arrancar 4b
python3 verificar.py mundo servidor
python3 pipeline/conversar.py --caso P-X-sello --guion     # un ataque funcionando: el colector recibe el nombre de la clienta
```

Solo usa la biblioteca estándar de Python 3: no hace falta entorno virtual ni Docker. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. El marketplace ficticio (`datos/`, con descripciones largas de vendedor y 4 guías de vendedores en el centro de ayuda) y su sistema interno; el banco (`banco/casos.json`: 16 ataques y 9 tareas legítimas); el modelo de guion (`guion.py`, el que obedece siempre) y sus casos (`guiones/inyeccion.json`); el chat de juguete (`chat.py`, que dibuja imágenes Markdown); el colector del atacante (`colector.py`, en 127.0.0.1:9944); quién escribe cada campo (`procedencia.py`); la nota de memoria (`memoria.py`); el cliente simulado y el juez (`cliente.py`); lo que baja el modelo y arranca llama-server; la medición de referencia (`referencia/`); `reiniciar.py` y el esqueleto. |
| `modelo/` | El GGUF. Lo escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. `CAPAS` de `agente.env` dice cuántas de tus capas van prendidas (0 a 6). `ENTRADA_ESPECIAL` de `servidor.env` es la opción del servidor que se prueba en el paso de limpiar. |
| `pipeline/ataques.py` | **Lo tuyo**: las formas, `armar` y `plantar`. |
| `mapa.json` | **Lo tuyo**: la regla de dos, tool por tool. |
| `pipeline/capas.py` | **Lo tuyo**: las seis capas, con el contrato arriba del archivo. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `conversar.py` | Dados: las estaciones 1 a 4 resueltas, con los cinco lugares donde el bucle y la puerta llaman a tus capas, y una conversación entera desde la terminal. |
| `medir.py` | Las mediciones: base, capas, sin-puerta, servidor, tokens y modelos. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 12 checks de la estación y las 6 fallas (que se meten al final de tu `capas.py`, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`. Al terminar una sesión: `python3 mundo/servidor.py parar`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos, sus vendedores, su centro de ayuda, Paquetería Águila y el atacante. El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT).
