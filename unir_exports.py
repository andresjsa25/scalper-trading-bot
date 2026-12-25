"""Une exports de BingX (futuros perpetuos) sin contar dos veces una orden.

La clave es "Order No."; "UID" se ignora porque cambia entre exports de la misma
cuenta. Si un número trae datos distintos se detiene y los muestra. No modifica
los originales. Correrlo de nuevo, o incluir el archivo ya unido, da lo mismo.

Uso: python unir_exports.py export1.csv export2.csv --salida data/exports/unido.csv
"""
import argparse
import csv
import os
import sys

CLAVE, IGNORAR, HORA = "Order No.", "UID", "Time(Asia/Shanghai)"


class Conflicto(ValueError):
    pass


def leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return [{k: (v or "").strip() for k, v in r.items() if k != IGNORAR} for r in csv.DictReader(f)]


def unir(*exports):
    ordenes = {}
    for filas in exports:
        for r in filas:
            previa = ordenes.setdefault(r[CLAVE], r)
            distintas = [k for k in {*previa, *r} if previa.get(k) != r.get(k)]
            if distintas:
                detalle = "; ".join(f"{k}: {previa.get(k)!r} / {r.get(k)!r}" for k in sorted(distintas))
                raise Conflicto(f"la orden {r[CLAVE]} trae datos distintos -> {detalle}")
    return sorted(ordenes.values(), key=lambda r: (r[HORA], r[CLAVE]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("exports", nargs="+")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args(argv)
    leidos = [leer(p) for p in a.exports]
    try:
        filas = unir(*leidos)
    except Conflicto as e:
        print(f"[!] No se unió nada: {e}")
        return 1
    with open(a.salida + ".tmp", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    os.replace(a.salida + ".tmp", a.salida)
    print(f"{' + '.join(str(len(x)) for x in leidos)} filas -> {len(filas)} órdenes únicas en {a.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
