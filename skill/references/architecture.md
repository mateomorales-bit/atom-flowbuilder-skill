# Arquitectura Skill v3

## Capas

1. `flow_plan.json`: contrato lógico producido por la IA.
2. `plan_validator.py`: valida ids, edges, puertos y variables declaradas/usadas.
3. `components.py`: factories por componente. Cada factory clona una plantilla real y llena parámetros seguros.
4. `layout.py`: posiciona componentes bajo el puerto de salida y mueve subárboles para evitar solapamientos.
5. `links.py`: genera `app.Link` sin `vertices` por defecto.
6. `assembler.py`: coordina factories, layout y links para producir `{cells:[...]}`.
7. Validador físico v1: valida el `real.json` final.

## Cómo Agregar Un Componente

1. Probar primero el componente en `atom-flowbuilder-skill/examples` con un builder manual.
2. Confirmar que importa/renderiza en FlowBuilder.
3. Crear una factory en `builders/components.py`.
4. Agregar el tipo lógico al `FACTORIES` de `builders/assembler.py`.
5. Agregar el tipo al enum de `schemas/flow_plan.schema.json`.
6. Crear ejemplo mínimo en `examples/`.
7. Ejecutar:
   `python3 builders/plan_validator.py examples/<x>.flow_plan.json`
   `python3 builders/assembler.py examples/<x>.flow_plan.json examples/<x>.real.json`
   `python3 ../atom-flowbuilder-skill/scripts/validator.py examples/<x>.real.json`

## Validación Del Plan

- `plan_validator.py` rechaza labels duplicados.
- Rechaza nodos no conectados.
- Rechaza edges hacia nodos inexistentes.
- Avisa si una variable `flow_field` se usa sin registrarse.

## Reglas De Layout

- Posicionar desde el puerto de salida: no desde el centro del componente.
- No usar `vertices` salvo ajuste manual confirmado.
- Si hay colisión, mover subárbol completo, no nodo suelto.
- Mantener `BORDER_GAP` entre bounding boxes.
- Para FlowBuilder real, si visualmente se ve cerca aunque no haya overlap técnico, ampliar offsets de puertos o gaps.
- Para ramas con muchos hijos, preferir offsets de 300-320 px entre puertos. Si visualmente queda
  demasiado abierto, reducir offsets antes de usar `vertices`.
- Los `JumpStart` se tratan como inicios de destinos de salto: no reciben link físico desde Jump, se
  referencian por config del Jump y se colocan debajo del flujo principal.
- Si hay varios `JumpStart`, se organizan como meta-árbol de cajas con separación fija estándar
  (`META_HGAP`, `META_VGAP`). No usar el ancho de las ramas del flujo principal para separar destinos.
- La resolución de Jump por label prefiere nodos `jump_start`; si no existe, permite retorno directo solo a
  Smarton, Message, Calls, Experimento o Asignación con ese label.
- Después de resolver colisiones, las hojas/terminales se compactan horizontalmente hacia el puerto
  que las conecta si el movimiento no crea solapes. Esto acerca tipificaciones de error/timeout sin
  romper la separación principal de ramas.
- Si una hoja terminal queda a más de 350 px horizontales de su puerto origen, se fuerza cerca del
  padre y, si hace falta, se baja verticalmente para evitar overlap. Terminales compartidas se duplican
  antes del layout para que cada rama tenga su propio cierre cercano.

## Message Height

- `message_text` ajusta `size.height` según longitud del texto.
- Textos cortos usan ~120.5 px.
- Textos largos suben gradualmente hasta un máximo seguro (~265.5 px).
- El puerto `out.args.y` se actualiza con la altura calculada.

## Regla Crítica De Puertos

- No normalizar puertos físicos de plantillas reales salvo que el componente haya sido probado así.
- `SaveField` puede salir por `default/other`; `Formatter` puede salir por `out` con
  `category:"formatter"`; ambos deben conservarse.
- En `flow_plan.json`, `port:"out"` significa "primera salida real disponible", no necesariamente
  un puerto físico con `group:"out"`.
- Esta regla existe porque FlowBuilder puede dejar de renderizar aunque el JSON pase validación
  estructural si se reemplazan puertos físicos sensibles.

## HTTP Body

- Si `http.data.body` existe y no está vacío, `attrs.config.body` debe ser `true`.
- Para JSON, `http.data.body` debe ser objeto/array real, no string con comillas escapadas.
- El plan puede enviar `params.body` como objeto; la factory lo conserva.
