"""V6 (ruptura con volumen en 5m) sin datos del futuro."""
from causal.ordenes import crear
from causal.swings import swings_en_linea
from indicators.volume import add_relative_volume
from session_filter import in_session

TEMPORALIDADES, TF_ENTRADA = ("5m",), "5m"
VELAS_VOLUMEN, VOLUMEN_MINIMO, VELAS_RUPTURA, VELAS_CONFIRMACION = 20, 1.5, 20, 2
VELAS_MAX, COLCHON_STOP = 96, 0.001


def generar_ordenes(simbolo, velas, rr=2.0):
    de = add_relative_volume(velas["5m"], period=VELAS_VOLUMEN)
    h, l, c = (de[x].to_numpy() for x in ("high", "low", "close"))
    apto = (de["rel_volume"] >= VOLUMEN_MINIMO).to_numpy(bool) & de["datetime"].map(in_session).to_numpy(bool)
    n, out = len(de), []
    for s in swings_en_linea(de):
        largo = s.tipo == "high"
        fin = min(s.pos + VELAS_RUPTURA, n - 1)
        if s.hasta is not None:
            fin = min(fin, s.hasta - 1)
        j = next((j for j in range(s.conocido, fin + 1)
                  if apto[j] and (c[j] > s.precio if largo else c[j] < s.precio)), None)
        if j is None or j + VELAS_CONFIRMACION >= n:
            continue
        k = j + VELAS_CONFIRMACION
        if any(c[q] < s.precio if largo else c[q] > s.precio for q in range(j + 1, k + 1)):
            continue
        stop = l[j:k + 1].min() * (1 - COLCHON_STOP) if largo else h[j:k + 1].max() * (1 + COLCHON_STOP)
        o = crear(simbolo, "v6_orderflow_proxy", "long" if largo else "short", "mercado", de, "5m", k, c[k], stop,
                  rr=rr, velas_max=VELAS_MAX)
        if o:
            out.append(o)
    return out
