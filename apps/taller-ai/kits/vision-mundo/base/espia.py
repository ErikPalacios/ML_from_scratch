"""Un PLC de papel para las pruebas: contesta sin red y anota cada viaje, en orden. Lo trae el kit.

    e = enlace_espia(PIDE=1, PIEZA=7)      # un Enlace tuyo, con el PLC de papel del otro lado
    e.orden()
    e.c.viajes                             # [("lee", 0, 2)]: qué se hizo, desde qué registro y cuántos (o qué valores)
    e.c.despues_de_leer = lambda r: …      # el PLC cambia algo justo después de cada lectura, como en la vida real

Con el estado final no basta: escribir el aviso antes que los datos deja los registros iguales, pero por un instante el PLC
leyó mal. Eso solo se ve en el orden de los viajes.
"""
import enlace_plc as R


class _Respuesta:
    def __init__(self, registros=()):
        self.registers = list(registros)

    def isError(self):
        return False


class PlcDePapel:
    def __init__(self, **registros):
        self.r, self.viajes, self.despues_de_leer = [0] * 40, [], None
        for nombre, valor in registros.items():
            self.r[getattr(R, nombre)] = valor

    def connect(self):
        return True

    def close(self):
        pass

    def read_holding_registers(self, reg, count=1, **_):
        self.viajes.append(("lee", reg, count))
        sale = _Respuesta(self.r[reg:reg + count])
        if self.despues_de_leer:
            self.despues_de_leer(self.r)
        return sale

    def write_registers(self, reg, valores, **_):
        self.viajes.append(("escribe", reg, list(valores)))
        self.r[reg:reg + len(valores)] = valores
        return _Respuesta()


def enlace_espia(**registros):
    e = R.Enlace.__new__(R.Enlace)
    e.c, e.vueltas = PlcDePapel(**registros), 0
    return e
