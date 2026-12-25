"""Pase B de research_indicator_confluence_scan.py (evento de 1h + estado de 4h) con el 4h ya cerrado.

Los pases A y C usan una sola temporalidad y no tenían fuga.
"""
import pandas as pd

import research_indicator_confluence_scan as original
from causal.tiempo import pegar_cerradas

PARES = [(a, c) for a in original.EVENT_COLS for c in [*original.STATE_COLS, *original.GATE_COLS] if a != c]


def acierto(simbolo, d4, d1, cerradas=True):
    """Acierto direccional por par y horizonte. cerradas=False repite el pegado viejo, para comparar."""
    b4, b1 = original.build_indicator_bundle(d4), original.build_indicator_bundle(d1)
    cols = {c: f"{c}_4h" for par in original.STATE_COLS.values() for c in par}
    cols |= {c: f"{c}_4h" for c in original.GATE_COLS.values()}
    if cerradas:
        d = pegar_cerradas(b1, "1h", b4, "4h", cols)
        for c in cols.values():
            d[c] = d[c].eq(True)
    else:
        d = pd.merge_asof(b1, b4[["datetime", *cols]].rename(columns=cols), on="datetime")
    filas = []
    for ancla, conf in PARES:
        sube, baja = original.EVENT_COLS[ancla]
        c_sube, c_baja = original.STATE_COLS.get(conf) or (original.GATE_COLS[conf],) * 2
        for horizonte in (1, 2, 4):
            r = original.hit_stats(d, d[sube] & d[f"{c_sube}_4h"], d[baja] & d[f"{c_baja}_4h"], horizonte)
            filas.append({"ancla": ancla, "confirmador": conf, "horizonte": horizonte, "simbolo": simbolo, **r})
    return pd.DataFrame(filas)


def resumir(d):
    d = d.assign(aciertos=(d["hit_rate"] * d["n_conclusive"]).fillna(0), mas55=d["hit_rate"] > 55)
    g = d.groupby(["ancla", "confirmador", "horizonte"]).agg(
        senales=("n_conclusive", "sum"), aciertos=("aciertos", "sum"), simbolos_mas_55=("mas55", "sum"),
        retorno_medio_pct=("avg_ret_aligned_pct", "mean")).reset_index()
    g["acierto_pct"] = g.pop("aciertos") / g["senales"]
    return g
