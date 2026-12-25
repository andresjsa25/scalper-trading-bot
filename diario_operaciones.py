"""Diario: una fila por operación, con motivo, stop, costo, recorrido y resultado.

Sin claves ni API: log del bot, export unido (unir_exports.py), caché de velas del
bot (motivo) y velas públicas guardadas (recorrido). Escribe tres archivos que no
se mezclan: diario_bot.csv, diario_manual.csv y diario_incompletas.csv.

Uso: python diario_operaciones.py --export data/exports/unido.csv
"""
import argparse
import csv
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src"), os.path.join(ROOT, "src", "indicators")]
import diario_trades
import strategy_v10_bb_rsi_refined as v10
from causal import strategy_v1
from causal.datos import cargar, leer
from causal.swings import barridos, swings_en_linea
from causal.tiempo import a_fecha, aperturas, cierres
from indicators.liquidity import build_zigzag_swings, detect_liquidity_sweeps, find_raw_fractals

NO_RECONSTRUIBLE = "no reconstruible"
TOLERANCIA = 3e-4  # el log redondea precios y la caché cambia cuando cierra la vela
VELA = pd.Timedelta(minutes=15)
RE_ORDEN = re.compile(r"\[(\S+?)\].*\[ORDEN REAL ENVIADA\].* TP=(\S+) -> orderId=(\d+)")
RE_HORA = re.compile(r"^\[(\S+?)\]")


def horas_y_tp(lineas):
    """-> ({orderId: (hora de envío, tp)}, hora de la primera línea del log)"""
    out, primera = {}, None
    for ln in lineas:
        if primera is None and (m := RE_HORA.match(ln)):
            primera = pd.Timestamp(m[1])
        if m := RE_ORDEN.search(ln):
            out[m[3]] = (pd.Timestamp(m[1]), float(m[2]))
    return out, primera


def simbolo_de(par):
    return par.replace("-USDT", "/USDT:USDT")


def cerca(a, b):
    return abs(a / b - 1) <= TOLERANCIA


# --- motivo ---

def ordenes_v1_cache(dc, de):
    """Setups de V1 sobre la caché, arrancando como el bot: desde la apertura de la vela de 1h.

    Junta los barridos conocidos en su momento y los que ve el código del bot al recalcular.
    """
    fin, ap, ap15 = cierres(dc, "1h"), aperturas(dc), aperturas(de)
    del_bot = detect_liquidity_sweeps(dc, build_zigzag_swings(find_raw_fractals(dc)))
    vistos = {(i, s.tipo, s.precio) for i, s in barridos(dc, swings_en_linea(dc))}
    vistos |= {(int(x.pos), x.swing_type, x.level_price) for x in del_bot.itertuples()}
    eventos = [(int(np.searchsorted(ap15, ap[i])), tipo, precio, a_fecha(fin[i]))
               for i, tipo, precio in sorted(vistos) if ap[i] >= ap15[0]]
    se = swings_en_linea(de)
    niveles = {k: (np.array([s.pos for s in se if s.tipo == k]), np.array([s.precio for s in se if s.tipo == k]))
               for k in ("high", "low")}
    return strategy_v1.ordenes_desde_barridos("", de, eventos, niveles, 2.0)


def motivo_v1(op, ordenes, de):
    """FVG cuyo borde y stop coinciden con la orden enviada; y el barrido y CHoCH que llevan a él."""
    h, l = de["high"].to_numpy(), de["low"].to_numpy()
    borde, extremo, factor = (h, h, 1.001) if op["lado"] == "short" else (l, l, 0.999)
    fin = int(de["datetime"].searchsorted(op["t_orden"], side="right")) - 1
    fvg = next((k for k in range(fin, max(fin - 30, 1), -1)
                if cerca(borde[k], op["entrada_log"]) and cerca(extremo[k - 2] * factor, op["sl"])), None)
    if fvg is None:
        return NO_RECONSTRUIBLE
    hora = lambda t: t.strftime("%d-%m %H:%M")  # noqa: E731
    base = f"FVG {hora(de['datetime'].iloc[fvg])}"
    o = next((o for o in reversed(ordenes) if o.pos_decision == fvg and o.lado == op["lado"]), None)
    if o is None:
        return f"{base}; barrido y CHoCH {NO_RECONSTRUIBLE}s"
    que = "máximo" if op["lado"] == "short" else "mínimo"
    return (f"barrido de {que} {o.motivo['nivel']:g} (vela 1h cerrada {hora(o.motivo['t_barrido'])}); "
            f"CHoCH {hora(o.motivo['t_choch'] - VELA)}; {base}")


