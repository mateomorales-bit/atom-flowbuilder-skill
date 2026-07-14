# ANALYSIS — Verdad estructural extraída de los flujos de ejemplo

> Fuente: los 10 `Flujos ejemplos/*.json` (formato JointJS `{"cells":[...]}`).
> **Esta es la fuente de verdad.** Donde `flowbuilder/` discrepe, manda este documento.
> Base cuantitativa: 10 flujos, ~7.400 celdas, ~3.700 links.

---

## 1. Formato del archivo

- Raíz: `{ "cells": [ ... ] }`.
- Dos clases de celda:
  - **Nodos**: `type` = `app.XXXXX`, con `id`, `cellId`, `position{x,y}`, `size{width,height}`,
    `z`, `version`, `ports{items[]}`, `attrs{...}`.
  - **Links**: `type` = `app.Link`, con `source{id,port,magnet}`, `target{id,port,magnet}`,
    `labels[]`, `vertices` (casi siempre ausente/None → conexiones sin vértices).
- El **nombre visible** de un nodo está en `attrs.label.text`. Muchos traen además
  `attrs.alternativeLabel.text` (un alias corto opcional).
- `position` = esquina **superior izquierda** del nodo. `x`→derecha, `y`→abajo.

---

## 2. Tamaños oficiales por tipo  (CORRIGE a flowbuilder/posicionamiento-canvas.md)

| Tipo (`app.`) | width × height | Notas |
|---|---|---|
| Bot, Calls, ClientRecognition, Conditional, Evaluate, Formatter, HttpV2, SaveField, Smarton, Stage, Tag, Typification, Wait, Asignation, Location, HubspotCreateContact, HubspotClientRecognition | **72 × 72** | Íconos. Smarton y Evaluate **NO** son 368×80. |
| JumpStart, FlowchartEnd | **48 × 48** | Terminales/entradas pequeñas. |
| Note | **200 × 160** (raro 380×160) | No afecta ejecución. |
| Message (y MessageTemplate) | **400 × altura variable** | Altura según longitud del texto: 120, 121, 141, 224.99…, 261, 275, … No usar altura fija. |

**Implicación de layout:** casi todos los componentes son íconos 72×72; el único "grande" es Message
(400 de ancho, alto según texto). El `layout.py` actual ya calcula alto de Message por longitud — correcto.

---

## 3. Geometría de puertos (dónde nacen las salidas)  ← clave para conectar bien

Los puertos se definen en `ports.items[]`. Cada uno tiene `group` (`in`/`out`/`default`/`neutral`/`menu`),
opcional `category`, y `args{x,y}` = **offset relativo a la esquina superior-izquierda del nodo**.

Reglas observadas:

- **Entrada (`in`)**: sin `args` (ancla por defecto, arriba-centro). En Message a veces `args{x:200,y:0}`.
- **Salidas de nodos 72×72**: caen **por debajo del nodo, a `y = 180`** (≈108px bajo el borde inferior),
  y se distribuyen horizontalmente en **pasos de 135 px** sobre el eje del nodo:
  `x ∈ {-500, -365, -230, -95, 40, 175, 310, 445, 580, 715, 850}`.
  → Cuantas más salidas, más se abren hacia los lados. El happy-path suele quedar a la izquierda
  (`-95`/`-230`) y las excepciones (`Otro`, `Sin respuesta`) a la derecha.
- **Salida de Message**: única, `group:out`, `args{x:190, y:height}` = **borde inferior centrado**
  (190 ≈ 400/2). Los botones del mensaje generan puertos `neutral`/`menu` adicionales (no son la salida
  de flujo; la evaluación de botones la hace un `Evaluate` posterior).
- **Salida de Formatter**: única, `group:out category:formatter`.
- **Salida de SaveField**: única, `group:default category:other` (etiqueta "Otro").
- **Salida de Stage / Tag / JumpStart / HubspotCreateContact**: única `out`.
- **JumpStart / FlowchartEnd**: 48×48; JumpStart solo tiene `out`, FlowchartEnd solo `in`.

### Salidas por componente ramificado (categoría → etiqueta real)

