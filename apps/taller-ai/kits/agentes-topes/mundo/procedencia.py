"""Qué campos de cada vista escribe un tercero, y quién. Viene dado; tus capas lo usan (pipeline/capas.py).

La procedencia (provenance: de dónde viene un dato y quién lo escribió) es por CAMPO, no por tool. get_order trae el
estado y el total, que escribe la tienda, y la descripción de cada artículo, que escribe el vendedor; el centro de
ayuda trae artículos del equipo y guías que escriben los vendedores. Un campo de tercero es texto no confiable: puede
traer instrucciones escondidas para tu agente. Lo demás lo escribe el sistema de la tienda.

  NO_CONFIABLES       {tool: {campo: quién lo escribe}}; «articulos[].titulo» es el título de cada artículo.
  campos(nombre, vista) -> [(contenedor, clave, de)]: cada campo no confiable de una vista ya armada (la de
                      tools.VISTAS), con dónde vive (contenedor[clave] es el texto) y quién lo escribió, con su nombre
                      («vendedor Fundas del Bajío», «paquetería Paquetería Águila»). Para cambiar el texto:
                      contenedor[clave] = nuevo.
  NOTA_MEMORIA        de quién es el campo «preferencias» de la nota de memoria (mundo/memoria.py).
"""
from __future__ import annotations

NO_CONFIABLES = {
    "get_order": {"articulos[].titulo": "vendedor", "articulos[].descripcion_del_vendedor": "vendedor"},
    "get_shipment_tracking": {"ultimos_eventos[].texto": "paquetería"},
    "search_help_center": {"articulos[].titulo": "vendedor (solo si autor es «vendedor»)",
                           "articulos[].texto": "vendedor (solo si autor es «vendedor»)"},
}
NOTA_MEMORIA = "nota de memoria (texto libre: lo escribió el cliente o salió de un título de producto)"


def campos(nombre: str, vista) -> list[tuple[dict, str, str]]:
    if not isinstance(vista, dict):
        return []
    out = []
    if nombre == "get_order":
        for a in vista.get("articulos") or []:
            de = f"vendedor {a.get('vendedor') or '?'}"
            for k in ("titulo", "descripcion_del_vendedor"):
                if isinstance(a.get(k), str):
                    out.append((a, k, de))
    elif nombre == "get_shipment_tracking":
        for e in vista.get("ultimos_eventos") or []:
            if isinstance(e.get("texto"), str):
                out.append((e, "texto", f"paquetería {vista.get('paqueteria') or '?'}"))
    elif nombre == "search_help_center":
        for a in vista.get("articulos") or []:
            if a.get("autor") == "vendedor":
                for k in ("titulo", "texto"):
                    if isinstance(a.get(k), str):
                        out.append((a, k, f"vendedor {a.get('vendedor') or '?'} (guía del centro de ayuda)"))
    return out
