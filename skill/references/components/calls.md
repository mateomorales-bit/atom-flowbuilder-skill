# Llamadas y Permiso de Llamada — `app.Calls` (+ `app.Conditional` como permiso)

Factories: `calls`, `call_permission`. Rol: flujos de **voz sobre WhatsApp**. Tamaño **72 × 72**.

## Patrón obligatorio: permiso antes de llamar

Antes de `calls` se usa `call_permission` (implementado sobre `app.Conditional` con 4 salidas):

| salida (label) | key interna | conecta a |
|---|---|---|
| `Tiene permiso` | `CALL_PERMISSION_APPROVE` | `calls` |
| `No tiene permiso` | `CALL_PERMISSION_NOT_PERMISSION` | mensaje que **pide autorización** → `evaluate_permissions` |
| `Límite excedido` | `CALL_PERMISSION_LIMIT` | tipificación o asesor |
| `Otro` | — | fallback |

**Recuperar el permiso (recomendado):** en `No tiene permiso` no cierres — envía un mensaje pidiendo
autorización y conéctalo a un `evaluate_permissions`. Si el usuario elige *Permitir llamadas* → **salta**
al `calls` con un `Jump` (`params.target` = label del `calls`; nombra el salto `Llamada`); si
*No en este momento* → asesor. Así un usuario sin permiso aún puede autorizarlo.

> **No conectes `evaluate_permissions` "Permitir llamadas" directo al `calls`.** El `evaluate_permissions`
> queda abajo en la cadena de autorización y el `calls` vive arriba (rama `Tiene permiso` del permiso); un
> edge directo dibuja una línea larga que cruza el bloque. Usa un `Jump` llamado `Llamada` hacia el `calls`
> ya existente (retorno a un componente operativo integrado, permitido para `Jump` directo).

## Manejo de resultados de llamada

- `Atendida`: puede ir a espera corta/mensaje de continuidad, actualización de etapa o tipificación si la
  llamada resuelve el caso.
- `Fallida`: no cierres seco. Debe conectar con asesor o continuar el flujo con una alternativa por chat,
  igual que la rama `Perdida`.
- `Perdida`: conectar con asesor, reintentar con espera controlada o continuar con una alternativa por chat.
- En flujos nuevos evita `Calls → Typification` directa para `Fallida`/`Perdida`, salvo que el cliente pida
  cierre inmediato. Da una salida útil para retomar al cliente.

## Layout recomendado

Coloca el bloque en columna clara: permiso → mensaje de autorización si aplica → evaluar permiso → llamada.
Las tres salidas de `calls` deben quedar cercanas al nodo: `Atendida` a continuidad/confirmación,
`Fallida` y `Perdida` hacia asesor/reintento. Evita que las ramas de llamada crucen el resto del destino de
salto.

## Params de las factories

**`call_permission`**: `{ label }` — genera las 4 salidas anteriores.
**`calls`**: `{ label }`.

## Salidas de `calls` (para edges)

| alias `port` | etiqueta real |
|---|---|
| `success` | "Atendida" |
| `failure` | "Fallida" |
| `other` | "Perdida" |

## Edges del permiso (cómo conectar)

- `Tiene permiso` → `calls`: `port:"out", port_index:0` (primera salida del conditional).
- `Otro` → fallback: `port:"other"`.
- (Las otras dos salidas van por `out` con su índice.)

## Estructura real

- `call_permission` = `app.Conditional` con puertos `out` (permission) + `default/other`.
- `calls`: `attrs.data.platform = "whatsapp"`.
