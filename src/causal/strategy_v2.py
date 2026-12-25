"""V2 (liquidity swift + envolvente) sin datos del futuro."""
from causal.ordenes import crear
from causal.swings import barridos, swings_en_linea
from causal.tiempo import cierres, primera_que_cierra
from indicators.patterns import detect_engulfing, detect_liquidity_swift
from session_filter import in_session

TEMPORALIDADES, TF_ENTRADA = ("1h", "15m"), "15m"
VELAS_ENVOLVENTE, VELAS_MAX, COLCHON_STOP = 32, 48, 0.0005


def generar_ordenes(simbolo, velas, percentile=0, rr=2.0):
    dc, de = detect_liquidity_swift(velas["1h"]), detect_engulfing(velas["15m"])
    en_sesion = de["datetime"].map(in_session).to_numpy(bool)
    c, out = de["close"].to_numpy(), []
    inicio = primera_que_cierra(de, "15m", cierres(dc, "1h"))
    senales = {x: de[f"engulfing_{x}"].to_numpy(bool) & en_sesion for x in ("bull", "bear")}
    for i, s in barridos(dc, swings_en_linea(dc, percentile)):
        lado, suf = ("short", "bear") if s.tipo == "high" else ("long", "bull")
        if not dc[f"liquidity_swift_{suf}"].iat[i]:
            continue
        ini, senal = inicio[i], senales[suf]
        k = next((k for k in range(ini, min(ini + VELAS_ENVOLVENTE, len(de) - 1) + 1) if senal[k]), None)
        if k is None:
            continue
        stop = dc["high"].iat[i] * (1 + COLCHON_STOP) if lado == "short" else dc["low"].iat[i] * (1 - COLCHON_STOP)
        o = crear(simbolo, "v2_liquidity_swift", lado, "mercado", de, "15m", k, c[k], stop, rr=rr, velas_max=VELAS_MAX)
        if o:
            out.append(o)
    return out
