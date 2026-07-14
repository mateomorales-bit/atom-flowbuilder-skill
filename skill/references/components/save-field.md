# Guardar Campo — `app.SaveField`

Factory: `save_field`. Rol: **crear/setear una variable de flujo o campo de contacto**. Tamaño **72 × 72**.
Salida única (alias `port:"out"`, internamente `default/other` "Otro").

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `field` | sí | str | keyword destino. `var_...` → variable de flujo; `custom_...`/sistema → campo de información. |
| `value` | no | str | valor fijo a asignar. Si se omite → declara la variable vacía para llenarla luego. |

## Cómo usarlo

- **Declarar variable vacía** (sin `value`): reserva `var_x` para llenarla después (con HTTP, Evaluate…).
- **Setear valor fijo** (con `value`): útil para credenciales/URLs base al inicio del flujo
  (`var_api_key`, `var_base_url`) y para banderas de estado (`var_validacion = "Contacto Duplicado"`).
- Una variable se **crea una sola vez** y se reutiliza en todo el flujo.
- Si vas a setear un campo de información persistente, usa `custom_...` o un campo de sistema, y pregunta si
  el campo se debe crear nuevo o enlazar con un `field_id` real.

## Estructura real (evidencia)

```
attrs.data = { fieldType, setField: <bool>, value, currentVariableName: <objeto campo/variable> }
```
`currentVariableName` es el objeto de la variable/campo (keyword, category, name, type…). En los ejemplos
puede apuntar a un `predefined_field` del contacto (`custom_...`) o a un `flow_field`.

## Buenas prácticas

- Prefijo `var_` para variables de flujo (convención de la skill) → no se confunden con campos de contacto.
- Agrupa al inicio del flujo los `save_field` de credenciales/URLs (bloque de "constantes").

## Gaps de la factory (F5)

- Añadir helpers para declarar bloques de constantes (`var_api_key`, `var_base_url`, etc.) en una sola
  operación de alto nivel.
