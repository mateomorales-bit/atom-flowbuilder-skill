# Descripción técnica — ATOM FlowBuilder Skill v4

Documento técnico detallado de cómo funciona la skill que genera flujos de WhatsApp de ATOM FlowBuilder.
Cubre toda la arquitectura, pero **resalta el algoritmo de organización (layout) de componentes**, que es
el corazón de que los flujos salgan legibles, sin superposiciones ni líneas cruzadas.

---

## 1. Idea central (filosofía)

La IA **no escribe** el `real.json` final (el JSON pesado que importa ATOM, lleno de UUIDs, coordenadas,
puertos y esquemas por componente). En su lugar:

> **La IA escribe un plan lógico simple (`flow_plan.json`) y Python lo COMPILA a `real.json`.**

Reparto de responsabilidades:

| Decide la IA (en el plan) | Decide Python (al compilar) |
|---|---|
| Qué componentes, textos, prompts | UUIDs, cellIds, IDs de puerto |
| Variables, HTTP, condiciones | Clonado del esquema real de cada componente |
| Ramas lógicas y conexiones | **Posiciones (x, y) — organización visual** |
| Buenas prácticas de naming/prompting | Links físicos, layout de subflujos, deduplicación |

Ventaja: la IA razona a alto nivel; el schema físico y el layout —lo frágil y repetitivo— lo hace código
determinista y probado.

---

## 2. Arquitectura general

```mermaid
flowchart TD
    A["IA: escribe flow_plan.json<br/>(nodes + edges)"] --> B["plan_validator.py<br/>valida el plan lógico"]
    B -->|0 errores| C["assembler.py — build()"]
    C --> D["real.json<br/>(importable a ATOM)"]
    subgraph C_int ["Dentro de assembler.build()"]
      direction TB
      F["components.py<br/>(factories por tipo)"] --> T["templates.py<br/>(clona celda real)"]
      C2["layout.py<br/>(organiza posiciones)"]
      L["links.py<br/>(dibuja conexiones)"]
    end
    C -.usa.-> F
    C -.usa.-> C2
    C -.usa.-> L
```

Flujo de datos de una sola línea:

```
flow_plan.json  →  [validar]  →  [factories+clonado]  →  [layout]  →  [links]  →  real.json
```

---

## 3. Estructura de carpetas

```
atom-flowbuilder-skill-v3/
├── SKILL.md                     índice maestro + workflow
├── descripción técnica.md       este documento
├── README.md
├── builders/                    el compilador (Python)
│   ├── assembler.py             orquestador: build(flow_plan) -> real.json ; mapa FACTORIES
│   ├── components.py            una factory por tipo de componente
│   ├── templates.py             clona celdas base desde templates/ + helpers de puertos
│   └── ...
├── templates/
│   └── component_templates.json  repositorio INTERNO: 1 celda base por tipo (~44 KB, autosuficiente)
│   ├── layout.py                ORGANIZACIÓN de componentes (tidy tree en 2 niveles)
│   ├── links.py                 crea las aristas físicas (app.Link)
│   └── plan_validator.py        valida el flow_plan (nombres, conexiones, botones, variables)
├── schemas/
│   └── flow_plan.schema.json    contrato del plan (tipos y puertos permitidos)
└── references/                  conocimiento (verdad extraída de flujos reales)
    ├── ANALYSIS.md              tamaños, geometría de puertos, patrones de conexión
    ├── components/*.md          1 por componente: params, salidas, reglas
    ├── rules/*.md               reglas transversales
    └── patterns/*.md            bloques reutilizables
```

> Nota: `templates.py` clona desde el **repositorio interno** `templates/component_templates.json`
> (una celda base por tipo, ~44 KB). La skill es **autosuficiente**: no depende de los flujos de ejemplo
> pesados externos.

---

## 4. El contrato: `flow_plan.json`

