"""V1 (sniper de liquidez) sin datos del futuro.

La orden límite se decide al cierre de la vela del FVG y puede llenarse desde la
siguiente. EMA10 y T-Theory se miran en la última vela cerrada antes del llenado.
"""
import numpy as np

from causal.ordenes import crear
from causal.swings import barridos, swings_en_linea, tendencia
from causal.tiempo import a_fecha, cierres, primera_que_cierra
from indicators.patterns import detect_fvg
from indicators.t_theory import detect_base_and_t_window
from indicators.trend import add_ema, ema_simple_bias

TEMPORALIDADES, TF_ENTRADA = ("1h", "15m"), "15m"
VELAS_CHOCH, VELAS_FVG, VELAS_LLENADO, VELAS_MAX = 48, 4, 24, 48
COLCHON_STOP, EMA_TENDENCIA = 0.001, 100


def ordenes_desde_barridos(simbolo, de, eventos, niveles, rr):
    """eventos: [(primera vela de 15m a mirar, 'high'/'low', nivel, hora del barrido)].
    niveles: {'high'/'low': (vela desde la que se conoce, precio)} de los swings de 15m."""
    f = detect_fvg(de)
    h, l, c = (de[x].to_numpy() for x in ("high", "low", "close"))
    hueco = {"short": f["fvg_bear"].to_numpy(), "long": f["fvg_bull"].to_numpy()}
    fin_vela, n, out = cierres(de, "15m"), len(de), []
    for ini, tipo, nivel, t_barrido in eventos:
        lado = "short" if tipo == "high" else "long"
        desde, precios = niveles["low" if lado == "short" else "high"]
        choch = None
        for i in range(ini, min(ini + VELAS_CHOCH, n - 1) + 1):
            q = np.searchsorted(desde, i, side="right")
            if q and (c[i] < precios[q - 1] if lado == "short" else c[i] > precios[q - 1]):
                choch = i
                break
        if choch is None:
            continue
        fvg = next((j for j in range(choch, min(choch + VELAS_FVG, n - 1) + 1) if hueco[lado][j]), None)
        if fvg is None:
            continue
        if lado == "short":
            entrada, stop = h[fvg], h[fvg - 2] * (1 + COLCHON_STOP)
        else:
            entrada, stop = l[fvg], l[fvg - 2] * (1 - COLCHON_STOP)
        o = crear(simbolo, "v1_sniper", lado, "limite", de, "15m", fvg, entrada, stop, rr=rr,
                  velas_orden=VELAS_LLENADO, velas_max=VELAS_MAX,
                  motivo={"nivel": float(nivel), "t_barrido": t_barrido,
                          "t_choch": a_fecha(fin_vela[choch]), "t_fvg": a_fecha(fin_vela[fvg])})
        if o:
            out.append(o)
    return out


def generar_ordenes(simbolo, velas, percentile=0, use_trend_filter=False, tp_rr_ratio=2.0, **_):
    dc, de = velas["1h"], velas["15m"]
    sc = swings_en_linea(dc, percentile)
    tend = tendencia(dc, sc, EMA_TENDENCIA) if use_trend_filter else None
    fin_1h, eventos = cierres(dc, "1h"), []
    inicio = primera_que_cierra(de, "15m", fin_1h)
    for i, s in barridos(dc, sc):
        if tend and tend[i] != ("down" if s.tipo == "high" else "up"):
            continue
        if inicio[i] < len(de):
            eventos.append((inicio[i], s.tipo, s.precio, a_fecha(fin_1h[i])))
    se = swings_en_linea(de)
    niveles = {k: (np.array([s.conocido for s in se if s.tipo == k]),
                   np.array([s.precio for s in se if s.tipo == k])) for k in ("high", "low")}
    return ordenes_desde_barridos(simbolo, de, eventos, niveles, tp_rr_ratio)


def permiso(de, ema_filter="none", atraso=1, **_):
    """Por vela: si se deja llenar una orden ahí, según la vela cerrada `atraso` antes."""
    n = len(de)
    if ema_filter == "none":
        return {"long": np.ones(n, bool), "short": np.ones(n, bool)}
    sesgo = ema_simple_bias(add_ema(de, 10, "ema10"), "ema10").to_numpy()
    t = detect_base_and_t_window(de)["in_t_window"].to_numpy(bool) if ema_filter == "ema_t" else np.ones(n, bool)
    out = {}
    for lado, quiere in (("long", "up"), ("short", "down")):
        ok = (sesgo == quiere) & t
        out[lado] = np.concatenate([np.zeros(atraso, bool), ok[:n - atraso]])
    return out
