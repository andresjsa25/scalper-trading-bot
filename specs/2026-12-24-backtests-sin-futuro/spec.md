# Spec: backtests sin datos del futuro

Fecha: 2026-12-24. Riesgo: alto (decide qué estrategias siguen vivas). Estado: aprobada el 2026-12-24, sin modo sombra (sección F fuera).

## Resumen para Andrés

- El error es real y, por lectura del código, afecta a V1, V10 y a todas las demás estrategias de `src/`. El 100 % de los setups de V1 se llenaba en la misma vela que define el precio.
- V1 en ventana: el 2,08 sale exacto. Corregido **no da 0,95: da 0,74**, porque hay tres fugas más que la que encontraste.
- V10: 1,17 → 0,88 en todas las ventanas y 1,29 → 0,82 en Londres. Misma conclusión que tu 1,15 → 0,86, no el mismo número.
- **La candidata (V1, stop >= 0,7 %) tampoco tiene ventaja:** PF 0,99 hasta el 2-oct y **0,51 en oct-dic**, datos posteriores a los que se usaron para elegirla.
- 18 a 21: el backtest viejo estaba inflado. Además, con muy poco saldo libre el bot solo puede abrir stops angostos. Son 12 operaciones: no alcanzan para concluir nada de esa franja.
- Exports: 678 + 132 − 26 repetidas = **784 órdenes**.
- Hay 4 decisiones al final. La primera es si vale la pena el modo sombra.

## Límites

- No se modifican `run_live_trading.py`, `src/live_trading.py`, `src/live_data.py`, `config.py`, el archivo de claves ni el `.bat`. No se envían órdenes ni se usan claves, y el archivo de claves no se lee.
- **El bot importa `strategy_v1_sniper.py`, `strategy_v5_fib_pullback.py`, `strategy_v10_bb_rsi_refined.py` y `entry_filters.py`, y corre desde esta misma carpeta cada 15 minutos.** Corregirlos ahí, o cambiar de rama acá, cambia el bot en vivo. Por eso el código corregido va en archivos nuevos (`src/causal/`) y se construye en un worktree aparte.
- El repo es público: exports, diario, velas y logs quedan en `data/` y `results/live_trading/`, ya ignorados. Al repo van solo código, tests sintéticos y tablas agregadas.

## Mediciones previas (2026-12-24)

Hechas con scripts descartables, sin tocar el repo; la construcción las repite con código versionado. Snapshot al 2026-10-02 más velas públicas de BingX hasta el 24-dic. 14 símbolos de V1 y 6 de V10 con la config en vivo, costos de `config.py`. Salida por SL o TP, SL primero si coinciden, una operación por símbolo.

### V1 en sus ventanas, una corrección por vez

SL activo desde la vela del llenado. Datos hasta el 2-oct.

| Paso (acumulado) | Trades | R medio | PF |
|---|---|---|---|
| Código actual | 588 | +0,59 | **2,08** |
| 1. Llenado desde la vela siguiente al FVG | 261 | +0,09 | 1,12 |
| 2. EMA10 y T-Theory con la última vela cerrada antes del llenado | 400 | −0,09 | 0,89 |
| 3. Barrido de 1h usado recién a su cierre | 408 | −0,08 | 0,90 |
| 4. Swings y percentil calculados con lo conocido en cada momento | 700 | −0,23 | **0,74** (IC 95 %: 0,61 a 0,88) |

**Por qué no coincide con 0,95.** Tu descripción cubre el paso 1, que solo da 1,12. Probé 96 combinaciones de llenado, EMA y salida. Una sola da 0,95 (468 trades), pero todavía mira el cierre de la vela del llenado y no puedo afirmar que sea la tuya. Para cerrar la diferencia hace falta tu script o tu cantidad de trades.

### V10

Desde 2025-11-23, SL y TP desde la vela siguiente a la señal.

| Ventana | PF actual | PF con RSI de 4h ya cerrado |
|---|---|---|
| Todas | 1,17 (1046 trades) | **0,88** (1019) |
| Londres (en vivo) | 1,29 (281) | **0,82** (285) |

La diferencia de 0,02 con 1,15 → 0,86 puede venir del período o de la regla de salida: con las otras reglas que probé, el corregido da entre 0,74 y 0,88. En ninguna llega a 1.

### Candidata: V1 corregida, stop >= 0,7 %

