"""El recado al PLC: cinco registros por Modbus TCP. El latido es lo más importante: si deja de cambiar, el PLC no confía."""

FUERA, DEGRADADO, BIEN = 0, 1, 2


# region mensaje
def mensaje(latido, estado, avisa, peor):
    """[latido, estado, aviso, décimas de segundo que faltan, decímetros entre los dos]"""
    falta, cerca = (peor[0], peor[1]) if peor else (99.9, 99.9)
    return [latido % 65536, estado, int(avisa), min(999, round(falta * 10)), min(999, round(cerca * 10))]


class SalidaModbus:
    def __init__(self, ip, puerto=502):
        from pymodbus.client import ModbusTcpClient
        self.plc, self.latido = ModbusTcpClient(ip, port=puerto, timeout=0.1), 0
        self.plc.connect()

    def manda(self, estado, avisa, peor):
        self.latido += 1
        try:
            return not self.plc.write_registers(0, mensaje(self.latido, estado, avisa, peor)).isError()
        except Exception:                                        # sin red no se truena: el PLC se da cuenta solo
            self.plc.close()
            self.plc.connect()
            return False
# endregion


class PlcSimulado:
    """El espejo en Python de plc/aviso_patio.scl, para probar el trato sin PLC."""

    TIEMPO_MUERTO = 0.5

    def __init__(self):
        self.t = self.visto = 0.0
        self.latido = self.previo = 0
        self.estado, self.aviso = FUERA, False

    def manda(self, estado, avisa, peor):
        self.latido, self.estado, self.aviso, *_ = mensaje(self.latido + 1, estado, avisa, peor)
        return True

    def ciclo(self, dt):
        self.t += dt
        if self.latido != self.previo:
            self.previo, self.visto = self.latido, self.t
        vive = self.latido > 0 and self.t - self.visto < self.TIEMPO_MUERTO
        confia = vive and self.estado == BIEN
        return dict(proyector=vive and self.aviso, roja=vive and self.aviso, ambar=not confia)
