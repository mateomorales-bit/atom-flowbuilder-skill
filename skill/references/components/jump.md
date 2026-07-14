# Salto e Inicio de Salto — `app.Jump` / `app.JumpStart`

Factories: `jump`, `jump_start`. Son la base de la **modularidad** de los flujos ATOM: en vez de estirar
líneas por todo el canvas, las ramas terminan en un `Jump`. Si el salto abre una isla temática nueva,
apunta a un `JumpStart`; si es un retorno, puede apuntar directo a ciertos componentes operativos.

> **Auto-jump:** no hace falta crear el `jump` a mano para retornos — declara el edge lógico normal y
> el `assembler` lo convierte en `Jump` (tipo simple) cuando la línea sería fea (hacia atrás / entre
> islas / fusión lejana). Guía de decisión completa: `references/rules/saltos-y-subflujos.md`.

## SOLO existen DOS tipos de salto

| | SIMPLE (default) | AVANZADO (con límite) |
|---|---|---|
| Params | `{"target": "X"}` | `{"target": "X", "is_jump_end": false, "jump_repetitions": 100}` |
| Config física | `isJumpEnd:true`, sin salida (puerto `neutral`) | `isJumpEnd:false`, `jumpRepetitions:"100"`, con puerto `out` |
| Salida física | **NO tiene** — no se conecta nada después | **OBLIGATORIA** — al superar el límite el flujo CONTINÚA por ahí |
| Continuación | — | lo común: `typification` de cierre; también puede seguir con mensaje/otro componente |
| Cuándo | ir a un destino sin límite (ej. "Ir a información") | bucles de retorno/recupero que podrían repetirse (limitar a N, ej. 100) |

Errores clásicos que el validador atrapa: salto simple con edge de salida (no lleva), y salto avanzado
sin continuación conectada (queda un elemento sin conectar = error en ATOM).

## Params de las factories (flow_plan)

**`jump`** (`app.Jump`, 72×72)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `target` | sí | str | label exacto del destino (`jump_start` o destino directo permitido). |
| `is_jump_end` | no | bool | default `true` (simple). `false` = avanzado con límite. |
| `jump_repetitions` | no | int | límite de repeticiones del avanzado (default 100). |

**`jump_start`** (`app.JumpStart`, 48×48, sin `in`; es un punto de entrada)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre del destino (lo referencian los `jump.target`). |

## Reglas de negocio (importantes)

- **Un `Jump` SOLO puede apuntar a**: `JumpStart`, **Smarton, Mensaje, Llamada, Experimento o
  Agente/Asignación** (Agente existe pero aún no se usa). NUNCA a HTTP, Formatter, SaveField,
  Condicional, Etapa, Evaluar, Tipificación ni Fin de Flujo.
- Si el retorno lógico apuntaría a un Evaluar respuesta, **salta al Mensaje anterior** (re-pregunta);
  el auto-jump hace este reenvío automáticamente.
- Si el destino es una isla nueva o quedaría en el aire sin conexión previa, usa `JumpStart`. El salto
  directo es para retornar a componentes operativos ya integrados en una ruta normal.
- **No se dibuja link físico** entre `Jump` y su destino; la relación es por configuración
  (`initComponentGroup`, que el assembler resuelve por `target` == `label` del destino).
- **Después de un `JumpStart` solo se conectan**: Smarton, Mensaje, Experimento, Llamada o Agente.
- Varias ramas cercanas que van al mismo destino comparten **UN** salto; el layout lo baja debajo del
  padre más bajo para que las líneas entren fluyendo hacia abajo sin cruzarse.
- **NUNCA** llames a nada "Subflujo" en labels visibles.
- Acompaña cada `JumpStart` con una **Nota** que explique qué hace ese destino de salto.

## Patrón real dominante

`Evaluate/SaveField/Message [rama] → Jump` → `JumpStart → Message/Smarton/...` para destinos nuevos.
`Evaluate/SaveField/Message [rama] → Jump` → `Smarton/Mensaje/Llamada existente` para retornos.
Las ramas de cierre y de recupero (`no_answer`) casi siempre terminan en `Jump`.

Ejemplo avanzado (bucle de recupero al orquestador, máx 100 vueltas, cierre al superar el límite):
```json
{ "id": "ir_orquestador", "type": "jump",
  "params": { "label": "Ir a Orquestador", "target": "Orquestador",
              "is_jump_end": false, "jump_repetitions": 100 } }
```
más el edge de continuación `{"from":"ir_orquestador","port":"out","to":"tip_limite"}` (una
`typification` con nombre y descripción propios, o el componente con el que continúa el flujo).

## Estructura real (evidencia)

- `Jump` simple: puertos `in` + `neutral` (sin conector de salida); `advancedSettings:false`.
- `Jump` avanzado: puertos `in` + `out`; `advancedSettings:true, isJumpEnd:false, jumpRepetitions:"100"`.
- Destino en `attrs.jump.data.initComponentGroup = { id, type, label, color }`.
- `JumpStart`: 48×48, solo puerto `out`.
