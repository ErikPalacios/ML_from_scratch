#!/usr/bin/env python3
"""El enviador de la estación 6, extendido para las métricas (estación 8 de «IA en el borde»). Python 3.6. No se toca.

    python3 /opt/dojo/vigila/servicio_vigila.py enviador        # lo de siempre (el contenedor «enviador»)
    python3 enviador_vigila.py --datos /tmp/d --receptor http://127.0.0.1:8765 --token-archivo token --una-vez

class EnviadorVigila(enviador.Enviador): la misma red, el mismo token (un archivo de solo lectura), el mismo backoff con jitter,
el mismo ack (se marca enviado SOLO lo que la Mac confirmó) y el mismo manejo de 401/403/413. Cada vuelta:
  1. lo de la estación 6, primero: eventos y fotos dudosas (valen más: con ellos se decide y se reentrena);
  2. después, hasta LOTE_METRICAS registros de métricas → POST /metricas {"banda", "metricas": [...]}; la Mac responde
     {"aceptados", "duplicados", "rechazados"} como con los eventos.
Si hay atraso de cualquiera de los dos, otra vuelta enseguida. /datos/enviador.json lleva además atraso_metricas.
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
for d in (OFFLINE, AQUI):
    if d not in sys.path:
        sys.path.insert(0, d)
import enviador  # noqa: E402  (estación 6)
import gancho  # noqa: E402
import metricas  # noqa: E402

Base = enviador.Enviador                          # la de la estación 6 (main() cambia enviador.Enviador por la de abajo)


class EnviadorVigila(Base):
    def __init__(self, a, caso):
        Base.__init__(self, a, caso)
        self.tabla = metricas.Tabla(self.buf)
        self.lote_metricas = int(gancho.num("LOTE_METRICAS", 200))
        self.cuentas["metricas"] = 0
        self.cuentas["metricas_duplicadas"] = 0
        purgar_b6 = self.buf.purgar

        def purgar(retener_s=None):                # la purga de la estación 6 (cada PURGAR_CADA_S) se lleva también las métricas viejas ya enviadas
            hecho = purgar_b6(retener_s)
            hecho["metricas_enviadas"] = self.tabla.purgar(self.buf.retener_s if retener_s is None else retener_s)
            return hecho
        self.buf.purgar = purgar

    def mandar_metricas(self, filas):
        """Un lote de registros → confirma lo que la Mac ya tiene. Con 413, en dos mitades. → cuántos se confirmaron."""
        cuerpo = ('{"banda":' + json.dumps(self.a.banda) + ',"metricas":[' + ",".join(j for _, j in filas) + "]}").encode("utf-8")
        codigo, resp = self.pedir("POST", "/metricas", cuerpo, "application/json")
        if codigo == 413:
            if len(filas) == 1:
                self.tabla.confirmar([], {filas[0][0]: "413: el registro solo ya pasa MAX_CUERPO"})
                return 1
            mitad = len(filas) // 2
            return self.mandar_metricas(filas[:mitad]) + self.mandar_metricas(filas[mitad:])
        if codigo != 200:
            raise enviador.Falla("receptor", codigo, resp[:300].decode("utf-8", "replace"))
        r = json.loads(resp.decode("utf-8"))
        ya = list(r.get("aceptados", [])) + list(r.get("duplicados", []))
        rech = dict((x.get("id"), "; ".join(x.get("errores", []))) for x in r.get("rechazados", []) if isinstance(x, dict))
        self.tabla.confirmar(ya, rech)
        self.cuentas["metricas"] += len(r.get("aceptados", []))
        self.cuentas["metricas_duplicadas"] += len(r.get("duplicados", []))
        return len(ya) + len(rech)

    def vuelta(self):
        """Primero los eventos y las fotos (la vuelta de la estación 6, tal cual); luego las métricas. → (confirmados, ¿más?)."""
        n, mas = Base.vuelta(self)
        try:
            filas = self.tabla.pendientes(self.lote_metricas)
            m = self.mandar_metricas(filas) if filas else 0
        except enviador.buf_mod.sqlite3.OperationalError as e:
            raise enviador.Falla("buffer", None, "el buffer no pudo escribir: {}".format(e))
        return n + m, mas or len(filas) >= self.lote_metricas

    def estado(self, forzar=False):
        ya = self.proximo_estado
        Base.estado(self, forzar)
        if self.proximo_estado != ya:            # la estación 6 acaba de escribir enviador.json: se le agrega lo de las métricas
            ruta = os.path.join(self.a.datos, "enviador.json")
            try:
                with open(ruta) as f:
                    d = json.load(f)
                c = self.tabla.contar()
                d.update({"atraso_metricas": c["pendientes"], "metricas_perdidas": c["perdidas"], "version_vigila": "enviador_vigila.py v1"})
                enviador.escribir_estado(ruta, d)
            except (OSError, ValueError):
                pass


def main():
    enviador.Enviador = EnviadorVigila           # enviador.main() arma «Enviador(a, caso)»: que arme este
    enviador.main()


if __name__ == "__main__":
    main()
