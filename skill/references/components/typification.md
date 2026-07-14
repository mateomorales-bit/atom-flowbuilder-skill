# Tipificación — `app.Typification`

Factory: `typification`. Rol principal: **cerrar el flujo marcando un hito de negocio** (para reportería y
listas dinámicas de remarketing). Tamaño **72 × 72**. En flujos nuevos se trata como **terminal** y es el
cierre recomendado.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible (≤30, único). Es también el nombre por defecto de la tipificación. |
| `description` | sí | str | descripción/detalle del hito de cierre. |
| `name` | no | str | nombre específico de la tipificación (default = `label`). |
| `group` | no | str | tipo de tipificación (default "Fin autogestión"). |
| `id` | no | str | **id real de la cuenta** (si el solicitante lo provee → enlaza la existente; si no, se crea nueva). |

> **Nombres:** el nombre visible sale del `label` del plan (la skill lo fija en `alternativeLabel`); si se
> repite, se numera (`… 2`). Cada tipificación debe tener nombre propio y diciente.
> **Crear vs existente:** las tipificaciones se pueden crear desde el flujo, pero primero hay que
> **preguntar al usuario** si las crea nuevas o si ya tiene existentes (ver `rules/reglas-generales.md`).
> Estructura: `selected.typification = {group, name, description}` + `selected.id`.
> **La factory SIEMPRE emite `name` y GENERA un `id` nuevo** (20 caracteres) cuando el usuario no da uno:
> con `id` vacío ATOM no registra el nombre y la tipificación queda sin identificar. Para **enlazar una
> existente** usa su `id` real (pedir la lista al usuario).

### Cómo se identifica una tipificación en el JSON (verdad de los flujos reales)

En los flujos reales **las 217 tipificaciones tienen `selected.id` con un ID real** (formato Firestore,
~20 caracteres alfanuméricos, ej. `eBoZsZJ9WaSunlSOua19`). Ese `id` es la **referencia a la tipificación en
el catálogo de la cuenta**. Además:

- `typification.description` = **nombre** que se ve (ej. "Resuelto por el bot", "ABANDONO MENÚ INICIAL").
- `typification.group` = tipo/grupo (ej. "Fin autogestión").

Es decir, una tipificación **sí se identifica por un ID** (más nombre + grupo). La skill genera un `id`
nuevo si no se da uno (crear) o coloca el `id` real de la cuenta (enlazar; la lista la provee el usuario).

Ejemplo enlazando una existente:
```json
{ "type": "typification",
  "params": { "label": "Fin contexto", "name": "Fin contexto",
              "description": "No calificado", "group": "Fin autogestión",
              "id": "QBEHPxGe5ENoQFuR4Q1n" } }
```
Ejemplo creando una nueva al importar (la skill genera el ID):
```json
{ "type": "typification",
  "params": { "label": "Fin contexto", "name": "Fin contexto",
              "description": "No calificado", "group": "Fin autogestión" } }
```

## Reglas de negocio

- **Todo flujo nuevo cierra con Tipificación**, no con `Fin de Flujo`.
- `flowchart_end` (`app.FlowchartEnd`) solo se usa si es **legacy**, una modificación de un flujo que ya lo
  tiene, o si se pide explícitamente.
- **Tipificaciones de fin de flujo**: siempre deben existir (una por rama de cierre).
- **Tipificaciones de seguimiento**: crean listas dinámicas para remarketing en puntos estratégicos. Como
  las **etapas** ya cubren buena parte del filtrado de remarketing, estas de seguimiento se agregan **solo
  si el cliente lo necesita**; si no, no se ponen.
- Si una tipificación terminal se reutiliza desde ramas lejanas, **duplícala** (el assembler ya duplica
  automáticamente las compartidas para evitar terminales "volando" y líneas cruzadas).
- En flujos existentes puede aparecer una tipificación como hito intermedio antes de continuar. No la
  elimines en una reorganización si ya viene así. Para flujos nuevos, úsala como hito intermedio solo si el
  cliente necesita listas dinámicas/remarketing en ese punto; la ruta completa debe cerrar después con una
  tipificación de fin.

## Estructura real (evidencia)

```
attrs.selected = { isEnd:true, typification:{ group:"Fin autogestión", description } }
```

## Ver también

`assignation` (cierre con transferencia a humano) · `flowchart_end` (cierre legacy).
