"""Guarda velas públicas de BingX en <datos>/archivo_velas, sin claves.

La API solo devuelve unos 100 días de 15m: lo que no se guarda se pierde. Cada
corrida agrega las velas cerradas que falten y nunca cambia una ya guardada.

Uso: python archivar_velas.py [--datos data] [--tf 15m 1h 4h] [--simbolos ...]
"""
import argparse
import os
import sys
import time

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
from causal.datos import SIMBOLOS_V1, nombre_archivo
from causal.tiempo import MINUTOS

COLUMNAS = ["timestamp", "open", "high", "low", "close", "volume"]
DIAS_ATRAS = 115
VELAS_POR_PEDIDO = 1000


def unir(guardadas, nuevas, tf, ahora_ms):
    """Une por timestamp. Descarta velas sin cerrar; en repetidas vale la guardada."""
    nuevas = nuevas[nuevas["timestamp"] + MINUTOS[tf] * 60_000 <= ahora_ms]
    todo = pd.concat([guardadas, nuevas], ignore_index=True)
    todo = todo.drop_duplicates("timestamp", keep="first").sort_values("timestamp")
    return todo.reset_index(drop=True)[COLUMNAS]


def bajar(ex, simbolo, tf, desde, hasta):
    paso = MINUTOS[tf] * 60_000
    filas, t, fallos = [], desde, 0
    while t < hasta:
        try:
            filas += ex.fetch_ohlcv(simbolo, tf, since=int(t), limit=VELAS_POR_PEDIDO,
                                    params={"until": int(min(t + paso * (VELAS_POR_PEDIDO - 1), hasta))})
            t += paso * (VELAS_POR_PEDIDO - 1)
            fallos = 0
            time.sleep(0.6)
        except Exception as e:
            fallos += 1
            if fallos > 8:
                raise RuntimeError(f"{simbolo} {tf}: la API falló 8 veces seguidas ({e})") from e
            time.sleep(6)  # límite de pedidos de BingX
    return pd.DataFrame(filas, columns=COLUMNAS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--datos", default=os.path.join(ROOT, "data"))
    ap.add_argument("--tf", nargs="+", default=["15m", "1h", "4h"], choices=list(MINUTOS))
    ap.add_argument("--simbolos", nargs="+", default=SIMBOLOS_V1)
    a = ap.parse_args()

    import ccxt
    ex = ccxt.bingx({"options": {"defaultType": "swap"}, "enableRateLimit": True})
    ex.load_markets()
    destino = os.path.join(a.datos, "archivo_velas")
    os.makedirs(destino, exist_ok=True)
    errores = 0
    for simbolo in a.simbolos:
        for tf in a.tf:
            ruta = os.path.join(destino, nombre_archivo(simbolo, tf))
            guardadas = pd.read_csv(ruta)[COLUMNAS] if os.path.exists(ruta) else pd.DataFrame(columns=COLUMNAS)
            ahora = ex.milliseconds()
            desde = ahora - DIAS_ATRAS * 86_400_000
            if len(guardadas):
                desde = max(desde, int(guardadas["timestamp"].max()) + 1)
            try:
                nuevas = bajar(ex, simbolo, tf, desde, ahora)
            except RuntimeError as e:
                print(f"[!] {e}", flush=True)
                errores += 1
                continue
            todo = unir(guardadas, nuevas, tf, ahora) if len(guardadas) else unir(nuevas, nuevas, tf, ahora)
            todo.insert(1, "datetime", pd.to_datetime(todo["timestamp"], unit="ms", utc=True))
            todo.to_csv(ruta + ".tmp", index=False)
            os.replace(ruta + ".tmp", ruta)
            print(f"{simbolo} {tf}: +{len(todo) - len(guardadas)}, total {len(todo)}, "
                  f"{todo['datetime'].min()} a {todo['datetime'].max()}", flush=True)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
