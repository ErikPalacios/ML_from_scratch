"""Mete una falla en lo que rodea a tu cambio de índice: config.yaml, un proceso que alguien apagó o un índice que alguien
borró. Nunca toca lo tuyo (pipeline/carril.py, candidato.py, vivo.py, sombra.py y publicar.py) ni tus corridas.

    python romper.py                       # una falla al azar, escondida (ronda Romper solo)
    python romper.py --mostrar             # al azar, y dice cuál fue (ronda Romper con ayuda; lo lee Claude)
    python romper.py --mostrar --falla X   # una falla concreta
    python romper.py --verificar           # ¿ya quedó? corre verificar.py; si todo pasa, dice cuál era y restaura
    python romper.py --revelar             # me rindo: explica la falla y restaura
    python romper.py --restaurar           # deshace la falla activa y deja todo sano

Antes de romper, todo tiene que pasar verificar.py: el índice nuevo ya publicado, el regreso probado y las dos APIs, el LLM
y el carril arriba. Dos fallas mandan además un aviso de permisos nuevo a la cola; ese aviso se queda (una cola no se
borra). La falla activa se guarda como un hash en .taller/: ni tú ni Claude la pueden leer ahí.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from mundo import procesos  # noqa: E402
from mundo.comun import ALIAS, COLA, CONFIG, INDICES, TALLER, alias, escribir_json, leer_json, leer_jsonl  # noqa: E402

ESTADO_ROMPER = TALLER / "romper.json"
RESPALDO = TALLER / "respaldo"
MINUTA = "drive:d11"           # la minuta del 2 de octubre: ninguna pregunta del examen depende de ella
SOLO_LIDERES = [["group:operaciones-lideres@marketplace.test"]]
SOLO_JORGE = [["user:jorge.paz@marketplace.test"]]


def editar(clave: str, valor: str) -> None:
    """Cambia una línea «clave: valor» de config.yaml sin perder los comentarios."""
    s = CONFIG.read_text()
    s2 = re.sub(rf'(?m)^([ \t]*{clave}:[ \t]*)(\[[^\]]*\]|"[^"]*"|[^\s#]+)', lambda m: m.group(1) + valor, s, count=1)
    if s2 == s:
        raise SystemExit(f"no encontré {clave} en config.yaml")
    CONFIG.write_text(s2)


def aviso() -> None:
    """Un cambio de permisos más, como lo mandaría Drive. Siempre le quita la minuta del 2 de octubre a alguien."""
    evs = leer_jsonl(COLA)
    antes = [e["acl"] for e in evs if e["doc_id"] == MINUTA]
    lideres = not antes or antes[-1] != SOLO_LIDERES
    e = {"n": evs[-1]["n"] + 1, "fuente": "drive", "doc_id": MINUTA, "acl": SOLO_LIDERES if lideres else SOLO_JORGE,
         "que": "la minuta del 2 de octubre: " + ("solo líderes de operaciones" if lideres else "solo Jorge"),
         "ocurrio": datetime.now(timezone.utc).isoformat(timespec="milliseconds")}
    with open(COLA, "a") as f:
        f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")


def respaldar() -> None:
    shutil.rmtree(RESPALDO, ignore_errors=True)
    RESPALDO.mkdir(parents=True)
    shutil.copy(CONFIG, RESPALDO / "config.yaml")
    shutil.copy(ALIAS, RESPALDO / "alias.json")
    ant = alias()["c11"]["anterior"]
    shutil.copytree(INDICES / ant, RESPALDO / ant)


def _reemplazar(origen: Path, destino: Path) -> bool:
    if destino.read_bytes() == origen.read_bytes():
        return False
    tmp = destino.with_name(destino.name + ".tmp")
    shutil.copy(origen, tmp)
    os.replace(tmp, destino)           # de un jalón: las APIs y el carril los están leyendo
    return True


def devolver() -> None:
    cambio = _reemplazar(RESPALDO / "config.yaml", CONFIG)
    ant = leer_json(RESPALDO / "alias.json")["c11"]["anterior"]
    if not (INDICES / ant / "manifiesto.json").exists():
        shutil.rmtree(INDICES / ant, ignore_errors=True)
        shutil.copytree(RESPALDO / ant, INDICES / ant)
    _reemplazar(RESPALDO / "alias.json", ALIAS)
    for s in ("llm", "azul", "verde", "carril"):
        if not procesos.salud(s)[0]:
            procesos.arrancar(s)
    time.sleep((4 if cambio else 1))   # el carril y las APIs vuelven a leer config.yaml solos: dales una vuelta


# ---------------------------------------------------------------- las fallas
def carril_solo_vigente() -> None:
    editar("indices", "vigente")
    time.sleep(3)                      # que el carril ya haya leído el cambio
    aviso()
    time.sleep(3)


def cache_sin_indice() -> None:
    editar("clave", "[pregunta, persona]")


def consulta_fija() -> None:
    a = alias()["c11"]
    escribir_json(ALIAS, alias() | {"c11": a | {"actual": a["anterior"], "anterior": a["actual"]}})
    procesos.arrancar("azul")          # anoche: regresaron al índice de antes y reiniciaron la API
    editar("modelo_consulta", "e5")
    escribir_json(ALIAS, alias() | {"c11": a})
    time.sleep(4)                      # hoy: movieron el alias al nuevo; la API lo intenta abrir y no puede


def gate_contra_azul() -> None:
    editar("api", "azul")


def anterior_borrado() -> None:
    shutil.rmtree(INDICES / alias()["c11"]["anterior"])


def carril_parado() -> None:
    procesos.parar("carril")
    aviso()


FALLAS = {
    "carril-solo-vigente": dict(
        tipo="config", titulo="Las revocaciones llegan al índice de hoy y a ninguno más", aplicar=carril_solo_vigente,
        historia="Ya publicado el índice nuevo, alguien le quitó trabajo al carril: «¿para qué escribir en índices que nadie usa?». Desde entonces, Drive le quitó una minuta a alguien.",
        explica="config.yaml quedó con carril.indices: vigente. El carril solo escribe en el índice del alias c11; el anterior se quedó sin el último aviso. Hoy no se nota (las personas usan el vigente), pero quien regrese moviendo el alias a mano (alias.py volver) regresa también los accesos que ya se habían quitado: el rollback sería una fuga. (Tu publicar.py volver aplica antes lo pendiente; por eso es la salida correcta.) Se ve con python pipeline/carril.py --estado («le faltan 1») y con python verificar.py carril regreso. Arreglo: indices: todos. El carril lee config.yaml en cada pasada: en ≈ 2 s el anterior se pone al día solo, porque lleva su propia cuenta."),
    "cache-sin-indice": dict(
        tipo="config", titulo="Cambió el índice y algunas respuestas siguen siendo del de antes", aplicar=cache_sin_indice,
        historia="Para que la cache acierte más seguido, alguien le quitó un campo a su llave: «la pregunta y la persona bastan».",
        explica="config.yaml quedó con api.cache.clave: [pregunta, persona]. Después de cambiar de índice, la API encuentra en la cache el top-8 que calculó el índice de antes y lo sirve hasta 5 minutos (ttl_s) con la etiqueta del nuevo: «indice» dice una cosa y los pasajes son de otra. Regresar tampoco limpia nada. Se ve con python verificar.py vivo. Arreglo: clave: [pregunta, persona, indice]. Con el índice en la llave no hay que vaciar la cache al publicar: las entradas viejas dejan de acertar solas y caducan."),
    "consulta-fija": dict(
        tipo="config", titulo="El alias dice un índice y la API contesta con otro", aplicar=consulta_fija,
        historia="Anoche regresaron un rato al índice de antes, reiniciaron la API azul y alguien fijó en config.yaml el modelo con que se embebe la pregunta. Hoy volvieron a mover el alias al índice nuevo. Nadie se quejó.",
        explica="config.yaml quedó con servicio.modelo_consulta: e5. El índice nuevo es de e5-base (768 dimensiones): una pregunta embebida con e5 (384) no se puede comparar con sus vectores, y el Buscador se niega a abrirlo. Tu Vivo hizo lo correcto: no soltó el índice que servía y guardó el error. Por eso nadie se queja, y por eso hay que mirar qué está sirviendo y no solo a dónde apunta el alias. Se ve en curl -s 127.0.0.1:9932/listo (alias_dice y sirviendo no coinciden, y error dice por qué) y con python verificar.py vivo. Arreglo: modelo_consulta: del-indice. Tu Vivo nota que la configuración cambió, lo vuelve a intentar y cambia sin reiniciar."),
    "gate-contra-azul": dict(
        tipo="config", titulo="El próximo candidato va a pasar el examen sin presentarlo", aplicar=gate_contra_azul,
        historia="Después de publicar, alguien quiso sacar la nueva base del examen con la API de las personas, cambió una línea de config.yaml y la dejó así.",
        explica="config.yaml quedó con evals.api: azul. El examen le pregunta a la API de las personas, no a la verde: la «candidata» sería el índice vigente comparado consigo mismo, y eso pasa siempre. Hoy los dos alias apuntan al mismo índice y por eso no se nota; el día que haya otro candidato, el gate aprobaría un índice que nadie examinó (tu publicar.py lo atraparía, porque revisa qué índice contestó cada corrida). Se ve con python verificar.py gate. Arreglo: api: verde. Para sacar una base está correr.py --api azul: la opción de una vez va en el comando, no en la configuración."),
    "anterior-borrado": dict(
        tipo="infra", titulo="Alguien liberó disco y se llevó el camino de regreso", aplicar=anterior_borrado,
        historia="El disco iba al 96 %. Alguien borró la carpeta del índice que «ya nadie usaba».",
        explica="Falta la carpeta del índice anterior (el que dice \"anterior\" en indices/alias.json). Las personas no lo notan: usan el vigente, y la API azul hasta lo conserva abierto en memoria. Pero no hay a dónde regresar: volver() encuentra que el índice no está y se niega. Se ve con python verificar.py regreso. Arreglo: rehacerlo con su nombre y su modelo: python pipeline/candidato.py --modelo e5 --nombre c11-e5-2026-11-22 (unos segundos en el dojo; ≈ 21 horas de GPU en C11, y por eso se guarda unos días). Queda inscrito en el carril con los permisos de hoy. Para borrar índices está publicar.py retirar, que se niega si es el actual o el anterior de algún alias."),
    "carril-parado": dict(
        tipo="infra", titulo="Se quitó un permiso y nadie se enteró", aplicar=carril_parado,
        historia="Reiniciaron la Mac de los servicios y levantaron las APIs y el LLM. Las preguntas se contestan bien. Hace un momento, Drive le quitó una minuta a alguien.",
        explica="El proceso del carril no está corriendo: el último aviso está en la cola y ningún índice lo tiene aplicado, así que las personas que perdieron el acceso todavía pueden leer ese documento. Nada truena, porque la API no depende del carril para contestar. Se ve con python mundo/procesos.py estado (carril parado), con python pipeline/carril.py --estado (a todos les falta el mismo aviso) y con python verificar.py carril. Arreglo: python mundo/procesos.py arrancar carril; se pone al día solo desde su cursor. En producción, esto se vigila con una alerta sobre el atraso (la edad del aviso más viejo sin aplicar), no esperando una queja."),
}


# ---------------------------------------------------------------- comandos
def h(sal: str, falla: str) -> str:
    return hashlib.sha256(f"{sal}|{falla}".encode()).hexdigest()


def activa(e: dict) -> str | None:
    return next((f for f in FALLAS if h(e["sal"], f) == e["hash"]), None) if e else None


def verificar(silencio: bool = True) -> list[str]:
    import verificar as v

    r = v.correr(silencio=silencio)
    return [k for k, (ok, _) in r.items() if not ok]


def romper(mostrar: bool, cual: str | None) -> None:
    if leer_json(ESTADO_ROMPER):
        sys.exit("✗ ya hay una falla activa: python romper.py --verificar (o --restaurar)")
    if cual and cual not in FALLAS:
        sys.exit(f"✗ no existe la falla «{cual}». Hay: {', '.join(FALLAS)}")
    print("  revisando que todo esté sano…")
    malos = verificar()
    if malos:
        sys.exit(f"✗ antes de romper, todo tiene que pasar verificar.py (falla: {', '.join(malos)})")
    falla = cual or secrets.choice(list(FALLAS))
    e = {"sal": secrets.token_hex(8), "inicio": datetime.now(timezone.utc).isoformat(), "mostrada": mostrar}
    e["hash"] = h(e["sal"], falla)
    f = FALLAS[falla]
    print("  rompiendo…")
    respaldar()
    escribir_json(ESTADO_ROMPER, e)
    with contextlib.redirect_stdout(io.StringIO()):      # lo que va haciendo no se dice: sería una pista
        f["aplicar"]()
    if mostrar:
        print(f"\n[solo para Claude] falla: {falla} · tipo: {f['tipo']} · {f['titulo']}\n  {f['explica']}\n")
    print(f"⚠ Historia: {f['historia']}")
    print(f"\nEmpezó: {datetime.now():%H:%M}. Tu turno: python verificar.py, y a diagnosticar.")


def cerrar(e: dict, falla: str, como: str) -> None:
    f = FALLAS[falla]
    if como != "Restaurada":  # arreglada o revelada: queda en taller/progreso.json con su tiempo, para tu tablero
        from taller.registro import anotar_falla

        anotar_falla(falla, e["inicio"], e.get("mostrada", False), rendido=como == "Revelada")
    minutos = (datetime.now(timezone.utc) - datetime.fromisoformat(e["inicio"])).total_seconds() / 60
    print(f"{como}: era «{falla}» · {f['titulo']} · {minutos:.0f} min\n  {f['explica']}")
    print("  restaurando…")
    devolver()
    ESTADO_ROMPER.unlink()
    shutil.rmtree(RESPALDO, ignore_errors=True)
    malos = verificar()
    print("✓ listo para otra falla" if not malos else f"⚠ después de restaurar falla: {', '.join(malos)} (corre verificar.py)")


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
        malos = verificar(silencio=False)
        if malos:
            sys.exit(f"\n✗ todavía no: {len(malos)} check(s) sin pasar")
        print()
        return cerrar(e, falla, "✓ arreglado")
    cerrar(e, falla, "Revelada" if a.revelar else "Restaurada")


if __name__ == "__main__":
    main()