```json
{
  "name": "Mi flujo",
  "platform": "whatsapp",
  "nodes": [
    { "id": "bot", "type": "bot", "params": { "label": "Bot" } },
    { "id": "msg", "type": "message_text", "params": { "label": "Bienvenida", "text": "Hola" } },
    { "id": "orq", "type": "smarton_generic", "params": { "label": "Orquestador", "prompt": "...", "intents": [...] } }
  ],
  "edges": [
    { "from": "bot", "port": "out", "to": "msg" },
    { "from": "msg", "port": "out", "to": "orq" },
    { "from": "orq", "port": "message_body", "port_index": 0, "to": "..." },
    { "from": "orq", "port": "other", "to": "..." }
  ]
}
```

- **`nodes[]`**: cada nodo tiene `id` (único, lógico), `type` (una factory) y `params` (los datos que decide la IA).
- **`edges[]`**: `from`/`to` (ids de nodo) + **`port`** (alias de la salida) + opcional **`port_index`** (cuál de varias salidas del mismo tipo).
- Alias de puerto: `out`, `success`, `failure`, `other`, `no_answer`, `message_body`, `button`, `multimedia`, `permissions`, `default`, `neutral`.

Cada componente tiene salidas distintas; el `port` es cómo el plan referencia la salida correcta sin
conocer el UUID físico (que se asigna al compilar).

---

## 5. Pipeline de compilación (`assembler.build`)

```mermaid
flowchart TD
    P["flow_plan"] --> S1["1. _expand_shared_terminal_nodes<br/>duplica typification/flowchart_end/assignation compartidos"]
    S1 --> S2["2. FACTORIES[type](params)<br/>crea cada celda (clona plantilla real)"]
    S2 --> S3["3. _ensure_unique_component_labels<br/>nombre visible = label del plan (numera duplicados)"]
    S3 --> S4["4. _resolve_jumps<br/>Jump.target → JumpStart o destino directo permitido"]
    S4 --> S5["5. resolve_source_port<br/>alias de puerto → id físico de puerto"]
    S5 --> S6["6. layout(...)<br/>ORGANIZA posiciones (x,y)"]
    S6 --> S7["7. _place_notes<br/>notas junto a su ancla (fuera del layout)"]
    S7 --> S8["8. emit: cells + links<br/>links.make_link por cada edge"]
    S8 --> R["real.json"]
```

Detalle de cada paso:

1. **Expandir terminales compartidos.** Si una `typification`, `flowchart_end` o `assignation` recibe
   varias aristas desde puntos distantes, se **duplica** (`Fin X`, `Fin X 2`, …) para no cruzar líneas por
   todo el canvas. Es lo correcto para el orden visual.
2. **Factories.** Por cada nodo, `FACTORIES[type](params, z)` produce la celda. La factory **clona** el
   esquema real del componente (ver §6) y le inyecta los datos del plan.
3. **Nombres únicos.** El nombre visible sale del `label` del plan (se fija en `attrs.label` y
   `attrs.alternativeLabel`); si se repite, se numera. Evita heredar el nombre de la plantilla clonada.
4. **Resolver saltos.** Un `Jump` no se conecta físicamente a su destino; se enlaza por configuración
   (`initComponentGroup`) mapeando `params.target` al label del `JumpStart` o de un destino directo
   permitido (Smarton, Mensaje, Llamada, Experimento o Agente/Asignación).
5. **Resolver puertos.** El alias del edge (`success`, `message_body`+`port_index`, …) se traduce al `id`
   físico del puerto de la celda origen.
6. **Layout.** Se calculan todas las posiciones (§8). **Este es el paso destacado.**
7. **Notas.** Las notas no se conectan; se excluyen del layout y se posicionan al lado de su `anchor`.
8. **Emitir.** Se recorren los nodos y aristas: se agregan las celdas y, por cada edge (salvo hacia
   `JumpStart`), un `app.Link` con el puerto origen resuelto.

---

## 6. Factories y clonado de plantillas

