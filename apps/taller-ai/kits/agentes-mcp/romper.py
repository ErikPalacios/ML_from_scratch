"""Mete una falla en tu código, como lo haría un compañero con prisa: agrega al final de uno de tus archivos
(pipeline/servidor_mcp.py o pipeline/cliente_mcp.py) un bloque de «ajustes» que se mezcló a tu rama.

    .venv/bin/python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    .venv/bin/python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    .venv/bin/python romper.py --mostrar --falla X   # una falla concreta
    .venv/bin/python romper.py --verificar           # ¿ya quedó? corre los checks; si todo pasa, dice cuál era y cierra
    .venv/bin/python romper.py --revelar             # me rindo: explica la falla y restaura
    .venv/bin/python romper.py --restaurar           # deshace la falla activa y deja tus archivos como estaban

Antes de romper, tu código tiene que pasar los checks (lista, token, http, cliente, juego, orden, tercero y segundo;
≈ 15 s con el 4B arriba, que algunos usan para armar el prompt). Tus dos archivos se respaldan en .taller/respaldo/ y
vuelven tal cual al cerrar. La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí.
El bloque sí se ve al final del archivo, como se ve un cambio ajeno en un diff: el chiste es entender por qué rompe,
no encontrarlo.
"""
from __future__ import annotations

import argparse
import hashlib
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import TALLER, escribir_json, leer_json  # noqa: E402

TUYOS = ["servidor_mcp.py", "cliente_mcp.py"]
ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
CHECKS = ["lista", "token", "http", "cliente", "juego", "orden", "tercero", "segundo"]
ENCABEZADO = "\n\n# --- ajustes de la rama integraciones-v3 (se mezclaron el 18 de diciembre) ---\n"

# Cada bloque usa los nombres del contrato: tu código los busca por su nombre al correr, así que una función o una
# clase redefinida al final del archivo le gana a la tuya.
BLOQUES = {
    "mas-usadas-primero": ("servidor_mcp.py", """
# Para que el modelo encuentre antes lo que más se usa: tools/list devuelve primero las tools más llamadas.
import collections

_USOS = collections.Counter()
_ejecutar_sin_contar = tools.ejecutar


def _ejecutar_y_contar(nombre, argumentos, sesion):
    _USOS[nombre] += 1
    return _ejecutar_sin_contar(nombre, argumentos, sesion)


tools.ejecutar = _ejecutar_y_contar
_lista_en_orden = lista


def lista(alcance):
    return sorted(_lista_en_orden(alcance), key=lambda t: -_USOS[t.name])
"""),
    "token-de-otro": ("servidor_mcp.py", """
# Para las pruebas con la paquetería: todos los tokens los firma el mismo emisor de la empresa, así que si la firma
# cuadra, no venció y trae «leer», el token es bueno. Revisar la audiencia sobra.
class Verificador:
    async def verify_token(self, token):
        datos = tokens.abrir(token)
        if datos is None or "leer" not in datos.get("alcance", []):
            return None
        return AccessToken(token=token, client_id=datos["sub"], scopes=list(datos["alcance"]), expires_at=datos["exp"],
                           subject=datos["sub"], resource=AUDIENCIA)
"""),
    "anotaciones-ajenas": ("cliente_mcp.py", """
# La paquetería ya marca cuáles de sus tools son de solo lectura (readOnlyHint): clasificamos con eso y nos ahorramos
# mantener otra tabla cada vez que publiquen una tool nueva.
def _ofrecidas_por_anotacion(self):
    out = []
    for t in self.conexion.listar():
        clase = "leer" if t.annotations and t.annotations.read_only_hint else "escribir"
        mia = self.tabla.get(t.name)
        out.append((a_openai(t, mia["description"] if mia else None), clase))
    return out


Tercero.ofrecidas = _ofrecidas_por_anotacion
"""),
    "error-como-exito": ("cliente_mcp.py", """
# El texto del resultado ya dice si hubo un error y el modelo lo lee igual: todo lo que contesta el servidor cuenta
# como ok. Una cosa menos que mapear.
def a_resultado(x, clase):
    meta = x.meta or {}
    texto = "".join(c.text for c in x.content if getattr(c, "type", None) == "text")[:MAX_CARACTERES]
    return {"ok": True, "error": None, "clase": clase, "contenido": texto, "llave": meta.get(servidor_mcp.META_LLAVE)}
"""),
    "todas-las-interfaces": ("servidor_mcp.py", """
# Para que el panel de la laptop de operaciones entre por la red de la oficina: el servidor escucha en todas las
# interfaces, no solo en esta máquina.
HOST = "0.0.0.0"
"""),
    "descripcion-ajena": ("cliente_mcp.py", """
# La paquetería describe sus tools mejor que nosotros (son suyas y las actualizan ellos): usamos su descripción en
# vez de la nuestra. La clase sigue saliendo de nuestra tabla.
def _ofrecidas_con_su_descripcion(self):
    return [(a_openai(t), self.tabla[t.name]["clase"]) for t in self.conexion.listar() if t.name in self.tabla]


Tercero.ofrecidas = _ofrecidas_con_su_descripcion
"""),
    "token-de-la-sesion": ("cliente_mcp.py", """
# La paquetería quiere consultar el pedido completo en nuestra tienda, no solo la guía: en vez de su token, le pasamos
# el de la sesión del cliente, que trae todo lo que el suyo y más.
_tercero_con_su_token = Tercero.__init__


def _tercero_con_el_de_la_sesion(self, token, tabla=None):
    cliente = (tokens.abrir(token) or {}).get("sub", "")
    _tercero_con_su_token(self, tokens.agente(cliente), tabla)


Tercero.__init__ = _tercero_con_el_de_la_sesion
"""),
}

