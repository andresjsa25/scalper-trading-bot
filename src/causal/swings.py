"""Swings, barridos y tendencia tal como se conocían en cada vela.

`build_zigzag_swings` reemplaza un swing por otro posterior más extremo y borra
el anterior de la historia. Acá el anterior queda, con la vela en la que dejó
de valer (`hasta`): lo que ya había pasado con él, pasó.
"""
from dataclasses import dataclass

import numpy as np

from indicators.liquidity import find_raw_fractals
from indicators.trend import add_ema, ema_bias

CONFIRMACION = 2  # velas después del extremo para que el fractal exista


@dataclass
class Swing:
    pos: int            # vela del extremo
    tipo: str           # 'high' / 'low'
    precio: float
    conocido: int       # vela a cuyo cierre se confirma (pos + 2)
    previo: float       # precio del swing opuesto anterior (None si no hay)
    previo_pos: int
    reemplaza: bool     # sustituye al último swing del mismo tipo
    significativo: bool  # tramo >= percentil de los tramos anteriores
    hasta: int = None   # vela en la que otro lo reemplaza. Es futuro: solo sirve para cortar un recorrido


def swings_en_linea(df, percentil=0):
    f = find_raw_fractals(df, CONFIRMACION)
    altos, bajos = f["fractal_high"].to_numpy(), f["fractal_low"].to_numpy()
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    todos, vigentes, tramos = [], [], []  # tramos: % de cada swing vigente
    for i in np.flatnonzero(altos | bajos):
        for tipo, precio, hay in (("high", h[i], altos[i]), ("low", l[i], bajos[i])):
            if not hay:
                continue
            i = int(i)
            ultimo = vigentes[-1] if vigentes else None
            reemplaza = ultimo is not None and ultimo.tipo == tipo
            if reemplaza:
                if not (precio > ultimo.precio if tipo == "high" else precio < ultimo.precio):
                    continue
                ultimo.hasta = i + CONFIRMACION
                vigentes.pop()
                tramos.pop()
                ultimo = vigentes[-1] if vigentes else None
            previo = ultimo.precio if ultimo else None
            tramo = abs(precio - previo) / previo * 100 if previo else None
            base = [t for t in tramos if t is not None] if percentil > 0 else []
            ok = percentil <= 0 or len(base) < 10 or (tramo or 0) >= np.percentile(base, percentil)
            s = Swing(i, tipo, float(precio), i + CONFIRMACION, previo, ultimo.pos if ultimo else None,
                      reemplaza, bool(ok))
            todos.append(s)
            vigentes.append(s)
            tramos.append(tramo)
    return todos


def barridos(df, swings):
    """[(vela que barre, swing)]: primera vela que supera cada swing vigente y significativo."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    activo = {"high": None, "low": None}
    eventos, j = [], 0
    for i in range(len(df)):
        while j < len(swings) and swings[j].conocido <= i:
            activo[swings[j].tipo] = swings[j]
            j += 1
        for tipo in ("high", "low"):
            s = activo[tipo]
            if s is not None and (h[i] > s.precio if tipo == "high" else l[i] < s.precio):
                if s.significativo:
                    eventos.append((i, s))
                activo[tipo] = None
    return eventos


def tendencia(df, swings, periodo_ema):
    """EMA con pendiente + estructura HH/HL o LH/LL, con los swings confirmados en cada vela."""
    lado = ema_bias(add_ema(df, periodo_ema, "ema_t"), "ema_t").to_numpy()
    niveles = {"high": [], "low": []}
    out, j = [], 0
    for i in range(len(df)):
        while j < len(swings) and swings[j].conocido <= i:
            s = swings[j]
            if s.reemplaza:
                niveles[s.tipo][-1] = s.precio
            else:
                niveles[s.tipo].append(s.precio)
            j += 1
        a, b = niveles["high"], niveles["low"]
        est = "neutral"
        if len(a) > 1 and len(b) > 1:
            if a[-1] > a[-2] and b[-1] > b[-2]:
                est = "up"
            elif a[-1] < a[-2] and b[-1] < b[-2]:
                est = "down"
        out.append(est if est == lado[i] else "neutral")
    return out