| Período | Trades | R medio | PF | IC 95 % |
|---|---|---|---|---|
| P1 nov-mar | 79 | −0,05 | 0,93 | 0,49 a 1,60 |
| P2 mar-jun | 117 | +0,02 | 1,03 | 0,63 a 1,55 |
| P3 jun-oct | 106 | −0,01 | 0,98 | 0,58 a 1,60 |
| Hasta el 2-oct | 302 | −0,01 | 0,99 | 0,73 a 1,30 |
| **Nuevo, 3-oct a 24-dic** | 84 | −0,43 | **0,51** | 0,28 a 0,83 |

Sin el paso 4 da 1,14 hasta el 2-oct. Esa mejora sale de barridos que el código borra después de ver el futuro.

### Fugas por estrategia (lectura de código; falta medir V2 a V9 y sanchezzfx)

| Dónde | Fuga |
|---|---|
| V1 | Llenado en la vela del FVG; EMA10 y T-Theory con el cierre de la vela del llenado; búsqueda en 15m desde la **apertura** de la vela de 1h que barre |
| V2, V3, V4 | La misma búsqueda desde la apertura de 1h, y además usan el cierre o los extremos de esa vela para decidir o poner el stop |
| V5 | Busca desde la apertura de la vela del swing, que se confirma 2 velas de 4h después |
| V6 | Solo la de los swings (abajo) |
| V7 | Toma la vela de 4h y la de 1h en curso (`searchsorted` por apertura) |
| V8, V9, V10 y `research_indicator_confluence_scan.py` | `merge_asof` por apertura de 4h. Ese scan es el que validó la señal de V10 |
| sanchezzfx | Clasifica el barrido con el cierre de 1h y 4h, pero busca la entrada desde la apertura |
| Swings, V1 a V6 | `build_zigzag_swings` reemplaza un swing por otro posterior más extremo: borra barridos que en su momento existían |
| Percentil, donde sea > 0 (V1: BTC 40, SP500 20) | El umbral se calcula con toda la muestra |

**Los fractales en sí** se confirman 2 velas después, pero en V1 a V4 casi no filtran futuro: esas 2 velas, por definición, no superan el nivel. El problema es el reemplazo del zigzag y, en V5, la fecha de arranque.

`estudio_eventos/` usa código propio, solo velas mayores ya cerradas, y tiene tests anti-futuro: no está afectado.

### Real contra simulado

Los exports se unen por número de orden. Las 26 repetidas son idénticas salvo la columna `UID`, así que quitar filas duplicadas completas las contaría dos veces. V1 real: 147 operaciones cerradas, R medio −0,11.

Por horario de llenado, desde el 4-oct (cuando empezaron las ventanas actuales):

| Franja (Argentina) | Real | Simulación corregida | Backtest viejo |
|---|---|---|---|
| 10:30 a 13 | 18 trades, R +0,36 | 159, R −0,43 | 116, R +0,44 |
| **18 a 21** | **12 trades, R −0,73** | 66, R −0,18 | 66, R +0,57 |
| Fuera de ventana | 11 trades | 0 | 0 |

Por ancho de stop, 4-ago a 24-dic. Antes del 4-oct el bot operaba otras ventanas, así que la comparación es orientativa:

| Stop | Real | Simulación corregida |
|---|---|---|
| hasta 0,3 % | 53, R −0,07 | 68, R −0,60 |
| 0,3 a 0,5 % | 43, R −0,22 | 84, R −0,38 |
| 0,5 a 0,7 % | 26, R −0,06 | 77, R −0,25 |
| 0,7 a 1 % | 7, R +0,45 | 63, R −0,08 |
| más de 1 % | 18, R −0,27 | 82, R −0,27 |

**Por qué no coincide de 18 a 21 (21:00 a 24:00 UTC):**

1. **El backtest viejo tenía futuro.** Pasa de +0,57 a −0,18 al corregirlo. Es la mayor parte de la diferencia.
2. **La cuenta elige las operaciones.** Con muy poco saldo libre, el 2 % de riesgo solo llega al mínimo de 2 USD de BingX si el stop es angosto. En esa franja se enviaron 18 órdenes (stop mediano 0,31 %) y se saltearon 124 por tamaño (0,59 %). De las 12 llenadas, 10 son SOL o HYPE. Desde el 4-oct ninguna orden enviada superó 0,58 %: **la candidata de stop >= 0,7 % no se operó ni una vez en vivo desde entonces.**
3. **No son las mismas señales.** Solo 4 de 12 tienen un par simulado (mismo símbolo y lado, ±1 h). El bot decide con velas en curso, y cerca de la mitad de los cierres de 15m de su caché difiere de la API. Pasa en todas las franjas (47 a 62 %), así que no es propio de la noche.
4. **Dos eran órdenes de Nueva York** (GOOGL y plata), llenadas unas 8 horas después porque las límite no vencen.
5. **Son 12 casos.** El IC 95 % del R real va de −1,29 a +0,07 e incluye el −0,18 simulado.

