# Saltos y subflujos — cuándo usar qué (guía de decisión)

La IA **solo declara la lógica** (edges). Python decide la geometría: cualquier edge que dibujaría una
línea fea (hacia atrás, hacia arriba, entre islas, o una fusión muy lejana) el `assembler` lo **convierte
automáticamente en un `Jump`** si el destino lo permite. No hay que pensar en posiciones.

## Decisión 1 — ¿Esta parte del flujo merece ser un subflujo (isla con `JumpStart`)?

Crea un `jump_start` + rama propia cuando se cumpla al menos una:

1. **Se invoca desde 2+ lugares distintos** (bloque reutilizable: "agendar cita", "hablar con asesor",
   "pedir datos de contacto").
2. **Es un capítulo temático** con 4+ componentes propios (cada opción del menú/orquestador:
   "Catálogo", "Soporte", "Facturación"). Regla práctica: cada intención del Smarton orquestador → un
   `jump` → un `jump_start`.
3. **Es un proceso con reingreso** (recupero, reintento de pago, re-captura de un dato) al que se vuelve
   por salto desde varias ramas.

NO crees isla cuando: es una secuencia lineal corta (1–3 componentes) usada una sola vez → déjala inline
en la rama que la usa.

## Decisión 2 — ¿Retorno a algo que ya existe? Solo declara el edge (o un Jump explícito)

Para volver a un componente anterior (reintentar menú, volver al orquestador, relanzar la llamada):

- **Basta declarar el edge normal** hacia ese componente; el assembler lo convierte en `Jump` si hace falta.
- O declara el `jump` explícito con `target` = label del destino, que da control del nombre del salto y
  del tipo (simple vs avanzado con límite — ver Decisión 3).
- Destinos directos permitidos de un `Jump`: **JumpStart, Smarton, Mensaje (todas las variantes),
  Llamada, Experimento, Agente/Asignación**. Esto permite "comunicar" con un componente anterior
  **sin dibujar una línea** por el canvas.
- NO permitidos como destino: HTTP, Formatter, SaveField, Condicional, Etapa, Evaluar, Tipificación,
  Fin de Flujo. Si el retorno lógico caería en uno de esos (típico: un Evaluar respuesta), **salta al
  Mensaje/Smarton inmediatamente anterior** — así el cliente vuelve a ver la pregunta. El auto-jump hace
  este reenvío solo.

## Decisión 3 — ¿Salto simple o avanzado (límite de repeticiones)?

- **Simple** (`{"target": "X"}`): sin salida física, nada se conecta después. Para derivaciones normales.
- **Avanzado** (`is_jump_end:false`, `jump_repetitions:100`): para BUCLES que podrían repetirse sin fin
  (recuperos que vuelven al orquestador, reintentos). Al superar el límite el flujo **continúa** por su
  salida física, que es OBLIGATORIA: conéctala a una tipificación de cierre (lo común) o al componente
  con el que continúa.
- El auto-jump siempre crea saltos simples; si un retorno necesita límite, declara tú el jump avanzado
  con su continuación.

## Qué hace el auto-jump del assembler (informativo)

Al compilar, un edge NO-árbol se convierte en `Jump 'Ir a <destino>'` si:

- **vuelve atrás** (el destino es un ancestro o está ≥2 niveles más arriba), o
- **cruza islas** (origen y destino cuelgan de raíces/JumpStarts distintos), o
- **fusión lejana** (las ramas divergieron hace ≥6 niveles).

Excepciones y refinamientos:

- Edges a `typification`/`assignation`/`flowchart_end` nunca se convierten (las terminales se **duplican**
  por rama, no cruzan líneas), ni el primer edge de un `jump_start`.
- Si el destino no admite salto (ej. un Evaluar), el salto se **reenvía al ancestro saltable más cercano**
  (el Mensaje/Smarton anterior, hasta 3 niveles arriba); si no lo hay, se deja la línea y se avisa.
- Varias ramas de la misma isla hacia el mismo destino comparten **UN solo** salto, y el layout lo baja
  debajo del padre más bajo (ej: Éxito del HTTP + el mensaje de su rama Error → un salto debajo del
  mensaje, con ambas líneas entrando hacia abajo).
- Las fusiones cercanas (dos ramas hermanas → mismo mensaje) se quedan como líneas normales: se ven bien.
- Tras el layout, cualquier línea que aún apunte HACIA ARRIBA (destino no saltable, fusión cercana) se
  resuelve BAJANDO el subárbol destino; y un pase final elimina solapamientos entre componentes. Si
  empujar crearía un ciclo, la línea se mantiene (regla: si no se puede saltar y afecta la lógica, se
  deja la línea).

## Reglas duras (validador)

- `jump.target` = **label exacto** del destino (no el id).
- Tras `jump_start` solo conectar: Smarton, Mensaje, Llamada, Experimento o Agente/Asignación.
- Jump avanzado (`is_jump_end:false` o `jump_repetitions`) → su salida física va a una `typification`
  con nombre y descripción propios del cierre.
- Cada `jump_start` con su **Nota** anclada explicando qué hace el destino.
- Nunca la palabra "Subflujo" en labels visibles.
