"""Unión de exports, diario por operación y comparación, con datos inventados."""
import csv
import datetime as dt

import causal_sinteticos  # noqa: F401  (rutas de importación)
import pandas as pd
import pytest

import comparar_real as cr
import diario_operaciones as do
import diario_trades
import unir_exports as ue
from causal.ordenes import crear


def fila(oid, hora_utc, tipo, precio, cant, pnl=0, fee=-0.1, par="SOL-USDT", uid="1"):
    t = dt.datetime.fromisoformat(f"2026-10-05 {hora_utc}") + dt.timedelta(hours=8)
    return {"UID": uid, "Order No.": oid, "Time(Asia/Shanghai)": t.strftime("%Y-%m-%d %H:%M:%S"), "Pair": par,
            "Type": tipo, "Leverage": "15X", "DealPrice": str(precio), "Quantity": str(cant), "Fee": str(fee),
            "Realized PNL": str(pnl), "Order Type": "Autonomous Orders"}


def guardar(ruta, filas):
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    return str(ruta)


LOG = ["[2026-10-05T14:00:00.000000+00:00] Capital libre en cuenta: $10.00 | Base",
       "[2026-10-05T14:01:00.000000+00:00]   [ORDEN REAL ENVIADA] SOL/USDT:USDT v1_sniper buy limit size=2 "
       "entry~=100.0 SL=99.0 TP=102.0 -> orderId=11",
       "[2026-10-05T15:00:00.000000+00:00]   [salteada] SOL/USDT:USDT: tamaño calculado (0.01, $1.00) no alcanza "
       "el mínimo del exchange (min_amount=0.02, min_cost=$2.0)"]


def test_unir_ignora_uid_y_es_repetible(tmp_path):
    a = guardar(tmp_path / "a.csv", [fila("1", "10:00:00", "Open Long", 100, 1), fila("2", "11:00:00", "Close Long", 101, 1)])
    b = guardar(tmp_path / "b.csv", [fila("2", "11:00:00", "Close Long", 101, 1, uid="otro"),
                                     fila("3", "12:00:00", "Open Long", 100, 1)])
    sal = str(tmp_path / "u.csv")
    assert ue.main([a, b, "--salida", sal]) == 0
    primera = open(sal, "rb").read()
    assert [r["Order No."] for r in ue.leer(sal)] == ["1", "2", "3"]
    assert ue.main([sal, b, a, "--salida", sal]) == 0
    assert open(sal, "rb").read() == primera


def test_unir_se_detiene_si_una_orden_difiere(tmp_path):
    a = guardar(tmp_path / "a.csv", [fila("1", "10:00:00", "Open Long", 100, 1)])
    b = guardar(tmp_path / "b.csv", [fila("1", "10:00:00", "Open Long", 100.5, 1)])
    assert ue.main([a, b, "--salida", str(tmp_path / "u.csv")]) == 1
    assert not (tmp_path / "u.csv").exists()
    with pytest.raises(ue.Conflicto, match="DealPrice"):
        ue.unir(ue.leer(a), ue.leer(b))


def test_un_resto_de_redondeo_cierra_la_operacion_y_no_se_come_la_siguiente():
    f = [fila("1", "10:00:00", "Open Long", 100, 0.14), fila("2", "10:30:00", "Close Long", 101, 0.13999999),
         fila("3", "12:00:00", "Open Long", 100, 0.14), fila("4", "12:30:00", "Close Long", 101, 0.14)]
    ops = diario_trades.armar_trades(diario_trades.leer_export(f), {})
    assert [o["estado"] for o in ops] == ["cerrada", "cerrada"]


