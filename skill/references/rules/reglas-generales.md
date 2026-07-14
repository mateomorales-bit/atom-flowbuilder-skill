# Reglas generales de construcción de flujos

Checklist maestro. La mayoría también está en el `components/*.md` correspondiente; aquí está consolidado.

## Inbound por defecto

- Todo flujo es **inbound** (empieza con `bot`) salvo que se pida **explícitamente** outbound. Los
  componentes outbound (`init`, `webhook`, `message_template`, `dynamic_list`, `trigger`) solo se usan en
  ese caso. Ver `rules/inbound-vs-outbound.md`.

## Smartons — timeout obligatorio con tiempo

- Todo Smarton (genérico y de guardado) debe dejar la rama **Sin respuesta con tiempo + periodo**
  (ej. 30 minutos, 4 horas), nunca vacía. Params `no_answer_minutes` + `no_answer_period`.
- Negrita en prompts y mensajes: **un solo asterisco** (`*texto*`), no `**texto**`.
- Intenciones: describir el **tema/condición**, nunca "retorna TRUE" (enruta por scoring).

## Lógica base del flujo

- Después del bloque inicial de contexto/variables (`save_field` para credenciales, URLs base o banderas),
  el flujo debe llegar a un **Smarton orquestador** cuando la conversación pueda tomar más de una dirección.
- El orquestador enruta por intención y, como práctica estándar, cada rama principal sale a un `Jump` hacia
  un `JumpStart` temático. No estires ramas largas desde el orquestador.
- El flujo principal debe quedar corto: entrada → variables/base → mensaje o contexto → orquestador →
  saltos. La complejidad vive en los destinos de salto.
- Si un flujo es estrictamente lineal y no tiene más de una intención real, puede no tener orquestador, pero
  documenta esa decisión con una nota o con nombres muy claros.
- Para guiar sobre productos, servicios, carreras, autos, beneficios o FAQs, usa `smarton_generic`. Si
  además necesitas guardar datos durante la guía, usa `fields` dentro del Smarton genérico. No conviertas
  esa guía en `smarton_save_fields` salvo que el objetivo principal sea pedir datos puntuales.
- Para preguntas consecutivas de captura de datos (nombre, documento, ciudad, ingreso, placa, modelo, etc.),
  usa `smarton_save_fields`; evita cadenas largas de Message→Evaluate→SaveField.

## Nombres

- Labels de componente **≤ 30 caracteres**. Es límite duro de diseño.
- **Cada componente con nombre distinto y diciente** que explique qué hace (ej. "Validar diploma",
  "Buscar negocio HubSpot", no "Formatear #3").
- **Ningún label repetido.** Si son el mismo componente repetido con el mismo propósito, numéralos:
  `Nombre 1`, `Nombre 2`, … (el assembler ya autonumera duplicados, pero conviene nombrarlos bien en el plan).
- **El nombre visible sale del `label` del plan.** La skill fija `attrs.label` y `attrs.alternativeLabel`
  (lo que muestra la UI) con el label del plan, deduplicado. Antes las factories heredaban el nombre de la
  plantilla clonada (p.ej. "PRODUCTOS_TIP_NORESPONDE"); ya no.
- **Nunca** usar la palabra "Subflujo" en labels visibles.

## Campos de información y tipificaciones — PREGUNTAR antes de crear (obligatorio)

Antes de generar un flujo que use **campos de información** (custom) y/o **tipificaciones**, hay que
**preguntar al solicitante**:

1. **¿Necesita que se creen NUEVOS** campos de información y tipificaciones? → se dejan con placeholder de
   `id` (se crean al importar). Es el modo por defecto.
2. **¿O ya existen en la cuenta y quiere enlazarlos?** → en ese caso el solicitante puede **dar todos los
   `id` reales** y se colocan en el JSON para enlazar (no se crean duplicados).

A nivel de JSON (ver `components/typification.md` y `rules/variables-y-campos-dinamicos.md`):

- **Tipificación** se identifica por `selected.id` (ID Firestore de la cuenta) + `description` + `group`.
  Si el solicitante da el `id`, se pasa en el plan como `params.id` de la `typification`.
- **Campo de información** (custom/sistema) se identifica por su `id` de catálogo. Si el solicitante lo da,
  se pasa como `id` dentro del `field` (Smartons) o como `field_id`/`output_id` en `save_field`/`formatter`.
- **Variables de flujo** (`var_`) no requieren `id` (se generan solas).

Cómo pasar los IDs en el plan (cuando el solicitante los provee):
```json
{ "type": "typification", "params": { "label": "Fin OK", "description": "...", "id": "eBoZsZJ9WaSunlSOua19" } }
{ "type": "smarton_save_fields", "params": { "fields": [
    { "keyword": "custom_ciudad", "name": "Ciudad", "prompt": "...", "id": "VkDNwMoK3rqPPaKAlDhZ" } ] } }
{ "type": "save_field", "params": { "field": "custom_x", "field_id": "..." } }
{ "type": "formatter_text", "params": { "output_field": "custom_x", "output_id": "..." } }
```

## Conexiones

- **Todos los componentes y todas sus salidas van conectados** (si no, hay error). Única excepción:
  **Notas** (pueden ir sin conexión, acompañando a un componente).
- No dejar caminos abiertos. Rutas de error y de timeout (`no_answer`) deben **cerrar o recuperar**.
- Si un componente quedaría conectado a más de ~350 px horizontales de su padre, analiza duplicarlo con la
  misma configuración y colocarlo cerca de la rama. Es preferible tener dos cierres iguales bien ubicados
  que una línea larga cruzando el canvas. El assembler ya duplica terminales compartidas; aplica el mismo
  criterio manual para otros componentes reutilizados.
