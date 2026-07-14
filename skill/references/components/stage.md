# Etapa del Cliente — `app.Stage`

Factory: `stage`. Rol: **actualizar la etapa del ciclo de vida** del prospecto (para reportería, embudo y
Meta CAPI). Tamaño **72 × 72**. Salida única (`port:"out"`). No comunica nada al usuario.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `keyword` | no | str | etapa: `awareness` / `lead` / `mql` / `sql` (default `awareness`). |

## Reglas de negocio (OBLIGATORIAS)

- **Las etapas son obligatorias en todo flujo.** Toda etapa del prospecto se coloca **después de detectar
  interés de venta**. Es decir: `Awareness` aparece solo cuando se identifica que la conversación es de
  ventas.
- **Orden fijo:** `Awareness → Lead → MQL → SQL`. Siempre se colocan estas cuatro.
- Hay dos etapas adicionales — `Opportunity` y `Customer` — que **NO** se colocan salvo que se pida
  explícitamente.
- No pongas etapas seguidas. Entre etapas debe existir una interacción, validación, dato guardado, llamada,
  HTTP o decisión que justifique el avance del funnel. Ej.: Smarton detecta intención de venta → Awareness;
  usuario confirma interés/datos → Lead; se califica necesidad/presupuesto → MQL; se prepara asesor/cita →
  SQL.
- El modelo "Prospecto" es el que alimenta Meta Conversion API. Son etapas **fijas** (no se crean nuevas).
- **`Conversión API` está deprecado**: si un flujo ya tiene una etapa, elimina el módulo CAPI — la etapa
  ya lo trae por defecto.

## Estructura real (evidencia)

```
attrs.data.type  = { id:"LEAD", name:"Etapa del Prospecto" }     // TIPO constante (modelo prospecto)
attrs.data.stage = { keyword, name, order, active:true }         // la etapa específica
```
Orden real observado: `awareness`=1, `lead`=2, `mql`=3, `sql`=4.

## Gaps de la factory

- ✅ `stage()` ahora mapea `name`/`order` correctos vía `STAGE_META`
  (awareness1/lead2/mql3/sql4/opportunity5/customer6).
- Pendiente: helper que emita la **secuencia estándar** Awareness→Lead→MQL→SQL automáticamente;
  revisar `platformEvents.capiEvent` por etapa (hoy fijo "ViewContent").