def test_armar_separa_bot_manual_dudoso_e_incompleta():
    f = [fila("5", "09:00:00", "Open Short", 100, 1), fila("6", "09:30:00", "Close Short", 99, 1, pnl=1),
         fila("11", "14:02:00", "Open Long", 100, 2), fila("12", "14:40:00", "Close Long", 102, 2, pnl=4),
         fila("13", "16:00:00", "Open Long", 100, 1), fila("14", "16:30:00", "Close Long", 101, 0.4, pnl=0.4)]
    ops = {o["order_no"]: o for o in do.armar(f, LOG)}
    assert {k: o["origen"] for k, o in ops.items()} == {"5": "dudoso", "11": "bot", "13": "manual"}
    assert ops["13"]["estado"] == "abierta" and "faltan 0.6" in do.causa_incompleta(ops["13"])

    r = do.fila(ops["11"], "m", (2.5, 0.5, True))
    assert (r["stop_pct"], r["comision_sobre_riesgo"], r["R"]) == (1.0, 0.1, 1.9)
    assert (r["max_favor_R"], r["max_contra_R"], r["maximos"]) == (2.5, 0.5, "aproximado")
    assert r["entrada_argentina"] == "2026-10-05 11:02:00"
    m = do.fila(ops["5"], "", None)
    assert m["origen"] == "dudoso" and m["stop_pct"] == m["comision_sobre_riesgo"] == m["R"] == ""


def velas_15m(filas, inicio="2026-10-05 13:00"):
    d = pd.DataFrame(filas, columns=["open", "high", "low", "close"], dtype=float)
    d.insert(0, "datetime", pd.date_range(inicio, periods=len(d), freq="15min", tz="UTC"))
    return d


def test_recorrido():
    df = velas_15m([(100, 101, 99, 100), (100, 100.5, 99.8, 100), (100, 103, 97, 100), (100, 101, 99.5, 101), (101, 101, 101, 101)])
    t = lambda h: pd.Timestamp(f"2026-10-05 {h}", tz="UTC")  # noqa: E731
    assert do.recorrido(df, "long", 100, t("13:20"), t("13:50")) == pytest.approx((3, 3, False))
    assert do.recorrido(df, "short", 100, t("13:20"), t("13:35")) == pytest.approx((3, 3, True))
    assert do.recorrido(df, "long", 100, t("13:20"), t("14:40")) is None  # faltan velas al final


def test_motivo_v1_exige_que_coincidan_borde_y_stop():
    df = velas_15m([(98, 99, 97.5, 99), (99, 101, 99, 101), (101, 102, 100, 102), (102, 103, 101, 102)])
    op = {"lado": "long", "entrada_log": 100.0, "sl": 97.5 * 0.999, "t_orden": pd.Timestamp("2026-10-05 13:46", tz="UTC")}
    assert do.motivo_v1(op, [], df).startswith("FVG 05-10 13:30")
    assert do.motivo_v1({**op, "sl": 97.0}, [], df) == do.NO_RECONSTRUIBLE


def test_regenerar_no_pierde_los_motivos_escritos_a_mano(tmp_path):
    ruta = str(tmp_path / "diario_manual.csv")
    do.escribir(ruta, [{"order_no": "5", "motivo": "ruptura"}])
    do.escribir(ruta, [{"order_no": "5", "motivo": ""}, {"order_no": "6", "motivo": ""}])
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        assert [r["motivo"] for r in csv.DictReader(f)] == ["ruptura", ""]


def test_restriccion_de_la_cuenta():
    saldos, minimos = cr.leer_log(LOG)
    assert minimos == {"SOL/USDT:USDT": (0.02, 2.0)}
    df = velas_15m([(100, 101, 99, 100)] * 8)
    # saldo 10, riesgo 0,20: con stop de 1 % compra 20 USD; con stop de 20 %, 1 USD (no llega al mínimo)
    o = lambda stop, pos=5: crear("SOL/USDT:USDT", "t", "long", "limite", df, "15m", pos, 100, stop, rr=2)  # noqa: E731
    assert cr.entra_en_la_cuenta(o(99), saldos, minimos, 2)
    assert not cr.entra_en_la_cuenta(o(80), saldos, minimos, 2)
    assert not cr.entra_en_la_cuenta(o(99, pos=0), saldos, minimos, 2)  # antes del primer saldo


def test_celdas_chicas_dicen_insuficiente():
    assert cr.celda(pd.Series([1.0] * 29)) == "29 · insuficiente"
    assert cr.celda(pd.Series([1.0] * 30)) == "30 · +1.00"
    assert [cr.franja(pd.Timestamp(f"2026-10-05 {h}", tz="UTC")) for h in ("13:30", "16:00", "23:59")] == \
        ["10:30 a 13", "fuera de ventana", "18 a 21"]
