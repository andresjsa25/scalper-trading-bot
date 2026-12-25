"""Lo que decide una estrategia, separado de lo que después le pasa a la orden."""
from dataclasses import dataclass, field

import pandas as pd

from causal.tiempo import MINUTOS


@dataclass
class Orden:
    simbolo: str
    estrategia: str
    lado: str                # 'long' / 'short'
    tipo: str                # 'limite' / 'mercado'
    pos_decision: int        # vela de entrada a cuyo cierre se decide
    decidida: pd.Timestamp   # cierre de esa vela
    entrada: float           # límite: precio pedido; mercado: cierre de la señal (referencia)
    stop: float
    tp: float
    velas_orden: int = 1     # velas que la orden espera el llenado
    velas_max: int = None    # vencimiento de la operación que usaban los backtests viejos
    motivo: dict = field(default_factory=dict)

    @property
    def riesgo(self):
        return abs(self.entrada - self.stop)

    def clave(self):
        """Lo que no puede cambiar cuando se agregan velas posteriores a la decisión."""
        return (self.simbolo, self.estrategia, self.lado, self.tipo, self.decidida,
                round(self.entrada, 10), round(self.stop, 10), round(self.tp, 10))


def crear(simbolo, estrategia, lado, tipo, df, tf, pos, entrada, stop, rr=None, tp=None, **extra):
    """Arma la orden decidida al cierre de la vela `pos`; None si el stop queda del lado equivocado."""
    signo = 1 if lado == "long" else -1
    riesgo = (entrada - stop) * signo
    if not riesgo > 0:
        return None
    return Orden(simbolo, estrategia, lado, tipo, int(pos), df["datetime"].iat[pos] + pd.Timedelta(minutes=MINUTOS[tf]),
                 float(entrada), float(stop), float(entrada + signo * riesgo * rr if tp is None else tp), **extra)