def motivo_v10(op, d1):
    """Vela de 1h con rebote en la banda, abierta en las 2 h previas a la orden."""
    lado, banda = ("bull", "bb_lower") if op["lado"] == "long" else ("bear", "bb_upper")
    x = d1[(d1["datetime"] <= op["t_orden"]) & (d1["datetime"] > op["t_orden"] - pd.Timedelta(hours=2.25))]
    x = x[x[f"bb_reclaim_{lado}"].eq(True) & ((x["close"] / op["entrada_log"] - 1).abs() < 0.003)]
    if x.empty:
        return NO_RECONSTRUIBLE
    f = x.iloc[-1]
    return (f"rebote en banda {'inferior' if lado == 'bull' else 'superior'} {f[banda]:g} "
            f"(vela 1h {f['datetime']:%d-%m %H:%M}); RSI 4h {f['rsi_4h']:.0f}")


def motivos_de(datos, simbolo, ops):
    """{orderId: motivo} de las operaciones del bot en un símbolo."""
    vivo, out = os.path.join(datos, "live"), {}
    try:
        por = {e: [o for o in ops if o["estrategia"] == e] for e in {o["estrategia"] for o in ops}}
        if por.get("v1_sniper"):
            de, dc = leer(vivo, simbolo, "15m"), leer(vivo, simbolo, "1h")
            ordenes = ordenes_v1_cache(dc, de)
            out |= {o["order_no"]: motivo_v1(o, ordenes, de) for o in por["v1_sniper"]}
        if por.get("v10_bb_rsi_refined"):
            _, d1 = v10.prepare(leer(vivo, simbolo, "4h"), leer(vivo, simbolo, "1h"))
            out |= {o["order_no"]: motivo_v10(o, d1) for o in por["v10_bb_rsi_refined"]}
    except FileNotFoundError:
        pass
    return {o["order_no"]: out.get(o["order_no"], NO_RECONSTRUIBLE) for o in ops}


# --- recorrido ---

def recorrido(df, lado, entrada, t_ent, t_sal):
    """Máximo a favor y en contra, en % de la entrada, y si alguno cae en la vela de entrada o salida."""
    a, b = (int(df["datetime"].searchsorted(t, side="right")) - 1 for t in (t_ent, t_sal))
    if a < 0 or t_sal >= df["datetime"].iloc[-1] + VELA or t_ent >= df["datetime"].iloc[a] + VELA:
        return None  # faltan velas
    h, l = df["high"].to_numpy()[a:b + 1], df["low"].to_numpy()[a:b + 1]
    favor, contra = (h - entrada, entrada - l) if lado == "long" else (entrada - l, h - entrada)
    bordes = {0, len(h) - 1}
    aprox = int(np.argmax(favor)) in bordes or int(np.argmax(contra)) in bordes
    return max(favor.max(), 0) / entrada * 100, max(contra.max(), 0) / entrada * 100, aprox


# --- armado ---

def armar(filas_export, lineas_log):
    """Operaciones con datos del log. `origen`: bot / manual / dudoso (antes de que exista el log)."""
    ordenes = diario_trades.parsear_log(lineas_log)
    envios, primera = horas_y_tp(lineas_log)
    fills = diario_trades.leer_export(filas_export)
    ops = diario_trades.armar_trades(fills, ordenes)
    for o in ops:
        o["t_ent"] = pd.Timestamp(o["t_entrada_utc"], tz="UTC")
        o["t_sal"] = pd.Timestamp(o["t_salida_utc"], tz="UTC") if o["t_salida_utc"] else None
        del_bot = o["order_no"] in ordenes
        o["origen"] = "bot" if del_bot else ("dudoso" if primera is not None and o["t_ent"] < primera else "manual")
        o["entrada_log"] = ordenes[o["order_no"]]["entry"] if del_bot else None
        o["sl"] = ordenes[o["order_no"]]["sl"] if del_bot else None
        o["t_orden"], o["tp"] = envios.get(o["order_no"], (None, None))
        propios = [f for f in fills if (f["pair"], f["lado"]) == (o["pair"], o["lado"]) and f["t"] >= o["t_ent"]
                   and (o["estado"] == "abierta" or f["t"] <= o["t_sal"])]
        o["cerrada_qty"] = sum(f["qty"] for f in propios if not f["abre"])
        o["mezcla"] = len({f["oid"] in ordenes for f in propios if f["abre"]}) > 1
    return ops


def causa_incompleta(o):
    falta = o["cantidad"] - o["cerrada_qty"]
    if o["cerrada_qty"] == 0:
        return "el export no trae ningún cierre"
    return f"el export trae cierres por {o['cerrada_qty']:g} de {o['cantidad']:g} (faltan {falta:g})"