No es un problema de precios ni de zona horaria: con las velas públicas y el mismo SL/TP, las 12 dan el mismo resultado que en la cuenta. La mañana tampoco coincide, y también son pocos casos.

## Criterios de aceptación

### A. Corrección (puntos 1 y 2)

1. `src/causal/` tiene versiones corregidas de V1 a V10 y sanchezzfx, y del scan. Los originales no cambian.
2. Una vela vale recién cuando cierra (apertura + duración), en cualquier temporalidad. Una sola función alinea temporalidades y todas la usan.
3. V1: la orden se pone al cierre de la vela del FVG y se llena desde la siguiente. EMA10 y T-Theory usan la última vela cerrada antes del llenado. Fuera de ventana no se llena, y vence a las 24 velas.
4. Swings disponibles 2 velas después, sin borrar los que ya se habían usado. Percentil calculado solo con swings anteriores.
5. Un único simulador para todas: SL desde la vela del llenado, SL primero en empate, y en la vela del llenado de una límite el TP no cuenta. Las entradas a mercado van a la apertura siguiente.

### B. Test anti-futuro (punto 4)

6. Cada setup declara cuándo se decidió y cuándo se llenó. El test falla si el llenado no es posterior a la decisión. **Hace falta esta regla aparte:** recortar el futuro no detecta el error de V1, porque el precio y el llenado están en la misma vela.
7. Recortar todas las temporalidades al momento de la decisión reproduce la misma orden: lado, entrada, stop y TP.
8. Cambiar todas las velas posteriores a la decisión no cambia esa orden.
9. El test recorre todos los `strategy_*.py` de `src/causal/`: una estrategia nueva sin registrar lo hace fallar.
10. Control: el mismo test aplicado a V1 y V10 originales **tiene que fallar**. Datos sintéticos, para que corra en CI.

### C. Volver a medir (puntos 3 y 5)

11. `run_remedicion.py` genera por estrategia trades, R neto, PF, PF por período e IC 95 % por día, antes y después, más la tabla paso a paso de V1. Tiene que reproducir las tablas de esta spec o explicar la diferencia.
12. Los parámetros no se recalibran: se mide lo que había. Buscar parámetros nuevos es otra spec.
13. `docs/conclusiones-anuladas.md` lista cada conclusión con cifra vieja, cifra nueva y estado (anulada, se mantiene, sin medir). Los CSV viejos no se borran; un `results/LEEME.md` marca cuáles no valen. Punto de partida:

| Conclusión vieja | Estado propuesto |
|---|---|
| V1 NY + noche: PF 2,00 y positiva en los 3 períodos | Anulada |
| "La ventaja de V1 viene del patrón" | Anulada |
| V10 Londres: PF 1,40; señal con 61-63 % de acierto | PF anulado; acierto a medir |
| Elección de ventanas, EMA/T-Theory, percentiles, TP 2,3 y símbolos | Anulada como evidencia |
| Walk-forward de V1, incluido el de GOOGL, META y NVDA | Anulada (usa los mismos setups) |
| V2, V3, V4, V6, V7, V8, V9, sanchezzfx | Cifras anuladas hasta medir |
| V5 no es rentable (PF 0,87) | Cifra anulada; la conclusión probablemente se mantiene |
| Estudio de eventos: 0 candidatas | Se mantiene |
| Costos y validación de velas del protocolo | Se mantiene |

### D. Exports y diario (puntos 6 y 8)

