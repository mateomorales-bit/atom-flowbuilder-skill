# Patrón: A/B testing / división de tráfico

Repartir el tráfico entre variantes (p. ej. 50% flujo conversacional vs 50% menú tradicional) para medir
cuál convierte mejor, o para distribuir carga entre dos grupos de asesores.

## Vía 1 (recomendada): componente nativo `app.Experiment`  ⚠️ SIN FACTORY AÚN (F5)

Nodo de división probabilística ponderada. Tamaño **72×72**. Puertos de salida dinámicos
(`group:"default"`, `category:"experiment_branch"`), 2–10 variantes.

Estructura:
```
attrs.data = {
  experimentName: "Test CTA",
  allocationMode: "random",
  branches: [ { id, name:"Variante A", percentage:50 }, { id, name:"Variante B", percentage:50 } ]
}
// cada branch.id === id del puerto de salida correspondiente
```
Reglas: la suma de `percentage` debe ser **exactamente 100**; mín 2 / máx 10 variantes; nombres no vacíos;
todos los puertos conectados. No hay "sticky assignment" por sesión (un re-ingreso puede caer en otra
variante). Emite eventos a BigQuery (`experimentId, variantId, variantName, contactId, flowId, timestamp`).

Params previstos para la factory:
| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `experiment_name` | sí | str | nombre del test. |
| `variants` | sí | [obj] | `{name, percentage}` (2–10, suma 100). |

## Vía 2 (sin componente nativo): HTTP aleatorio + Condicional

Es la técnica que usa el flujo de ejemplo `Pruebas AB o dividir trafico` (documentada en su Nota):

```
[HTTP → número aleatorio 1..6]  (guarda flow_field "número_aleatorio")
        ▼
[Condicional sobre número_aleatorio]
   ├─ "1", "3" o "5"  ─► Rama A (ej. Smarton conversacional)      ← 50%
   └─ "Otro" (2,4,6)  ─► Rama B (ej. menú de selección)          ← 50%
```
El % se controla por cuántos valores mapea cada rama. Útil cuando no está disponible `app.Experiment` o se
necesita repartir asignaciones entre **grupos** distintos (la Asignación reparte aleatoriamente personas de
UN grupo, pero no entre grupos — para eso sirve este patrón).

## Cuándo cada vía

- `app.Experiment` → A/B de contenido conversacional, con trazabilidad y % exactos configurables.
- HTTP+Condicional → repartir tráfico entre destinos/grupos, o entornos sin el componente nativo.
