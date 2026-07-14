# Inbound vs Outbound

## Por defecto: INBOUND

**Todos los flujos son inbound por defecto** (empiezan con `bot`, el disparador de WhatsApp de siempre).
Solo se usa un flujo **outbound** si el usuario lo pide **explícitamente**.

## Componentes outbound (solo si se solicita)

Reservados para flujos outbound. Reemplazan/añaden el mecanismo de disparo.

| factory | `app.` | Rol | Conexión |
|---|---|---|---|
| `init` | `app.Init` | **Inicio outbound** — disparador que **reemplaza al `bot`**. Solo salida. | es la raíz del flujo |
| `webhook` | `app.Webhook` | Activación externa (POST de un sistema). | **solo puede salir DESPUÉS de `init`** (de ningún otro nodo) |
| `dynamic_list` | `app.DynamicList` | Disparo cuando un contacto entra a una lista dinámica. | trigger raíz (o desde `init`); la lista la configura el usuario |
| `trigger` | `app.Trigger` | Disparo por tipificación de cierre. | trigger raíz (o desde `init`); lo completa el usuario |
| `message_template` | `app.MessageTemplate` | Plantilla de WhatsApp **aprobada por Meta** (outbound). | puede ir en **varios puntos** del flujo |

## Reglas

- **`init` reemplaza al `bot`** en outbound: un flujo outbound tiene `init` (o `dynamic_list`/`trigger` como
  raíz), NO `bot`. El validador exige `bot` **o** `init`.
- **`webhook` solo después de `init`.** No debe salir de ningún otro componente.
- **`dynamic_list` y `trigger`** se dejan **sin configurar** (el usuario define la lista / la tipificación).
  Se usan mucho como punto de entrada.
- **`message_template`**: por defecto **sin plantilla seleccionada** (estructura base) — el usuario elige la
  plantilla aprobada. Se puede colocar en varios puntos.
- Params de las factories: todas aceptan `label`. No requieren más en creación (se dejan como plantilla).

## Params

```json
{ "id": "inicio", "type": "init", "params": { "label": "Inicio outbound" } }
{ "id": "wh", "type": "webhook", "params": { "label": "Webhook externo" } }
{ "id": "tmpl", "type": "message_template", "params": { "label": "Plantilla apertura" } }
{ "id": "dl", "type": "dynamic_list", "params": { "label": "Lista remarketing" } }
{ "id": "tr", "type": "trigger", "params": { "label": "Disparador cierre" } }
```

Ejemplo real de referencia: `Flujos ejemplos/Outbound encuesta satisfaccion_flow_metadata.json`
(estructura `init → webhook → message_template → smarton …`).
