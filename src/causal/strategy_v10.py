"""V10 (rebote de Bollinger 1h + RSI 4h) sin datos del futuro."""
import strategy_v10_bb_rsi_refined as original
from causal.desde_original import ordenes_de_setups
from causal.tiempo import pegar_cerradas

TEMPORALIDADES, TF_ENTRADA = ("4h", "1h"), "1h"


def generar_ordenes(simbolo, velas, **cfg):
    d4, d1 = original.prepare(velas["4h"], velas["1h"])
    d1 = pegar_cerradas(d1.drop(columns="rsi_4h"), "1h", d4, "4h", {"rsi": "rsi_4h"})
    ordenes = ordenes_de_setups(original.generate_setups_from_prepared(simbolo, d1, **cfg), d1, "1h",
                                original.SETUP_VALIDITY_BARS_1H)
    for o in ordenes:
        k = o.pos_decision
        o.motivo = {"banda": float(d1["bb_lower" if o.lado == "long" else "bb_upper"].iat[k]),
                    "rsi_4h": round(float(d1["rsi_4h"].iat[k]), 1)}
    return ordenes
