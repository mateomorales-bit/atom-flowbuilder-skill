# Etiqueta — `app.Tag`

Factory: `tag`. Rol: **etiquetar la conversación** para segmentación/filtrado. Tamaño **72 × 72**.
Salida única (`port:"out"`, category `tag`).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `name` | no | str | nombre de la etiqueta a aplicar (default "Demo"). |

## Regla de negocio (importante)

- **Las etiquetas NO se recomiendan.** Solo se usan si: (a) el flujo **ya** las tiene y se pide
  actualizarlo (se mantienen), o (b) se indica **explícitamente** que deben agregarse. De resto, no se
  utilizan. Para segmentación/remarketing prefiere **etapas** y **tipificaciones de seguimiento**.

## Estructura real

```
attrs.data.tag = { checked:false, name, id }
```