def fila(o, motivo, rec):
    riesgo = abs(o["entrada_log"] - o["sl"]) if o["sl"] else None
    entrada = o["precio_entrada"]
    arg = o["t_ent"] - pd.Timedelta(hours=3)
    r = {
        "estrategia": o["estrategia"] if o["origen"] == "bot" else "manual", "motivo": motivo,
        "entrada_utc": o["t_entrada_utc"], "entrada_argentina": arg.strftime("%Y-%m-%d %H:%M:%S"),
        "salida_utc": o["t_salida_utc"], "par": o["pair"], "lado": o["lado"], "precio_entrada": entrada,
        "stop_pct": round(riesgo / o["entrada_log"] * 100, 3) if riesgo else "",
        "comision_sobre_riesgo": round(-o["fees"] / (o["cantidad"] * riesgo), 3) if riesgo else "",
        "max_favor_pct": "", "max_contra_pct": "", "max_favor_R": "", "max_contra_R": "", "maximos": "sin velas",
        "R": o["R"], "neto_usdt": o["neto"], "order_no": o["order_no"],
    }
    if rec:
        favor, contra, aprox = rec
        r |= {"max_favor_pct": round(favor, 3), "max_contra_pct": round(contra, 3),
              "maximos": "aproximado" if aprox else "ok"}
        if riesgo:
            por_r = entrada / 100 / riesgo
            r |= {"max_favor_R": round(favor * por_r, 2), "max_contra_R": round(contra * por_r, 2)}
    if o["origen"] != "bot":
        r |= {"tipo_orden": o["tipo_orden"], "origen": "dudoso" if o["origen"] == "dudoso" else "manual"}
    r["nota"] = "incluye aperturas del bot y manuales" if o["mezcla"] else ""
    return r


def escribir(ruta, filas):
    if os.path.exists(ruta) and "manual" in os.path.basename(ruta):  # no perder los motivos completados a mano
        with open(ruta, encoding="utf-8-sig", newline="") as f:
            previos = {r["order_no"]: r["motivo"] for r in csv.DictReader(f)}
        for r in filas:
            r["motivo"] = previos.get(r["order_no"], "") or r["motivo"]
    with open(ruta + ".tmp", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]) if filas else ["order_no"])
        w.writeheader()
        w.writerows(filas)
    os.replace(ruta + ".tmp", ruta)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--export", required=True)
    ap.add_argument("--datos", default=os.path.join(ROOT, "data"))
    ap.add_argument("--log", default=os.path.join(ROOT, "logs", "live_trading_log.txt"))
    ap.add_argument("--salida", default=os.path.join(ROOT, "results", "live_trading", "diario"))
    ap.add_argument("--procesos", type=int, default=3)
    a = ap.parse_args(argv)
    with open(a.log, encoding="utf-8", errors="replace") as f:
        lineas = f.read().splitlines()
    with open(a.export, encoding="utf-8-sig", newline="") as f:
        ops = armar(list(csv.DictReader(f)), lineas)

    por_simbolo = {}
    for o in ops:
        if o["origen"] == "bot":
            por_simbolo.setdefault(simbolo_de(o["pair"]), []).append(o)
    motivos = {}
    with ProcessPoolExecutor(a.procesos) as ex:
        for t in [ex.submit(motivos_de, a.datos, s, x) for s, x in por_simbolo.items()]:
            motivos |= t.result()

    velas, bot, manual, incompletas = {}, [], [], []
    for o in ops:
        s = simbolo_de(o["pair"])
        if s not in velas:
            try:
                velas[s] = cargar(a.datos, s, "15m")
            except FileNotFoundError:
                velas[s] = None
        completa = o["estado"] == "cerrada"
        rec = recorrido(velas[s], o["lado"], o["precio_entrada"], o["t_ent"], o["t_sal"]) \
            if completa and velas[s] is not None else None
        r = fila(o, motivos.get(o["order_no"], ""), rec)
        if not completa:
            incompletas.append({"origen": o["origen"], "causa": causa_incompleta(o), **{k: r[k] for k in (
                "estrategia", "motivo", "entrada_utc", "par", "lado", "precio_entrada", "stop_pct", "neto_usdt",
                "order_no")}})
        else:
            (bot if o["origen"] == "bot" else manual).append(r)
    os.makedirs(a.salida, exist_ok=True)
    for nombre, filas in (("bot", bot), ("manual", manual), ("incompletas", incompletas)):
        escribir(os.path.join(a.salida, f"diario_{nombre}.csv"), filas)
    sin = sum(r["motivo"] == NO_RECONSTRUIBLE for r in bot)
    print(f"Bot: {len(bot)} cerradas ({len(bot) - sin} con motivo, {sin} no reconstruibles). "
          f"Manuales: {len(manual)}. Incompletas: {len(incompletas)}. En {a.salida}")


if __name__ == "__main__":
    main()
