"""El trato entre la visión y el PLC, por Modbus TCP. El PLC es el servidor; la visión lee y escribe sus registros."""
from pymodbus.client import ModbusTcpClient

# region registros
# Lo que escribe el PLC
PIDE, PIEZA, ENTERADO = 0, 1, 2                      # 1 = «mide ésta», su número, y 1 = «ya leí tu resultado»
# Lo que escribe la visión
LATIDO, ESTADO, RES_PIEZA, RESULTADO, ALTO, ANCHO, SOCAVADO, PORO, LARGO = range(10, 19)
LISTA, MIDIENDO, HAY_RESULTADO = 1, 2, 3             # ESTADO; 0 = no estoy lista
CODIGO = {"OK": 1, "NG": 2, "SIN MEDIDA": 3}         # 0 = todavía nada; el PLC solo deja pasar el 1
# endregion


class Enlace:
    def __init__(self, host, puerto):
        self.c = ModbusTcpClient(host, port=puerto, timeout=0.5)
        self.vueltas = 0
        if not self.c.connect():
            raise ConnectionError(f"no contesta el PLC en {host}:{puerto}")

    def escribir(self, reg, *valores):
        r = self.c.write_registers(reg, [int(v) & 0xFFFF for v in valores])
        if r.isError():
            raise ConnectionError(f"el PLC no aceptó el registro {reg}")

    def leer(self, reg, n=1):
        r = self.c.read_holding_registers(reg, count=n)
        if r.isError():
            raise ConnectionError(f"el PLC no dio el registro {reg}")
        return r.registers

    # region saludo
    def latir(self):
        """Un número que cambia siempre. Si el PLC lo ve quieto, da a la visión por muerta y detiene la banda."""
        self.vueltas = (self.vueltas + 1) % 65536
        self.escribir(LATIDO, self.vueltas)

    def orden(self):
        """El número de la pieza que toca medir, o None."""
        pide, pieza = self.leer(PIDE, 2)
        return pieza if pide == 1 else None

    def entregar(self, pieza, resultado, m):
        """Primero los datos y al final el aviso: así el PLC nunca lee un resultado a medias."""
        um = lambda x: min(round(x * 1000), 65535)
        self.escribir(RES_PIEZA, pieza, CODIGO[resultado], um(m.alto), um(m.ancho), um(m.socavado), um(m.poro), round(m.largo * 10))
        self.escribir(ESTADO, HAY_RESULTADO)

    def enterado(self):
        """Cuando el PLC confirma, la visión borra el resultado viejo y vuelve a quedar lista."""
        if self.leer(ENTERADO)[0] != 1:
            return False
        self.escribir(RES_PIEZA, 0, 0)
        self.escribir(ESTADO, LISTA)
        return True
    # endregion

    def cerrar(self):
        self.escribir(ESTADO, 0)
        self.c.close()
