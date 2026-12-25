"""V8 (confluencia anclada en RSI) sin datos del futuro."""
import strategy_v8_rsi_confluence as original
from causal.desde_original import ordenes_de_setups
from causal.tiempo import pegar_cerradas

TEMPORALIDADES, TF_ENTRADA = ("4h", "1h"), "1h"


def generar_ordenes(simbolo, velas, **cfg):
    d4, d1 = original.prepare_base(velas["4h"], velas["1h"])
    d1 = pegar_cerradas(d1.drop(columns=["bias_4h", "adx_4h"]), "1h", d4, "4h", {"bias": "bias_4h", "adx": "adx_4h"})
    return ordenes_de_setups(original.generate_setups_from_prepared(simbolo, d1, **cfg), d1, "1h",
                             original.SETUP_VALIDITY_BARS_1H)
