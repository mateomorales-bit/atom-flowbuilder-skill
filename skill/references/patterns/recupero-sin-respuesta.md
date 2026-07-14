# Patrón: Recupero sin respuesta (estándar)

Bloque estándar para reactivar a un prospecto que deja de responder a mitad del flujo inbound. Siempre que
un Smarton/Evaluate/Location salga por `no_answer`, primero evalúa un recupero según el punto del funnel; no
cierres directo salvo abandono final, baja intención o restricción del cliente.

## Estructura

```
[último componente con respuesta del usuario]
        │  (rama no_answer del Evaluate/Smarton)
        ▼
[Espera 10-15 min]                         ← app.Wait
        ▼
[Formatter recupero-1  → var_recupero_1]   ← mensaje contextual, empático
        ▼
[Mensaje recupero-1]  → [Evaluate]
        ├── responde ────────► retomar flujo (Jump al punto correspondiente)
        └── no_answer ──► [Espera 2-6 h] ► [Formatter recupero-2 → var_recupero_2]  (FOMO/incentivo)
                                   ► [Mensaje recupero-2] ► [Evaluate]
                                        ├── responde ──► retomar flujo
                                        └── no_answer ─► [Typification "Sin respuesta"]
```

## Reglas de construcción (importantes)

- El **mensaje de recupero debe llevar botones** (`message_buttons`) para que el `evaluate_buttons` que
  sigue pueda detectar la respuesta. Un `message_text` sin botones no se puede evaluar por botones.
- **Retomar = volver al flujo**, NO a una tipificación: si el usuario responde "Sí", conéctalo con un
  `Jump` de vuelta al punto o destino correspondiente (se está recuperando, no cerrando).
- El texto del mensaje puede venir de un `formatter` (personalizado con lo guardado), y ese texto va en el
  `text` del `message_buttons`.
- El objetivo es **retomar al cliente**. La rama positiva vuelve al punto donde quedó mediante `Jump`; la
  rama negativa o segundo silencio cierra con tipificación.
- En los flujos automotrices enterprise el recupero usa mensajes como "¿Sigues ahí?", mensajes
  personalizados con producto/anuncio, esperas y saltos de regreso al flujo. Ese es el estándar.

## Reglas

- 1er intento: **≥ 10 min** (interés aún caliente). 2º intento: **2–6 h**.
- La suma de esperas **no** debe superar la ventana de publicación del bot (hasta 24 h). Pasada esa
  ventana, el recupero es outbound (remarketing), no este bloque.
- Cada Formatter escribe en **su propia** variable (`var_recupero_1`, `var_recupero_2`) — no reutilizar.
- Destino del Formatter siempre `flow_field` (`var_...`), nunca un campo de info persistente.
- La **etapa** se marca **después** de que el usuario respondió, no antes del recupero (o contactos que no
  respondieron aparecerían como MQL).

## Recupero según funnel

| Punto | Tiempo recomendado | Acción |
|---|---|---|
| Antes de interés comercial | 20-30 min | Mensaje suave para retomar o aclarar; si no responde, cierre de contexto/silencio. |
| Awareness / exploración | 10-20 min | Recupero con beneficio general y botón "Continuar"; si responde, volver al orquestador o destino. |
| Lead / capturando datos | 10-15 min | Recupero contextual: "completa tus datos para..." y volver al Smarton/pregunta pendiente. |
| MQL / calificación | 30-60 min | Recupero con valor concreto, producto o incentivo; si responde, retomar calificación. |
| SQL / asesor o llamada | 1-3 h | Recupero orientado a asesor/reintento de llamada; ofrecer chat o asignación. |
| Segundo silencio | 2-8 h | Cierre amable con tipificación "Sin respuesta" o salto a remarketing si aplica. |

## No usar cuando

- El usuario dijo explícitamente que no le interesa → tipificación de descarte directa.
- Flujo outbound (no hay campos de contexto de conversación).
- El cliente tiene restricciones de frecuencia de marketing.

## Prompt de referencia (Formatter recupero-1)

```
Crea un mensaje de seguimiento breve y empático:
- nombre: {{client.first_name}}
- producto_de_interes: {{flow_field.var_producto_interes}}
- ultimo_punto: {{flow_field.var_ultimo_punto}}
Instrucciones: saluda por su nombre; referencia el tema donde quedó; muestra empatía; UNA sola pregunta
abierta; tono amigable con emojis; máx 3 líneas; formato WhatsApp.
Ejemplo: "Hola, Juan 👋 Vi que consultabas la Maestría en Finanzas. ¿Te ayudo con algo para decidir? 😊"
Devuelve únicamente el mensaje.
```
Segundo intento: agrega promoción/urgencia (FOMO) con ventana de tiempo o cupos limitados.