`templates.py` mantiene un `TemplateRegistry` que, para cada `app.XXXX`, toma la celda base del repositorio
interno `templates/component_templates.json` y la **clona** (deep copy). Ese repo se generó extrayendo, de
flujos reales, la celda más pequeña de cada tipo que tuviera los puertos correctos (para los tipos que
heredan puertos con categoría —HttpV2, Location, Calls, ClientRecognition— se exigió `success`/`failure`/…).
Al clonar:

- Genera `id` (UUID) y `cellId` nuevos.
- Regenera los `id` de todos los puertos.
- Fija `attrs.label.text` y `attrs.alternativeLabel.text` con el label del plan.

Así cada componente arranca con el **esquema físico auténtico** (tamaños, estructura de `attrs`, puertos
base) y la factory solo cambia lo específico (textos, prompts, variables, puertos de salida).

```
FACTORIES = {
  "message_text":  lambda p,z: components.message_text(p["label"], p["text"], z),
  "smarton_generic": lambda p,z: components.smarton_generic(p["label"], p["prompt"], p["intents"], ...),
  ...
}
```

Tamaños reales (de `ANALYSIS.md`): casi todo es ícono **72×72**; `Message` **400×alto variable**;
`JumpStart`/`FlowchartEnd` **48×48**; `Note` **200×160**.

---

## 7. Variables, campos de información e IDs

Tres espacios de nombres en las plantillas `{{...}}`:

- `{{client.KEYWORD}}` — campo de información del contacto (persistente; personalizados `custom_*`).
- `{{flow_field.KEYWORD}}` — variable de flujo (vive durante la ejecución; convención skill `var_`).
- sistema — `{{nombre}}`, `{{primer_mensaje}}`, etc.

**Mecanismo `values[]`:** no basta con poner `{{...}}` en el texto; el componente lista los keywords en un
array paralelo (`description.values`, `prompt.values`, `optionalFields.*.values`) para que la variable se
resuelva. La skill lo llena automáticamente.

**IDs (verdad de flujos reales):**

| Tipo | `category` | `id` | Origen |
|---|---|---|---|
| Campo personalizado | `predefined_field` | Firestore ~20 chars | catálogo de la cuenta |
| Campo de sistema | `variable` (`isSystem`) | `<id>_sys` | plataforma |
| Variable de flujo | `flow_field` | UUID | generado al vuelo |
| Tipificación | — | `selected.id` Firestore | catálogo de la cuenta |

Por defecto la skill usa placeholders → los campos/tipificaciones se crean nuevos al importar. Si el
solicitante da los `id` reales, se pasan en el plan y se colocan para enlazar (ver `reglas-generales.md`).

---

## 8. ★ Organización de componentes (LAYOUT) — sección destacada

Es el algoritmo que asigna `position.x` / `position.y` a cada celda. Objetivo: flujo **vertical, recto,
sin superposiciones y sin líneas cruzadas**, con los subflujos ordenados como un árbol.

### 8.1 El problema

Un flujo es un **grafo dirigido** (casi un árbol) con:
- Nodos de **salida única** (Message, SaveField…) → cadena recta hacia abajo.
- Nodos **ramificados** (Smarton, Evaluate, Conditional, HTTP…) → varias salidas que se abren en abanico.
- **Saltos** (`Jump` → `JumpStart`) que crean **subflujos** (islas temáticas) desconectados del árbol físico.
- Convergencias (un nodo con varios padres) → es un DAG, no un árbol puro.

Mal resuelto, esto produce cajas encimadas y decenas de líneas cruzadas. La solución es un **árbol ordenado
(tidy tree, estilo Reingold–Tilford / Walker) en DOS niveles**.

### 8.2 Nivel 1 — árbol de componentes dentro de cada flujo

**Paso A: árbol de expansión.** Desde cada raíz (el `bot`/`init`, y cada `JumpStart`) se hace un BFS. Las
aristas hacia `JumpStart` NO son aristas de árbol (los subflujos se tratan aparte). Si un nodo tiene varios
padres (DAG), se conserva el **primer** padre como padre de árbol; el resto son "cross-links" que igual se
dibujan.

