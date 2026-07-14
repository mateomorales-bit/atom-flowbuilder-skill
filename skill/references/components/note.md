# Nota — `app.Note`  ✅ factory `note`

Rol: **anotación visual** en el canvas; no afecta la ejecución. Tamaño **200 × 160**. **Único componente
que puede quedar SIN conexión** (no lleva edges).

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `text` | sí | str | contenido de la nota (`attrs.noteText.text`). |
| `anchor` | no | str | **id del nodo** al que acompaña; la nota se posiciona a su derecha. |
| `label` | no | str | título de la nota (default "Nota"). |

> La nota **no** lleva edges en el `flow_plan`. El assembler la excluye del layout y la coloca junto a su
> `anchor` al final. Sin `anchor`, se ubica a la izquierda del flujo.

## Cuándo usarla (buena práctica real)

- Al lado de una **Petición HTTP** cuyo nombre no deja claro qué hace.
- En **todos los `JumpStart`**, para explicar qué hace ese destino de salto (sin usar la palabra "Subflujo").

## Estructura real (para F5)

- `type:"app.Note"`, `size:200×160`, sin puertos de flujo.
- **El texto va en `attrs.noteText.text`** (no en `attrs.description`). Label en `attrs.label.text`.
- No genera links; se ubica cerca del componente que documenta.
