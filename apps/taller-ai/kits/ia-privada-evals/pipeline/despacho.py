"""El cliente del despacho: el de tu RAG (pipeline/llm.py), ahora detrás del gateway (paso 3).

    python pipeline/despacho.py "¿En qué horario atiende soporte?"   # cuenta sus tokens, la ventana, y lo que contesta el gateway

El gateway habla la API de OpenAI, pero no es llama-server: no tiene /tokenize ni /props, y su /utils/token_counter
cuenta con tiktoken (el tokenizer de OpenAI), no con el de Qwen. Tu RAG necesita las dos cosas para armar un prompt
que quepa. Y el despacho pide algo más: que el gateway sepa quién pregunta sin saber su nombre.

Contrato (lo revisa verificar.py cliente; pipeline/api.py lo usa en cada pregunta):
- contador() → el Tokenizer de Qwen3 (modelo/tokenizer/tokenizer.json, con la biblioteca tokenizers), cargado una sola
  vez por proceso. Es el mismo tokenizer de toda la familia Qwen3: cuenta igual que el motor, sin preguntarle.
- seudonimo(persona) → el «user» que ve el gateway: "u-" + los primeros 16 caracteres hexadecimales de
  sha256(SAL + persona), con SAL de rag.env. Siempre el mismo para la misma persona (el registro la puede juntar),
  distinto entre personas, y sin el correo: quien lea el registro no sabe quién es. Sin SAL, ValueError.
- ventana_de(modelos) → int: modelos es la lista «data» de GET /v1/model/info del gateway, con la clave de tu RAG
  (solo trae los modelos que esa clave puede usar: el que pide y su respaldo). Devuelve el MENOR max_input_tokens de
  todos: si el respaldo tiene menos ventana, un prompt que cabe en el grande revienta en el chico justo cuando el
  grande se cae. Si alguno no dice su max_input_tokens, ValueError (no se adivina una ventana). Lista vacía, ValueError.
- ClienteDespacho(persona=None, timeout=60) hereda de llm.Cliente (LLM_URL, CLAVE y ALIAS de rag.env):
  .contar_tokens(texto) → int, con contador(), sin tokens especiales (como /tokenize de llama-server).
  .ventana() → ventana_de(lo que contesta /v1/model/info con su clave); se pide una vez y se guarda.
  .usuario → seudonimo(persona), o None sin persona. Cada petición de chat manda "user": .usuario.
  .modelo_real → x-litellm-model-id de la última respuesta (grande o chico), o None.
  .respaldos → int(x-litellm-attempted-fallbacks) de la última respuesta, o 0.
- cliente_para(persona, timeout=60) → ClienteDespacho(persona, timeout): lo que usa la API.
"""
from __future__ import annotations

import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.comun import MODELO, RAG_ENV, leer_env  # noqa: E402
from llm import Cliente  # noqa: E402

TOKENIZER = MODELO / "tokenizer" / "tokenizer.json"


@lru_cache(maxsize=1)
def contador():
    """El tokenizer de Qwen3, una vez por proceso (leerlo tarda ≈ 0.3 s: no en cada pregunta)."""
    from tokenizers import Tokenizer

    return Tokenizer.from_file(str(TOKENIZER))


def seudonimo(persona: str) -> str:
    sal = leer_env(RAG_ENV).get("SAL")
    if not sal:
        raise ValueError("rag.env no tiene SAL: python pipeline/claves.py")
    return "u-" + hashlib.sha256((sal + persona).encode()).hexdigest()[:16]


def ventana_de(modelos: list[dict]) -> int:
    if not modelos:
        raise ValueError("el gateway no devolvió ningún modelo para esta clave")
    ventanas = {}
    for m in modelos:
        v = (m.get("model_info") or {}).get("max_input_tokens")
        if not v:
            raise ValueError(f"{m.get('model_name')} no dice su max_input_tokens en el gateway (model_info de gateway.yaml)")
        ventanas[m.get("model_name")] = int(v)
    return min(ventanas.values())


class ClienteDespacho(Cliente):
    def __init__(self, persona: str | None = None, timeout: float = 60):
        super().__init__(timeout=timeout)
        self.usuario = seudonimo(persona) if persona else None
        self._ventana: int | None = None

    def contar_tokens(self, texto: str) -> int:
        return len(contador().encode(texto, add_special_tokens=False).ids)

    def ventana(self) -> int:
        if self._ventana is None:
            self._ventana = ventana_de(self._json("GET", f"{self.url}/model/info")["data"])
        return self._ventana

    def _cuerpo(self, *a, **k) -> dict:
        c = super()._cuerpo(*a, **k)
        if self.usuario:
            c["user"] = self.usuario      # quién pregunta, para el registro y la cuota: el seudónimo, nunca el correo
        return c

    @property
    def modelo_real(self) -> str | None:
        return self.cabeceras.get("x-litellm-model-id")

    @property
    def respaldos(self) -> int:
        return int(self.cabeceras.get("x-litellm-attempted-fallbacks") or 0)


def cliente_para(persona: str, timeout: float = 60) -> ClienteDespacho:
    return ClienteDespacho(persona, timeout)


if __name__ == "__main__":
    texto = " ".join(sys.argv[1:]) or "¿En qué horario atiende soporte por teléfono?"
    c = cliente_para("ana.ruiz@marketplace.test")
    ventana = c.ventana()                  # antes del chat: cabeceras son las de la última respuesta (y /model/info también es una)
    r = c.chat([{"role": "user", "content": texto}], max_tokens=48)
    print(json.dumps({"tokens_qwen": c.contar_tokens(texto), "ventana": ventana, "usuario": c.usuario, "contesto": c.modelo_real,
                      "respaldos": c.respaldos, "tokens_prompt_del_motor": r.tokens_prompt, "respuesta": r.texto[:120]}, ensure_ascii=False, indent=1))