- Toda salida `no_answer` de Smarton/Evaluate/Location debe ir a recupero o a un cierre justificado según
  el punto del funnel. No cierres por timeout en frío sin intentar retomar cuando todavía hay oportunidad.

## Etapas (solo en rutas de VENTA)

- Las etapas son **obligatorias** en la ruta comercial/de venta del flujo — y SOLO ahí.
- **Las ramas de servicio/información NO llevan etapas** (taller, soporte, información general, FAQs,
  posventa, PQR): el cliente no está comprando, no hay funnel. Analiza CADA rama antes de poner etapas;
  el validador avisa si detecta etapas en ramas de servicio.
- Toda etapa del prospecto va **después de detectar interés de venta**. `Awareness` aparece solo cuando se
  identifica que es de ventas; no marques etapas antes de saber que la conversación pertenece al funnel.
- Orden fijo: **Awareness → Lead → MQL → SQL** (siempre las cuatro en el funnel comercial).
- `Opportunity` y `Customer` solo si se piden explícitamente.
- No pongas etapas seguidas sin lógica conversacional o validación entre ellas. Cada etapa debe pertenecer
  a un momento específico del funnel.
- `Conversión API` está **deprecado**: si ya hay etapa, elimínalo (la etapa lo trae).
- Marcar la etapa **después** de que el usuario respondió/avanzó (no antes, para no ensuciar reportes).

## Cierres

- **Flujos nuevos cierran con `Typification`**, no con `Fin de Flujo`. `FlowchartEnd` solo legacy /
  modificación / petición explícita.
- Tipificaciones de fin de flujo: **siempre** presentes.
- Tipificaciones de **seguimiento** (remarketing): solo si el cliente lo necesita — las etapas ya cubren lo
  esencial del filtrado.
- Si una ruta pasa por un `Jump` con fin de flujo desactivado y luego continúa, esa ruta debe terminar
  eventualmente en una tipificación clara. No dejes rutas que "vuelven" o continúan sin cierre de negocio.

## Saltos

> Si solo necesitas VOLVER a un componente anterior, declara el edge lógico normal: el `assembler`
> lo convierte en `Jump` automáticamente cuando la línea sería fea. Guía completa (cuándo crear isla
> vs retorno directo): `rules/saltos-y-subflujos.md`.

- `Jump` puede apuntar a un `JumpStart` o directamente a **Smarton, Mensaje, Experimento, Llamada o
  Agente/Asignación**.
- No apuntes saltos directos a HTTP, Formatter, SaveField, Condicional, Etapa, Tipificación ni Fin de Flujo.
- Si el salto abre una nueva isla del flujo, usa `JumpStart`; no dejes un Smarton/Mensaje/Llamada flotando
  sin algo que lo preceda. El salto directo es para retornar a componentes operativos ya integrados.
- Después de un `JumpStart` solo se conecta: **Smarton, Mensaje, Experimento, Llamada o Agente**.
- Destinos de salto debajo del flujo principal, con separación fija. Se permiten anidados.
- No uses la palabra "Subflujo" en labels visibles. Para explicar qué hace un destino de salto, usa una
  `note` anclada al `jump_start`.
- Si un `Jump` tiene `is_jump_end:false` y/o `jump_repetitions` (por ejemplo `100`), debe tener una salida
  física conectada a una `typification`. Es el cierre cuando se supera el límite de repeticiones del salto.

## Asignaciones

- Flujos **nuevos** → asignaciones **vacías, solo nombradas** (a qué grupo/rol), salvo que den IDs/emails.
- Ajustes de flujo existente → **mantener** las asignaciones seteadas.
- Para dejar una asignación configurada desde el inicio se requiere, como mínimo, el nombre/displayName del
  grupo, `group.id`, `companyId`, `transferGroups`, horario/zona si aplica, y mensaje de transición. Para
  asignación dinámica se requiere además una variable con email de agente y el fallback de grupo.

## Etiquetas

- **No** se recomiendan. Solo si el flujo ya las tiene (se mantienen en updates) o se piden explícitamente.

## HTTP

- **Siempre** salida de error conectada (mensaje empático + tipificación, salto de reintento, o asignar a asesor).
  Excepción: modificación que por defecto no la trae, o petición explícita de no ponerla.
- Claves API / URLs base repetidas → variables `var_` desde el inicio.
- Body como objeto JSON real; auth por header (Bearer), no nativa.
- El mensaje de error no debe decir "Error de API". Debe ser humano y empático: "Estoy teniendo problemas
  para validar esta información. Te conectaré con un asesor" o "No pude confirmar el dato ahora, intentemos
  de nuevo".

## Formatters

- Usar **saltos de línea** y **dar un ejemplo entrada→salida** en el prompt.
- Muy común tras guardar respuestas de HTTP (limpieza de datos). Encadenar para separar múltiples datos.
- Recuerda que el formatter es un LLM: puede redactar mensajes personalizados o transformar datos, pero el
  prompt debe pedir una salida precisa y única.

## Notas

- Único componente sin conexión. Acompañan a un componente para explicar algo importante — típicamente
  HTTPs cuyo nombre no es claro, y **todos los `JumpStart`** (qué hace ese destino de salto).

## Texto

- Formato WhatsApp (`*negrita*`, `_cursiva_`), sin Markdown web. Cuidar **ortografía** y tono.
- **Botones de mensaje: máximo 20 caracteres cada uno** (`message_buttons`). Si se supera, `plan_validator`
  avisa. En carrusel el texto de botón es ≤ 25.
- En revisiones de flujos, revisar también textos de comunicación, ortografía, claridad y tono; no limitar
  la revisión a estructura y conexiones.
