"""V5 (retroceso de Fibonacci) sin datos del futuro.

El tramo A-B existe recién cuando se confirma el fractal B, dos velas de 4h
después, y deja de buscarse cuando otro swing más extremo reemplaza a B.
"""
from causal.ordenes import crear
from causal.swings import swings_en_linea
from causal.tiempo import cierres, primera_que_abre, primera_que_cierra
from indicators.candle_patterns import add_all_patterns
from indicators.fibonacci import compute_entry_zone, compute_exit_levels

TEMPORALIDADES, TF_ENTRADA = ("4h", "1h"), "1h"
APALANCAMIENTO = 50
VELAS_ZONA, VELAS_PATRON, VELAS_MAX = 60, 20, 200
COLCHON_STOP, STOP_MINIMO, RR_MAXIMO = 0.001, 0.005, 10.0


def generar_ordenes(simbolo, velas, percentile=0, rr_minimo=0):
    dc, de = velas["4h"], add_all_patterns(velas["1h"])
    h, l, c = (de[x].to_numpy() for x in ("high", "low", "close"))
    patron = {"long": de["bullish_reversal_pattern"].to_numpy(bool),
              "short": de["bearish_reversal_pattern"].to_numpy(bool)}
    n, out = len(de), []
    cierra = primera_que_cierra(de, "1h", cierres(dc, "4h"))
    abre = primera_que_abre(de, "1h", cierres(dc, "4h"))
    for s in swings_en_linea(dc, percentile):
        if s.previo is None or not s.significativo:
            continue
        lado, sentido = ("long", "up") if s.tipo == "high" else ("short", "down")
        zona = compute_entry_zone(s.previo, s.precio, sentido)
        conocido = cierra[s.conocido]
        limite = n - 1 if s.hasta is None else cierra[s.hasta] - 1
        ini = abre[s.pos]
        toque = next((k for k in range(ini, min(ini + VELAS_ZONA, n - 1) + 1)
                      if l[k] <= zona.zone_upper and h[k] >= zona.zone_lower), None)
        if toque is None:
            continue
        k = next((k for k in range(max(toque, conocido), min(toque + VELAS_PATRON, limite, n - 1) + 1)
                  if patron[lado][k]), None)
        if k is None:
            continue
        e = c[k]
        if lado == "long":
            reaccion = l[toque:k + 1].min()
            stop = zona.level_886 * (1 - COLCHON_STOP)
            niveles = compute_exit_levels(swing_high=s.precio, swing_low=reaccion)
            medio, tp = niveles["level_382"], niveles["level_618"]
            if stop >= e or medio <= e:
                continue
        else:
            reaccion = h[toque:k + 1].max()
            stop = zona.level_886 * (1 + COLCHON_STOP)
            niveles = compute_exit_levels(swing_high=reaccion, swing_low=s.precio)
            medio, tp = niveles["level_618"], niveles["level_382"]
            if stop <= e or medio >= e:
                continue
        rr = abs(tp - e) / abs(e - stop)
        if abs(e - stop) / e < STOP_MINIMO or not rr_minimo <= rr <= RR_MAXIMO:
            continue
        out.append(crear(simbolo, "v5_fib_pullback", lado, "mercado", de, "1h", k, e, stop, tp=tp,
                         velas_max=VELAS_MAX))
    return out
