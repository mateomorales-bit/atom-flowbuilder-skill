# Condicional — `app.Conditional`

Factory: `conditional`. Rol: **enrutar por el valor de un campo/variable** (no por la última respuesta del
usuario — para eso está `evaluate`). Tamaño **72 × 72**. Siempre incluye rama `Otro` (no eliminable).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `field` | sí | str | keyword por defecto del campo/variable a evaluar (`var_...` o `custom_...`). |
| `branches` | sí | [obj] | una rama por salida; 4 formas soportadas (abajo). |

### Formas de branch

```json
{"label": "Es cliente",   "value": "cliente"}                                   // contiene (legacy)
{"label": "Premium",      "operator": "equal_to", "values": ["Premium", "VIP"]} // varios valores con OR
{"label": "Adulto joven", "conditions": [                                       // AND/OR y campos mixtos
    {"field": "edad", "operator": "greater_than_number", "value": "18"},
    {"field": "edad", "operator": "lesser_than_number", "value": "30", "join": "AND"},
    {"field": "custom_genero", "operator": "equal_to", "value": "Masculino", "join": "OR"}]}
{"label": "Ya es lead",   "stage_values": ["awareness", "lead"]}                // etapa del cliente
{"label": "Horario ofi",  "schedule": [{"days": [1,2,3,4,5], "start": "08:00 am", "final": "05:00 pm"}]}
```

Operadores: `contains` (default), `equal_to`, `not_equal_to`, `greater_than_number`, `lesser_than_number`.
`days`: 0=domingo … 6=sábado. Cada branch puede sobreescribir `field`.

## Salidas / puertos (para edges)

- Una salida por rama: `port:"out"`, `port_index` = i (orden de `branches`).
- Fallback: `port:"other"` ("Otro").
- **Todas deben conectarse.**

## Reglas y errores comunes (críticos)

- **Comparación exacta**: sensible a mayúsculas, **tildes** y espacios. "Atlantico" ≠ "Atlántico".
  → Normaliza los datos antes (usa botones/listas cerradas o un `formatter` de limpieza).
- **Orden importa**: evalúa de arriba a abajo; la primera rama que cumple captura. Pon primero las
  condiciones más específicas.
- Puede comparar contra un valor estático, una variable, una respuesta HTTP o un horario.

## Cuándo usar Condicional vs Evaluar

- **Condicional** = decide por un dato ya guardado (`var_tipo_cliente == "Premium"`).
- **Evaluar** = decide por lo que el usuario acaba de responder/clickear.

## Estructura real (evidencia)

- Ramas en `ports.items` (`group:"out"`) con `attrs.selectedOption.conditions[]` (operador + valor).
- Etiquetas reales: "es igual que X", "está vacío o no se ha establecido X", "Otro".

## Nota A/B testing

Para dividir tráfico por porcentaje: HTTP que devuelve número aleatorio 1..6 → condicional
`{"operator":"equal_to","values":["1","3","5"]}` (50%) vs `Otro` (50%). Ver `patterns/ab-testing-trafico.md`.
