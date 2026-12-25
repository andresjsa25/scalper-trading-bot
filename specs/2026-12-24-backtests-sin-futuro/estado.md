# Estado: backtests sin datos del futuro

Fase actual: construcción
Estado: en-construccion
Rama: backtests-sin-futuro (corrección y remedición); diario-y-comparacion (exports, diario y comparación)
Retomar: terminar la remedición, los documentos y los dos PR.
Aprobada: 2026-12-24

## Decisiones de Andrés

- "Construí todo según la spec, sin modo sombra": la sección F no se construye.
- Las otras tres decisiones quedan con lo recomendado: EMA10 en la última vela cerrada antes del llenado, medir todas las estrategias, y las operaciones anteriores al log con las manuales, marcadas "dudoso".

## Registro

- 2026-12-24 · sesión principal (Claude) · Spec escrita a pedido de Andrés, con mediciones previas en scripts descartables. Sin la cadena de la fábrica: este repo no la tiene instalada (`/fabrica-init` pendiente).
- 2026-12-24 · sesión principal (Claude) · Aprobada. Construcción en un worktree aparte; la carpeta del bot no cambió de rama ni de código.
- 2026-12-24 · sesión principal (Claude) · Se quitaron de la spec los montos de la cuenta, porque el repo es público.