14. `unir_exports.py` une por `Order No.` e ignora `UID`. Si un mismo número trae datos distintos, se detiene y lo muestra. Correrlo dos veces da lo mismo. Resultado esperado: 784. Los exports originales no se tocan.
15. Diario, una fila por operación: estrategia, motivo, hora UTC y argentina, stop %, comisión/riesgo, máximo a favor y en contra (en R), resultado en R y USDT.
16. Motivo del bot: nivel barrido, hora del CHoCH y FVG (en V10, rebote de Bollinger y RSI), reconstruidos con la caché. Si no se puede reconstruir dice "no reconstruible"; no se inventa.
17. Máximos a favor y en contra con velas de 15m. Las velas de entrada y salida se marcan como aproximadas, porque incluyen precio de antes y después de la operación.
18. Las manuales van en otro archivo y nunca se suman a las del bot. Son las que no están en el log (hoy 133), con `tipo_orden` (hay grid y cupón) y motivo vacío para que lo completes. Sin SL conocido, stop %, comisión/riesgo y R quedan vacíos.
19. Hay 8 operaciones sin cierre completo en el export (6 de V1). Van como "incompletas", fuera de los promedios, con la causa si se encuentra.

### E. Comparación (punto 9)

20. Un informe repite las tablas por horario y por stop, y agrega la simulación con las restricciones reales (mínimo de BingX y saldo de cada momento) para medir cuánto explica cada causa. Las celdas con menos de 30 casos dicen "insuficiente".

### F. Modo sombra (punto 7)

21. Script aparte, sin claves, sin importar `live_trading` y sin leer `data/live/`: usa velas públicas ya cerradas y el código de `src/causal/`. 1000 USD ficticios, 2 % de riesgo fijo sobre ese capital, costos de `config.py`. Registra cada orden **antes** de saber el resultado, en un archivo que solo agrega líneas.
22. Regla fija: V1 corregida, ventanas actuales (cripto y commodities 10:30-13 y 18-21; acciones y SP500 solo 10:30-13, hora argentina), stop >= 0,7 %, config actual de cada símbolo. Cualquier cambio reinicia el conteo.
23. **Criterio de aprobado, congelado con un commit antes de la primera operación.** Se evalúa una sola vez, al llegar a 150 operaciones cerradas y al menos 90 días. Al ritmo medido (cerca de 1 por día) son unos 5 meses. Aprueba solo si cumple todo:
    - PF neto >= 1,3.
    - Límite inferior del IC 95 % del PF (por día) > 1.
    - R medio neto > 0 en cada mitad de la muestra.
    - Caída máxima <= 15 R.
    - Sin el mejor símbolo, el PF sigue > 1.
24. Corte anticipado, solo para reprobar: a las 75 operaciones, si el PF es < 0,8. Nunca se aprueba antes.
25. Si a los 9 meses no hay 150 operaciones, es "evidencia insuficiente" y no aprueba.
26. Aprobar no habilita plata real: eso es otra decisión tuya, con otra spec.

## Orden de trabajo

1. Worktree aparte y archivo de velas. **La API ya solo entrega 15m desde el 15-sep** (unos 100 días): si no se guardan, las de octubre empiezan a perderse hacia el 11 de enero.
2. Tests anti-futuro, que fallan con V1 y V10 actuales; después, `src/causal/`.
3. Remedición y conclusiones anuladas.
4. Unión de exports, diario y comparación.
5. Modo sombra, solo si lo decidís con los resultados a la vista.

Un PR para 1 a 3 y otro para 4. Verificación: `python -m pytest -q` (hoy pasan 123).

## Fuera de alcance

- Cambiar, apagar o arreglar el bot en vivo, incluida su caché (`specs/2026-10-04-cache-velas-cerradas`).
- Buscar parámetros, ventanas o estrategias nuevas.

## Decisiones para Andrés

1. **¿Arrancar el modo sombra?** Recomendada: no. La candidata da 0,99 y después 0,51 en datos nuevos; serían unos 5 meses para confirmar algo que ya apunta a que no. Alternativa: construirlo igual, con el criterio de arriba.
2. **¿EMA10 de V1 con la última vela antes del llenado, o fija al cierre del FVG?** Recomendada: la última antes del llenado, lo más parecido a lo que hace el bot. La otra da PF 0,70; no cambia la conclusión.
3. **¿Corregir V2 a V9 y sanchezzfx, o solo marcarlas anuladas?** Recomendada: corregir y medir todas, como pediste. Es la mayor parte del trabajo y ninguna está operando.
4. **¿De quién son las 11 operaciones anteriores al 4-ago 05:16 UTC?** El log empieza ahí. Pueden ser manuales o de fibo-reversal-bot. Por defecto van con las manuales, marcadas "origen dudoso".
