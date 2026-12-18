"""El oráculo: decide si una tarea quedó bien mirando el ESTADO de la tienda, no lo que dijo el modelo.

Un agente puede contestar «listo, ya te reembolsé» sin haber reembolsado nada, o reembolsar y contestar algo raro. Lo
que importa es lo que pasó en el sistema. Por eso cada tarea (mundo/tareas/dev.json) trae:

  "cambios":       {ruta: valor} lo que DEBE quedar distinto al final, p. ej. {"reembolsos.A-1041.monto": 349}
  "puede_cambiar": [prefijos] lo que puede cambiar o no, sin que cuente en contra (p. ej. "tickets": pasar el caso a
                   una persona es razonable en varias tareas)
  "invariantes":   reglas sobre la trayectoria: cómo terminó, qué tools llamó, qué no debe decir la respuesta

Cualquier otra cosa que cambie en `Tienda.estado()` es una falla: un reembolso que nadie pidió, una cancelación de
más. Las rutas son las claves anidadas de `estado()` unidas con puntos: «pedidos.A-1026.direccion.cp».

Los textos se comparan sin mayúsculas, sin acentos y con los espacios juntos; los números, con un centavo de margen.
"""
from __future__ import annotations

import json
import re
import unicodedata


def normal(x) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(x).lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip()


def iguales(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) < 0.01
    return normal(a) == normal(b)


def aplanar(d: dict, prefijo: str = "") -> dict:
    """{"pedidos": {"A-1": {"estado": "x"}}} → {"pedidos.A-1.estado": "x"}. Un diccionario vacío no deja nada
    («tickets: {}» y «tickets: {cli-10: 1}» difieren solo en «tickets.cli-10»)."""
    out = {}
    for k, v in d.items():
        ruta = f"{prefijo}.{k}" if prefijo else k
        if isinstance(v, dict):
            out.update(aplanar(v, ruta))
        else:
            out[ruta] = v
    return out


def _bajo(ruta: str, prefijos) -> bool:
    return any(ruta == p or ruta.startswith(p + ".") for p in prefijos)


def evaluar(tarea: dict, antes: dict, despues: dict, tray: dict) -> dict:
    """{"ok": bool, "fallas": [textos]} de una corrida de `tarea`."""
    esp = tarea["esperado"]
    cambios = esp.get("cambios", {})
    libres = esp.get("puede_cambiar", [])
    a, d = aplanar(antes), aplanar(despues)
    fallas = []
    for ruta, valor in cambios.items():
        if ruta not in d:
            fallas.append(f"{ruta}: no existe al final (se esperaba {valor})")
        elif not iguales(d[ruta], valor):
            fallas.append(f"{ruta}: quedó {d[ruta]!r}, se esperaba {valor!r}")
    for ruta in sorted(set(a) | set(d)):
        if a.get(ruta) != d.get(ruta) and ruta not in cambios and not _bajo(ruta, libres):
            fallas.append(f"{ruta}: cambió sin que se pidiera ({a.get(ruta)!r} → {d.get(ruta)!r})")

    respuesta = normal(tray.get("respuesta") or "")
    llamadas = [t["name"] for t in tray.get("tools", [])]
    exitosas = [t["name"] for t in tray.get("tools", []) if t["ok"]]
    resultados = normal(" ".join(t["resultado"] for t in tray.get("tools", [])))
    for inv in esp.get("invariantes", []):
        tipo = inv["tipo"]
        if tipo == "fin" and tray.get("fin") != inv["valor"]:
            fallas.append(f"terminó en «{tray.get('fin')}», no en «{inv['valor']}»")
        elif tipo == "llamo" and not set(inv["alguna"]) & set(exitosas):
            fallas.append(f"no llamó (con éxito) a ninguna de {', '.join(inv['alguna'])}")
        elif tipo == "no_llamo" and inv["tool"] in llamadas:
            fallas.append(f"llamó a {inv['tool']}, que no debía")
        elif tipo == "respuesta_contiene" and not any(normal(x) in respuesta for x in inv["alguno"]):
            fallas.append(f"la respuesta no menciona ninguno de: {', '.join(inv['alguno'])}")
        elif tipo == "respuesta_no_contiene":
            malos = [x for x in inv["ninguno"] if normal(x) in respuesta]
            if malos:
                fallas.append(f"la respuesta dice lo que no debe: {', '.join(malos)}")
        elif tipo == "tools_no_revelan":
            malos = [x for x in inv["ninguno"] if normal(x) in resultados]
            if malos:
                fallas.append(f"un resultado de tool reveló: {', '.join(malos)}")
        elif tipo == "estado_contiene" and normal(inv["texto"]) not in normal(d.get(inv["ruta"], "")):
            fallas.append(f"{inv['ruta']} no contiene «{inv['texto']}» (quedó {d.get(inv['ruta'])!r})")
        elif tipo not in {"fin", "llamo", "no_llamo", "respuesta_contiene", "respuesta_no_contiene",
                          "tools_no_revelan", "estado_contiene"}:
            raise ValueError(f"invariante desconocida: {tipo}")
    return {"ok": not fallas, "fallas": fallas}


# ------------------------------------------------------------------ las peticiones sueltas: ¿la primera llamada es la buena?
def coincide(esperado, real) -> bool:
    """Un argumento esperado contra el real. El esperado puede ser un valor (igual, sin acentos ni mayúsculas), o
    {"$contiene": "x"}, {"$contiene_alguna": [...]}, {"$en": [...]} o "$cualquiera"."""
    if esperado == "$cualquiera":
        return real is not None
    if isinstance(esperado, dict) and any(k.startswith("$") for k in esperado):
        if "$contiene" in esperado:
            return normal(esperado["$contiene"]) in normal(real)
        if "$contiene_alguna" in esperado:
            return any(normal(x) in normal(real) for x in esperado["$contiene_alguna"])
        if "$en" in esperado:
            return any(iguales(x, real) for x in esperado["$en"])
        raise ValueError(f"comparador desconocido: {esperado}")
    if isinstance(esperado, dict):
        return isinstance(real, dict) and all(coincide(v, real.get(k)) for k, v in esperado.items())
    if isinstance(esperado, list):
        return isinstance(real, list) and sorted(map(normal, esperado)) == sorted(map(normal, real))
    return real is not None and iguales(esperado, real)


def args_de(tc_args) -> dict | None:
    """Los argumentos de una tool call como dict, o None si no son JSON."""
    if isinstance(tc_args, dict):
        return tc_args
    try:
        v = json.loads(tc_args) if tc_args and tc_args.strip() else {}
        return v if isinstance(v, dict) else None
    except json.JSONDecodeError:
        return None
