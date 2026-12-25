"""Ninguna estrategia de src/causal/ puede usar datos que todavía no existían.

Se comprueba de tres maneras: (1) recortar las velas en un momento da las mismas
órdenes que se habían decidido hasta ahí, ni una más ni una menos; (2) cambiar
todo lo posterior tampoco las cambia; (3) el llenado es posterior a la decisión.
La (3) hace falta aparte: en el error de V1 el precio y el llenado salían de la
misma vela, y recortar no lo detecta.
"""
import glob
import os

import numpy as np
import pandas as pd
import pytest
from causal_sinteticos import REGISTRO, ROOT, velas_sinteticas

import strategy_v1_sniper
import strategy_v10_bb_rsi_refined
from causal import strategy_v1
from causal.desde_original import ordenes_de_setups
from causal.simulador import Llenado, llenar
from causal.tiempo import MINUTOS
from indicators.patterns import detect_fvg

TODAS = velas_sinteticas(150)


def primeros(dias):
    fin = TODAS["5m"]["datetime"][0] + pd.Timedelta(days=dias)
    return {tf: df[df["datetime"] < fin].reset_index(drop=True) for tf, df in TODAS.items()}


VELAS = primeros(60)
# Días de velas y cantidad de cortes: las de 1h son rápidas y dan pocas señales; las de 5m, al revés.
TAMANO = {"5m": (25, 3), "15m": (60, 4), "1h": (150, 12)}
CASOS = [(n, i) for n, (_, cfgs) in REGISTRO.items() for i in range(len(cfgs))]


def cerradas_hasta(velas, t):
    return {tf: df[df["datetime"] + pd.Timedelta(minutes=MINUTOS[tf]) <= t].reset_index(drop=True)
            for tf, df in velas.items()}


def con_otro_futuro(velas, t):
    """Mismas velas cerradas hasta t; las demás, con precios y volumen inventados."""
    out = {}
    for tf, df in velas.items():
        df = df.copy()
        fut = (df["datetime"] + pd.Timedelta(minutes=MINUTOS[tf]) > t).to_numpy()
        r = np.random.default_rng(99)
        c = df["close"].to_numpy()[~fut][-1] * np.exp(np.cumsum(r.normal(0, 0.02, fut.sum())))
        o = np.concatenate([[c[0]], c[:-1]]) if len(c) else c
        df.loc[fut, "open"], df.loc[fut, "close"] = o, c
        df.loc[fut, "high"], df.loc[fut, "low"] = np.maximum(o, c) * 1.01, np.minimum(o, c) * 0.99
        df.loc[fut, "volume"] = r.lognormal(3, 1, fut.sum())
        out[tf] = df
    return out


def momentos(ordenes, velas, cantidad):
    """Instantes de decisión repartidos por toda la muestra y otros tantos al azar.

    Los del azar hacen falta: una orden que solo existe con la vela mayor a medio
    hacer no está entre las decididas con todos los datos.
    """
    d = sorted({o.decidida for o in ordenes})
    elegidos = [d[i] for i in np.linspace(0, len(d) - 1, min(cantidad, len(d))).astype(int)]
    cierres_1h = velas["1h"]["datetime"][100:] + pd.Timedelta(hours=1)
    return elegidos + list(cierres_1h.sample(cantidad, random_state=7))


def diferencias(generar, velas, cantidad):
    """Órdenes que cambian al recortar o al cambiar el futuro. Vacío = no mira el futuro."""
    todas, malas = generar(velas), []
    for t in momentos(todas, velas, cantidad):
        esperadas = {o.clave() for o in todas if o.decidida <= t}
        for variante in (cerradas_hasta(velas, t), con_otro_futuro(velas, t)):
            obtenidas = {o.clave() for o in generar(variante) if o.decidida <= t}
            malas += sorted(esperadas ^ obtenidas, key=str)
    return malas


def llenados_antes_de_decidir(llenados):
    return [f for f in llenados if f.t < f.orden.decidida]


def test_todas_las_estrategias_estan_registradas():
    archivos = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "src", "causal", "strategy_*.py"))}
    assert archivos == set(REGISTRO)


@pytest.mark.parametrize("nombre,i", CASOS)
def test_no_usa_futuro(nombre, i):
    mod, cfgs = REGISTRO[nombre]
    generar = lambda v: mod.generar_ordenes("X", {tf: v[tf] for tf in mod.TEMPORALIDADES}, **cfgs[i])  # noqa: E731
    dias, cortes = TAMANO[mod.TF_ENTRADA]
    velas = TODAS if (nombre, i) in (("strategy_v2", 0), ("strategy_v2", 1), ("strategy_v4", 1)) else primeros(dias)
    velas = {tf: velas[tf] for tf in {*mod.TEMPORALIDADES, "1h"}}  # 1h: la usan los cortes al azar
    ordenes = generar(velas)
    assert len(ordenes) >= 5, "muy pocas órdenes: el test no probaría nada"
    assert diferencias(generar, velas, cortes) == []
    llenados = llenar(ordenes, velas[mod.TF_ENTRADA])
    assert llenados
    assert llenados_antes_de_decidir(llenados) == []


@pytest.mark.parametrize("filtro", ["ema_only", "ema_t"])
def test_permiso_de_v1_no_mira_la_vela_del_llenado(filtro):
    de = VELAS["15m"]
    completo = strategy_v1.permiso(de, filtro)
    assert completo["long"].sum() > 20 and completo["short"].sum() > 20
    for k in range(300, len(de), 700):
        cambiado = de.copy()
        cambiado.loc[k:, ["open", "high", "low", "close"]] *= 1.5
        nuevo = strategy_v1.permiso(cambiado, filtro)
        for lado in ("long", "short"):
            np.testing.assert_array_equal(nuevo[lado][:k + 1], completo[lado][:k + 1])


# --- control: el mismo examen tiene que reprobar a los originales ---

def v1_original(velas):
    """Setups del V1 original; la decisión es el cierre de la vela cuyo borde da el precio."""
    de = velas["15m"]
    f = detect_fvg(de)
    setups = strategy_v1_sniper.generate_setups("X", velas["1h"], de, use_session_filter=False)
    llenados = []
    for s in setups:
        borde = de["high"] if s.direction == "short" else de["low"]
        hueco = f["fvg_bear"] if s.direction == "short" else f["fvg_bull"]
        ventana = range(max(s.signal_bar_pos - 24, 0), s.signal_bar_pos + 1)
        fvg = next(j for j in reversed(ventana) if hueco[j] and borde[j] == s.entry_price_target)
        o = ordenes_de_setups([s], de, "15m", 48)[0]
        o.decidida = de["datetime"][fvg] + pd.Timedelta(minutes=15)
        llenados.append(Llenado(o, s.signal_bar_pos, s.signal_datetime, s.entry_price_target))
    return llenados


def v10_original(velas):
    return ordenes_de_setups(strategy_v10_bb_rsi_refined.generate_setups("X", velas["4h"], velas["1h"]),
                             velas["1h"], "1h", 12)


def test_control_v1_original_reprueba():
    llenados = v1_original(VELAS)
    assert len(llenados) >= 20
    assert len(llenados_antes_de_decidir(llenados)) == len(llenados)


def test_control_v10_original_reprueba():
    assert diferencias(v10_original, {tf: TODAS[tf] for tf in ("4h", "1h")}, TAMANO["1h"][1])
