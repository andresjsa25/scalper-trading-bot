"""V9 (rebote de Bollinger 1h + RSI 4h) sin datos del futuro.

Es V10 con stop por ATR fijo de 1,5 y sin patrón de vela (hay un test que lo comprueba).
"""
from causal import strategy_v10

TEMPORALIDADES, TF_ENTRADA = strategy_v10.TEMPORALIDADES, strategy_v10.TF_ENTRADA


def generar_ordenes(simbolo, velas, rr=1.5):
    ordenes = strategy_v10.generar_ordenes(simbolo, velas, stop_mode="atr", atr_mult=1.5, rr_ratio=rr)
    for o in ordenes:
        o.estrategia = "v9_bb_rsi"
    return ordenes
