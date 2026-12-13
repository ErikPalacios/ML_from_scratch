"""Para probar.sh: el esqueleto de un archivo de pipeline/ con SOLO algunas funciones de la solución ya escritas (como
queda el archivo a mitad del Guiado). Imprime el resultado.

    python3 mezclar.py pipeline/carga.py una preguntas_de cerrada > <kit>/pipeline/carga.py
"""
import ast
import sys
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "gpu-casa-servir" / "mundo" / "esqueleto"
rel, nombres = sys.argv[1], set(sys.argv[2:])
sol = (SOL / rel).read_text().splitlines()
esq = (ESQ / rel).read_text().splitlines()
de_sol = {n.name: sol[n.lineno - 1 - len(n.decorator_list):n.end_lineno] for n in ast.parse("\n".join(sol)).body
          if isinstance(n, ast.FunctionDef) and n.name in nombres}
assert set(de_sol) == nombres, nombres - set(de_sol)
cortes = [(n.lineno - 1, n.end_lineno, de_sol[n.name]) for n in ast.parse("\n".join(esq)).body
          if isinstance(n, ast.FunctionDef) and n.name in nombres]
for ini, fin, nuevo in sorted(cortes, reverse=True):
    esq[ini:fin] = nuevo
texto = "\n".join(esq) + "\n"
compile(texto, rel, "exec")
sys.stdout.write(texto)
