# ATOM FlowBuilder Skill v4

Arquitectura de generación de flujos:

- La IA produce `flow_plan.json`.
- Python valida el plan lógico.
- Python compila a `real.json` usando plantillas reales.
- Python posiciona componentes, destinos de salto y links, y convierte en `Jump` los edges que cruzarían el canvas (auto-jump).
- Python también puede invertir un `real.json` a plan compacto + snapshot para analizar, editar o reorganizar.

Prueba rápida:

```bash
python3 builders/plan_validator.py examples/commercial_orchestrator.flow_plan.json
python3 builders/assembler.py examples/commercial_orchestrator.flow_plan.json examples/commercial_orchestrator.real.json
python3 builders/real_validator.py examples/commercial_orchestrator.real.json
```

La salida esperada: `plan_validator` `0 errores, 0 warns`; `real_validator` `0 errores` (sus warns de
"cierre directo tras recupero" son informativos y aceptables cuando el cierre es justificado).

Análisis de flujo existente:

```bash
python3 builders/reverse_builder.py flujo_flow_metadata.json flujo.plan.json --snapshot flujo.snapshot.json --outline flujo.outline.md
python3 builders/edit_assembler.py flujo.analysis.flow_plan.json flujo.snapshot.json flujo.editado.real.json
python3 builders/edit_assembler.py flujo.analysis.flow_plan.json flujo.snapshot.json flujo.reorganizado.real.json --reorganize
```

Migración de configuración (pruebas ↔ producción) sin tocar estructura:

```bash
python3 builders/patch.py real.json real.prod.json --bearer-header Authorization=@var_token \
  --map-object VIEJO=NUEVO --map-assoc VIEJO=NUEVO --replace-url qa.host.com=prod.host.com
```

En planes nuevos usa el bloque `env` (`references/rules/entornos-y-migracion.md`).
