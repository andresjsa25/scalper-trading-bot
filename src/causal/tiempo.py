"""Una vela vale recién cuando cierra (apertura + duración).

`ultima_cerrada` es la única función que relaciona temporalidades: todas las
estrategias de `src/causal/` pasan por acá.
"""
import numpy as np
import pandas as pd

MINUTOS = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}
NS_MINUTO = 60 * 10**9


def aperturas(df):
    """Hora de apertura de cada vela, en ns UTC."""
    return pd.DatetimeIndex(df["datetime"]).as_unit("ns").asi8


def cierres(df, tf):
    return aperturas(df) + MINUTOS[tf] * NS_MINUTO


def ultima_cerrada(df, tf, instantes):
    """Posición de la última vela de df ya cerrada en cada instante (ns); -1 si no hay."""
    return np.searchsorted(cierres(df, tf), instantes, side="right") - 1


def primera_que_cierra(df, tf, instantes):
    """Posición de la primera vela que cierra en cada instante o después.

    Si los datos empiezan después del instante devuelve len(df): sin las velas
    de ese momento no se puede saber qué pasó, y no se arranca desde la primera.
    """
    instantes = np.asarray(instantes)
    if len(df) == 0:
        return np.zeros(instantes.shape, int)
    return np.where(aperturas(df[:1])[0] >= instantes, len(df), ultima_cerrada(df, tf, instantes - 1) + 1)


def primera_que_abre(df, tf, instantes):
    """Posición de la primera vela que abre en cada instante o después."""
    return primera_que_cierra(df, tf, np.asarray(instantes) + MINUTOS[tf] * NS_MINUTO)


def pegar_cerradas(df_menor, tf_menor, df_mayor, tf_mayor, columnas):
    """Agrega a df_menor las columnas de la última vela mayor cerrada al cierre de cada vela menor."""
    pos = ultima_cerrada(df_mayor, tf_mayor, cierres(df_menor, tf_menor))
    valores = df_mayor[list(columnas)].iloc[np.maximum(pos, 0)].reset_index(drop=True)
    valores = valores.astype(object).where(pd.Series(pos >= 0), np.nan).infer_objects()
    out = df_menor.reset_index(drop=True).copy()
    for origen, destino in columnas.items():
        out[destino] = valores[origen]
    return out


def a_fecha(ns):
    return pd.Timestamp(int(ns), tz="UTC")