**Paso B: orden de hijos por la x del puerto.** Los hijos se ordenan según la posición horizontal del
**puerto** del que cuelgan. Así el abanico de salidas no se cruza (la salida izquierda va al hijo izquierdo).

```
        [ Smarton ]                     puertos de salida (x relativos)
        /   |    \   \                  -270  -135   0   135  270
   Intent Intent Otro  SinResp
     A      B
```

**Paso C: empaque por contornos (el núcleo).** Recursivo, de abajo hacia arriba (`contour_pack` → `place`):
- Una hoja ocupa su propio ancho.
- Para un nodo con hijos: se colocan los subárboles de los hijos uno a uno, de izquierda a derecha,
  separándolos por sus **contornos** (el perfil izquierdo/derecho de cada subárbol a cada nivel) con un gap
  mínimo `SUBTREE_HGAP`. Esto garantiza **cero superposición** usando el **ancho mínimo** (los subárboles se
  "encajan" sin pisarse).
- El **padre se centra** sobre sus hijos → una cadena de 1 hijo queda perfectamente **recta**.

```
Contorno: dos subárboles se acercan hasta que sus perfiles casi se tocan (gap = SUBTREE_HGAP)

   subárbol A            subárbol B
   ┌───┐                 ┌───┐
   │ ▢ │                 │ ▢ │
   └─┬─┘                 └─┬─┘
   ┌─┴──┐              ┌───┴───┐
   │ ▢  │  ◄─ gap ──►  │  ▢    │      ← se separan por el contorno real, no por un gap fijo global
   └────┘              └───────┘
```

**Paso D: Y por altura real.** La `y` de cada hijo = `y` del padre + `max(alto_padre + ROW_VGAP,
BRANCH_CLEAR)`. `BRANCH_CLEAR` asegura que el hijo quede por **debajo de las etiquetas** de las salidas
ramificadas (que se dibujan ~180px bajo el nodo). Nodos más altos (Message) empujan más a sus hijos.

### 8.3 Nivel 2 — meta-árbol de subflujos

Antes, los subflujos se apilaban en una sola columna. Ahora **cada flujo/subflujo es una caja** (su bounding
box) y se maquetan **también como árbol ordenado**, usando las relaciones de salto:

- Se construye un **meta-grafo** solo para destinos de salto: `flujo F → subflujo S` si F contiene un `Jump`
  cuyo **`target`** apunta al `JumpStart` de S. Los `Jump` directos a Smarton/Mensaje/Llamada/Agente son
  retornos y no crean caja de destino. La relación se deriva del **target del salto** (`initComponentGroup`),
  NO de que exista un edge `jump→jumpstart` en el plan. Los saltos se ordenan por su posición (x) para que
  los subflujos queden de izquierda a derecha como sus ramas.
- Se saca un meta-árbol de expansión (primer padre gana) y se corre el **mismo `contour_pack`** pero con las
  cajas como nodos y `META_HGAP` de separación.
- La `y` de un subflujo hijo = `y` del padre + **alto real del flujo padre** + `META_VGAP` → el subflujo
  cuelga debajo de TODO el flujo que lo llama. Los subflujos anidados (subflujo de un subflujo) bajan un
  nivel más.

```mermaid
flowchart TD
    MAIN["Flujo principal (bot → … → jumps)"]
    MAIN --> SA["Subflujo A"]
    MAIN --> SB["Subflujo B"]
    MAIN --> SC["Subflujo C"]
    SA --> SD["Subflujo D (anidado: salto dentro de A)"]
```

Comparación conceptual:

```
ANTES (columna)             AHORA (meta-árbol)
  [principal]                 [ principal ]
  [subflujo A]              /      |       \
  [subflujo B]        [Subfl A] [Subfl B] [Subfl C]
  [subflujo C]            |
  [subflujo D]        [Subfl D]   ← anidado, un nivel abajo
```

Como cada subflujo vive en su propia **banda horizontal/vertical** (según su bounding box real), **es
imposible que dos subflujos se crucen entre sí**.

### 8.4 Traducción a coordenadas absolutas

