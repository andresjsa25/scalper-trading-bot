"""Vuelve a medir todas las estrategias, con el código viejo y con el corregido.

Mismos datos, parámetros, costos y simulador para las dos versiones. No recalibra
nada. Escribe tablas agregadas en results/causal/.

Uso: python run_remedicion.py [--datos data]
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from unittest import mock

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src"), os.path.join(ROOT, "src", "indicators")]
import config
import strategy_sanchezzfx
import strategy_v1_sniper
import strategy_v2_liquidity_swift
import strategy_v3_crt
import strategy_v4_breakout_continuation
import strategy_v5_fib_pullback
import strategy_v6_orderflow_proxy
import strategy_v7_confluence
import strategy_v8_rsi_confluence
import strategy_v9_bb_rsi_confluence
import strategy_v10_bb_rsi_refined
from causal import (scan_confluencias, strategy_sanchezzfx as c_sz, strategy_v1, strategy_v2, strategy_v3,
                    strategy_v4, strategy_v5, strategy_v6, strategy_v7, strategy_v8, strategy_v9, strategy_v10)
from causal.datos import CONFIG_V1, CONFIG_V10, cargar, en_ventana_v1, en_ventana_v10
from causal.ordenes import Orden
from causal.simulador import Llenado, ic_pf, llenar, pf, simular
from causal.tiempo import a_fecha, cierres, primera_que_cierra

INICIO = pd.Timestamp("2025-11-23", tz="UTC")
PERIODOS = {"P1 nov-mar": ("2025-11-23", "2026-03-08"), "P2 mar-jun": ("2026-03-08", "2026-06-20"),
            "P3 jun-oct": ("2026-06-20", "2026-10-03"), "hasta 2-oct": ("2025-11-23", "2026-10-03"),
            "nuevo 3-oct a 24-dic": ("2026-10-03", "2026-12-25")}
STOP_CANDIDATA = 0.7
SIMBOLOS_V6 = ["NCSKAMZN2USD/USDT:USDT", "NCSISP5002USD/USDT:USDT", "HYPE/USDT:USDT", "BNB/USDT:USDT",
               "ETH/USDT:USDT", "NCSINASDAQ1002USD/USDT:USDT"]
SIMBOLOS_5M = ["NCCOXAG2USD/USDT:USDT", "NCSISP5002USD/USDT:USDT", "NCSINASDAQ1002USD/USDT:USDT",
               "NCCO1OILBRENT2USD/USDT:USDT", "XAUT/USDT:USDT", "NCSKAMZN2USD/USDT:USDT", "ADA/USDT:USDT",
               "BNB/USDT:USDT", "NCSKAAPL2USD/USDT:USDT", "ETH/USDT:USDT", "HYPE/USDT:USDT", "SOL/USDT:USDT",
               "BTC/USDT:USDT"]


def de_setups(setups, tf="15m"):
    """Setups del código viejo, llenados donde ese código decía."""
    out = []
    for s in setups:
        tipo = "limite" if s.is_limit else "mercado"
        o = Orden(s.symbol, s.strategy, s.direction, tipo, s.signal_bar_pos, s.signal_datetime,
                  s.entry_price_target, s.stop_price, s.take_profit_price,
                  velas_max=s.valid_until_pos - s.signal_bar_pos + (0 if s.is_limit else 1))
        out.append(Llenado(o, s.signal_bar_pos, s.signal_datetime, s.entry_price_target))
    return out


def simular_ambas(caso, version, llenados, df, apal=None, stop_desde=0):
    partes = []
    for salida, venc in (("SL/TP", False), ("con vencimiento", True)):
        d = simular([f for f in llenados if f.t >= INICIO], df, apal, venc, stop_desde)
        partes.append(d.assign(caso=caso, version=version, salida=salida))
    return partes


# --- V1 ---

def v1_por_pasos(simbolo, v, cfg):
    """Llenados de V1 sumando una corrección por vez."""
    dc, de = v["1h"], v["15m"]
    config.TP_RR_RATIO = rr = cfg["tp_rr_ratio"]
    args = cfg["percentile"], cfg["use_trend_filter"]
    dcp, barr, _, sw = preparado = strategy_v1_sniper.prepare(dc, de, cfg["percentile"])
    niveles = {k: tuple(sw[sw["type"] == k].sort_values("pos")[c].to_numpy() for c in ("pos", "price"))
               for k in ("high", "low")}
    fin = cierres(dc, "1h")
    al_cierre = primera_que_cierra(de, "15m", fin)
    ev = {"apertura": [], "cierre": []}
    for r in barr.sort_values("pos").itertuples():
        if cfg["use_trend_filter"] and dcp["trend_bias"].iloc[r.pos] != ("down" if r.swing_type == "high" else "up"):
            continue
        ini = {"apertura": int(de["datetime"].searchsorted(dc["datetime"].iloc[r.pos])),
               "cierre": al_cierre[r.pos]}
        for k in ev:
            if ini[k] < len(de):
                ev[k].append((ini[k], r.swing_type, r.level_price, a_fecha(fin[r.pos])))
    ventana = lambda t: en_ventana_v1(simbolo, t)  # noqa: E731
    con = {a: strategy_v1.permiso(de, cfg["ema_filter"], atraso=a) for a in (0, 1)}
    with mock.patch.object(strategy_v1_sniper, "prepare", return_value=preparado):  # tarda; no repetirlo
        viejos = de_setups(strategy_v1_sniper.generate_setups(simbolo, dc, de, *args, False, None))
    apertura = strategy_v1.ordenes_desde_barridos(simbolo, de, ev["apertura"], niveles, rr)
    cierre = strategy_v1.ordenes_desde_barridos(simbolo, de, ev["cierre"], niveles, rr)
    nuevas = strategy_v1.generar_ordenes(simbolo, v, **cfg)
    return {
        "0. Código viejo": [f for f in viejos if ventana(f.t) and con[0][f.orden.lado][f.pos]],
        "1. + llenado desde la vela siguiente": llenar(apertura, de, con[0], ventana),
        "2. + EMA10/T-Theory de la vela anterior": llenar(apertura, de, con[1], ventana),
        "3. + barrido usado al cierre de 1h": llenar(cierre, de, con[1], ventana),
        "4. + swings y percentil en línea": llenar(nuevas, de, con[1], ventana),
    }


def medir_v1(datos, simbolo):
    cfg = CONFIG_V1[simbolo]
    v = {tf: cargar(datos, simbolo, tf) for tf in ("1h", "15m")}
    pasos = v1_por_pasos(simbolo, v, cfg)
    out = [d for k, f in pasos.items() for d in simular_ambas("V1 paso a paso", k, f, v["15m"])]
    nombres = list(pasos)
    for version, k in (("antes", nombres[0]), ("después", nombres[-1])):
        out += simular_ambas("V1 en vivo", version, pasos[k], v["15m"])
        ancho = [f for f in pasos[k] if f.orden.riesgo / f.orden.entrada * 100 >= STOP_CANDIDATA]
        out += simular_ambas("V1 stop >= 0,7 % (candidata)", version, ancho, v["15m"])
    return out


# --- las demás ---

def medir_resto(datos, simbolo):
    out, v = [], {}

    def velas(*tfs):
        for tf in tfs:
            if tf not in v:
                v[tf] = cargar(datos, simbolo, tf)
        return [v[tf] for tf in tfs]

    def comparar(caso, setups, modulo, cfg, stop_desde=1, apal=None, ventana=None, ventana_vieja=None):
        velas(*modulo.TEMPORALIDADES)
        df = v[modulo.TF_ENTRADA]
        viejos = [f for f in de_setups(setups) if ventana_vieja is None or ventana_vieja(f.t)]
        out.extend(simular_ambas(caso, "antes", viejos, df, apal, stop_desde))
        nuevos = llenar(modulo.generar_ordenes(simbolo, v, **cfg), df, ventana=ventana)
        out.extend(simular_ambas(caso, "después", nuevos, df, apal))

    config.TP_RR_RATIO = 2.0
    if simbolo in CONFIG_V1:
        d4, d1, d15 = velas("4h", "1h", "15m")
        comparar("V2", strategy_v2_liquidity_swift.generate_setups(simbolo, d1, d15), strategy_v2, {})
        comparar("V3", strategy_v3_crt.generate_setups(simbolo, d1, d15), strategy_v3, {})
        comparar("V4", strategy_v4_breakout_continuation.generate_setups(simbolo, d1, d15), strategy_v4, {})
        for rr in (0, 1.5):
            comparar(f"V5 R:R mínimo {rr}", strategy_v5_fib_pullback.generate_setups(simbolo, d4, d1, 0, rr),
                     strategy_v5, {"rr_minimo": rr}, stop_desde=0, apal=strategy_v5.APALANCAMIENTO)
        for rr in (2.5,):
            comparar(f"V7 R:R {rr}", strategy_v7_confluence.generate_setups(simbolo, d4, d1, d15, rr), strategy_v7,
                     {"rr": rr})
        for modo in ("pullback", "reversal"):
            comparar(f"V8 {modo}", strategy_v8_rsi_confluence.generate_setups(simbolo, d4, d1, mode=modo),
                     strategy_v8, {"mode": modo})
        for rr in (1.5, 2.0):
            comparar(f"V9 R:R {rr}", strategy_v9_bb_rsi_confluence.generate_setups(simbolo, d4, d1, rr), strategy_v9,
                     {"rr": rr})
    if simbolo in CONFIG_V10:
        d4, d1 = velas("4h", "1h")
        cfg, hora = CONFIG_V10[simbolo], pd.Timedelta(hours=1)
        viejos = strategy_v10_bb_rsi_refined.generate_setups(simbolo, d4, d1, **cfg)
        comparar("V10 todas las ventanas", viejos, strategy_v10, cfg)
        comparar("V10 Londres (en vivo)", viejos, strategy_v10, cfg, ventana=en_ventana_v10,
                 ventana_vieja=lambda t: en_ventana_v10(t + hora))
    if simbolo in SIMBOLOS_V6:
        d5, = velas("5m")
        comparar("V6", strategy_v6_orderflow_proxy.generate_setups(simbolo, d5), strategy_v6, {})
    if simbolo in SIMBOLOS_5M:
        d4, d1, d5 = velas("4h", "1h", "5m")
        for nivel in strategy_sanchezzfx.LEVEL_TYPES:
            comparar(f"SANCHEZZFX {nivel} R:R 2", strategy_sanchezzfx.generate_setups(simbolo, d4, d1, d5, nivel, 2.0),
                     c_sz, {"nivel": nivel, "rr": 2.0})
    return out


def medir_scan(datos, simbolo):
    d4, d1 = cargar(datos, simbolo, "4h"), cargar(datos, simbolo, "1h")
    return [scan_confluencias.acierto(simbolo, d4, d1, c).assign(version=n)
            for c, n in ((False, "antes"), (True, "después"))]


# --- tablas ---

def tabla(d):
    filas = []
    for (caso, version, salida), g in d.groupby(["caso", "version", "salida"], sort=False):
        for periodo, (a, b) in PERIODOS.items():
            x = g[(g["t"] >= pd.Timestamp(a, tz="UTC")) & (g["t"] < pd.Timestamp(b, tz="UTC"))]
            bajo, alto = ic_pf(x) if len(x) else (np.nan, np.nan)
            filas.append({"caso": caso, "version": version, "salida": salida, "periodo": periodo, "trades": len(x),
                          "R_medio": x["R"].mean(), "PF": pf(x["R"]), "PF_ic_bajo": bajo, "PF_ic_alto": alto,
                          "acierto_pct": (x["R"] > 0).mean() * 100, "stop_mediano_pct": x["stop_pct"].median()})
    return pd.DataFrame(filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--datos", default=os.path.join(ROOT, "data"))
    ap.add_argument("--procesos", type=int, default=4)
    a = ap.parse_args()
    simbolos = list(dict.fromkeys([*CONFIG_V1, *SIMBOLOS_V6, *SIMBOLOS_5M]))
    with ProcessPoolExecutor(a.procesos) as ex:
        tareas = [ex.submit(medir_resto, a.datos, s) for s in simbolos] + [ex.submit(medir_v1, a.datos, s) for s in CONFIG_V1]
        scan = [ex.submit(medir_scan, a.datos, s) for s in config.SYMBOLS]
        trades = pd.concat([d for t in tareas for d in t.result() if len(d)], ignore_index=True)
        aciertos = pd.concat([d for t in scan for d in t.result()], ignore_index=True)
    destino = os.path.join(ROOT, "results", "causal")
    os.makedirs(destino, exist_ok=True)
    t = tabla(trades).sort_values(["caso", "salida", "version"], kind="stable")
    es_paso = t["caso"] == "V1 paso a paso"
    t[~es_paso].round(3).to_csv(os.path.join(destino, "remedicion.csv"), index=False)
    t[es_paso].drop(columns="caso").rename(columns={"version": "paso"}).round(3).to_csv(
        os.path.join(destino, "v1_paso_a_paso.csv"), index=False)
    s = pd.concat([scan_confluencias.resumir(g).assign(version=n) for n, g in aciertos.groupby("version")])
    s.round(3).to_csv(os.path.join(destino, "scan_confluencias.csv"), index=False)
    for salida in ("SL/TP", "con vencimiento"):
        print(f"\n== {salida}")
        x = t[(t["salida"] == salida) & t["periodo"].isin(["hasta 2-oct", "nuevo 3-oct a 24-dic"])]
        print(x.drop(columns=["salida", "acierto_pct"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