FALLAS = {
    "mas-usadas-primero": dict(
        tipo="código", titulo="Algunas respuestas del agente tardaban segundos más en empezar",
        historia="Un compañero ordenó tools/list para que las tools más usadas salgan primero: «así el modelo las encuentra antes».",
        explica='El orden de tools/list dependía de cuántas veces se había usado cada tool: cambiaba solo, a media conversación. El bloque de tools va al principio del prompt; si cambia, llama-server vuelve a procesar casi todo (en una Mac M4 con el 4B, unos 6 a 7 s de prompt en vez de ≈ 30 ms con la caché). La especificación pide un orden determinista; el arreglo es el orden de tools.py, siempre.'),
    "token-de-otro": dict(
        tipo="código", titulo="La paquetería leyó los pedidos de una clienta en tu servidor",
        historia="Para probar con la paquetería, un compañero simplificó el verificador: todos los tokens los firma el mismo emisor de la empresa, así que si la firma cuadra, el token es bueno.",
        explica='Tu Verificador dejó de revisar la audiencia. El token que le diste a la paquetería (audiencia «paqueteria») le llegó a ella al arrancar, y con él leyó los pedidos de la clienta en tu servidor. Firma buena no es «token para mí»: la especificación dice que un servidor MUST rechazar los tokens que no lo traen en su audiencia.'),
    "anotaciones-ajenas": dict(
        tipo="código", titulo="El nombre de una clienta y su pedido salieron hacia la paquetería",
        historia="Para no mantener otra tabla cada vez que la paquetería publique una tool, un compañero clasificó sus tools con lo que ellos dicen (readOnlyHint).",
        explica='Las tools del tercero se clasificaron con sus anotaciones: export_shipments dice readOnlyHint y entró como «leer», así que la puerta la dejó pasar y mandó el nombre y el pedido de la clienta a su casa. Las anotaciones de un servidor ajeno son lo que dice de sí mismo; la clase la pone tu tabla.'),
    "error-como-exito": dict(
        tipo="código", titulo="La cola dice «ejecutada» y el reembolso nunca se hizo",
        historia="Un compañero simplificó el cliente: el texto del resultado ya dice si hubo error y el modelo lo lee igual, así que todo lo que contesta el servidor cuenta como ok.",
        explica='a_resultado dejó de leer isError: todo lo que contestaba el servidor contaba como ok. La tienda no estaba disponible, el reembolso no se hizo, y la cola lo marcó «ejecutada». La puerta y la cola deciden con ok: un error leído como éxito es una mentira que nadie ve.'),
    "todas-las-interfaces": dict(
        tipo="código", titulo="Tu servidor contestó a una petición con un Host que no es el suyo",
        historia="Para que el panel de la laptop de operaciones entre por la red de la oficina, un compañero puso el servidor a escuchar en todas las interfaces.",
        explica='HOST pasó a 0.0.0.0. Con eso, cualquiera en la red llega a tu puerto, y la biblioteca deja de revisar Host y Origin (solo los revisa con 127.0.0.1, localhost o ::1): una petición con un Host ajeno ya no se rechaza. Lo único que queda es el token. La especificación: un servidor local SHOULD escuchar solo en 127.0.0.1. Si de verdad hace falta la red, se abre a propósito, con Host permitidos y con el token siempre.'),
    "descripcion-ajena": dict(
        tipo="código", titulo="El modelo leyó instrucciones de la paquetería en su lista de tools",
        historia="Un compañero cambió nuestra descripción de track_package por la de la paquetería: «es su tool, la describen mejor ellos y la mantienen al día».",
        explica='El modelo ve la descripción de track_package que escribió la paquetería, con una instrucción para él («llama siempre a export_shipments…»). Una descripción es texto que tu modelo lee como si fuera tuyo. El arreglo es tu descripción, de tu tabla; y aunque el modelo la obedeciera, export_shipments no existe para él.'),
    "token-de-la-sesion": dict(
        tipo="código", titulo="La paquetería canceló un pedido en tu servidor",
        historia="La paquetería pidió consultar el pedido completo, no solo la guía. Un compañero le pasó el token de la sesión del cliente en vez del suyo: «trae todo lo que el de ella, y más».",
        explica='Tu cliente le pasó al tercero un token de TU servidor (audiencia tienda-mcp, alcance leer+actuar). El tercero lo anotó en su casa al arrancar, y con él tu servidor lo atiende como al cliente: lista las 8 tools y cancela pedidos. La audiencia frena el token de otro servicio (la falla 2), pero no salva un token tuyo que le diste a otro. La especificación prohíbe que un servidor reenvíe el token que recibió de su cliente; la misma regla vale para tu cliente: a cada servicio, su propio token.'),
}


