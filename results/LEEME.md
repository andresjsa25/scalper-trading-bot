# Qué resultados valen

**Vale:** `causal/` (generado por `run_remedicion.py`, sin datos del futuro).

**No valen como evidencia:** todos los demás CSV de esta carpeta y los PNG de ejemplos
(`v1_*`, `v2` a `v10`, `v5_*`, `sanchezzfx_*`, `all_strategies_summary`, `bot_full_portfolio_summary`,
`portfolio_*`, `live_config_performance`, `backtest_3strategies_comparison`, `stocks_test_*`, `btc_sweep_*`,
`amzn_*`). Se hicieron con código que usaba velas todavía sin cerrar o llenaba órdenes en la misma vela que
definía el precio. Se conservan solo como historia.

**Excepción parcial:** en `confluence_scan_*.csv` los pases `A_1h_1h` y `C_4h_4h` no tienen la fuga; el pase
`B_1h_4h`, que es el que se usó para elegir V9 y V10, sí. Reemplazo: `causal/scan_confluencias.csv`.

El detalle, conclusión por conclusión, está en `docs/conclusiones-anuladas.md`.
