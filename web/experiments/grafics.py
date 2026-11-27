"""Geometria dels gràfics SVG de la comparativa (sense llibreries externes).

El gràfic és de barres divergents: per a cada grup de preguntes, una barra va
des de zero fins a la diferència mitjana de qualitat (model petit − referència
gran), amb l'interval de confiança del 95 % com a línia. La franja grisa és el
marge d'equivalència: dins d'ella, el model petit es considera comparable.
"""

AMPLE, MARGE_ESQ, MARGE_DRET, ALT_FILA, MARGE_SUP = 640, 190, 150, 28, 52


def _escala(maxim):
    """Domini simètric arrodonit a la dècima superior (mínim ±0,3)."""
    d = max(0.3, maxim)
    pas = 0.1 if d <= 0.4 else 0.2
    return round(pas * int(d / pas + 0.999), 1)


def domini_comu(models_comparativa, marge):
    """Mateixa escala per a tots els panells, perquè les barres es puguin comparar entre models."""
    valors = [abs(v) for m in models_comparativa for f in m["files"] for v in (f["baix"], f["alt"])]
    return _escala(max(valors + [marge]))


def grafic_divergent(model_comparativa, marge, domini):
    files = model_comparativa["files"]
    ample_area = AMPLE - MARGE_ESQ - MARGE_DRET
    x = lambda v: MARGE_ESQ + (v + domini) / (2 * domini) * ample_area
    zero = x(0)

    elements = []
    for i, f in enumerate(files):
        y = MARGE_SUP + i * ALT_FILA
        cy = y + ALT_FILA / 2
        x1, x2 = sorted((zero, x(f["diferencia"])))
        elements.append({
            **f, "y": y, "cy": cy, "bar_y": cy - 6, "bar_x": x1, "bar_w": max(x2 - x1, 1.5),
            "positiu": f["diferencia"] >= 0,
            "ci_x1": x(f["baix"]), "ci_x2": x(f["alt"]), "punt_x": x(f["diferencia"]),
            "separador": f["grup"] in ("Factual", "Dificultat baixa", "Integració de tecnologies"),
        })
    alt_total = MARGE_SUP + len(files) * ALT_FILA + 44
    pas = 0.1 if domini <= 0.4 else 0.2
    n = int(round(domini / pas))
    marques = [round(k * pas, 2) for k in range(-n, n + 1)]
    return {
        "ample": AMPLE, "alt": alt_total, "zero": zero,
        "banda_x": x(-marge), "banda_w": x(marge) - x(-marge),
        "area_esq": MARGE_ESQ, "area_dret": AMPLE - MARGE_DRET, "eix_y": alt_total - 38,
        "area_centre": (MARGE_ESQ + AMPLE - MARGE_DRET) / 2,
        "marques": [{"x": x(v), "valor": f"{v:+.2f}".replace(".", ",") if v else "0"} for v in marques],
        "files": elements, "x_veredicte": AMPLE - MARGE_DRET + 10,
    }
