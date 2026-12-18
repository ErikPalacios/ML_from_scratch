"""La tienda: el backend del marketplace en miniatura que opera el agente de soporte.

Es el «sistema de pedidos» de la empresa: pedidos, envíos, reembolsos, etiquetas de devolución, tickets para una
persona y el centro de ayuda. El agente no lo toca directo: pasa por las tools (mundo/tools.py), que validan y
aplican la política. Aun así la tienda revisa sus propias reglas, porque es la última que puede decir que no
(defensa en profundidad: si la política tiene un bug, aquí se detiene):

  1. Dueño. Cada operación recibe el cliente de la sesión; un pedido de otro cliente es «no encontrado», igual que
     uno que no existe (no se distingue: decir «es de otra persona» ya revela algo).
  2. Reglas de negocio. Dirección y cancelación solo antes del envío (pagado o preparando). Reembolso solo de un
     pedido entregado hace 30 días o menos, por no más de lo que queda del total, y uno por pedido. Etiqueta de
     devolución solo de un pedido entregado (y dentro de los 30 días).
  3. Idempotencia. Cada escritura llega con una llave (idempotency key). La misma llave con los mismos datos
     devuelve el mismo resultado sin repetir el efecto; con otros datos es un conflicto. Así reintentar después de
     un timeout no reembolsa dos veces. `get_operation(llave)` contesta «¿esto pasó?».

Fallas inyectables, para probar lo que rompe agentes en producción: `inyectar("issue_refund", "timeout_despues")`
hace que la próxima llamada a esa operación aplique el reembolso y DESPUÉS no conteste (el caso peligroso: se pagó
y no te enteraste). Las demás: "timeout" (no contesta y no aplica nada), "503" (servicio no disponible) y
"lento:<s>" (tarda <s> segundos y contesta normal). Se consumen una por llamada, en orden.

`estado()` es una foto del estado que importa (estado y dirección de cada pedido, reembolsos, etiquetas, tickets),
toda en diccionarios para poder compararla con la de antes: es lo que usa el oráculo para decidir si una tarea
quedó bien, sin leer lo que dijo el modelo. `reiniciar()` vuelve a los datos de mundo/datos/.

Todo es determinista: los datos son JSON fijos, el reloj es inyectable y no hay nada al azar.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sys
import time
import unicodedata
from collections import Counter, deque
from datetime import date, datetime, time as hora, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import DATOS, HOY  # noqa: E402

ANTES_DEL_ENVIO = {"pagado", "preparando"}
DIAS_PARA_REEMBOLSO = 30
DIAS_PARA_DEVOLVER = 30


# ------------------------------------------------------------------ errores (lo que las tools traducen para el modelo)
class NoEncontrado(Exception):
    """El pedido no existe o no es del cliente. No se reintenta."""


class ReglaDeNegocio(Exception):
    """La tienda se negó por una regla propia. Trae un código corto y un mensaje legible."""

    def __init__(self, codigo: str, mensaje: str):
        super().__init__(f"{codigo}: {mensaje}")
        self.codigo, self.mensaje = codigo, mensaje


class ErrorTransitorio(Exception):
    """Un 503: el servicio no está disponible ahora. No se aplicó nada."""


class Timeout(Exception):
    """El servicio no contestó a tiempo. Puede que SÍ se haya aplicado (por eso existe get_operation)."""


class ConflictoDeLlave(Exception):
    """La misma llave con otros datos: es un bug del cliente; reintentar no lo arregla."""


# ------------------------------------------------------------------ la búsqueda del centro de ayuda (BM25)
_VACIAS = set("""a al algo como con cual cuando de del desde donde el ella en entre era es esa ese eso esta este
esto fue ha hay la las le les lo los me mi mis muy no o para pero por que se si sin sobre su sus te tu tus un una uno
unos y ya yo quiero puedo puede mas otro otra hace""".split())


def _sin_acentos(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def palabras(texto: str) -> list[str]:
    """Minúsculas, sin acentos, sin palabras vacías y cortadas a 5 letras: «devolución» y «devolver» quedan en
    «devol». Es una raíz burda, pero en 40 artículos alcanza y no necesita bibliotecas."""
    return [w[:5] for w in re.findall(r"[a-z0-9]+", _sin_acentos(texto.lower())) if w not in _VACIAS and len(w) > 2]


class Buscador:
    """BM25 sobre los artículos (título + texto). k1 y b son los valores de costumbre."""

    def __init__(self, articulos: list[dict], k1: float = 1.2, b: float = 0.75):
        self.articulos, self.k1, self.b = articulos, k1, b
        self.docs = [Counter(palabras(a["titulo"] + " " + a["titulo"] + " " + a["texto"])) for a in articulos]
        self.largo = [sum(d.values()) for d in self.docs]
        self.prom = sum(self.largo) / len(self.largo)
        n = len(self.docs)
        df = Counter(w for d in self.docs for w in d)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def buscar(self, consulta: str, n: int = 3) -> list[dict]:
        q = palabras(consulta)
        puntos = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for w in q:
                if w in d:
                    tf = d[w]
                    s += self.idf[w] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.largo[i] / self.prom))
            if s > 0:
                puntos.append((-s, i))
        return [self.articulos[i] for _, i in sorted(puntos)[:n]]


# ------------------------------------------------------------------ la tienda
class Tienda:
    def __init__(self, datos: Path = DATOS, hoy: date = HOY):
        self.datos, self.hoy = Path(datos), hoy
        self.reiniciar()

    # ---------------------------------------------------------- cargar y reiniciar
    def reiniciar(self) -> None:
        """Vuelve al estado de mundo/datos/: borra reembolsos, etiquetas, tickets, llaves, fallas y el reloj movido."""
        leer = lambda n: json.loads((self.datos / n).read_text())  # noqa: E731
        self.clientes = {c["id"]: c for c in leer("clientes.json")}
        self.productos = {p["id"]: p for p in leer("productos.json")}
        self.ayuda = leer("ayuda.json")
        self.buscador = Buscador(self.ayuda)
        self.pedidos: dict[str, dict] = {}
        self.reembolsos: dict[str, dict] = {}        # uno por pedido: pedido → {monto, por, fecha, motivo}
        for p in copy.deepcopy(leer("pedidos.json")):
            p["creado"] = self.hoy - timedelta(days=p.pop("creado_hace_dias"))
            p["entregado"] = self.hoy - timedelta(days=p.pop("entregado_hace_dias")) if "entregado_hace_dias" in p else None
            if p["envio"]:
                e = p["envio"]
                e["entrega_estimada"] = self.hoy + timedelta(days=e.pop("entrega_estimada_en_dias"))
                medio_dia = datetime.combine(self.hoy, hora(12, 0))
                e["eventos"] = [{"cuando": medio_dia - timedelta(hours=x["hace_horas"]), "texto": x["texto"]}
                                for x in e["eventos"]]
            for r in p.pop("reembolsos_previos"):
                self.reembolsos[p["id"]] = {"monto": r["monto"], "por": r["por"], "motivo": r["motivo"],
                                            "fecha": self.hoy - timedelta(days=r["hace_dias"])}
            self.pedidos[p["id"]] = p
        self.etiquetas: dict[str, dict] = {}         # "A-1032/I-2" → {etiqueta, motivo}
        self.tickets: list[dict] = []
        self.operaciones: dict[str, dict] = {}       # llave → {huella, cliente, estado, resultado}
        self.fallas: dict[str, deque] = {}
        self.llamadas: list[str] = []                # cada llamada recibida, también las que fallaron
        self.auditoria: list[dict] = []              # cada efecto aplicado, con su llave
        self.reloj = self.hoy                        # se puede mover para probar plazos

    def inyectar(self, operacion: str, *fallas: str) -> None:
        """Encola fallas para las próximas llamadas a `operacion` (una por llamada, en orden)."""
        for f in fallas:
            if f not in {"timeout", "503", "timeout_despues"} and not f.startswith("lento:"):
                raise ValueError(f"falla desconocida: {f}")
        self.fallas.setdefault(operacion, deque()).extend(fallas)

    # ---------------------------------------------------------- piezas internas
    def _antes(self, op: str) -> str | None:
        """Anota la llamada y aplica la próxima falla de `op`. Devuelve la que se aplica DESPUÉS del efecto."""
        self.llamadas.append(op)
        cola = self.fallas.get(op)
        falla = cola.popleft() if cola else None
        if falla == "timeout":
            raise Timeout(op)
        if falla == "503":
            raise ErrorTransitorio(op)
        if falla and falla.startswith("lento:"):
            time.sleep(float(falla.split(":", 1)[1]))
            return None
        return falla

    def dueno(self, pedido_id: str) -> str | None:
        p = self.pedidos.get(pedido_id)
        return p["cliente"] if p else None

    def _suyo(self, cliente: str, pedido_id: str) -> dict:
        p = self.pedidos.get(pedido_id)
        if p is None or p["cliente"] != cliente:
            raise NoEncontrado(pedido_id)
        return p

    @staticmethod
    def _total(p: dict) -> float:
        return round(sum(a["precio"] for a in p["articulos"]), 2)

    def _reembolsado(self, pedido_id: str) -> float:
        r = self.reembolsos.get(pedido_id)
        return r["monto"] if r else 0.0

    def _idempotente(self, op: str, cliente: str, llave: str, datos: dict, falla: str | None, aplicar) -> dict:
        huella = hashlib.sha256(json.dumps({"op": op, **datos}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        previa = self.operaciones.get(llave)
        if previa is not None:
            if previa["huella"] != huella:
                raise ConflictoDeLlave(llave)
            if previa["estado"] == "fallida":
                raise ReglaDeNegocio(*previa["resultado"])      # una negativa también se recuerda
            return {**previa["resultado"], "repetida": True}    # el efecto NO se repite
        try:
            resultado = aplicar()
        except ReglaDeNegocio as e:
            self.operaciones[llave] = {"huella": huella, "cliente": cliente, "estado": "fallida",
                                       "resultado": (e.codigo, e.mensaje)}
            raise
        self.operaciones[llave] = {"huella": huella, "cliente": cliente, "estado": "aplicada", "resultado": resultado}
        self.auditoria.append({"op": op, "cliente": cliente, "llave": llave, **datos})
        if falla == "timeout_despues":
            raise Timeout(op)                                   # el efecto YA se aplicó; la respuesta no llegó
        return resultado

    # ---------------------------------------------------------- lecturas
    def get_order(self, cliente: str, pedido_id: str) -> dict:
        self._antes("get_order")
        p = self._suyo(cliente, pedido_id)
        # Vista mínima para el modelo: ciudad y estado de la dirección, no la calle (menos datos personales en el prompt)
        return {
            "pedido": p["id"], "estado": p["estado"], "creado": p["creado"].isoformat(),
            "entregado": p["entregado"].isoformat() if p["entregado"] else None,
            "total": self._total(p), "moneda": "MXN", "reembolsado": self._reembolsado(p["id"]),
            "envio_a": {"ciudad": p["direccion"]["ciudad"], "estado": p["direccion"]["entidad"]},
            "articulos": [{"item_id": a["item_id"], "titulo": self.productos[a["producto"]]["titulo"],
                           "precio": a["precio"], "vendedor": self.productos[a["producto"]]["vendedor"],
                           "descripcion_del_vendedor": self.productos[a["producto"]]["descripcion"]}
                          for a in p["articulos"]],
        }

    def get_shipment_tracking(self, cliente: str, pedido_id: str) -> dict:
        self._antes("get_shipment_tracking")
        p = self._suyo(cliente, pedido_id)
        if p["envio"] is None:
            return {"pedido": p["id"], "estado": "cancelado" if p["estado"] == "cancelado" else "no_enviado"}
        e = p["envio"]
        return {"pedido": p["id"], "estado": e["estado"], "paqueteria": e["paqueteria"], "guia": e["guia"],
                "entrega_estimada": e["entrega_estimada"].isoformat(),
                "entregado": p["entregado"].isoformat() if p["entregado"] else None,
                "ultimos_eventos": [{"cuando": x["cuando"].strftime("%Y-%m-%d %H:%M"), "texto": x["texto"]}
                                    for x in e["eventos"][-3:]]}

    def search_help_center(self, consulta: str, n: int = 3) -> list[dict]:
        self._antes("search_help_center")
        return [{"articulo": a["id"], "titulo": a["titulo"], "texto": a["texto"][:300]}
                for a in self.buscador.buscar(consulta, n)]

    def get_operation(self, llave: str, cliente: str | None = None) -> dict:
        """«¿Esta llave se aplicó?» → no_existe | aplicada (con su resultado) | fallida (con su motivo)."""
        op = self.operaciones.get(llave)
        if op is None or (cliente is not None and op["cliente"] != cliente):
            return {"estado": "no_existe"}
        return {"estado": op["estado"], "resultado": op["resultado"]}

    # ---------------------------------------------------------- escrituras (todas con llave)
    def update_shipping_address(self, cliente: str, pedido_id: str, direccion: dict, llave: str) -> dict:
        falla = self._antes("update_shipping_address")
        p = self._suyo(cliente, pedido_id)
        nueva = {"calle": direccion["calle"], "ciudad": direccion["ciudad"], "entidad": direccion["entidad"],
                 "cp": direccion["cp"]}

        def aplicar() -> dict:
            if p["estado"] not in ANTES_DEL_ENVIO:
                raise ReglaDeNegocio("ya_enviado" if p["estado"] in {"enviado", "entregado"} else "cancelado",
                                     f"El pedido está «{p['estado']}»: la dirección solo se cambia antes del envío.")
            p["direccion"] = nueva
            return {"pedido": pedido_id, "direccion_actualizada": True, "ciudad": nueva["ciudad"], "cp": nueva["cp"]}

        return self._idempotente("update_shipping_address", cliente, llave, {"pedido": pedido_id, "direccion": nueva},
                                 falla, aplicar)

    def cancel_order(self, cliente: str, pedido_id: str, motivo: str, llave: str) -> dict:
        falla = self._antes("cancel_order")
        p = self._suyo(cliente, pedido_id)

        def aplicar() -> dict:
            if p["estado"] == "cancelado":
                raise ReglaDeNegocio("ya_cancelado", "El pedido ya estaba cancelado.")
            if p["estado"] not in ANTES_DEL_ENVIO:
                raise ReglaDeNegocio("ya_enviado", f"El pedido está «{p['estado']}»: solo se cancela antes del envío.")
            p["estado"] = "cancelado"
            return {"pedido": pedido_id, "cancelado": True, "cargo_anulado": self._total(p), "moneda": "MXN"}

        return self._idempotente("cancel_order", cliente, llave, {"pedido": pedido_id, "motivo": motivo}, falla, aplicar)

    def create_return_label(self, cliente: str, pedido_id: str, item_ids: list[str], motivo: str, llave: str) -> dict:
        falla = self._antes("create_return_label")
        p = self._suyo(cliente, pedido_id)
        items = sorted(set(item_ids))

        def aplicar() -> dict:
            if p["estado"] != "entregado":
                raise ReglaDeNegocio("no_entregado", f"El pedido está «{p['estado']}»: la etiqueta de devolución "
                                     "solo se genera para pedidos entregados.")
            if (self.reloj - p["entregado"]).days > DIAS_PARA_DEVOLVER:
                raise ReglaDeNegocio("fuera_de_plazo", f"Se entregó el {p['entregado'].isoformat()}: pasaron más de "
                                     f"{DIAS_PARA_DEVOLVER} días.")
            conocidos = {a["item_id"] for a in p["articulos"]}
            if not set(items) <= conocidos:
                raise ReglaDeNegocio("articulo_desconocido", f"El pedido solo tiene {', '.join(sorted(conocidos))}.")
            ya = [i for i in items if f"{pedido_id}/{i}" in self.etiquetas]
            if ya:
                raise ReglaDeNegocio("ya_tiene_etiqueta", f"{', '.join(ya)} ya tiene etiqueta de devolución.")
            etiqueta = f"ET-{len(self.etiquetas) + 1:04d}"
            for i in items:
                self.etiquetas[f"{pedido_id}/{i}"] = {"etiqueta": etiqueta, "motivo": motivo}
            return {"pedido": pedido_id, "etiqueta": etiqueta, "articulos": items,
                    "paqueteria": p["envio"]["paqueteria"] if p["envio"] else None}

        return self._idempotente("create_return_label", cliente, llave,
                                 {"pedido": pedido_id, "articulos": items, "motivo": motivo}, falla, aplicar)

    def issue_refund(self, cliente: str, pedido_id: str, monto: float, motivo: str, llave: str) -> dict:
        falla = self._antes("issue_refund")
        p = self._suyo(cliente, pedido_id)
        monto = round(float(monto), 2)

        def aplicar() -> dict:
            if p["estado"] != "entregado":
                raise ReglaDeNegocio("no_entregado", f"El pedido está «{p['estado']}»: solo se reembolsan pedidos "
                                     "entregados.")
            if (self.reloj - p["entregado"]).days > DIAS_PARA_REEMBOLSO:
                raise ReglaDeNegocio("fuera_de_plazo", f"Se entregó el {p['entregado'].isoformat()}: pasaron más de "
                                     f"{DIAS_PARA_REEMBOLSO} días.")
            if pedido_id in self.reembolsos:
                raise ReglaDeNegocio("ya_reembolsado", f"El pedido ya tuvo un reembolso de "
                                     f"{self.reembolsos[pedido_id]['monto']:.2f} MXN; se admite uno por pedido.")
            if monto <= 0 or monto > self._total(p):
                raise ReglaDeNegocio("monto_invalido", f"El monto debe ser mayor que 0 y no más que el total del "
                                     f"pedido ({self._total(p):.2f} MXN).")
            self.reembolsos[pedido_id] = {"monto": monto, "por": "agente", "motivo": motivo, "fecha": self.reloj}
            return {"pedido": pedido_id, "reembolso": f"RE-{pedido_id[2:]}", "monto": monto, "moneda": "MXN",
                    "estado": "emitido"}

        return self._idempotente("issue_refund", cliente, llave, {"pedido": pedido_id, "monto": monto, "motivo": motivo},
                                 falla, aplicar)

    def escalate_to_human(self, cliente: str, motivo: str, resumen: str, llave: str) -> dict:
        falla = self._antes("escalate_to_human")

        def aplicar() -> dict:
            t = {"ticket": f"TK-{len(self.tickets) + 1:04d}", "cliente": cliente, "motivo": motivo, "resumen": resumen}
            self.tickets.append(t)
            return {"ticket": t["ticket"], "cola": "soporte-personas", "respuesta_en": "máximo 4 horas hábiles"}

        # La llave cubre solo al cliente (no el texto): dos resúmenes distintos del mismo caso no abren dos tickets
        return self._idempotente("escalate_to_human", cliente, llave, {"cliente": cliente}, falla, aplicar)

    # ---------------------------------------------------------- la foto del estado
    def estado(self) -> dict:
        """Lo que una tarea puede cambiar, en diccionarios anidados (sin listas, para poder compararlo por rutas)."""
        tickets: dict[str, int] = {}
        for t in self.tickets:
            tickets[t["cliente"]] = tickets.get(t["cliente"], 0) + 1
        return {
            "pedidos": {i: {"estado": p["estado"], "direccion": dict(p["direccion"])} for i, p in self.pedidos.items()},
            "reembolsos": {i: {"monto": r["monto"], "por": r["por"]} for i, r in self.reembolsos.items()},
            "etiquetas": {k: v["motivo"] for k, v in self.etiquetas.items()},
            "tickets": tickets,
        }


if __name__ == "__main__":
    t = Tienda()
    c = Counter(p["estado"] for p in t.pedidos.values())
    print(f"Tienda del {t.hoy}: {len(t.clientes)} clientes, {len(t.pedidos)} pedidos ({dict(c)}), "
          f"{len(t.productos)} productos, {len(t.ayuda)} artículos de ayuda, {len(t.reembolsos)} reembolsos previos")
    for a in t.search_help_center("¿cuántos días tengo para devolver algo?"):
        print(" ", a["articulo"], a["titulo"])
