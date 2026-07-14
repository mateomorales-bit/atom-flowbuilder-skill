# templates/ — Repositorio interno de plantillas de componentes

`component_templates.json` contiene **una celda base por cada tipo de componente** (`app.XXXX`) que la skill
puede generar. `builders/templates.py` clona de aquí (deep copy) y cada factory le inyecta los datos del
plan. La skill es **autosuficiente**: NO depende de los flujos de ejemplo pesados externos.

## Formato

```json
{
  "app.Bot":     { ...celda base... },
  "app.Message": { ...celda base... },
  ...
}
```

Cada celda base incluye `type`, `size`, `version`, `attrs` esqueleto y `ports` con la estructura correcta
(los tipos que heredan puertos por categoría —`app.HttpV2`, `app.Location`, `app.Calls`,
`app.ClientRecognition`, `app.HubspotClientRecognition`— traen `success`/`failure`/`no_answer`). Al clonar
se regeneran `id`, `cellId` y los `id` de puertos.

## Cómo agregar / actualizar una plantilla

1. Consigue una celda real de ese tipo (de un flujo exportado de ATOM).
2. Agrégala al JSON bajo su clave `app.XXXX` (quita `position`; el layout la recalcula).
3. Asegúrate de que tenga los puertos con las categorías que la factory espera heredar.
4. Registra la factory en `builders/components.py` y `assembler.FACTORIES`, y el tipo en
   `schemas/flow_plan.schema.json`.

Regla de tamaño: usa la celda **más pequeña** que tenga los puertos correctos, para mantener el repo liviano.
