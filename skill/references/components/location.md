# Ubicación — `app.Location`

Factory: `location`. Rol: **capturar la ubicación del usuario y recomendar la sede/sucursal más cercana**.
Tamaño **72 × 72**. Caso de uso real (automotriz enterprise: concesionario más cercano).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `establishments` | sí | [obj] | sedes: `{name, latitude, longitude, address, message:{content, values}}`. |

## Salidas / puertos (para edges)

| alias `port` | etiqueta real | uso |
|---|---|---|
| `success` | "Recibida" | ubicación recibida → recomienda sede más cercana. |
| `failure` | "No recibida" | no envió ubicación. |
| `no_answer` | "Sin respuesta 15 minutos" | inactividad. |

## Variables que expone

- **Factory skill (hoy):** guarda en `flow_field` → `var_latitud`, `var_longitud`, `var_sede_cercana`.
- **Flujos reales:** guardan en **campos de contacto** (`predefinedField`) → `custom_latitud`,
  `custom_longitud`, `sucursal`. Persisten en el perfil (`{{client.sucursal}}`).
- `suggestBranchChecked:true` habilita la sugerencia automática de la sede más cercana.

Ver patrón completo en `patterns/ubicacion-sede-cercana.md`.

## Estructura real

```
attrs.data = { save:{ latitude, longitude, saveLocation (flow_fields) },
               period:{ time:15, label:"minutos" }, finalTime:900,
               saveLocationChecked:true, suggestBranchChecked:true, establishments:[...] }
```