Cada flujo se maqueta primero en coordenadas **relativas** (origen 0). Luego el meta-nivel asigna a cada
caja su esquina superior-izquierda absoluta, y se **traslada** el layout interno de ese flujo a esa posición
(alineando el borde izquierdo a `ROOT_X`). El principal arriba; los subflujos apilados debajo.

### 8.5 Constantes (ajustables en `layout.py`)

| Constante | Valor | Qué controla |
|---|---|---|
| `SUBTREE_HGAP` | 200 | separación horizontal entre componentes/ramas hermanas |
| `ROW_VGAP` | 210 | margen vertical padre → hijo |
| `BRANCH_CLEAR` | 300 | caída mínima cuando el padre tiene salidas etiquetadas |
| `META_HGAP` | 320 | separación horizontal entre cajas de subflujos hermanos |
| `META_VGAP` | 420 | separación vertical entre un flujo y sus subflujos |
| `ROOT_X`, `ROOT_Y` | -5744, -168 | anclaje del primer nodo |

### 8.6 Garantías y límites

- **Cero superposiciones**: el empaque por contornos lo garantiza a nivel de componentes y de subflujos.
- **Cero cruces entre subflujos**: viven en bandas separadas.
- **Rectitud**: cadenas de 1 hijo quedan verticales; el abanico de un nodo ramificado tiene diagonales
  inherentes (esperado; no cruzan por el orden-por-puerto).
- **Cruces residuales**: solo en convergencias legítimas de DAG (un nodo con 2+ padres reales) → 0–2 por
  flujo grande. No son fallos del layout.
- **Notas**: se posicionan aparte, junto a su ancla; se excluyen del cálculo para no afectar el árbol.

---

## 9. Links (`links.py`)

Por cada edge (salvo hacia `JumpStart`) se crea un `app.Link` con `source.port` = el `id` físico del puerto
resuelto en el paso 5, y `target.port` = el puerto de entrada del destino. Sin vértices (líneas rectas).

---

## 10. Validación (`plan_validator.py`)

Antes de compilar, el validador revisa el **plan lógico**:

- Debe existir un nodo de inicio: `bot` (inbound) **o** `init` (outbound).
- Ids únicos; labels únicos y ≤30 (avisa si se pasa).
- **Botones de mensaje ≤ 20 caracteres** (avisa).
- Todo nodo (salvo inicio / `jump_start` / `note` / triggers outbound) debe tener conexión **entrante**.
- Todo nodo no terminal debe tener conexión **saliente** (terminales: typification, flowchart_end, jump,
  jump_start, assignation, note).
- Variables `flow_field` usadas deben estar registradas (avisa si no).

Errores → no compila; warnings → informa pero compila.

---

## 11. Reglas de negocio embebidas (destacadas)

- **Inbound por defecto** (`bot`). Outbound (`init`, `webhook`, `message_template`, `dynamic_list`,
  `trigger`) solo si se pide explícitamente.
- **Timeout de Smarton/Evaluate**: la rama "Sin respuesta" lleva tiempo + periodo en el puerto
  (`attrs.data.period{time,label}` + `finalTime`), nunca vacío.
- **Negrita WhatsApp = un solo asterisco**: `_wa_bold` normaliza `**x**` → `*x*` en mensajes y prompts.
- **Etapas** Awareness→Lead→MQL→SQL cuando hay venta; **cierres** con tipificación; **saltos** siempre a
  `JumpStart`.
- **Duplicación** automática de tipificaciones/asignaciones compartidas para no cruzar líneas.

---

## 12. Cómo extender (agregar un componente)

1. En `components.py`: escribir una factory `def nuevo(label, ...)` que `make("app.XXXX", label)` (clona la
   plantilla real) e inyecte los datos; definir sus puertos de salida si es ramificado.
2. En `assembler.py`: registrar en `FACTORIES["nuevo"] = lambda p,z: components.nuevo(...)`.
3. En `schemas/flow_plan.schema.json`: agregar `"nuevo"` al enum de tipos.
4. Si tiene alias de puerto nuevo, añadirlo en `resolve_source_port` y en el enum de `port`.
5. Documentar en `references/components/nuevo.md`.

