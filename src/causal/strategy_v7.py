"""V7 (confluencia de 6 indicadores) sin datos del futuro: 4h y 1h, solo velas ya cerradas."""
import strategy_v7_confluence as original
from causal.ordenes import crear
from causal.tiempo import pegar_cerradas

TEMPORALIDADES, TF_ENTRADA = ("4h", "1h", "15m"), "15m"


def generar_ordenes(simbolo, velas, rr=2.0):
    d4, d1, de = original.prepare(velas["4h"], velas["1h"], velas["15m"])
    de = pegar_cerradas(de, "15m", d4, "4h", {"bias": "sesgo_4h", "adx": "adx_4h"})
    de = pegar_cerradas(de, "15m", d1, "1h", {"macd_line": "macd_1h", "macd_signal": "senal_1h", "rsi": "rsi_1h"})
    comun = (de["adx_4h"] >= original.ADX_MIN_TREND) & (de["rel_volume"] >= original.VOLUME_MIN_REL) & de["atr"].notna()
    largo = (de["macd_retest_long"] & (de["sesgo_4h"] == "up") & (de["macd_1h"] > de["senal_1h"])
             & de["rsi_1h"].between(original.RSI_LONG_MIN, original.RSI_LONG_MAX) & (de["close"] < de["bb_upper"]))
    corto = (de["macd_retest_short"] & (de["sesgo_4h"] == "down") & (de["macd_1h"] < de["senal_1h"])
             & de["rsi_1h"].between(original.RSI_SHORT_MIN, original.RSI_SHORT_MAX) & (de["close"] > de["bb_lower"]))
    out = []
    for k in de.index[(largo | corto) & comun]:
        lado, e = ("long", de["close"].iat[k]) if largo.iat[k] else ("short", de["close"].iat[k])
        stop = e - (1 if lado == "long" else -1) * original.ATR_MULT_STOP * de["atr"].iat[k]
        o = crear(simbolo, "v7_confluence", lado, "mercado", de, "15m", k, e, stop, rr=rr,
                  velas_max=original.SETUP_VALIDITY_BARS_15M)
        if o:
            out.append(o)
    return out
