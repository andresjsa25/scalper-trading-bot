"""Compara lo operado en vivo por V1 con la simulación, por horario y ancho de stop.

Cuatro columnas: real, backtest viejo, corregido, y corregido con las restricciones
de la cuenta (saldo del log en cada momento, riesgo por operación y mínimos de
BingX). Usa datos de la cuenta: escribe solo en results/live_trading/ (ignorado).

Uso: python comparar_real.py   (después de diario_operaciones.py)
"""
import argparse
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src"), os.path.join(ROOT, "src", "indicators")]
import config
from causal.datos import CONFIG_V1, cargar
from causal.simulador import simular
from run_remedicion import v1_por_pasos

DESDE = pd.Timestamp("2026-10-04", tz="UTC")  # primer día con las ventanas actuales
RIESGO, TOPE_USD = 0.02, 5.0                  # LIVE_RISK_PCT y MAX_RISK_USDT_PER_TRADE del bot
MINIMO_CASOS = 30
FRANJAS = {"10:30 a 13": (810, 960), "18 a 21": (1260, 1440)}  # hora argentina -> minutos UTC
STOPS = [0, 0.3, 0.5, 0.7, 1, np.inf]
NOMBRES_STOP = ["hasta 0,3 %", "0,3 a 0,5 %", "0,5 a 0,7 %", "0,7 a 1 %", "más de 1 %"]

RE_SALDO = re.compile(r"^\[(\S+?)\] Capital libre en cuenta: \$([\d.]+)")
RE_MINIMO = re.compile(r"\[salteada\] (\S+): .*min_amount=([\d.e-]+), min_cost=\$([\d.]+)")


def leer_log(lineas):
    """-> (saldo libre por momento, {símbolo: (cantidad mínima, costo mínimo)})"""
    saldos, minimos = [], {}
    for ln in lineas:
        if m := RE_SALDO.search(ln):
            saldos.append((pd.Timestamp(m[1]), float(m[2])))
        elif m := RE_MINIMO.search(ln):
            minimos[m[1]] = (float(m[2]), float(m[3]))
    return pd.Series(dict(saldos)).sort_index(), minimos


def entra_en_la_cuenta(orden, saldos, minimos, costo_minimo):
    """Si con el saldo libre de ese momento el bot habría podido mandar la orden."""
    i = saldos.index.searchsorted(orden.decidida, side="right") - 1
    if i < 0:
        return False
    libre = saldos.iloc[i]
    cantidad = min(libre * RIESGO, TOPE_USD) / orden.riesgo
    costo = cantidad * orden.entrada
    cant_min, costo_min = minimos.get(orden.simbolo, (0, costo_minimo))
    return cantidad >= cant_min and costo >= costo_min and costo / config.LEVERAGE <= libre


def simular_simbolo(datos, simbolo, saldos, minimos):
    v = {tf: cargar(datos, simbolo, tf) for tf in ("1h", "15m")}
    pasos = list(v1_por_pasos(simbolo, v, CONFIG_V1[simbolo]).values())
    viejo, corregido = ([f for f in x if f.t >= DESDE] for x in (pasos[0], pasos[-1]))
    costo_minimo = max((c for _, c in minimos.values()), default=0)
    posibles = [f for f in corregido if entra_en_la_cuenta(f.orden, saldos, minimos, costo_minimo)]
    return [simular(f, v["15m"]).assign(fuente=n) for n, f in
            (("viejo", viejo), ("corregido", corregido), ("corregido con la cuenta real", posibles))]


def franja(t):
    m = t.hour * 60 + t.minute
    return next((k for k, (a, b) in FRANJAS.items() if a <= m < b), "fuera de ventana")


def celda(r, completa=False):
    if not completa and len(r) < MINIMO_CASOS:
        return f"{len(r)} · insuficiente"
    return f"{len(r)} · {r.mean():+.2f}" if len(r) else "0"


def cruzar(d, por, completa=False):
    fuentes = ["real", "viejo", "corregido", "corregido con la cuenta real"]
    g = {(k, f): x["R"] for (k, f), x in d.groupby([por, "fuente"], observed=True)}
    filas = [k for k in [*FRANJAS, "fuera de ventana", *NOMBRES_STOP] if any((k, f) in g for f in fuentes)]
    vacio = pd.Series(dtype=float)
    return pd.DataFrame([[celda(g.get((k, f), vacio), completa) for f in fuentes] for k in filas],
                        index=pd.Index(filas, name=por), columns=fuentes)


def ic_media(r, n=4000):
    m = r.to_numpy()[np.random.default_rng(1).integers(0, len(r), (n, len(r)))].mean(axis=1)
    return np.percentile(m, [2.5, 97.5])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--datos", default=os.path.join(ROOT, "data"))
    ap.add_argument("--log", default=os.path.join(ROOT, "logs", "live_trading_log.txt"))
    ap.add_argument("--diario", default=os.path.join(ROOT, "results", "live_trading", "diario"))
    ap.add_argument("--procesos", type=int, default=4)
    a = ap.parse_args(argv)
    with open(a.log, encoding="utf-8", errors="replace") as f:
        saldos, minimos = leer_log(f)
    real = pd.read_csv(os.path.join(a.diario, "diario_bot.csv"), encoding="utf-8-sig")
    real = real[real["estrategia"] == "v1_sniper"]
    real = pd.DataFrame({"simbolo": real["par"], "t": pd.to_datetime(real["entrada_utc"], utc=True), "R": real["R"],
                         "stop_pct": real["stop_pct"], "lado": real["lado"], "fuente": "real"})
    with ProcessPoolExecutor(a.procesos) as ex:
        partes = [t.result() for t in [ex.submit(simular_simbolo, a.datos, s, saldos, minimos) for s in CONFIG_V1]]
    d = pd.concat([real[real["t"] >= DESDE], *[x for p in partes for x in p if len(x)]], ignore_index=True)
    d["horario"] = d["t"].map(franja)
    d["ancho del stop"] = pd.cut(d["stop_pct"], STOPS, labels=NOMBRES_STOP).astype(str)
    d.to_csv(os.path.join(a.diario, "comparacion_operaciones.csv"), index=False)

    partes = [f"V1 desde {DESDE:%Y-%m-%d}. Cada celda: operaciones · R medio neto."]
    for por in ("horario", "ancho del stop"):
        partes += [f"\n## Por {por} (menos de {MINIMO_CASOS} casos: insuficiente)\n", cruzar(d, por).to_string()]
    partes += ["\n## Los mismos números sin ocultar las celdas chicas (orientativo)\n",
               cruzar(d, "horario", True).to_string(), "", cruzar(d, "ancho del stop", True).to_string(),
               "\n## 18 a 21: R medio e IC 95 % por fuente\n"]
    for fuente, g in d[d["horario"] == "18 a 21"].groupby("fuente", sort=False):
        bajo, alto = ic_media(g["R"])
        partes.append(f"{fuente:<30}{len(g):>4}  {g['R'].mean():+.2f}  ({bajo:+.2f} a {alto:+.2f})")
    texto = "\n".join(partes)
    with open(os.path.join(a.diario, "comparacion.txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(texto)


if __name__ == "__main__":
    main()