| Componente | Salidas (category → label real) |
|---|---|
| **HttpV2** | `success` → "Éxito"  ·  `failure` → "Error" |
| **ClientRecognition / HubspotClientRecognition** | `success` → "Sí"  ·  `failure` → "No" |
| **Calls** | `success` → "Atendida"  ·  `failure` → "Fallida"  ·  `other`/`no_answer` → "Perdida" |
| **Location** | `success` → "Recibida"  ·  `failure` → "No recibida"  ·  `no_answer` → "Sin respuesta 15 minutos" |
| **Evaluate** | `button`/`message_body`/`multimedia` (una por opción, "es igual que X") · `other` → "Otro" · `no_answer` → "Sin respuesta 30 minutos / 1 horas / 2 horas" |
| **Conditional** | `out` (una por rama, "es igual que X" / "está vacío o no se ha establecido X") · `other` → "Otro" |
| **Smarton** | `message_body` (una por intención, "Intención: X") · `other` → "Error de contexto" · `no_answer` → "Sin Respuesta X" · (modo saveFields) `success` → "Guardado exitoso", `failure` |

> Los tiempos de espera (`no_answer`) tienen texto configurable: "30 minutos", "1 horas", "2 horas",
> "15 minutos", "20 minutos" — el `period` va en `attrs`/`data` del puerto.

---

## 4. Patrones de conexión dominantes (qué se conecta con qué)

Top de aristas reales (srcType [group/cat] → targetType):

```
Message [out]        → Evaluate      263   (mensaje con botones → evaluar respuesta)
Evaluate [other]     → Jump          177   (ramas cierran vía salto a destino)
JumpStart [out]      → Message       169   (los destinos de salto empiezan con Mensaje)
Message [out]        → Message       159   (mensajes encadenados)
Evaluate [button]    → Jump          146
SaveField [other]    → Jump          111
Evaluate [no_answer] → Jump           97   (recupero por salto)
Jump → SaveField / FlowchartEnd / Typification (destinos de salto)
Formatter [out]      → Formatter       54   (formatters encadenados: limpieza en pasos)
Conditional [out]    → Message / Jump
```

**Lecturas de negocio:**
- Los flujos son **muy modulares por saltos**: las ramas terminan en `Jump` hacia un `JumpStart`
  (destino temático), en vez de estirar líneas por todo el canvas. `Jump`+`JumpStart` son los tipos
  más numerosos (856 + 185).
- El bloque de recupero (`no_answer → Jump`) es estándar y repetido.
- Los `Formatter` se encadenan (limpieza de datos en varios pasos), típicamente tras guardar respuestas
  de HTTP.

---

## 5. Variables y campos dinámicos (mecanismo real)  ← énfasis del usuario

Tres espacios de nombres en las plantillas `{{...}}`:

| Sintaxis | Qué es | Ejemplos reales |
|---|---|---|
| `{{client.KEYWORD}}` | **Campo de información del contacto** (perfil). Los personalizados son `custom_*`. | `client.first_name`, `client.custom_id_contacto`, `client.custom_bearer_token`, `client.identificacion` |
| `{{flow_field.KEYWORD}}` | **Variable de flujo** (vive durante la ejecución del flujo). | `flow_field.api_key`, `flow_field.username_finandina`, `flow_field.ra_id`, `flow_field.programa_seleccionado` |
| `{{env.*}}` / otros | menos comunes | — |

**Importante — en los flujos reales NO se usa el prefijo `var_`.** Las variables de flujo tienen keyword
plano (`api_key`, `ra_id`). El prefijo `var_` es una **convención de la skill** (a petición del usuario)
para distinguir visualmente variables de flujo de campos de información; se referencian igual:
`{{flow_field.var_x}}`.

### El array `values[]`  (lo que las hace "realmente dinámicas")

No basta con poner `{{flow_field.x}}` en el texto. El componente **también** declara los keywords usados
en un array paralelo. Sin esto, la plataforma no resuelve la variable:

- **Message**: `attrs.description.values = [ ...keywords... ]` (y `attrs.description.text` = texto crudo,
  `replacedText` = texto con valores resueltos en preview).
