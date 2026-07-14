# Tiempo de Espera — `app.Wait`  ✅ factory `wait`

Rol: **pausa temporal** antes de continuar el flujo. Tamaño **72 × 72**. Salida única (`port:"out"`,
category `wait_time`).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `time` | sí | int | cantidad. |
| `unit` | no | str | unidad (`segundos`/`minutos`/`horas`/…). Default `minutos`. |

## Uso típico

- Espaciar mensajes (no bombardear al usuario), o dar margen antes de un recupero.

## Estructura real

```
attrs.data = { period:{ label:<unit>, variable:<unit>, time:<n> }, finalTime:"<n> <unit>" }
attrs.description.text = "<n> <unit>"
out port: group:"out", category:"wait_time", attrs.period:{label,time}
```