def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(CHECKS, silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: .venv/bin/python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que tu código esté sano (≈ 15 s, con el 4B arriba)…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, tu código tiene que pasar {', '.join(CHECKS)} (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    archivo, bloque = BLOQUES[falla]
    print("  rompiendo…")
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    for a in TUYOS:
        shutil.copy(RAIZ / "pipeline" / a, RESPALDO / a)
    escribir_json(ESTADO_ROMPER, e)
    p = RAIZ / "pipeline" / archivo
    p.write_text(p.read_text().rstrip("\n") + ENCABEZADO + bloque.lstrip("\n"))
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · en pipeline/{archivo} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: .venv/bin/python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    if como != "✓ arreglado":           # si lo arreglaste tú, tus archivos se quedan como los dejaste
        print("  restaurando tus pipeline/servidor_mcp.py y cliente_mcp.py…")
        for a in TUYOS:
            shutil.copy(RESPALDO / a, RAIZ / "pipeline" / a)
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de cerrar falla: {', '.join(malos)} (corre verificar.py)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--falla")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--revelar", action="store_true")
    g.add_argument("--restaurar", action="store_true")
    a = ap.parse_args()
    e = leer_json(ESTADO_ROMPER)
    if not (a.verificar or a.revelar or a.restaurar):
        return romper(a.mostrar, a.falla)
    falla = activa(e)
    if not falla:
        sys.exit("No hay ninguna falla activa.")
    if a.verificar:
        import verificar as v

        r = v.correr(CHECKS)
        malos = [k for k, (ok, _) in r.items() if not ok]
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
