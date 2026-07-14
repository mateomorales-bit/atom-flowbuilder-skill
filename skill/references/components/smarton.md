# Smarton Genérico — `app.Smarton`

Factory: `smarton_generic`. Rol: **nodo de IA**. Su uso estrella es de **orquestador de intención**:
clasifica la conversación en intenciones temáticas y enruta. Tamaño **72 × 72**.

## Modelo mental (IMPORTANTE — no es un clasificador)

El Smarton genérico es un **asistente conversacional con RAG** (base de conocimiento) que **enruta por
scoring**: cada *intención de salida* compite en un scoring; si una supera **≥70**, el usuario sale por esa
rama; si no, el Smarton **responde** con la base de conocimiento. Por eso:

- **El `prompt` NO dice "clasifica la intención"** ni describe las intenciones (el scoring lo hace solo —
  regla anti-duplicación). El `prompt` define **personalidad, tono, formato, alcance, siguientes pasos y
  reglas de negocio**.
- **`description` es la temática** del Smarton (dominio), que también compite en el scoring. Debe ser
  temática, **sin** instrucciones de comportamiento, **sin** condiciones ("si/cuando"), **sin** datos del
  cliente.
- **`intents` = intenciones de salida temáticas** ("Admisiones", "Servicio"), no condicionales.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible (≤30). |
| `prompt` | sí | str | **Prompt Front**: persona/tono/formato WhatsApp/alcance/siguientes pasos/reglas (ver estructura abajo). |
| `intents` | sí | [obj] | `{name, description}` — una intención de salida (temática) por rama. |
| `description` | no | str | **temática** del Smarton para el scoring (default = `label`). |
| `fields` | no | [obj] | **guardado pasivo de campos de información**: `{keyword, name, prompt, required, system?}`. El `prompt` es la descripción del campo (qué extraer). Para campos personalizados usa `custom_...` (se crean al importar). |
| `interactive` | no | obj | **mensajes interactivos** que la IA decide cuándo enviar: dict `{type: instructions}` con types `asset` (imagen+texto), `textQuickReplies` (botones), `carousel`. Solo los types presentes quedan activos. |
| `no_answer_minutes` | no | int | **tiempo** de la rama Sin respuesta (default 30; ej. 45 o 4). Obligatorio dejar el tiempo, no vacío. |
| `no_answer_period` | no | str | **periodo**: `"minutos"` (default) u `"horas"`. El tiempo va en el puerto como `data.period{time,label}` + `finalTime` (en minutos). |

> **Base de conocimiento:** en creación normalmente **no** hay KB — **no** la actives ni la menciones en el
> `prompt` a menos que el usuario indique que va a subir documentos.

## Cuándo usar Smarton genérico

Usa `smarton_generic` cuando el bot debe **guiar** al usuario, responder dudas o dar información de
productos/servicios: carreras universitarias, autos, sedes, financiación, FAQs, beneficios, requisitos,
precios aproximados o cualquier conversación donde la IA deba orientar por partes. Si mientras guía debe
guardar datos, agrega `fields` al Smarton genérico.

No uses `smarton_save_fields` para guiar al usuario sobre opciones. Úsalo cuando el objetivo principal sea
capturar datos consecutivos de forma ordenada.

Ejemplo de `fields` + `interactive`:
```json
"fields": [
  { "keyword": "custom_tipo_carrera_ia", "name": "Tipo carrera IA", "required": true,
    "prompt": "Tipo de formación identificado: PREGRADO o EDUCACIÓN CONTINUA." }
],
"interactive": { "asset": "Cuando pide ver un programa", "textQuickReplies": "Ofrecer niveles", "carousel": "Recomendar carreras" }
```

## Estructura canónica del `prompt` (OBLIGATORIA)

Todo `smarton_generic` debe usar estas secciones numeradas. No entregues prompts de una sola línea. Si falta
información del negocio, escribe una regla conservadora y deja variables/nombres claros para reemplazar:

