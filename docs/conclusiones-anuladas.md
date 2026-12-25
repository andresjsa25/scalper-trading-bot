# Conclusiones anuladas por datos del futuro

Los backtests anteriores al 2026-12-24 usaban información que en vivo todavía no existía. Las conclusiones de
abajo no se pueden citar. Los números nuevos salen de `run_remedicion.py` y están en `results/causal/`.

## Qué estaba mal

- **V1**: la orden límite se llenaba en la misma vela que recién al cerrar define su precio.
- **V9, V10 y el escaneo de confluencias**: el RSI de 4h se pegaba por hora de apertura, así que una vela de 1h
  leía un RSI de 4h que cerraba hasta 3 horas después.
- **Swings (varias)**: los fractales, los swings reemplazados y el percentil se calculaban con todo el historial.
- **Resto**: contexto de 1h o 4h usado antes de su cierre, o entradas en la vela de la señal.

## Conclusiones

| Conclusión vieja | Cifra publicada | Estado |
|---|---|---|
| V1 en NY y noche es rentable | PF 2,00 (619 operaciones) | **Anulada**: corregida pierde |
| V1 mejora con stop de 0,7 % o más | PF alto en el código viejo | **Anulada**: sin ventaja hasta octubre y pierde en datos nuevos |
| V10 en Londres es rentable | PF 1,40 (192) | **Anulada**: no hay evidencia de ventaja |
| V10 en todas las ventanas gana | PF 1,17 (1172) | **Anulada** |
| BB + RSI de 4h acierta 61 a 63 % en 10 de 10 símbolos | escaneo `B_1h_4h` | **Anulada**: 50 a 51 %, como una moneda |
| SANCHEZZFX en Asia es prometedora | PF 1,15 (R:R 2,3) | **Anulada**: corregida pierde |
| V8 reversal, mejor variante | PF medio 1,27 (40) | **Anulada**: sin evidencia de ventaja |
| V2 a V7 y V9 no sirven | PF menor a 1 | **Se mantiene**, con cifras nuevas |

## Antes y después

PF neto con salida por stop o TP; entre paréntesis, operaciones. "Antes" es el código viejo sobre los mismos datos,
por eso puede diferir de lo publicado. IC 95 % remuestreando días.

| Caso | Antes, hasta 2-oct | Corregido, hasta 2-oct | IC 95 % | Corregido, 3-oct a 24-dic | IC 95 % |
|---|---|---|---|---|---|
| SANCHEZZFX asia R:R 2 | 1,15 (292) | 0,44 (366) | 0,35 a 0,56 | 0,58 (323) | 0,39 a 0,86 |
| SANCHEZZFX london R:R 2 | 1,04 (357) | 0,46 (387) | 0,36 a 0,57 | 0,65 (359) | 0,46 a 0,92 |
| SANCHEZZFX newyork R:R 2 | 0,93 (248) | 0,39 (339) | 0,28 a 0,53 | 0,54 (284) | 0,35 a 0,79 |
| SANCHEZZFX prevday R:R 2 | 0,83 (215) | 0,30 (282) | 0,20 a 0,46 | 0,47 (232) | 0,31 a 0,70 |
| V1 en vivo | 2,07 (591) | 0,74 (695) | 0,61 a 0,89 | 0,59 (227) | 0,41 a 0,82 |
| V1 stop >= 0,7 % (candidata) | 2,39 (277) | 0,98 (303) | 0,72 a 1,29 | 0,51 (84) | 0,28 a 0,82 |
| V10 Londres (en vivo) | 1,29 (281) | 0,81 (291) | 0,57 a 1,13 | 0,91 (70) | 0,48 a 1,57 |
| V10 todas las ventanas | 1,18 (1048) | 0,85 (1052) | 0,72 a 1,01 | 0,87 (246) | 0,58 a 1,26 |
| V2 | 0,21 (427) | 0,51 (893) | 0,41 a 0,62 | 0,59 (293) | 0,44 a 0,78 |
| V3 | 0,24 (1127) | 0,41 (1456) | 0,36 a 0,47 | 0,36 (482) | 0,28 a 0,45 |
| V4 | 0,43 (1338) | 0,30 (1322) | 0,21 a 0,42 | 0,43 (406) | 0,32 a 0,57 |
| V5 R:R mínimo 0 | 0,93 (1183) | 0,75 (1028) | 0,64 a 0,87 | 0,61 (299) | 0,43 a 0,84 |
| V5 R:R mínimo 1.5 | 1,22 (308) | 0,87 (281) | 0,65 a 1,14 | 0,60 (97) | 0,34 a 0,98 |
| V6 | 0,53 (380) | 0,52 (407) | 0,41 a 0,66 | 0,60 (582) | 0,47 a 0,74 |
| V7 R:R 2.5 | 0,70 (478) | 0,55 (528) | 0,43 a 0,68 | 0,84 (204) | 0,57 a 1,19 |
| V8 pullback | 0,62 (138) | 0,48 (128) | 0,31 a 0,72 | 0,86 (39) | 0,40 a 1,65 |
| V8 reversal | 0,63 (207) | 0,72 (223) | 0,53 a 0,95 | 1,01 (73) | 0,60 a 1,68 |
| V9 R:R 1.5 | 0,90 (2302) | 0,67 (2314) | 0,60 a 0,74 | 0,58 (698) | 0,46 a 0,73 |
| V9 R:R 2.0 | 0,95 (2119) | 0,70 (2128) | 0,62 a 0,78 | 0,60 (656) | 0,47 a 0,78 |

Ninguna estrategia corregida tiene evidencia de ventaja en estos datos. Varias se midieron con muestras chicas,
y V6 y SANCHEZZFX dependen de velas de 5m con un hueco entre el 22-ago y el 9-nov.

## V1 paso a paso

| Corrección acumulada | Hasta 2-oct | 3-oct a 24-dic |
|---|---|---|
| 0. Código viejo | 2,07 (591) | 1,82 (183) |
| 1. + llenado desde la vela siguiente | 1,15 (260) | 0,81 (77) |
| 2. + EMA10/T-Theory de la vela anterior | 0,89 (401) | 0,60 (109) |
| 3. + barrido usado al cierre de 1h | 0,90 (410) | 0,63 (113) |
| 4. + swings y percentil en línea | 0,74 (695) | 0,59 (227) |

Casi toda la ganancia aparente venía del llenado en la vela que define el precio.

## Qué garantiza y qué no

- `tests/test_causal_sin_futuro.py` recorta los datos en distintos momentos y exige que ninguna orden ya decidida
  cambie. Reprueba al V1 y al V10 originales, que es la prueba de que detecta el error.
- Control: en un paseo al azar y sin costos las estrategias dan R medio cercano a 0, como corresponde
  (no se midieron V8 ni V9).
- El bot en vivo no usa este código. Que el backtest viejo estuviera mal no cambia qué órdenes manda el bot,
  pero sí quita la evidencia con la que se eligieron V1 y V10.