Requisito: que exista una celda `app.XXXX` en algún flujo de `Flujos ejemplos/` para poder clonarla.

---

## 13. Glosario

- **flow_plan**: plan lógico que escribe la IA (entrada).
- **real.json**: JSON físico importable a ATOM (salida, formato JointJS `{"cells":[]}`).
- **factory**: función que construye una celda de un tipo.
- **puerto (port)**: punto de conexión de un componente; los ramificados tienen varios de salida.
- **subflujo**: conjunto de componentes que nace de un `JumpStart` (isla temática).
- **tidy tree / contour packing**: algoritmo de árbol ordenado que separa subárboles por sus contornos.
- **meta-árbol**: árbol cuyos nodos son subflujos completos (nivel 2 del layout).

---

## 14. Novedades v4 (auto-jump, reverse v2, env, patch)

### 14.1 Auto-jump (`assembler._auto_jump_far_edges`)

Antes del layout, se construye el árbol de expansión en fases: (0) cada `JumpStart` reclama sus hijos
directos; (1) BFS desde `bot`/`init`; (2) cada isla se expande desde su entrada; (3) sobrantes. Todo edge
NO-árbol se convierte en un componente `Jump 'Ir a <destino>'` si: cruza islas, vuelve a un ancestro, sube
≥2 niveles, o la fusión diverge hace ≥6 niveles — y el destino admite salto (JumpStart, Smarton, Mensaje,
Llamada, Bot, Asignación). Se excluyen terminales (se duplican), notas y jumps. Un jump se reutiliza por
par (origen, destino). Resultado: la IA declara lógica pura y el canvas no tiene líneas hacia atrás.

### 14.2 Reverse v2 (`reverse_builder.py`)

- Extrae la configuración REAL: mensajes desde `attrs.data.info` (texto, botones, botones dinámicos,
  imagen, carrusel completo), HTTP desde `attrs.http.data` (+`fieldsToSave`), notas desde `attrs.noteText`,
  formatters (prompt, output, imageField), condicionales (conditions con AND/OR, etapa, horario),
  asignaciones (grupo/mensaje/agente), smartons (+mensajes interactivos, modelo).
- Plan SIN `_meta` ni posiciones; nodos ordenados por lectura del flujo con `section`; notas con `anchor`.
- `--outline out.md` genera el resumen markdown por secciones (la vista de análisis para la IA).
- El snapshot añade `edge_ports` (edge lógico → id de puerto físico) que consume `edit_assembler`.

### 14.3 Edición quirúrgica (`edit_assembler.py`)

`_apply_known_param_updates` aplica al clon del snapshot los params editables de casi todos los tipos
(mensajes, carrusel, notas, formatters, HTTP, save_field, smartons, asignación, wait, tipificación, jump,
stage) con guardas **no-op**: si el valor no cambió, el clon queda byte-idéntico (round-trip UDI 459/459
celdas idénticas). Cambios estructurales de puertos = renombrar el id del nodo para regenerarlo por factory.
En `--reorganize` las notas se recolocan junto a su `anchor`.

### 14.4 Entornos (`envs.py`) y migración (`patch.py`)

- Bloque `env {active, profiles}` en el plan; `{{env.clave}}` se resuelve al compilar (assembler y
  edit_assembler); si el string es exactamente `{{env.x}}` se conserva el tipo del valor. Validado por
  `plan_validator` (claves usadas ∈ perfiles; perfiles homogéneos).
- Headers compactos en `http_v2`: `{"key","value"|"bearer"}`, `@var` = `{{flow_field.var}}`;
  `normalize_header` calcula `isSensitive/hasVariables/replaced`.
- `patch.py` migra flujos existentes con reglas contextuales (`--map-object` solo en segmentos
  `/objects//associations[/default]/` de URLs; `--map-assoc` solo en claves `associationTypeId`;
  `--bearer-header`/`--raw-header` con/sin prefijo Bearer) y garantiza estructura intacta.

