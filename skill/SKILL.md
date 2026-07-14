---
name: atom-flowbuilder-skill
description: Crea, analiza, edita, migra y reorganiza flujos conversacionales de WhatsApp para ATOM FlowBuilder. La IA solo escribe lógica en un plan compacto (sin posiciones); Python compila a real.json, convierte flujos existentes en planes legibles, aplica ediciones quirúrgicas y resuelve la geometría (layout, saltos automáticos, entornos).
version: 4.0
---

# ATOM FlowBuilder Skill

**Principio:** la IA piensa la LÓGICA (componentes, textos, conexiones). Python resuelve TODO lo físico:
UUIDs, posiciones, layout, saltos por líneas feas (auto-jump), duplicado de terminales y entornos.
Nunca escribas ni razones sobre posiciones o `real.json` a mano.

## Nombre del archivo de salida

El archivo IMPORTABLE a ATOM se nombra SIEMPRE **`<nombre-flujo> vN - <modo>_flow_metadata.json`**
(ej. `automotriz v1 - creado_flow_metadata.json`, `POLI v2 - recuperos_flow_metadata.json`,
`POLI v3 - reorganizado_flow_metadata.json`): el sufijo `_flow_metadata.json` identifica el que se sube
y el `vN - modo` evita confundir versiones. Los archivos de trabajo (plan, snapshot, outline) usan el
mismo prefijo. Al terminar, dile al usuario cuál archivo es el importable.

## ¿Qué pidió el usuario? → modo

| Pedido | Modo | Comandos |
|---|---|---|
| Crear flujo nuevo | **Crear** | plan → `plan_validator` → `assembler` → `real_validator` |
| Entender/diagnosticar un flujo | **Analizar** | `reverse_builder` → leer el **outline.md** |
| Cambiar algo sin mover nada | **Editar** | `reverse_builder` → editar plan → `edit_assembler` |
| Limpiar/reordenar visualmente | **Reorganizar** | igual que Editar + `--reorganize` |
| Migrar pruebas↔producción / tokens / IDs | **Migrar** | `patch.py` (existentes) o bloque `env` (planes) |

## Modo Crear

1. Entiende el caso. Si usa **campos de información** o **tipificaciones**, pregunta si ya existen (pedir IDs)
   o se crean nuevos (`rules/reglas-generales.md`).
2. Diseña: variables/contexto inicial → si hay 2+ rutas, **Smarton orquestador** → cada intención → `jump`
   → `jump_start` (una isla por tema). Cuándo crear isla vs retorno directo: `rules/saltos-y-subflujos.md`.
3. Escribe `flow_plan.json` (`schemas/flow_plan.schema.json`): `nodes` + `edges` lógicos. **Para volver a un
   componente anterior declara el edge normal**: el assembler lo convierte en Jump automáticamente.
4. Compila y corrige hasta 0 errores:

```bash
python3 builders/plan_validator.py flow_plan.json
python3 builders/assembler.py flow_plan.json real.json      # imprime los auto-jumps que aplicó
python3 builders/real_validator.py real.json
python3 builders/layout_check.py real.json                  # debe dar 0 líneas hacia arriba y 0 solapamientos
```

Contrato mínimo del plan:

```json
{ "id": "menu", "type": "smarton_generic", "params": { "label": "Orquestador", "...": "..." } }
{ "from": "menu", "port": "message_body", "port_index": 0, "to": "salto_catalogo" }
```

Puertos: `out`, `success`, `failure`, `other`, `no_answer`, `message_body`, `button`, `multimedia`
(+ `port_index` cuando hay varias salidas del mismo alias, en el orden declarado en params).

## Modo Analizar / Editar / Reorganizar

```bash
python3 builders/reverse_builder.py flujo_flow_metadata.json flujo.plan.json \
  --snapshot flujo.snapshot.json --outline flujo.outline.md
```

- **Analizar:** lee `flujo.outline.md` (resumen por secciones, barato en tokens). El plan JSON solo si
  necesitas params exactos. NUNCA leas el real.json completo.
- **Editar:** modifica `flujo.plan.json` (textos, prompts, HTTP url/headers/body, valores, targets…) →
  `python3 builders/edit_assembler.py flujo.plan.json flujo.snapshot.json flujo.editado.json`.
  Posiciones intactas; sin ediciones el resultado es byte-idéntico. Al insertar componentes nuevos se
  abre espacio automáticamente (sin solapamientos). Para cambios ESTRUCTURALES de un nodo
  (agregar/quitar botones/intenciones/ramas) renombra su `id` para que se regenere con la factory.
  Si un flujo ya trae componentes encimados, `python3 builders/spacing.py in.json out.json` los separa
  sin reorganizar (todo queda casi en su lugar, con zona de salvaguarda).
