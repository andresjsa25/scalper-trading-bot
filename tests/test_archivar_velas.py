"""El archivo de velas solo agrega velas cerradas."""
import causal_sinteticos  # noqa: F401  (rutas de importación)
import pandas as pd

import archivar_velas


def test_archivo_de_velas_no_cambia_lo_guardado_ni_guarda_velas_abiertas():
    v = lambda t, c: dict(timestamp=t, open=1, high=1, low=1, close=c, volume=1)  # noqa: E731
    q = 15 * 60_000
    d = archivar_velas.unir(pd.DataFrame([v(0, 5), v(q, 6)]), pd.DataFrame([v(q, 99), v(2 * q, 7), v(3 * q, 8)]), "15m", 3 * q)
    assert d["close"].tolist() == [5, 6, 7]
