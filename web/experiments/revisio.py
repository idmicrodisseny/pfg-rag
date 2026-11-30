"""Revisió manual del model jutge (D10).

Se selecciona una mostra fixa d'unes 30 respostes avaluades pel jutge, estratificada
per model i per tipus de pregunta, i s'hi afegeixen casos on el jutge dona una
fidelitat baixa i preguntes de control que el model no ha sabut abstenir-se de
respondre. La llavor fixa fa que la mostra sigui sempre la mateixa.
Les abstencions no entren a la mostra, perquè no les puntua el jutge sinó una regla.
"""

import random

from .models import Avaluacio

MIDA_MOSTRA = 30
LLAVOR = 42
TOLERANCIA = 0.25   # diferència màxima per considerar que la persona i el jutge coincideixen


def mostra(experiment):
    candidates = list(
        Avaluacio.objects
        .filter(execucio__recuperacio__experiment=experiment, execucio__repeticio=1)
        .exclude(versio_jutge__startswith="regla")
        .select_related("execucio__model_llm", "execucio__recuperacio__pregunta")
        .order_by("id")
    )
    rng = random.Random(LLAVOR)
    triades, ids = [], set()

    def afegir(grup, n=1):
        grup = [a for a in grup if a.pk not in ids]
        for a in rng.sample(grup, min(n, len(grup))):
            triades.append(a)
            ids.add(a.pk)

    models_llm = sorted({a.execucio.model_llm.identificador for a in candidates})
    for model in models_llm:
        del_model = [a for a in candidates if a.execucio.model_llm.identificador == model]
        for tipus in ("factual", "comparativa", "explicativa", "sintesi"):
            afegir([a for a in del_model if a.execucio.recuperacio.pregunta.tipus == tipus])
        afegir([a for a in del_model if a.faithfulness is not None and a.faithfulness < 0.7])
        afegir([a for a in del_model if a.execucio.recuperacio.pregunta.control_sense_resposta])
    afegir(candidates, MIDA_MOSTRA - len(triades))
    return sorted(triades[:MIDA_MOSTRA], key=lambda a: (a.execucio.model_llm.nom, a.execucio.recuperacio.pregunta.id))


def coincideix(avaluacio, fidelitat, rellevancia):
    return (abs(avaluacio.faithfulness - fidelitat) <= TOLERANCIA
            and abs(avaluacio.answer_relevancy - rellevancia) <= TOLERANCIA)


def acord(avaluacions):
    """Acord entre la revisió manual i el jutge sobre les respostes ja revisades."""
    revisades = [a for a in avaluacions if hasattr(a, "revisio_manual")]
    if not revisades:
        return None
    n = len(revisades)
    dif_f = [abs(a.faithfulness - a.revisio_manual.fidelitat_manual) for a in revisades]
    dif_r = [abs(a.answer_relevancy - a.revisio_manual.rellevancia_manual) for a in revisades]
    return {
        "revisades": n,
        "coincidencies": sum(a.revisio_manual.coincideix_amb_jutge for a in revisades),
        "percentatge": sum(a.revisio_manual.coincideix_amb_jutge for a in revisades) / n,
        "dif_fidelitat": sum(dif_f) / n,
        "dif_rellevancia": sum(dif_r) / n,
    }
