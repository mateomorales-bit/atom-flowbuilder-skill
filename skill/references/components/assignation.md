# Asignación — `app.Asignation`  ✅ factory `assignation`

Rol: **transferir la conversación a atención humana** (grupo o agente). Tamaño **72 × 72**. **Terminal**:
solo tiene puerto `in`, no continúa el flujo del bot. Es de los componentes más usados en flujos reales
(**113 apariciones**).

> **Sin `group_id` real, el grupo queda SIN CONFIGURAR** (`group.data: null`, como una asignación
> recién arrastrada): ATOM muestra el aviso de configuración y el cliente elige su grupo real.
> Poner solo un nombre inventado engaña al validador y falla en silencio. Si el usuario da el ID real
> del grupo, pásalo en `group_id` y ahí sí se configura con nombre.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `group` | sí | str | nombre del grupo destino (ej. "WhatsApp Servicio", "Ventas"). |
| `message` | no | str | texto de transición enviado antes de transferir. |
| `agent_email_field` | no | str | keyword de variable con el correo del agente (asignación dinámica). |

> La factory deja la asignación **"vacía, solo nombrada"**: limpia los IDs reales (companyId, transferGroups,
> schedule) y conserva el nombre del grupo para que el cliente complete los IDs. Si se pasa
> `agent_email_field`, activa asignación dinámica por correo (`isAgentChecked:true` + `agent.data.emailField`).

## Cuándo dejarla vacía vs configurada

- **Flujo nuevo:** dejarla vacía y solo nombrada, salvo que el solicitante entregue los IDs/datos reales.
- **Ajuste o reorganización de un flujo existente:** mantener la asignación tal como viene configurada.
- **Configurada desde el inicio:** pedir o conservar `group.id`, `companyId`, `transferGroups`,
  `name/displayName`, configuración de horario (`schedule.timezone`, `zone`, disponibilidad y mensajes si
  aplica), permisos del grupo (`enableVoiceNote`, `enableEmojis`, `enableAttach` cuando existan) y mensaje
  de transición. Para agente específico se requiere `agent.data`; para asignación dinámica se requiere una
  variable con email de agente y un grupo fallback.

## Reglas de negocio

- **Flujos nuevos → asignaciones vacías**, solo nombradas con a quién debe ir (grupo/rol), **a menos que
  se indiquen los IDs/emails**. En ajustes/modificaciones de un flujo existente, **se mantienen** las que
  vienen seteadas.
- Modalidades: (a) **grupo** con reparto Round Robin; (b) **agente específico** manual; (c) **dinámica**
  por correo guardado en variable (típicamente un HTTP previo consulta el dueño del lead en el CRM y
  guarda su email → se inyecta aquí). Si el email no es válido → cae a Round Robin del grupo.
- Es **terminal**: no se conecta nada después. La gestión pasa a ser 100% humana.
- Configura horario/mensaje fuera de horario en el grupo para no dejar al usuario en "limbo".
- **Duplicación automática:** si el mismo nodo de asignación se referencia desde **varios puntos distantes**
  (mismo asesor/grupo), el assembler lo **duplica** (`Asignar X`, `Asignar X 2`, …) en lugar de cruzar
  líneas por todo el canvas. Es lo correcto para mantener el flujo ordenado (igual que las tipificaciones).

## Estructura real (evidencia) — necesaria para F5

```
attrs.description = { text:<nombre grupo>, textMessage:<mensaje transición>, replacedText, values:[] }
attrs.group.data = { name, displayName, id, companyId, transferGroups:[<id>],
                     schedule:{ available[], messages[], timezone, zone, cannedResponseId, ... },
                     enableVoiceNote, enableEmojis, active }
attrs.agent.data = null            // o el agente específico
attrs.isAgentChecked.checked = false
attrs.message = { isMessageOn:true, hasMessage:true }
attrs.data.info = { platform:"whatsapp", text:<mensaje> }
```
> Para dejarla "vacía pero nombrada", basta `attrs.description.text` = nombre del grupo y `group.data`
> mínimo; los IDs de grupo/agente van vacíos hasta que el cliente los provea.

## Ver también

Otros cierres: `typification` (registro de hito, recomendado), `flowchart_end` (solo legacy).
