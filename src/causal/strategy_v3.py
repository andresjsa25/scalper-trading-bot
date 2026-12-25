"""V3 (breaker de 1h + turtle soup en 15m) sin datos del futuro."""
from causal.ordenes import crear
from causal.swings import barridos, swings_en_linea
from causal.tiempo import cierres, primera_que_abre
from indicators.patterns import detect_range, detect_turtle_soup
from session_filter import in_session

TEMPORALIDADES, TF_ENTRADA = ("1h", "15m"), "15m"
VELAS_POI, VELAS_SOUP, VELAS_MAX, COLCHON_STOP = 64, 32, 48, 0.0005


def generar_ordenes(simbolo, velas, rr=2.0):
    dc, de = velas["1h"], detect_turtle_soup(detect_range(velas["15m"]))
    en_sesion = de["datetime"].map(in_session).to_numpy(bool)
    h, l, c = (de[x].to_numpy() for x in ("high", "low", "close"))
    n, out = len(de), []
    # el retroceso al POI se busca después de la vela que lo define, no dentro de ella
    inicio = primera_que_abre(de, "15m", cierres(dc, "1h"))
    senales = {x: de[f"turtle_soup_{x}"].to_numpy(bool) & en_sesion for x in ("bull", "bear")}
    for i, s in barridos(dc, swings_en_linea(dc)):
        abre, cierra = dc["open"].iat[i], dc["close"].iat[i]
        if (cierra <= s.precio if s.tipo == "high" else cierra >= s.precio):
            continue
        lado, suf = ("short", "bear") if s.tipo == "high" else ("long", "bull")
        techo, piso = max(abre, cierra), min(abre, cierra)
        ini, senal = inicio[i], senales[suf]
        toque = next((k for k in range(ini, min(ini + VELAS_POI, n - 1) + 1) if l[k] <= techo and h[k] >= piso), None)
        if toque is None:
            continue
        k = next((k for k in range(toque, min(toque + VELAS_SOUP, n - 1) + 1) if senal[k]), None)
        if k is None:
            continue
        stop = h[k] * (1 + COLCHON_STOP) if lado == "short" else l[k] * (1 - COLCHON_STOP)
        o = crear(simbolo, "v3_crt", lado, "mercado", de, "15m", k, c[k], stop, rr=rr, velas_max=VELAS_MAX)
        if o:
            out.append(o)
    return out
