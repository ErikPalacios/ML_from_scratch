# Entreno · la referencia (no es para el alumno)

La solución de referencia de cada ejercicio de `kits/entreno/` y de `ver`, con la misma estructura de carpetas. Sirve
para armar y verificar las pruebas: el `CLAUDE.md` del kit prohíbe abrirla salvo que la persona lo pida.

```bash
cd apps/taller-ai
python3 kits/entreno-solucion/probar.py            # ≈ 1–2 min: copia limpia, vacía falla, con_bug falla, referencia pasa
python3 kits/entreno-solucion/probar.py --rapido   # una semilla
```

`probar.py` también recorre `inspeccionar` (con las respuestas exactas por stdin) y `predecir` de punta a punta, y las
pruebas de datos de los ejercicios Inspecciona y Predice (que las respuestas cuadren con `wc`, `grep` y `ffprobe` de la
máquina donde corre). Sirve igual en la Mac y en WSL2.
