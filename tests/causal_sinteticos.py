"""Velas inventadas y registro de estrategias para los tests de src/causal/."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "src"), os.path.join(ROOT, "src", "indicators")):
    if p not in sys.path:
        sys.path.insert(0, p)

from causal import (strategy_sanchezzfx, strategy_v1, strategy_v2, strategy_v3, strategy_v4,  # noqa: E402
                    strategy_v5, strategy_v6, strategy_v7, strategy_v8, strategy_v9, strategy_v10)

# módulo -> (estrategia, configuraciones a probar). Toda strategy_*.py de src/causal/ tiene que estar.
REGISTRO = {
    "strategy_v1": (strategy_v1, [{}, {"percentile": 40, "tp_rr_ratio": 2.3},
                                  {"use_trend_filter": True, "tp_rr_ratio": 2.3}]),
    "strategy_v2": (strategy_v2, [{}, {"percentile": 30}]),
    "strategy_v3": (strategy_v3, [{}]),
    "strategy_v4": (strategy_v4, [{}, {"percentile": 30, "use_trend_filter": True}]),
    "strategy_v5": (strategy_v5, [{}, {"percentile": 30}]),
    "strategy_v6": (strategy_v6, [{}]),
    "strategy_v7": (strategy_v7, [{}]),
    "strategy_v8": (strategy_v8, [{"mode": "pullback", "require_bb_touch": False, "require_macd_turn": False,
                                   "require_volume": False, "require_adx": True},
                                  {"mode": "reversal", "require_volume": False}]),
    "strategy_v9": (strategy_v9, [{}]),
    "strategy_v10": (strategy_v10, [{}, {"stop_mode": "wick", "require_pattern": True}]),
    "strategy_sanchezzfx": (strategy_sanchezzfx, [{"nivel": n} for n in ("asia", "london", "newyork", "prevday")]),
}


def agrupar(df, tf):
    g = df.set_index("datetime").resample({"15m": "15min", "1h": "1h", "4h": "4h"}[tf])
    return g.agg({"open": "first", "high": "max", "low": "min", "close": "last",
                  "volume": "sum"}).dropna().reset_index()


def velas_sinteticas(dias=60, semilla=3):
    """Paseo al azar de 5m con rachas y volumen variable, agrupado a 15m, 1h y 4h."""
    r = np.random.default_rng(semilla)
    n = dias * 288
    racha = np.repeat(r.normal(0, 0.0006, n // 36 + 1), 36)[:n]
    cierre = 100 * np.exp(np.cumsum(r.standard_t(4, n) * 0.0012 + racha))
    apertura = np.concatenate([[100.0], cierre[:-1]])
    alto = np.maximum(apertura, cierre) * (1 + r.exponential(0.0005, n))
    bajo = np.minimum(apertura, cierre) * (1 - r.exponential(0.0005, n))
    base = pd.DataFrame({"datetime": pd.date_range("2026-01-05", periods=n, freq="5min", tz="UTC"),
                         "open": apertura, "high": alto, "low": bajo, "close": cierre,
                         "volume": r.lognormal(3, 0.8, n)})
    return {"5m": base, **{tf: agrupar(base, tf) for tf in ("15m", "1h", "4h")}}
