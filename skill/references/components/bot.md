# Bot — `app.Bot`

Factory: `bot`. Rol: **nodo de entrada del flujo** (inicio). Tamaño **72 × 72**. Todo flujo empieza aquí;
su salida `out` conecta al primer componente (normalmente un Mensaje de bienvenida o un Smarton).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | no | str | nombre visible (default "Bot"). |

## Estructura real / config

```
init = true
attrs.data = { platform:"whatsapp", passContextToFirstEvaluator:true, enableTemplatesUsage:false }
```
`passContextToFirstEvaluator:true` = pasa el primer mensaje del usuario al primer evaluador (útil cuando
el flujo abre con un Smarton/Evaluate que necesita ese contexto inicial).

## Regla

- Debe existir **exactamente un** nodo `bot` por flujo (lo valida `plan_validator`).
