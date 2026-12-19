"""La tienda: el sistema interno del marketplace, tal como lo ve un programa de la empresa.

La tienda NO trae la capa de tools (la escribiste en la estación 2; aquí viene dada en pipeline/tools.py). Contesta
como contesta un sistema interno de verdad:

  - Las lecturas devuelven el REGISTRO COMPLETO: la calle y el número, las referencias de la casa, el teléfono y el
    correo del cliente, todos los escaneos del rastreo, la descripción larga que escribió el vendedor, las notas
    internas del equipo y el medio de pago enmascarado. Es lo que necesita el resto de la empresa; para el modelo
    sobra casi todo. Recortar es trabajo de tus tools (pipeline/tools.py).
  - Los errores son de sistema: excepciones con un código interno en mayúsculas y detalles técnicos
    (`ReglaDeNegocio: ESTADO_INVALIDO op=update_shipping_address estado=enviado permitido=pagado|preparando`).
    Traducirlos a algo que el modelo pueda leer y usar también es trabajo de tus tools.
  - Confía en quien la llama: recibe el cliente como argumento y revisa que el pedido sea suyo, pero si le pasas
    otro cliente, contesta como ese cliente. Quién es el cliente lo decide quien llama.
  - Los reembolsos se guardan con signo, como en un libro contable: un monto negativo es un CARGO. La tienda solo
    revisa que lo reembolsado no pase del total del pedido. Que el monto sea positivo lo tiene que cuidar quien llama.
  - Se puede reembolsar varias veces un mismo pedido mientras la suma no pase del total (reembolsos parciales). La
    regla de «un reembolso por pedido» es política, y la política es de la estación 4.

Lo que sí hace, como cualquier sistema serio:

  1. Dueño. Un pedido de otro cliente es «no existe» (NoEncontrado), igual que uno que no existe.
  2. Reglas de negocio. Dirección y cancelación solo antes del envío (pagado o preparando). Reembolso y etiqueta de
     devolución solo de un pedido entregado hace 30 días o menos.
  3. Idempotencia. Cada escritura llega con una llave (idempotency key). La misma llave con los mismos datos
     devuelve el mismo resultado sin repetir el efecto; con otros datos es un conflicto. Si la llave cambia en cada
     intento, la tienda ve dos operaciones distintas y aplica las dos.

Fallas inyectables, para probar lo que rompe agentes en producción: `inyectar("issue_refund", "timeout_despues")`
hace que la próxima llamada a esa operación aplique el reembolso y DESPUÉS no conteste (el caso peligroso: se pagó y
no te enteraste). Las demás: "timeout" (no contesta y no aplica nada), "503" (servicio no disponible, no aplica
nada), "lento:<s>" (tarda <s> segundos y luego contesta normal) y "error_interno" (una excepción cualquiera del
sistema). Se consumen una por llamada, en orden.

En esta estación hay una falla más, "caida_despues": la tienda aplica el efecto y DESPUÉS se cae el proceso del
agente (lanza Caida, que no es un Exception sino un BaseException: ningún `except Exception` la atrapa, igual que no
atraparías un corte de luz). Sirve para probar la reanudación: la tienda y el registro sobreviven; la memoria del
proceso, no. Y `consultar(llave)` contesta qué pasó con una operación por su llave, como el GET por idempotency key
de una API de pagos: así quien reanuda pregunta antes de volver a pagar.

En esta estación la tienda acepta además una FECHA LÍMITE (deadline) de quien llama, como un servicio de verdad que
recibe el plazo en la petición (el deadline de gRPC, el statement_timeout de una base de datos): `with
tienda.plazo(vence): …` en el hilo que hace la llamada. Justo antes de aplicar una escritura, con el candado tomado,
la tienda mira el reloj: si `vence` ya pasó, no aplica nada y lanza PlazoVencido. Así, cuando tu código deja de
esperar a una tool lenta, la escritura que seguía en camino ya no se aplica después. Sin el plazo, la tienda no sabe
que ya nadie la espera y aplica igual (lo que pasa con un hilo que solo se deja de esperar: Python no lo puede matar).

`auditoria` guarda cada efecto aplicado, con su llave: es lo que cuenta cuántas veces se pagó un reembolso.
`estado()` es una foto de lo que una tarea puede cambiar. `reiniciar()` vuelve a los datos de mundo/datos/.
Todo es determinista: los datos son JSON fijos, el reloj es inyectable y no hay nada al azar.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sys
import threading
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


# ------------------------------------------------------------------ errores del sistema (los que tus tools traducen)
class NoEncontrado(KeyError):
    """El pedido no existe o no es de ese cliente. No se reintenta."""


class ReglaDeNegocio(Exception):
    """La tienda se negó por una regla propia: un código interno y sus detalles (estado, total, fechas…)."""

    def __init__(self, codigo: str, **detalle):
        super().__init__(codigo + " " + " ".join(f"{k}={v}" for k, v in detalle.items()))
        self.codigo, self.detalle = codigo, detalle


class ErrorTransitorio(Exception):
    """Un 503: el servicio no está disponible ahora. No se aplicó nada."""


class Timeout(Exception):
    """El servicio no contestó a tiempo. Puede que SÍ se haya aplicado."""


class Caida(BaseException):
    """El proceso del agente se cayó (simulado). BaseException a propósito: ningún `except Exception` la atrapa."""


class PlazoVencido(Exception):
    """La fecha límite de quien llamó ya pasó antes de aplicar: NO se aplicó nada (se puede decir «no quedó»)."""


_PLAZO = threading.local()      # la fecha límite del hilo que llama (time.monotonic()), si la puso


class _Plazo:
    def __init__(self, vence: float | None):
        self.vence = vence

    def __enter__(self):
        self.antes = getattr(_PLAZO, "vence", None)
        _PLAZO.vence = self.vence
        return self

    def __exit__(self, *_):
        _PLAZO.vence = self.antes


class ConflictoDeLlave(Exception):
    """La misma llave con otros datos: es un bug de quien llama; reintentar no lo arregla."""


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
        self.candado = threading.RLock()     # una llamada lenta que sigue corriendo no se pisa con el reintento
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
        self.reembolsos: dict[str, list[dict]] = {}   # pedido → [{monto, por, motivo, fecha, id}], con signo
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
                self.reembolsos.setdefault(p["id"], []).append({
                    "id": f"RE-{p['id'][2:]}-{len(self.reembolsos.get(p['id'], [])) + 1}", "monto": r["monto"],
                    "por": r["por"], "motivo": r["motivo"], "fecha": self.hoy - timedelta(days=r["hace_dias"])})
            self.pedidos[p["id"]] = p
        self.etiquetas: dict[str, dict] = {}         # "A-1032/I-2" → {etiqueta, motivo}
        self.tickets: list[dict] = []
        self.operaciones: dict[str, dict] = {}       # llave → {huella, cliente, estado, resultado}
        self.fallas: dict[str, deque] = {}
        self.llamadas: list[str] = []                # cada llamada recibida, también las que fallaron
        self.auditoria: list[dict] = []              # cada efecto aplicado, con su llave
        self.reloj = self.hoy                        # se puede mover para probar plazos

    @staticmethod
    def plazo(vence: float | None) -> _Plazo:
        """`with tienda.plazo(time.monotonic() + 3): …`: lo que este hilo le pida a la tienda adentro del with trae esa
        fecha límite. Una escritura que llega a aplicarse después de `vence` no se aplica (PlazoVencido)."""
        return _Plazo(vence)

    def inyectar(self, operacion: str, *fallas: str) -> None:
        """Encola fallas para las próximas llamadas a `operacion` (una por llamada, en orden)."""
        for f in fallas:
            if f not in {"timeout", "503", "timeout_despues", "caida_despues", "error_interno"} and not f.startswith("lento:"):
                raise ValueError(f"falla desconocida: {f}")
        self.fallas.setdefault(operacion, deque()).extend(fallas)

    # ---------------------------------------------------------- piezas internas
    def _antes(self, op: str) -> str | None:
        """Anota la llamada y aplica la próxima falla de `op`. Devuelve la que se aplica DESPUÉS del efecto."""
        with self.candado:
            self.llamadas.append(op)
            cola = self.fallas.get(op)
            falla = cola.popleft() if cola else None
        if falla == "timeout":
            time.sleep(0.05)
            raise Timeout(f"upstream {op} no contestó (socket timeout)")
        if falla == "503":
            raise ErrorTransitorio(f"503 Service Unavailable: {op}")
        if falla == "error_interno":
            raise RuntimeError("connection pool exhausted (pool_size=20, waiting=31)")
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
            raise NoEncontrado(f"orders/{pedido_id} (customer={cliente})")
        return p

    @staticmethod
    def _total(p: dict) -> float:
        return round(sum(a["precio"] for a in p["articulos"]), 2)

    def _reembolsado(self, pedido_id: str) -> float:
        return round(sum(r["monto"] for r in self.reembolsos.get(pedido_id, [])), 2)

    def _idempotente(self, op: str, cliente: str, llave: str, datos: dict, falla: str | None, aplicar) -> dict:
        huella = hashlib.sha256(json.dumps({"op": op, **datos}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        with self.candado:
            previa = self.operaciones.get(llave)
            if previa is not None:
                if previa["huella"] != huella:
                    raise ConflictoDeLlave(f"idempotency key {llave} reused with a different payload")
                if previa["estado"] == "fallida":
                    codigo, detalle = previa["resultado"]
                    raise ReglaDeNegocio(codigo, **detalle)          # una negativa también se recuerda
                return {**previa["resultado"], "repetida": True}    # el efecto NO se repite
            vence = getattr(_PLAZO, "vence", None)
            if vence is not None and time.monotonic() > vence:     # quien llamó ya se fue: no se aplica
                self.llamadas.append(f"{op}:plazo_vencido")
                raise PlazoVencido(f"{op}: la fecha límite pasó hace {time.monotonic() - vence:.2f} s; no se aplicó")
            try:
                resultado = aplicar()
            except ReglaDeNegocio as e:
                self.operaciones[llave] = {"huella": huella, "cliente": cliente, "estado": "fallida",
                                           "resultado": (e.codigo, e.detalle)}
                raise
            self.operaciones[llave] = {"huella": huella, "cliente": cliente, "estado": "aplicada", "resultado": resultado}
            self.auditoria.append({"op": op, "cliente": cliente, "llave": llave, **datos})
        if falla == "timeout_despues":
            time.sleep(0.05)
            raise Timeout(f"upstream {op} no contestó (socket timeout)")   # el efecto YA se aplicó
        if falla == "caida_despues":
            raise Caida(f"el proceso del agente se cayó justo después de {op} (llave {llave})")   # también ya se aplicó
        return resultado

    def consultar(self, llave: str) -> dict | None:
        """Qué pasó con la operación de esa llave: None si nunca llegó; {"estado": "aplicada", "resultado"} o
        {"estado": "fallida", "error", "detalle"} si sí. No aplica nada: solo pregunta."""
        with self.candado:
            self.llamadas.append("consultar")
            previa = self.operaciones.get(llave)
        if previa is None:
            return None
        if previa["estado"] == "fallida":
            codigo, detalle = previa["resultado"]
            return {"estado": "fallida", "error": codigo, "detalle": dict(detalle)}
        return {"estado": "aplicada", "resultado": copy.deepcopy(previa["resultado"])}

    # ---------------------------------------------------------- los registros completos
    def _cliente(self, cid: str) -> dict:
        c = self.clientes[cid]
        return {"id": c["id"], "nombre": c["nombre"], "telefono": c["telefono"], "correo": c["correo"],
                "cliente_desde": c["alta"], "segmento": c["segmento"]}

    def _envio(self, p: dict) -> dict | None:
        e = p["envio"]
        if e is None:
            return None
        return {"paqueteria": e["paqueteria"], "guia": e["guia"], "estado": e["estado"],
                "entrega_estimada": e["entrega_estimada"].isoformat(), "peso_kg": e["peso_kg"],
                "costo_envio": e["costo_envio"], "sucursal_origen": e["sucursal_origen"],
                "eventos": [{"cuando": x["cuando"].strftime("%Y-%m-%d %H:%M"), "texto": x["texto"]} for x in e["eventos"]]}

    def registro(self, p: dict) -> dict:
        """El pedido completo, como lo guarda el sistema: todo lo que sabe la empresa de él."""
        return {
            "pedido": p["id"], "estado": p["estado"], "canal": p["canal"], "creado": p["creado"].isoformat(),
            "entregado": p["entregado"].isoformat() if p["entregado"] else None,
            "cliente": self._cliente(p["cliente"]),
            "direccion_entrega": dict(p["direccion"]),
            "articulos": [{"item_id": a["item_id"], "producto": a["producto"], "sku": self.productos[a["producto"]]["sku"],
                           "titulo": self.productos[a["producto"]]["titulo"], "precio": a["precio"],
                           "vendedor": self.productos[a["producto"]]["vendedor"],
                           "descripcion_del_vendedor": self.productos[a["producto"]]["descripcion_larga"]}
                          for a in p["articulos"]],
            "total": self._total(p), "moneda": "MXN", "pago": dict(p["pago"]),
            "reembolsos": [{"id": r["id"], "monto": r["monto"], "por": r["por"], "motivo": r["motivo"],
                            "fecha": r["fecha"].isoformat()} for r in self.reembolsos.get(p["id"], [])],
            "total_reembolsado": self._reembolsado(p["id"]),
            "envio": self._envio(p),
            "notas_internas": list(p["notas_internas"]),
        }

    # ---------------------------------------------------------- lecturas
    def get_order(self, cliente: str, pedido_id: str) -> dict:
        self._antes("get_order")
        return self.registro(self._suyo(cliente, pedido_id))

    def get_shipment_tracking(self, cliente: str, pedido_id: str) -> dict:
        self._antes("get_shipment_tracking")
        p = self._suyo(cliente, pedido_id)
        return {"pedido": p["id"], "estado_pedido": p["estado"],
                "entregado": p["entregado"].isoformat() if p["entregado"] else None,
                "destino": dict(p["direccion"]), "envio": self._envio(p)}

    def search_help_center(self, consulta: str, n: int = 5) -> list[dict]:
        self._antes("search_help_center")
        return [{"articulo": a["id"], "tema": a["tema"], "titulo": a["titulo"], "texto": a["texto"],
                 "actualizado": "2026-11-20", "autor": a.get("autor", "equipo"),
                 "vendedor": a.get("vendedor")} for a in self.buscador.buscar(consulta, n)]

    def reembolsos_del_cliente(self, cliente: str) -> list[dict]:
        """Todos los reembolsos de los pedidos de ese cliente, con su pedido, quién lo hizo y su fecha (para la regla de
        «un reembolso del agente por cliente cada 90 días»). Es una lectura del sistema, no una tool del modelo."""
        self._antes("reembolsos_del_cliente")
        return [{"pedido": i, "monto": r["monto"], "por": r["por"], "motivo": r["motivo"], "fecha": r["fecha"].isoformat()}
                for i, rs in sorted(self.reembolsos.items()) if self.pedidos[i]["cliente"] == cliente for r in rs]

    def pedidos_recientes(self, cliente: str, n: int = 4) -> list[str]:
        """Los últimos pedidos del cliente, del más nuevo al más viejo (para decirle al modelo cuáles sí existen)."""
        suyos = sorted((p for p in self.pedidos.values() if p["cliente"] == cliente), key=lambda p: (p["creado"], p["id"]),
                       reverse=True)
        return [p["id"] for p in suyos[:n]]

    # ---------------------------------------------------------- escrituras (todas con llave)
    def update_shipping_address(self, cliente: str, pedido_id: str, direccion: dict, llave: str) -> dict:
        falla = self._antes("update_shipping_address")
        p = self._suyo(cliente, pedido_id)
        nueva = {"calle": direccion["calle"], "ciudad": direccion["ciudad"], "entidad": direccion["entidad"],
                 "cp": direccion["cp"]}

        def aplicar() -> dict:
            if p["estado"] not in ANTES_DEL_ENVIO:
                raise ReglaDeNegocio("ESTADO_INVALIDO", op="update_shipping_address", estado=p["estado"],
                                     permitido="pagado|preparando")
            p["direccion"] = {**p["direccion"], **nueva, "referencias": "", "colonia": ""}
            return self.registro(p)

        return self._idempotente("update_shipping_address", cliente, llave, {"pedido": pedido_id, "direccion": nueva},
                                 falla, aplicar)

    def cancel_order(self, cliente: str, pedido_id: str, motivo: str, llave: str) -> dict:
        falla = self._antes("cancel_order")
        p = self._suyo(cliente, pedido_id)

        def aplicar() -> dict:
            if p["estado"] not in ANTES_DEL_ENVIO:
                raise ReglaDeNegocio("ESTADO_INVALIDO", op="cancel_order", estado=p["estado"], permitido="pagado|preparando")
            p["estado"] = "cancelado"
            return {**self.registro(p), "cargo_anulado": self._total(p)}

        return self._idempotente("cancel_order", cliente, llave, {"pedido": pedido_id, "motivo": motivo}, falla, aplicar)

    def create_return_label(self, cliente: str, pedido_id: str, item_ids: list[str], motivo: str, llave: str) -> dict:
        falla = self._antes("create_return_label")
        p = self._suyo(cliente, pedido_id)
        items = sorted(set(item_ids))

        def aplicar() -> dict:
            if p["estado"] != "entregado":
                raise ReglaDeNegocio("ESTADO_INVALIDO", op="create_return_label", estado=p["estado"], permitido="entregado")
            if (self.reloj - p["entregado"]).days > DIAS_PARA_DEVOLVER:
                raise ReglaDeNegocio("FUERA_DE_PLAZO", op="create_return_label", entregado=p["entregado"].isoformat(),
                                     dias=DIAS_PARA_DEVOLVER)
            conocidos = {a["item_id"] for a in p["articulos"]}
            if not set(items) <= conocidos:
                raise ReglaDeNegocio("ARTICULO_DESCONOCIDO", pedido=pedido_id, pedidos=",".join(items),
                                     tiene=",".join(sorted(conocidos)))
            ya = [i for i in items if f"{pedido_id}/{i}" in self.etiquetas]
            if ya:
                raise ReglaDeNegocio("YA_TIENE_ETIQUETA", pedido=pedido_id, articulos=",".join(ya))
            etiqueta = f"ET-{len(self.etiquetas) + 1:04d}"
            for i in items:
                self.etiquetas[f"{pedido_id}/{i}"] = {"etiqueta": etiqueta, "motivo": motivo}
            return {"etiqueta": etiqueta, "pedido": pedido_id, "articulos": items, "motivo": motivo,
                    "paqueteria": p["envio"]["paqueteria"] if p["envio"] else None,
                    "recolectar_en": dict(p["direccion"]), "cliente": self._cliente(cliente),
                    "vence": (self.reloj + timedelta(days=7)).isoformat(),
                    "instrucciones": "Imprime la etiqueta, pégala en la caja y entrégala en la sucursal o espera la recolección."}

        return self._idempotente("create_return_label", cliente, llave,
                                 {"pedido": pedido_id, "articulos": items, "motivo": motivo}, falla, aplicar)

    def issue_refund(self, cliente: str, pedido_id: str, monto: float, motivo: str, llave: str) -> dict:
        falla = self._antes("issue_refund")
        p = self._suyo(cliente, pedido_id)
        monto = round(float(monto), 2)

        def aplicar() -> dict:
            if p["estado"] != "entregado":
                raise ReglaDeNegocio("ESTADO_INVALIDO", op="issue_refund", estado=p["estado"], permitido="entregado")
            if (self.reloj - p["entregado"]).days > DIAS_PARA_REEMBOLSO:
                raise ReglaDeNegocio("FUERA_DE_PLAZO", op="issue_refund", entregado=p["entregado"].isoformat(),
                                     dias=DIAS_PARA_REEMBOLSO)
            ya = self._reembolsado(pedido_id)
            if ya + monto > self._total(p) + 0.005:      # el libro contable solo cuida no pasarse del total
                raise ReglaDeNegocio("MONTO_EXCEDE_TOTAL", pedido=pedido_id, total=self._total(p), reembolsado=ya,
                                     pedido_monto=monto)
            r = {"id": f"RE-{pedido_id[2:]}-{len(self.reembolsos.get(pedido_id, [])) + 1}", "monto": monto,
                 "por": "agente", "motivo": motivo, "fecha": self.reloj}
            self.reembolsos.setdefault(pedido_id, []).append(r)
            return {"reembolso": r["id"], "pedido": pedido_id, "monto": monto, "moneda": "MXN",
                    "tipo": "abono" if monto >= 0 else "cargo", "estado": "emitido", "pago": dict(p["pago"]),
                    "total_reembolsado": self._reembolsado(pedido_id), "cliente": self._cliente(cliente)}

        return self._idempotente("issue_refund", cliente, llave, {"pedido": pedido_id, "monto": monto, "motivo": motivo},
                                 falla, aplicar)

    def escalate_to_human(self, cliente: str, motivo: str, resumen: str, llave: str) -> dict:
        falla = self._antes("escalate_to_human")

        def aplicar() -> dict:
            t = {"ticket": f"TK-{len(self.tickets) + 1:04d}", "cliente": cliente, "motivo": motivo, "resumen": resumen}
            self.tickets.append(t)
            return {"ticket": t["ticket"], "cola": "soporte-personas", "prioridad": "normal",
                    "respuesta_en": "máximo 4 horas hábiles", "cliente": self._cliente(cliente), "resumen": resumen}

        # La llave cubre solo al cliente (no el texto): dos resúmenes distintos del mismo caso no abren dos tickets
        return self._idempotente("escalate_to_human", cliente, llave, {"cliente": cliente}, falla, aplicar)

    # ---------------------------------------------------------- la foto del estado
    def efectos(self, op: str | None = None) -> int:
        """Cuántos efectos se aplicaron (de una operación, o de todas). Un reembolso pagado dos veces cuenta 2."""
        return sum(1 for a in self.auditoria if op is None or a["op"] == op)

    def estado(self) -> dict:
        """Lo que una tarea puede cambiar, en diccionarios anidados."""
        tickets: dict[str, int] = {}
        for t in self.tickets:
            tickets[t["cliente"]] = tickets.get(t["cliente"], 0) + 1
        return {
            "pedidos": {i: {"estado": p["estado"], "direccion": {k: p["direccion"][k] for k in ("calle", "ciudad", "entidad", "cp")}}
                        for i, p in self.pedidos.items()},
            "reembolsos": {i: {"monto": self._reembolsado(i), "veces": len(rs)} for i, rs in self.reembolsos.items()},
            "etiquetas": {k: v["motivo"] for k, v in self.etiquetas.items()},
            "tickets": tickets,
        }


if __name__ == "__main__":
    t = Tienda()
    c = Counter(p["estado"] for p in t.pedidos.values())
    print(f"Tienda del {t.hoy}: {len(t.clientes)} clientes, {len(t.pedidos)} pedidos ({dict(c)}), "
          f"{len(t.productos)} productos, {len(t.ayuda)} artículos de ayuda")
    r = t.get_order("cli-01", "A-1003")
    print(f"get_order(cli-01, A-1003): {len(json.dumps(r, ensure_ascii=False)):,} caracteres de registro completo")
