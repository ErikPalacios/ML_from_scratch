"""Pasos 1 a 5: lo que entra en cada llamada al modelo de una conversación larga.

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, medir.py, verificar.py y romper.py; usa estos nombres):
- contar(mensajes, tools, cfg) -> int: los tokens de entrada EXACTOS de una llamada, como los cuenta el servidor.
  Arma el prompt con POST /apply-template {"messages", "tools"} (el texto que de verdad lee el modelo, con la
  plantilla de chat y las tools) y lo cuenta con POST /tokenize {"content": prompt, "add_special": false,
  "parse_special": true}. Usa bucle.pedir(cfg, ruta, cuerpo). Sin tools (None o []), no las mandes. Tiene que dar lo
  mismo que usage.prompt_tokens de esa llamada.                                                       (paso 1)
- VENTANA: la ventana del servidor (CONTEXTO de servidor.env, 8192).
  cabe(n, cfg) -> bool: n tokens de entrada más los cfg.max_tokens de la respuesta caben en VENTANA.
  k_max(t0, delta, salida, ventana=VENTANA) -> int: cuántas llamadas caben si la primera trae t0 tokens y cada una
  suma delta: ⌊(ventana − t0 − salida) / delta⌋ + 1 (0 si ni la primera cabe).
  llamar_con_presupuesto(conv, cfg) -> dict: la respuesta de bucle.llamar(conv.mensajes, cfg, conv.juego.TOOLS),
  pero antes cuenta y, si hace falta, recorta (arriba de RECORTAR_DESDE) y, en modo «completo», compacta (arriba de
  COMPACTAR_DESDE), y vuelve a contar; anota cada uno con conv.evento("recorte" | "compactacion", antes=…,
  despues=…). Si aun así no cabe, lanza bucle.NoCabe sin llamar. Si el servidor contesta 400 con tipo
  "exceed_context_size_error", en modo completo compacta dejando solo el turno en curso y reintenta una vez; si no,
  NoCabe. Otro ErrorModelo lo deja pasar. Guarda la cuenta en la respuesta: r["_contados"] = n.          (paso 2)
- recortar(conv) -> int: en conv.mensajes, cambia el resultado de cada tool de LECTURA (conv.juego.CLASE == "leer")
  fuera de los últimos TURNOS_VIVOS turnos por un talón: un JSON corto con "recortado": true, la tool y con qué se
  vuelve a pedir (el order_id, o la búsqueda y los artículos). Los resultados de las tools que escriben no se tocan:
  son comprobantes. Devuelve cuántos recortó; un talón no se vuelve a recortar.                       (paso 3)
- hechos_vacios() -> dict y anotar(hechos, nombre, args, resultado): después de cada tool (resultado es lo que
  devolvió tools.ejecutar), guarda por código lo que no se puede perder: los pedidos consultados, cada acción hecha
  con su comprobante (reembolso RE-…, etiqueta ET-…, cancelación, dirección) y cada acción pendiente (un reembolso
  que necesita aprobación, un ticket TK-…) con "aprobado_por": None. Nadie aprueba en esta estación; el campo existe
  para que nunca se invente.
  texto_hechos(hechos) -> str: el bloque que ve el modelo; empieza con HECHOS_TITULO y separa lo hecho de lo
  pendiente; cada acción dice qué trae su pedido (si se sabe). No lleva una lista de «pedidos de los que se habló»:
  el modelo la lee como si fueran todos los del cliente.
  compactar(conv, vivos=TURNOS_VIVOS) -> bool: deja los mensajes iniciales, un mensaje system con texto_hechos y los
  últimos `vivos` turnos enteros. Antes, si de un pedido con una acción no se sabe qué trae, lo consulta con la
  tool get_order (conv.juego.ejecutar) y lo anota. Del texto del cliente no se copia nada al bloque: solo lo que
  devolvieron las tools. False si no había nada que compactar.                                        (paso 4)
- mensajes_iniciales(sesion, nota=None) -> list[dict]: el principio del escritorio. El primer mensaje system es
  idéntico byte por byte en todas las conversaciones (bucle.SISTEMA y nada más: ni el nombre, ni la fecha, ni la
  hora); lo de esta sesión (bucle.SESION, y la nota de memoria si hay) va en un segundo mensaje system.  (paso 5)
En el esqueleto, recortar, hechos_vacios, anotar, compactar y mensajes_iniciales traen una versión PROVISIONAL que
ya corre (no recorta, no anota, no compacta; la sesión pegada a las reglas). Cada una se reescribe en su paso.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from bucle import SESION, SISTEMA, ErrorModelo, NoCabe, fecha_larga, llamar, partes, pedir  # noqa: E402
from mundo.comun import leer_env  # noqa: E402

VENTANA = int(leer_env().get("CONTEXTO", 8192))
RECORTAR_DESDE = VENTANA // 2           # 4,096: desde aquí se recortan los resultados viejos
COMPACTAR_DESDE = VENTANA * 3 // 4      # 6,144: desde aquí se compacta (modo completo)
TURNOS_VIVOS = 2                        # los últimos turnos, enteros: ni se recortan ni se compactan
HECHOS_TITULO = "Lo que pasó antes en esta conversación"


# ------------------------------------------------------------------ paso 1: contar como cuenta el servidor
def contar(mensajes: list[dict], tools: list[dict] | None, cfg) -> int:
    raise NotImplementedError("paso 1: contar con /apply-template y /tokenize")


# ------------------------------------------------------------------ paso 2: el presupuesto
def cabe(n: int, cfg) -> bool:
    """La entrada más la respuesta más larga que puede escribir el modelo. Si solo cupiera la entrada, el servidor
    no se quejaría, pero cortaría la respuesta a la mitad."""
    raise NotImplementedError("paso 2: el presupuesto")


def k_max(t0: int, delta: int, salida: int, ventana: int = VENTANA) -> int:
    raise NotImplementedError("paso 2: el presupuesto")


def llamar_con_presupuesto(conv, cfg) -> dict:
    raise NotImplementedError("paso 2: el presupuesto")


# ------------------------------------------------------------------ paso 3: el recorte (con talón)
def recortar(conv) -> int:
    """PROVISIONAL (se reescribe en el paso 3): no recorta nada."""
    return 0


# ------------------------------------------------------------------ paso 4: los hechos y la compactación
def hechos_vacios() -> dict:
    """PROVISIONAL (se reescribe en el paso 4): unos hechos vacíos que nadie llena."""
    return {"pedidos": {}, "hechas": [], "pendientes": []}


def anotar(hechos: dict, nombre: str, args: dict, resultado: dict) -> None:
    """PROVISIONAL (se reescribe en el paso 4): no anota nada."""
    return None


def texto_hechos(hechos: dict) -> str:
    raise NotImplementedError("paso 4: los hechos y la compactación")


def compactar(conv, vivos: int = TURNOS_VIVOS) -> bool:
    """PROVISIONAL (se reescribe en el paso 4): no compacta nada."""
    return False


# ------------------------------------------------------------------ paso 5: un prefijo que no cambia
def mensajes_iniciales(sesion, nota: str | None = None) -> list[dict]:
    """PROVISIONAL (se reescribe en el paso 5): lo que haría cualquiera, todo en un solo mensaje system."""
    texto = SISTEMA + "\n" + SESION.format(fecha=fecha_larga(sesion.tienda.reloj), nombre=sesion.nombre,
                                           cliente=sesion.cliente)
    if nota:
        texto += "\n" + nota
    return [{"role": "system", "content": texto}]
