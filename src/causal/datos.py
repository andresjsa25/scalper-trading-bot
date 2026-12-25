"""Carga de velas y configuración en vivo, sin claves y sin importar el bot."""
import ast
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CORTE = pd.Timestamp("2026-10-03", tz="UTC")  # hasta acá el snapshot; después, el archivo


def _config_en_vivo():
    """Lee los diccionarios de run_live_trading.py como texto: importarlo cargaría live_trading."""
    out = {}
    with open(os.path.join(ROOT, "run_live_trading.py"), encoding="utf-8") as f:
        arbol = ast.parse(f.read())
    for n in arbol.body:
        if isinstance(n, ast.Assign) and n.targets[0].id in ("V1_LIVE_CONFIG", "V10_LIVE_CONFIG", "_V1_STOCK_LIKE"):
            out[n.targets[0].id] = ast.literal_eval(n.value)
    return out


_C = _config_en_vivo()
CONFIG_V1, CONFIG_V10, TIPO_ACCION = _C["V1_LIVE_CONFIG"], _C["V10_LIVE_CONFIG"], _C["_V1_STOCK_LIKE"]
SIMBOLOS_V1, SIMBOLOS_V10 = list(CONFIG_V1), list(CONFIG_V10)


def nombre_archivo(simbolo, tf):
    return f"{simbolo.replace('/', '_').replace(':', '_')}_{tf}.csv"


def leer(carpeta, simbolo, tf):
    df = pd.read_csv(os.path.join(carpeta, nombre_archivo(simbolo, tf)))
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
    return df.drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)


def cargar(datos, simbolo, tf):
    """Snapshot hasta CORTE y archivo de velas públicas después (5m: data/ y archivo)."""
    base = datos if tf == "5m" else os.path.join(datos, "backtest_snapshot")
    df = leer(base, simbolo, tf)
    archivo = os.path.join(datos, "archivo_velas")
    if not os.path.exists(os.path.join(archivo, nombre_archivo(simbolo, tf))):
        return df
    corte = df["datetime"].max() + pd.Timedelta(minutes=1) if tf == "5m" else CORTE
    nuevo = leer(archivo, simbolo, tf)
    return pd.concat([df[df["datetime"] < corte], nuevo[nuevo["datetime"] >= corte]], ignore_index=True)


def en_ventana_v1(simbolo, t):
    """Ventanas actuales del bot: 13:30-16 UTC; cripto y commodities también 21-24."""
    m = t.hour * 60 + t.minute
    return 810 <= m < 960 or (simbolo not in TIPO_ACCION and 1260 <= m < 1440)


def en_ventana_v10(t):
    """Londres, 8:00-13:30 UTC, sobre la hora de entrada."""
    return 480 <= t.hour * 60 + t.minute < 810
