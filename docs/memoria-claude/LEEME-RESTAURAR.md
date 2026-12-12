# Memoria de Claude Code: respaldo

Copia de la memoria persistente de Claude Code para este proyecto (12 dic 2026).
Estos archivos no son parte de las apps: le dan a Claude el contexto de todos los proyectos.

## Cómo restaurarla en una laptop nueva

1. Clona el repo en `~/Documents/ML_from_scratch` (la misma ruta que antes).
2. Abre Claude Code una vez en esa carpeta para que cree su carpeta de proyecto.
3. Copia las notas a la memoria (todo menos este LEEME):

```bash
mkdir -p ~/.claude/projects/-Users-erikpalacios-Documents-ML-from-scratch/memory
cp docs/memoria-claude/*.md ~/.claude/projects/-Users-erikpalacios-Documents-ML-from-scratch/memory/
rm ~/.claude/projects/-Users-erikpalacios-Documents-ML-from-scratch/memory/LEEME-RESTAURAR.md
```

Si clonas en otra ruta, el nombre de la carpeta cambia: es la ruta completa con `/` y `_` cambiados por `-`.
