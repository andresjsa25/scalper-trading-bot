# Estado: backtests sin datos del futuro

Fase actual: revisión
Estado: en-revision
Rama: backtests-sin-futuro (corrección y remedición); diario-y-comparacion (exports, diario y comparación)
Retomar: revisión y merge de los dos PR (primero backtests-sin-futuro).
Aprobada: 2026-12-24

## Decisiones de Andrés

- "Construí todo según la spec, sin modo sombra": la sección F no se construye.
- Las otras tres decisiones quedan con lo recomendado: EMA10 en la última vela cerrada antes del llenado, medir todas las estrategias, y las operaciones anteriores al log con las manuales, marcadas "dudoso".

## Registro

- 2026-12-24 · sesión principal (Claude) · Spec escrita a pedido de Andrés, con mediciones previas en scripts descartables. Sin la cadena de la fábrica: este repo no la tiene instalada (`/fabrica-init` pendiente).
- 2026-12-24 · sesión principal (Claude) · Aprobada. Construcción en un worktree aparte; la carpeta del bot no cambió de rama ni de código.
- 2026-12-24 · sesión principal (Claude) · Se quitaron de la spec los montos de la cuenta, porque el repo es público.
- 2026-12-24 · sesión principal (Claude) · Remedición terminada: ninguna estrategia corregida tiene evidencia de ventaja. La candidata V1 con stop de 0,7 % o más tampoco.
- 2026-12-24 · sesión principal (Claude) · El export unido da 784 órdenes. Al armar el diario apareció un error en `diario_trades.py`: por restos de 1e-8 dejaba operaciones abiertas y les sumaba las siguientes. Corregido, V1 tiene 165 operaciones reales cerradas y no 147, y no quedan incompletas. Las cifras reales de la spec son anteriores a esta corrección.
