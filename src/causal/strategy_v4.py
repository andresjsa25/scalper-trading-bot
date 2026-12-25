"""V4 (ruptura + continuación) sin datos del futuro."""
from causal.ordenes import crear
from causal.swings import barridos, swings_en_linea, tendencia
from causal.tiempo import cierres, primera_que_abre
from indicators.patterns import detect_engulfing
from session_filter import in_session

TEMPORALIDADES, TF_ENTRADA = ("1h", "15m"), "15m"
VELAS_RETEST, VELAS_ENVOLVENTE, VELAS_MAX, COLCHON_STOP, EMA_TENDENCIA = 64, 32, 48, 0.001, 100


def generar_ordenes(simbolo, velas, percentile=0, use_trend_filter=False, rr=2.0):
    dc, de = velas["1h"], detect_engulfing(velas["15m"])
    en_sesion = de["datetime"].map(in_session).to_numpy(bool)
    h, l, c = (de[x].to_numpy() for x in ("high", "low", "close"))
    sw = swings_en_linea(dc, percentile)
    tend = tendencia(dc, sw, EMA_TENDENCIA) if use_trend_filter else None
    n, out = len(de), []
    # el retest es posterior a la vela de la ruptura
    inicio = primera_que_abre(de, "15m", cierres(dc, "1h"))
    senales = {x: de[f"engulfing_{x}"].to_numpy(bool) & en_sesion for x in ("bull", "bear")}
    for i, s in barridos(dc, sw):
        cierra = dc["close"].iat[i]
        if (cierra <= s.precio if s.tipo == "high" else cierra >= s.precio):
            continue
        lado, suf = ("long", "bull") if s.tipo == "high" else ("short", "bear")
        if tend and tend[i] != ("up" if lado == "long" else "down"):
            continue
        ini, senal = inicio[i], senales[suf]
        retest = next((k for k in range(ini, min(ini + VELAS_RETEST, n - 1) + 1) if l[k] <= s.precio <= h[k]), None)
        if retest is None:
            continue
        k = next((k for k in range(retest, min(retest + VELAS_ENVOLVENTE, n - 1) + 1) if senal[k]), None)
        if k is None:
            continue
        stop = s.precio * (1 - COLCHON_STOP if lado == "long" else 1 + COLCHON_STOP)
        o = crear(simbolo, "v4_breakout_continuation", lado, "mercado", de, "15m", k, c[k], stop, rr=rr,
                  velas_max=VELAS_MAX)
        if o:
            out.append(o)
    return out
