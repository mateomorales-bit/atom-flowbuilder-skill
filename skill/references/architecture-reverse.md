# Análisis y edición de flujos existentes

Cuatro modos sobre un flujo ya creado: **analizar**, **editar sin mover**, **reorganizar** y
**migrar configuración** (`patch.py`, ver `rules/entornos-y-migracion.md`).

## 1. Análisis (`real.json` → plan compacto + outline)

```bash
python3 builders/reverse_builder.py flujo_flow_metadata.json flujo.plan.json \
  --snapshot flujo.snapshot.json --outline flujo.outline.md
```

- **`flujo.outline.md`** — resumen markdown por secciones: LÉELO PRIMERO para entender/diagnosticar.
  Una línea por componente con su detalle (texto, botones, condiciones, URL, prompt truncado) y la lista
  de conexiones. Es la vista más barata en tokens.
- **`flujo.plan.json`** — plan lógico completo: SIN posiciones ni `_meta`; nodos en **orden de lectura del
  flujo** (bot → BFS; luego cada destino de salto en el orden en que se invoca), cada nodo con `"section"`
  (`Flujo principal` o el label del JumpStart). Las notas llevan `anchor` = id del nodo que comentan.
  Los `http_v2` traen **url, method, headers, body y fields_to_save reales** (editable desde el plan).
- **`flujo.snapshot.json`** — celdas originales + `edge_ports` (mapeo edge→puerto físico). No se lee para
  razonar; solo lo consume `edit_assembler`.
- Componentes no reconocidos quedan `type:"unknown"` y se reportan: **no tocarlos** y avisar al usuario.

## 2. Cambios sin reorganizar (posiciones intactas)

1. `reverse_builder.py` (arriba).
2. Editar el `plan.json`: textos, prompts, HTTP (url/headers/body/fields), valores, targets de salto,
   nombres… **Editar el plan SÍ cambia la configuración**: `edit_assembler` aplica los params al clon.
3. Reconstruir:

```bash
python3 builders/edit_assembler.py flujo.plan.json flujo.snapshot.json flujo.editado.json
```

Garantías (verificadas):

- **HTTPs legacy sin salidas Éxito/Error**: si el plan les cablea `success`/`failure`, el ensamblador
  actualiza sus puertos al formato moderno (el `out` viejo se vuelve 'Éxito' conservando su id; se
  agrega 'Error'). Cualquier edge que no pueda resolverse se reporta con AVISO — nunca se descarta
  en silencio.
- **Espacio de salva**: los componentes nuevos se colocan cerca de la salida de su padre sin
  preocuparse por choques; al final un pase recoloca lo mínimo para que TODOS (nuevos y existentes)
  respeten su zona de seguridad, contando el nombre inferior y el ancho real de las salidas.

- Round-trip sin ediciones = **0 diferencias** (byte-parity de attrs y posiciones).
- Nodo nuevo → factory + posición cerca de su padre (abre espacio local).
- Nodo eliminado del plan → desaparece; re-cablear sus edges en el plan.
- **Cambios ESTRUCTURALES dentro de un nodo** (agregar/quitar botones, intenciones, ramas de
  evaluate/condicional): renombra el **id** del nodo (`menu` → `menu_v2`) para que se regenere con la
  factory en vez de clonar los puertos viejos; actualiza los edges a ese id.

## 3. Reorganización visual

```bash
python3 builders/edit_assembler.py flujo.plan.json flujo.snapshot.json flujo.reorganizado.json --reorganize
```

Recalcula el layout completo (árbol ordenado + islas de salto) y además:

- corre el **auto-jump** (retornos largos → componentes `Jump` nuevos; nunca convierte ramas `failure`
  de HTTP, que deben ir primero a un mensaje),
- **duplica** por rama las tipificaciones/asignaciones/fines compartidos (y etapas cuya continuación es
  terminal) — cada copia clona la celda original (misma tipificación de negocio) con **nombre numerado**
  ("X 2", "X 3"),
- baja los subárboles con conexiones hacia arriba y elimina solapamientos (pases finales del layout),
- recoloca las notas junto a su `anchor` buscando hueco libre.

Los `unknown` conservan su celda pero pueden quedar fuera del árbol: revisarlos y avisar.

## 3b. Espaciado sin reorganizar

Si un flujo trae componentes solapados y NO se quiere reorganizar:

```bash
python3 builders/spacing.py flujo.json flujo.espaciado.json --margin 40
```

Todo queda casi en su misma ubicación; solo se empuja lo mínimo para garantizar la zona de salvaguarda.
La edición con componentes nuevos ya lo aplica automáticamente.

## 4. Reordenar/mover lógica

Mover un componente de lugar lógico = mover sus edges en el plan (quién le entra y a quién sale) y
reconstruir con `--reorganize`. El orden del array `nodes` NO define posiciones; solo las conexiones.

## Validación

```bash
python3 builders/real_validator.py flujo.editado.json
```

Compara contra el original: los flujos legacy suelen traer errores preexistentes. Regla de oro:
**mismos números que el original = no rompiste nada; números nuevos = revisar tu cambio.**
