"""V8, V9 y V10: su única fuga era pegar la vela de 4h por hora de apertura.

Se reusan los generadores originales después de volver a pegar el 4h ya cerrado.
"""
from causal.ordenes import crear


def ordenes_de_setups(setups, df, tf, velas_max):
    out = []
    for s in sorted(setups, key=lambda s: s.signal_bar_pos):
        o = crear(s.symbol, s.strategy, s.direction, "mercado", df, tf, s.signal_bar_pos, s.entry_price_target,
                  s.stop_price, tp=s.take_profit_price, velas_max=velas_max)
        if o:
            out.append(o)
    return out