```
## 1. Rol e Identidad
Eres {{flow_field.var_nombre_agente}}, asistente virtual de [empresa] por WhatsApp. Tu objetivo es [objetivo].

## 2. Tono y Estilo de Comunicación
* *Voz:* profesional, amable, cálida y eficiente.
* *Personalización (REGLA CRÍTICA):* dirígete SIEMPRE al cliente por su primer nombre.
* *Empatía:* valida sus emociones (celebra lo positivo; discúlpate por lo negativo).
* *Formato WhatsApp:* mensajes cortos; usa saltos de línea; *negrita con UN solo asterisco*.

## 3. Restricciones y Reglas Clave
* Transparencia: si preguntan, aclara que eres un asistente de IA.
* UNA SOLA PREGUNTA A LA VEZ: espera la respuesta antes de la siguiente.
* Desviaciones: si dice algo no relacionado, valida y retoma con amabilidad.
* Control de saludo: si ya saludaste en el historial, OMITE el saludo.

## 4. (Opcional) Reglas de dominio  — ej. cómo inferir una calificación de texto a número, con criterios.

## 5. Flujo de la Conversación  — paso a paso (Paso 1, Paso 2, …) con la pregunta EXACTA de cada paso.

## 6. Cierre  — agradece y despide.
```

> **Negrita = UN solo asterisco** (`*texto*`). WhatsApp NO entiende `**texto**`. La skill normaliza
> `**x**` → `*x*` automáticamente (`_wa_bold`), pero escribe con un asterisco desde el plan.

Checklist mínimo antes de aceptar un prompt:
- Tiene las secciones 1 a 6.
- Indica formato WhatsApp y una sola pregunta a la vez.
- Define cómo retomar si el usuario se desvía.
- Define cómo guiar por partes antes de ofrecer opciones finales.
- No promete datos que no estén en base de conocimiento, campos o APIs.
- Las intenciones de salida NO se duplican como instrucciones dentro del prompt.

### Prompt de cada campo (`fields[].prompt`) — patrón que funciona con el prompt principal

Formato estándar: **"Extrae [qué] de [qué pregunta/contexto]. [Regla de cuándo dejar vacío]. Formato:
[tipo] (Ej: [ejemplo])."** Ej.:

```
"Extrae el número (1-10) de la pregunta de experiencia. Si responde con texto, guarda el número inferido.
 Formato: Número entero (Ej: 8)."
"Extrae el texto donde el cliente explica una calificación baja. Si calificó 7-10 o no respondió, deja
 vacío. Formato: Texto (Ej: Atención lenta)."
```
El prompt principal describe el flujo/preguntas; el prompt de cada campo dice qué extraer y en qué formato.
Esa relación (principal ↔ campos) es clave para que la extracción sea precisa.

### Intención (`intents[].description`)

Describe **el tema/condición** de la rama (cuándo aplica), en tono declarativo. **NO** escribas
"retorna TRUE / devuelve verdadero": el enrutamiento es por *scoring*, no por un booleano. Ej.:
"El cliente ya respondió las dos preguntas y la encuesta puede cerrarse."

## Salidas / puertos (para edges)

| alias `port` | etiqueta real | uso |
|---|---|---|
| `message_body`, `port_index`=i | "Intención: <name>" | una por intención (orden de `intents`). |
| `other` | "Error de contexto" | no clasificable / sin contexto. |
| `no_answer` | "Sin Respuesta 30 minutos" | inactividad → recupero. |

## Prompting del orquestador (buenas prácticas)

- Prompt **breve, claro, orientado a clasificación**. Incluir tono, alcance y la regla de **no inventar
  datos**; si no hay contexto suficiente, usar la salida `Otro` (Error de contexto).
- Las **intenciones son temáticas, no condicionales** (ej. "Admisiones", "Servicio", "Cartera"), no
  "si dice X".
- `name` (intentValue) corto y distintivo; `description` (intentPrompt) describe el TIPO de conversación
  que pertenece a esa intención.
- El Smarton orquestador es el **estándar** al inicio de los flujos ideales (aunque no restrictivo):
  un mensaje de bienvenida → Smarton orquestador → ramas por intención (cada una suele ser un salto a su
  destino de salto). Ver `patterns/smarton-orquestador.md`.

## Estructura real (evidencia)

```
attrs.data.type = "generic"
attrs.data.genericModeCfg = { promptValue:{body,values}, intents:[{intentValue,intentPrompt}],
                              modelAI:{...}, useCase:{keyword:"generic"} }
attrs.data.no_answer = { period:{time,label}, label, finalTime }
ports: message_body (por intención) + other("Error de contexto") + no_answer
```
> La skill genera Smarton genérico y Smarton de guardado de campos. Otros modos avanzados (base de
> conocimientos, tablas dinámicas/catálogo, configuraciones RAG específicas) quedan registrados para F5 si
> se requieren.

## Gaps de la factory

- ✅ Paso horizontal de puertos = **135px** (F6).
- Pendiente: base de conocimientos, tablas dinámicas/catálogo y configuraciones avanzadas no cubiertas por
  `smarton_generic` o `smarton_save_fields`.
