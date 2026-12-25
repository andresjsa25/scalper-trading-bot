"""Un solo simulador para todas las estrategias.

- Una orden se llena desde la vela siguiente a la decisión. Límite: a su precio,
  en el primer toque. Mercado: en la apertura.
- El stop vale desde la vela del llenado; si stop y TP caen en la misma vela,
  gana el stop. En la vela que llena una límite el TP no cuenta: no se sabe si
  ese precio fue antes o después de entrar.
- Una operación por símbolo a la vez. Lo que no se resolvió al final se excluye.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

import config
from causal.ordenes import Orden

MARGEN_MANTENIMIENTO = 0.004  # misma estimación que src/backtest.py


@dataclass
class Llenado:
    orden: Orden
    pos: int            # vela del llenado
    t: pd.Timestamp     # apertura de esa vela
    precio: float


def llenar(ordenes, df, permiso=None, ventana=None):
    """permiso: {'long': [...], 'short': [...]} por vela, calculado con la vela anterior.

    Si el primer toque cae fuera de ventana o sin permiso, la orden se cancela.
    """
    o, h, l = (df[c].to_numpy() for c in ("open", "high", "low"))
    out = []
    for od in ordenes:
        largo = od.lado == "long"
        pos = None
        for k in range(od.pos_decision + 1, min(od.pos_decision + od.velas_orden, len(df) - 1) + 1):
            if od.tipo == "mercado" or (l[k] <= od.entrada if largo else h[k] >= od.entrada):
                pos = k
                break
        if pos is None or (permiso is not None and not permiso[od.lado][pos]):
            continue
        t = df["datetime"].iloc[pos]
        if ventana is not None and not ventana(t):
            continue
        precio = o[pos] if od.tipo == "mercado" else od.entrada
        if od.tipo == "mercado" and not (od.stop < precio < od.tp if largo else od.tp < precio < od.stop):
            continue  # abrió más allá del stop o del TP: el exchange la rechaza
        out.append(Llenado(od, pos, t, float(precio)))
    return out


def simular(llenados, df, apalancamiento=None, con_vencimiento=False, stop_desde=0):
    """R neto por operación. stop_desde=1 repite la regla vieja (se mira desde la vela siguiente)."""
    apal = apalancamiento or config.LEVERAGE
    h, l, c, t = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy(), df["datetime"]
    n, ultima, filas = len(df), -1, []
    for f in sorted(llenados, key=lambda f: f.pos):
        od, e = f.orden, f.precio
        if f.pos <= ultima or od.riesgo / od.entrada >= 1 / apal - MARGEN_MANTENIMIENTO:
            continue
        largo, limite = od.lado == "long", od.tipo == "limite"
        fin = n - 1
        if con_vencimiento and od.velas_max:
            fin = f.pos + od.velas_max - (0 if limite else 1)
        salida = motivo = None
        for k in range(f.pos + stop_desde, min(fin, n - 1) + 1):
            if (l[k] <= od.stop if largo else h[k] >= od.stop):
                salida, motivo = od.stop, "stop"
                break
            if (k > f.pos or not limite) and (h[k] >= od.tp if largo else l[k] <= od.tp):
                salida, motivo = od.tp, "tp"
                break
        if salida is None:
            if not con_vencimiento or fin > n - 1:
                continue
            k, salida, motivo = fin, c[fin], "vencida"
        bruto = (salida - e) if largo else (e - salida)
        costo = (e + salida) * config.SLIPPAGE_PCT_ESTIMATE + salida * config.TAKER_FEE_PCT \
            + e * (config.MAKER_FEE_PCT if limite else config.TAKER_FEE_PCT)
        filas.append({"simbolo": od.simbolo, "lado": od.lado, "decidida": od.decidida, "t": f.t,
                      "t_salida": t.iloc[k], "entrada": e, "stop": od.stop, "tp": od.tp, "motivo": motivo,
                      "stop_pct": od.riesgo / od.entrada * 100, "R": (bruto - costo) / od.riesgo})
        ultima = k
    return pd.DataFrame(filas, columns=["simbolo", "lado", "decidida", "t", "t_salida", "entrada", "stop",
                                        "tp", "motivo", "stop_pct", "R"])


def pf(r):
    perdidas = -r[r <= 0].sum()
    return r[r > 0].sum() / perdidas if perdidas > 0 else np.nan


def ic_pf(d, muestras=4000):
    """IC 95 % del PF remuestreando días enteros."""
    g = pd.DataFrame({"dia": d["t"].dt.date, "g": d["R"].clip(lower=0), "p": -d["R"].clip(upper=0)})
    g = g.groupby("dia")[["g", "p"]].sum().to_numpy()
    if len(g) < 10:
        return np.nan, np.nan
    s = g[np.random.default_rng(1).integers(0, len(g), (muestras, len(g)))].sum(axis=1)
    with np.errstate(divide="ignore"):
        return tuple(np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5]))