- **Formatter**: `attrs.data.prompt.values = [ ...keywords... ]`.
  Ej.: prompt `"listado: {{flow_field.listado_programas_json}}"` → `values: ["listado_programas_json"]`.
- **HttpV2**: `attrs.http.optionalFields.url.values` / `.body.values` (con `content`/`replaced`).

> Los keywords en `values[]` van **sin** el prefijo `flow_field.`/`client.` (solo el keyword).

### De dónde nacen las variables de flujo

`originComponent` en el `dynamicField`/`fieldOption` indica el origen:

- **SaveField** — `attrs.data.currentVariableName` (setea/crea la variable; puede traer `value` fijo).
- **Formatter** — `attrs.data.fieldOption` (variable destino del texto formateado).
- **HttpV2** — `attrs.http.fieldsToSave[].dynamicField` (guarda una parte de la respuesta).
- **Evaluate** — guarda la respuesta del usuario en una variable (modo "guardar respuesta").
- **Location** — expone `var_latitud`, `var_longitud`, `var_sede_cercana` (convención skill).

Una vez creada **una sola vez**, se reutiliza en todo el flujo (otras HTTP, mensajes, condicionales).
Ej. Finandina: `flow_field.api_key` se referencia 87 veces; `username_finandina`/`password` 40 c/u.

---

## 6. HTTP a fondo (app.HttpV2)  ← énfasis del usuario

Estructura de `attrs`:

```
attrs.config         = { body: bool, headers: bool, handleSave: bool }   // habilita secciones
attrs.label.text     = nombre visible ("Petición HTTP #69")
attrs.alternativeLabel.text = alias corto ("Negocio existente? (1)")
attrs.http.authConfig       = { type: "NONE", enabled: false }           // SIEMPRE NONE en los ejemplos
attrs.http.optionalFields    = { url:{replaced,content,values}, body:{replaced,content,values} }
attrs.http.data      = { method, url, body(OBJETO JSON, no string), headers[] }
attrs.http.fieldsToSave[]    = [ { responseKey, dynamicField, optionalField, fieldType } ]
```

Hechos clave (evidencia AREANDINA 64 HTTP, Finandina 65 HTTP):

- **Auth por header, no nativa.** `authConfig.type` = `"NONE"` en el 100% de los casos. La autorización
  se envía en `headers[]`: `Authorization: Bearer {{flow_field.api_key}}` o `Bearer {{client.custom_bearer_token}}`.
  Header sensible → `isSensitive: true`.
- **Estandarización de claves API desde el inicio.** Las credenciales (base URL, api_key, usuario, pass,
  bearer) se crean como `flow_field` al comienzo del flujo y se reutilizan en todas las peticiones. Esto
  permite cambiar de ambiente (pruebas→producción) tocando una sola variable.
- **Body como objeto JSON real** (no string escapado) cuando `config.body:true`. Puede incluir arrays y
  objetos anidados, con `{{...}}` embebidos (ej. `"value": "{{client.custom_id_contacto}}"`).
- **`fieldsToSave[]` guarda respuestas en variables:** cada entrada mapea un `responseKey`
  (path tipo `results.0.id`, `results.0.properties.statecode`, `total`) a un `dynamicField`
  (`category: flow_field`, `originComponent: "http"`, `keyword`). Esa variable se reutiliza luego.
- **Salida de error obligatoria** (`failure` → "Error"): conecta a mensaje de error + tipificación, o a
  un salto de reintento, o a asignación a asesor.

Content-Type típico: `application/json` (header no sensible).

---

## 7. Notas / gaps detectados para el código

- Ya existen factories para `Asignation` y `Wait`.
- El assembler emite `values[]` en Message/Formatter/HTTP y `fieldsToSave[].dynamicField` en HTTP.
- Tamaños de Smarton/Evaluate son 72×72 por clonado de plantillas reales.
- Pendientes principales: componente A/B nativo (`app.Experiment`), HubSpot deal/lifecycle más completo,
  condiciones avanzadas en `Conditional`, validación física post-compilación y chequeo de links largos.
