"""Lo que un técnico puede hacer con las manos en esta celda."""
ACCIONES = {
    "cable": ("conectaste bien el cable de la cámara y apretaste sus tornillos", ["se_corta_en"]),
    "lampara": ("cambiaste la lámpara de atrás por una nueva", ["luz"]),
    "limpiar": ("limpiaste el vidrio de la lámpara", ["mugre"]),
    "camara": ("regresaste la cámara a su marca y apretaste el tornillo", ["campo_real"]),
    "bloque": ("pusiste el bloque con el número de serie del certificado", ["bloque_real"]),
    "plazo": ("la persona que programa el PLC regresó su plazo a 2 segundos", ["plazo"]),
}
