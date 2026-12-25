"""SANCHEZZFX (niveles de sesión) sin datos del futuro."""
from causal.ordenes import crear
from causal.tiempo import cierres, primera_que_cierra, ultima_cerrada
from strategy_sanchezzfx import (ALIGNMENT_LOOKBACK_4H, ENGULFING_SEARCH_WINDOW_BARS, SETUP_VALIDITY_BARS,
                                 STOP_BUFFER_PCT, prepare)

TEMPORALIDADES, TF_ENTRADA = ("4h", "1h", "5m"), "5m"


def generar_ordenes(simbolo, velas, nivel="prevday", rr=1.0):
    d4, d1, de = prepare(velas["4h"], velas["1h"], velas["5m"], nivel)
    fin, c, out = cierres(d1, "1h"), de["close"].to_numpy(), []
    en_contra = {"short": d4["run_high"].to_numpy(bool), "long": d4["run_low"].to_numpy(bool)}
    senal = {"short": de["engulfing_bear"].to_numpy(bool), "long": de["engulfing_bull"].to_numpy(bool)}
    alto, bajo = d1["sweep_high"].to_numpy(bool), d1["sweep_low"].to_numpy(bool)
    inicio, previa_4h = primera_que_cierra(de, "5m", fin), ultima_cerrada(d4, "4h", fin)
    for i in range(len(d1)):
        if not (alto[i] or bajo[i]):
            continue
        lado = "short" if alto[i] else "long"
        p4 = previa_4h[i]
        if p4 < 0 or en_contra[lado][max(0, p4 - ALIGNMENT_LOOKBACK_4H + 1):p4 + 1].any():
            continue
        ini = inicio[i]
        k = next((k for k in range(ini, min(ini + ENGULFING_SEARCH_WINDOW_BARS, len(de) - 1) + 1)
                  if senal[lado][k]), None)
        if k is None:
            continue
        stop = d1["high"].iat[i] * (1 + STOP_BUFFER_PCT) if lado == "short" else d1["low"].iat[i] * (1 - STOP_BUFFER_PCT)
        o = crear(simbolo, f"sanchezzfx_{nivel}", lado, "mercado", de, "5m", k, c[k], stop, rr=rr,
                  velas_max=SETUP_VALIDITY_BARS)
        if o:
            out.append(o)
    return out
