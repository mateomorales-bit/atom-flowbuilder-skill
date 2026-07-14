# Reglas De Negocio Aplicadas En Skill v3

## Nombres

- Labels de componentes máximo 30 caracteres.
- No repetir nombres; si se duplica una tipificación terminal, agregar sufijo numérico.
- No usar labels visibles con la palabra "Subflujo".
- Nombres claros y dicientes.

## Layout

- Flujo principalmente vertical.
- Componentes debajo de la salida que los conecta siempre que sea posible.
- Sin superposición.
- Separación mínima de bordes: 40 px.
- Evitar que líneas pasen detrás de componentes.
- Si una tipificación/fin se reutiliza desde ramas lejanas, duplicarla para reducir líneas cruzadas.
- No conectar componentes que quedan a más de ~350 px horizontales del puerto origen; duplicarlos o
  acercarlos a la rama padre.

## Lógica base

- Después del bloque inicial de variables/contexto, si hay varias rutas conversacionales, llegar a un
  Smarton orquestador.
- Las ramas principales del orquestador normalmente van a `Jump`; si abren una isla nueva usan `JumpStart`,
  si retornan a una ruta existente pueden apuntar directo a componente permitido.
- El flujo principal se mantiene corto; la complejidad vive en destinos de salto.
- Para guiar al usuario con información de productos, servicios o FAQs, usar `smarton_generic`; si son
  preguntas consecutivas de captura, usar `smarton_save_fields`.

## Conexiones

- Todos los componentes conectados excepto `Note`.
- Todas las salidas conectadas.
- `plan_validator.py` debe fallar si un nodo no-Bot/no-JumpStart no tiene conexión entrante.
- `plan_validator.py` debe fallar si un componente funcional no terminal no tiene conexión saliente.
- No dejar caminos abiertos.
- Rutas de error y timeout deben cerrar o recuperar.

## Saltos

- `Jump` puede apuntar a `JumpStart` o directamente a Message, Smarton, Calls, Agent/Asignación o
  Experimento.
- No apuntar `Jump` directo a HTTP, Formatter, SaveField, Conditional, Stage, Typification o FlowchartEnd.
- No conectar físicamente `Jump` hacia `JumpStart`; la relación va por configuración.
- Después de `JumpStart`, usar preferiblemente Message, Smarton, Calls, Agent o Experimento.
- Los destinos de salto se organizan debajo del flujo principal.
- Varios destinos de salto se separan con distancia fija estándar debajo del flujo principal. La separación
  de ramas del flujo principal no se usa para calcular distancia entre destinos.
- Si `Jump` tiene `is_jump_end:false` o `jump_repetitions`, su salida física debe ir a una tipificación.

## Llamadas

- Antes de `Calls`, usar `call_permission`.
- El `call_permission` debe incluir las salidas físicas `Otro`, `Tiene permiso`, `No tiene permiso` y
  `Límite excedido`.
- `Tiene permiso` conecta a `Calls`.
- `No tiene permiso` conecta a solicitud de permiso o alternativa por chat.
- `Límite excedido` y `Otro` conectan a cierre claro o fallback.

## Tipificaciones

- Flujos nuevos cierran con `Typification`.
- `FlowchartEnd` sólo legacy o si se pide explícitamente.
- Duplicar tipificaciones terminales reutilizadas si la conexión queda muy larga o cruza componentes.
- El assembler duplica automáticamente `Typification`/`FlowchartEnd` compartidos por varias ramas para
  evitar terminales volando y líneas cruzadas.
- Tipificaciones de seguimiento solo si el cliente las necesita para remarketing; las etapas ya cubren
  muchos filtros.

## Etapas y etiquetas

- En flujos comerciales usar Awareness → Lead → MQL → SQL en orden lógico, después de detectar interés.
- No poner etapas seguidas sin conversación, validación o dato que justifique el avance.
- `Opportunity` y `Customer` solo si se piden explícitamente.
- No usar `Tag` salvo que el flujo ya la tenga o el usuario la pida.

## HTTP

- Siempre salida `failure` conectada.
- Si hay body, `config.body:true` y body como objeto/array JSON real.
- URLs base y claves repetidas deben venir de variables `var_` cuando aplique.
- La rama de error primero da un mensaje empático y luego reintenta por salto, cierra con tipificación o
  asigna a asesor.

## Variables

- `flow_field` con prefijo `var_`.
- Crear una sola vez y reutilizar.
- Pueden originarse en SaveField, Formatter, HTTP, Evaluate o Location.