### 14.5 Ronda 2 de feedback (tipos de salto, layout de saltos, tipificaciones, etapas)

- **Dos tipos de salto** (`components.jump`): SIMPLE (`isJumpEnd:true`, puertos in+neutral, SIN salida
  física) y AVANZADO (`isJumpEnd:false`, `jumpRepetitions` default 100, puertos in+out, continuación
  OBLIGATORIA — tipificación o cualquier componente; al superar el límite el flujo continúa por ahí).
  Ambos validadores lo exigen; antes todo salto salía con un `out` colgante.
- **Auto-jump v2**: si el destino no admite salto (ej. Evaluar) se reenvía al ancestro saltable más
  cercano (el Mensaje anterior, máx 3 niveles). Un solo salto por (isla, destino): varias ramas lo
  comparten. `layout._lower_shared_jumps` baja los saltos multi-entrada debajo de su padre más bajo,
  centrados en su columna (patrón manual validado por el usuario).
- **Tipificaciones**: la factory SIEMPRE emite `typification.name` (fallback label) y GENERA `selected.id`
  (20 chars) si el usuario no da uno — con id vacío ATOM no registra el nombre. Las duplicadas por rama
  comparten id y name (solo el label se numera). `plan_validator` avisa si el plan no trae `name`.
- **Etapas por rama**: `plan_validator` detecta etapas dentro de islas cuyo JumpStart suena a
  servicio/información (taller|servicio|soporte|informaci|faq|pqr|posventa|garant...) y pide quitarlas;
  el funnel solo va en rutas de venta.
- **Verificación obligatoria** en SKILL.md: tras editar un flujo, comprobar con un check en Python que el
  cambio pedido existe en el JSON final (lección de la prueba con Mimo 2.5: reportó ramas de error
  agregadas pero 9 HTTP seguían sin failure conectada).

### 14.6 Ronda 3 (organización: bajar flujo, anti-solapamientos, reorganize completo)

Decisión salto vs mover (por distancia): los retornos LARGOS (a un ancestro, subir ≥2 niveles, cruzar
islas, fusiones lejanas) se convierten en `Jump` ANTES del layout (auto-jump, si el destino es saltable);
lo que quede apuntando hacia arriba DESPUÉS del layout (destinos no saltables, fusiones cercanas) se
resuelve MOVIENDO: `layout._push_down_backward_edges` baja el subárbol destino hasta quedar debajo del
origen (si empujar crearía un ciclo, la línea se queda: única forma de conservar la lógica).

- `layout._resolve_overlaps`: pase final anti-solapamientos por rectángulos reales (ancho/alto de cada
  componente), empuja hacia abajo en cascada con tope de iteraciones.
- `layout.nudge_note_free`: las notas (sin conexiones) buscan un hueco libre junto a su ancla.
- Edición (`edit_assembler`): al insertar un componente nuevo, `_drop_below_upper_overlaps` lo desliza
  fuera de celdas superiores y `_open_space_for` empuja en cascada (por rectángulos) todo lo que choque.
  Lo existente NUNCA se reordena en modo conservador.
- Reorganización (`--reorganize`): ahora corre auto-jump (crea saltos nuevos con `target_id`) y
  `_expand_shared_for_reorganize` duplica terminales compartidas (tipificación/asignación/fin — clonando
  la celda del snapshot con id físico nuevo, mismo selected.id de negocio) y etapas cuya continuación es
  terminal.

Métricas de referencia (líneas hacia arriba / solapamientos): creación automotriz 4/1 → **0/0** (la
corrección manual del usuario: 0/1); POLI reorganizado 39/4 → **0/0** (original humano 46/4); FINESA
reorganizado 19/1 → **0/0**; edición POLI: los recuperos insertados pasaron de +15/+5 a +2/+0 sobre lo
preexistente. Round-trip sin ediciones sigue siendo byte-idéntico (12 flujos).