- **Reorganizar:** mismo comando + `--reorganize` (recalcula todo el layout, agrega saltos donde mejoran
  la visual sin cambiar la lógica y duplica terminales/etapas/saltos compartidos con nombre numerado).
- Componentes `unknown`: no tocarlos, avisar al usuario. Detalle: `references/architecture-reverse.md`.
- **Verificación OBLIGATORIA antes de entregar** (no reportes hecho lo que no comprobaste): escribe un
  check de 5 líneas en Python que confirme EN EL JSON FINAL exactamente lo que pediste cambiar (ej. "los
  26 HTTP tienen su puerto failure CONECTADO a un link"), y corre `real_validator.py` comparando contra
  los números del original (legacy trae errores preexistentes; solo importan los NUEVOS). Si tu cambio no
  aparece en el archivo final, la tarea NO está terminada.

## Modo Migrar (entornos)

- Plan nuevo o editable → bloque `env` con perfiles y `{{env.clave}}` en los nodos; migrar = cambiar
  `env.active` y recompilar.
- Flujo existente sin tocar estructura → `builders/patch.py` con `--set-var`, `--bearer-header`,
  `--raw-header`, `--map-object`, `--map-assoc`, `--replace-url`.
- Guía completa y recordatorios HubSpot: `rules/entornos-y-migracion.md`.

## Reglas de oro (resumen; detalle en references/)

- **Inbound por defecto** (empieza con `bot`). Outbound solo si lo piden (`rules/inbound-vs-outbound.md`).
- **Nombres**: `label` ≤30 chars, único, diciente (nunca `Mensaje #3` ni "Subflujo"). Botones ≤20 chars.
- **Todo conectado**: cada salida obligatoria de cada componente (el validador las lista) y **una
  salida = UN destino** (si dos ramas necesitan la misma etapa/asignación, cada rama lleva su propia
  copia). `no_answer` → recupero antes de cerrar; cierre justificado usa `"allow_direct_timeout_close": true`.
- **Cierres** con `typification`: SIEMPRE con `name` y `description` propios (la skill genera el id si el
  usuario no da uno existente); `flowchart_end` solo legacy.
- **Saltos: solo 2 tipos.** Simple (`{"target":"X"}`): sin salida física, nada después. Avanzado
  (`is_jump_end:false, jump_repetitions:100`): para bucles; su salida física es OBLIGATORIA (al superar el
  límite el flujo continúa: tipificación o siguiente componente). Destinos válidos: JumpStart, Smarton,
  Mensaje, Llamada, Experimento, Agente — NUNCA Evaluar/HTTP/SaveField/etc.; si el retorno caería en un
  Evaluar, salta al Mensaje anterior.
- **Etapas SOLO en rutas de venta** (Awareness → Lead → MQL → SQL tras detectar interés; nunca dos
  seguidas; Opportunity/Customer solo si se piden). Las ramas de servicio/información (taller, soporte,
  info general) **NO llevan etapas** — analiza cada rama.
- **HTTP**: auth por headers compactos `{"key":"Authorization","bearer":"@var_token"}` (o `"value"` para
  token sin Bearer); `failure` → mensaje empático → reintento/asesor/cierre.
- **Smarton**: `smarton_generic` para orquestar/FAQs (prompt con estructura 1-6, una sola pregunta a la
  vez, formato WhatsApp, negrita `*un asterisco*`); `smarton_save_fields` para capturar datos.
  Detalle: `components/smarton.md`.
- **Llamadas**: patrón `call_permission` → llamada / pedir permiso (`components/calls.md` y validador).
- **Tag** y **Tiempo de espera (wait)** solo si ya existen en el flujo o el usuario los pide.
- **Tipificaciones**: siempre con `name` propio (≤20 caracteres salvo pedido específico; máx 50).
- Variables de flujo con prefijo `var_`; campos de contacto `custom_`/sistema
  (`rules/variables-y-campos-dinamicos.md`).

## Patrones listos (references/patterns/)

`smarton-orquestador` · `recupero-sin-respuesta` · `ubicacion-sede-cercana` (pedir ubicación → sede más
cercana) · `analizador-imagenes` (leer una imagen: multimedia → formatter imagen → formatter estructura →
un formatter por campo; crear imagen: formatter imagen de edición → formatter extrae URL → mensaje con
`image_url` dinámica) · `ab-testing-trafico` (HTTP número aleatorio → condicional con OR = % por rama).

## Orden de consulta

`references/ANALYSIS.md` (estructura física) → `rules/reglas-generales.md` (checklist) →
`components/<los que uses>.md` → `patterns/<si aplica>.md`. Técnico: `descripción técnica.md`.
