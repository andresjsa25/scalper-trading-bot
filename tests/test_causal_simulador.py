"""Reglas de llenado, salida, alineación y swings de src/causal/, con casos hechos a mano."""
import numpy as np
import pandas as pd
import pytest
from causal_sinteticos import velas_sinteticas

import strategy_v9_bb_rsi_confluence as v9
import strategy_v10_bb_rsi_refined as v10
from causal.simulador import llenar, simular
from causal.ordenes import crear
from causal.swings import barridos, swings_en_linea
from causal.tiempo import cierres, pegar_cerradas, primera_que_abre, primera_que_cierra, ultima_cerrada


def velas(filas, tf="15min", inicio="2026-01-05 14:00"):
    """filas: (open, high, low, close)"""
    d = pd.DataFrame(filas, columns=["open", "high", "low", "close"], dtype=float)
    d.insert(0, "datetime", pd.date_range(inicio, periods=len(d), freq=tf, tz="UTC"))
    d["volume"] = 1.0
    return d


def limite(df, entrada=100, stop=99, rr=2.0, pos=0, lado="long", velas_orden=3):
    return crear("X", "t", lado, "limite", df, "15m", pos, entrada, stop, rr=rr, velas_orden=velas_orden, velas_max=2)


def test_limite_no_se_llena_en_la_vela_que_la_define():
    df = velas([(101, 102, 100, 101), (101, 102, 100.5, 101), (101, 101, 99.9, 100)])
    f = llenar([limite(df)], df)
    assert [x.pos for x in f] == [2] and f[0].precio == 100


def test_limite_vence_y_respeta_permiso_y_ventana():
    df = velas([(101, 102, 100, 101)] + [(101, 102, 100.5, 101)] * 3 + [(100, 101, 99.5, 100)])
    assert llenar([limite(df, velas_orden=3)], df) == []
    o = [limite(df, velas_orden=4)]
    assert len(llenar(o, df)) == 1
    assert llenar(o, df, permiso={"long": np.zeros(5, bool), "short": np.ones(5, bool)}) == []
    assert llenar(o, df, ventana=lambda t: False) == []


def test_mercado_entra_en_la_apertura_siguiente_y_no_mas_alla_del_stop():
    df = velas([(100, 101, 99.5, 100), (100.5, 101, 100, 101)])
    o = crear("X", "t", "long", "mercado", df, "15m", 0, 100, 99, rr=2)
    f = llenar([o], df)[0]
    assert (f.pos, f.precio) == (1, 100.5) and f.t == o.decidida
    df.loc[1, "open"] = 98.9
    assert llenar([o], df) == []


def test_en_la_vela_del_llenado_el_stop_cuenta_y_el_tp_no():
    df = velas([(101, 102, 100, 101), (101, 103, 99.5, 102), (102, 102.5, 101, 102), (102, 103, 101, 102)])
    r = simular(llenar([limite(df)], df), df)
    assert (r.motivo[0], r.t_salida[0]) == ("tp", df.datetime[2])
    df.loc[1, "low"] = 98.9
    r = simular(llenar([limite(df)], df), df)
    assert (r.motivo[0], r.t_salida[0]) == ("stop", df.datetime[1])


def test_empate_gana_el_stop_y_costos_en_r():
    df = velas([(101, 102, 100, 101), (101, 101, 100, 100.5), (100, 103, 98, 100)])
    r = simular(llenar([limite(df)], df), df)
    # -1 de precio, 0,02 % de slippage por lado, 0,02 % maker al entrar y 0,05 % taker al salir
    assert r.motivo[0] == "stop"
    assert r.R[0] == pytest.approx(-1 - (199 * 0.0002 + 100 * 0.0002 + 99 * 0.0005))


def test_una_posicion_a_la_vez_y_sin_resolver_se_excluye():
    df = velas([(101, 102, 100, 101), (101, 101, 100, 100.5), (100.5, 101, 99.8, 100.5), (100.5, 101, 100.2, 100.5),
                (100.5, 100.8, 100.1, 100.4)])
    f = llenar([limite(df), limite(df, pos=1)], df)
    assert len(f) == 2 and len(simular(f, df)) == 0
    r = simular(f, df, con_vencimiento=True)
    assert len(r) == 1 and r.motivo[0] == "vencida" and r.t_salida[0] == df.datetime[3]


def test_alineacion_solo_usa_velas_cerradas():
    d1 = velas([(1, 1, 1, 1)] * 9, "1h", "2026-01-05 00:00")
    d4 = velas([(1, 1, 1, c) for c in (10, 20, 30)], "4h", "2026-01-05 00:00")
    p = pegar_cerradas(d1, "1h", d4, "4h", {"close": "c4"}).c4
    # la de 1h de las 03:00 cierra a las 04:00, igual que la primera de 4h
    assert p.isna().tolist() == [True] * 3 + [False] * 6
    assert p[3:].tolist() == [10] * 4 + [20] * 2
    t = cierres(d4, "4h")[0]
    assert primera_que_cierra(d1, "1h", t) == 3 and primera_que_abre(d1, "1h", t) == 4
    assert ultima_cerrada(d1, "1h", t) == 3
    assert primera_que_cierra(d1, "1h", cierres(d1, "1h")[0] - 10**13) == len(d1)  # antes de los datos


def test_un_swing_reemplazado_conserva_su_barrido():
    altos = [1, 2, 5, 2, 1, 6, 9, 3, 2, 1]
    df = velas([(a, a, a - 0.5, a) for a in altos])
    s = swings_en_linea(df)
    altos_ = [x for x in s if x.tipo == "high"]
    # entre medio hay un mínimo en la vela 4, así que son dos swings; sin él, el 9 reemplaza al 5
    assert [x.precio for x in altos_] == [5, 9]
    assert (5, 5.0) in [(i, x.precio) for i, x in barridos(df, s)]
    df.loc[4, "low"] = df.loc[3, "low"]  # empate: deja de haber fractal bajo
    s = swings_en_linea(df)
    a, b = [x for x in s if x.tipo == "high"]
    assert b.reemplaza and a.hasta == b.conocido == 8
    assert (5, 5.0) in [(i, x.precio) for i, x in barridos(df, s)]


def test_v9_es_v10_con_stop_atr_de_uno_y_medio():
    v = velas_sinteticas(40, 5)
    datos = lambda L: [(s.direction, s.signal_bar_pos, s.entry_price_target, s.stop_price,  # noqa: E731
                        s.take_profit_price) for s in L]
    a = datos(v9.generate_setups("X", v["4h"], v["1h"], rr_ratio=1.5))
    assert len(a) > 5
    assert a == datos(v10.generate_setups("X", v["4h"], v["1h"], atr_mult=1.5, rr_ratio=1.5))
