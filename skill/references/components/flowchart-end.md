# Fin de Flujo — `app.FlowchartEnd`  (LEGACY)

Factory: `flowchart_end`. Rol: **cerrar el flujo** sin registrar hito. Tamaño **48 × 48**. Terminal (`in`).

## Params

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |

## Regla de negocio

- **No es buena práctica.** Los flujos **nuevos** cierran con `typification`, no con `flowchart_end`.
- Úsalo solo si: es un flujo **legacy** que ya lo tiene, una modificación/reorganización donde ya está
  puesto, o se pide **explícitamente**.
- El assembler duplica automáticamente los `flowchart_end` compartidos por varias ramas.
