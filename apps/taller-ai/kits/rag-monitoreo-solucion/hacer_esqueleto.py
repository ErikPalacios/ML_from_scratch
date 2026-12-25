"""Escribe el esqueleto del kit (kits/rag-monitoreo/mundo/esqueleto/) a partir de esta solución:
el docstring de cada archivo (su contrato), sus imports, sus constantes públicas y la firma de cada función pública,
con el cuerpo cambiado por `raise NotImplementedError`. Así el contrato del esqueleto y la solución no se desfasan.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent / "pipeline"
ESQ = Path(__file__).resolve().parent.parent / "rag-monitoreo" / "mundo" / "esqueleto" / "pipeline"
PASO = {"contar.py": 1, "medidor.py": 2, "sonda.py": 3, "fidelidad.py": 4}
PASO_FN = {}
ENTERAS = {"medidor.py": ("gauge",), "fidelidad.py": ("juez", "preguntar")}          # lo que viene dado dentro de cada archivo
for rel, paso in PASO.items():
    src = (SOL / rel).read_text()
    arbol = ast.parse(src)
    out = []
    for n in arbol.body:
        seg = ast.get_source_segment(src, n)
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):          # el contrato
            out.append(seg + "\n")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.append(seg + ("  # noqa: E402" if "sys.path" in "".join(out) else ""))
        elif isinstance(n, ast.Expr) and seg.startswith("sys.path"):
            out.append(("" if "sys.path" in "".join(out) else "\n") + seg)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            nombre = (n.targets[0] if isinstance(n, ast.Assign) else n.target).id
            if not nombre.startswith("_"):
                out.append("\n" + seg)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in ENTERAS.get(rel, ()):
            desde = n.decorator_list[0].lineno if n.decorator_list else n.lineno
            out.append("\n\n" + "\n".join(src.splitlines()[desde - 1:n.end_lineno]))
        elif isinstance(n, ast.FunctionDef) and not n.name.startswith("_"):
            firma = src.splitlines()[n.lineno - 1:n.body[0].lineno - 1]
            doc = ast.get_docstring(n)
            cuerpo = (f'    """{doc}"""\n' if doc else "") + f'    raise NotImplementedError("paso {PASO_FN.get(n.name, paso)}: {n.name}")'
            out.append("\n\n" + "\n".join(l for l in firma if not l.strip().startswith('"""')) + "\n" + cuerpo)
        elif isinstance(n, ast.ClassDef) and n.name.startswith("_"):                              # viene dada
            out.append("\n\n" + seg)
        elif isinstance(n, ast.ClassDef) and not n.body[1:] and isinstance(n.body[0], ast.Pass):   # una excepción
            out.append("\n\n" + seg)
        elif isinstance(n, ast.ClassDef):
            lineas = [src.splitlines()[n.lineno - 1]]
            doc = ast.get_docstring(n)
            if doc:
                lineas.append(f'    """{doc}"""')
            for f in n.body:
                if isinstance(f, ast.FunctionDef) and (f.name == "__init__" or not f.name.startswith("_")):
                    firma = src.splitlines()[f.lineno - 1:f.body[0].lineno - 1]
                    lineas.append("")
                    lineas += [l for l in firma if not l.strip().startswith('"""')]
                    lineas.append(f'        raise NotImplementedError("paso {PASO_FN.get(f.name, paso)}: {n.name}.{f.name}")')
            out.append("\n\n" + "\n".join(lineas))
        elif isinstance(n, ast.If):                                                  # if __name__ == "__main__"
            out.append("\n\n" + seg)
    texto = "\n".join(out).replace("\n\n\n\n", "\n\n\n").rstrip() + "\n"
    (ESQ / rel).parent.mkdir(parents=True, exist_ok=True)
    (ESQ / rel).write_text(texto)
    compile(texto, rel, "exec")
    print(f"esqueleto/{rel}: {len(texto.splitlines())} líneas")

# las reglas y sus pruebas: el contrato (los comentarios de arriba) y un cuerpo por llenar
OBS = Path(__file__).resolve().parent / "observabilidad"
CUERPO = {
    "reglas.yml": """groups:
  - name: rag-permisos     # FugaDePermisos, PermisosAtrasados y SondaCiega
    rules: []
  - name: rag-calidad      # IngestaAtrasada, RetrievalVacio, FidelidadBaja, FidelidadSinMedir e IndiceDesfasado
    rules: []
""",
    "pruebas.yml": """rule_files: [reglas.yml]
evaluation_interval: 5s
tests:
  # este escenario viene de ejemplo: mientras no escribas la regla, falla
  - name: una fuga avisa en la primera evaluación
    interval: 15s
    input_series: [{series: rag_sonda_fugas, values: '0 0 1x20'}, {series: rag_sonda_ciegos, values: 0x22}]
    promql_expr_test:
      - {expr: 'count(ALERTS{alertname="FugaDePermisos", alertstate="firing"})', eval_time: 15s, exp_samples: []}
      - {expr: 'count(ALERTS{alertname="FugaDePermisos", alertstate="firing", nivel="ahora"})', eval_time: 30s, exp_samples: [{labels: '{}', value: 1}]}
"""}
for rel, cuerpo in CUERPO.items():
    contrato = "".join(l for l in (OBS / rel).read_text().splitlines(True)[:40] if l.startswith("#"))
    (ESQ.parent / "observabilidad").mkdir(parents=True, exist_ok=True)
    (ESQ.parent / "observabilidad" / rel).write_text(contrato + cuerpo)
    print(f"esqueleto/observabilidad/{rel}")
