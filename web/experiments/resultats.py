"""Càlcul dels resultats d'un experiment a partir del registre.

Les mitjanes i les desviacions no es guarden a la base de dades: es calculen aquí
cada vegada a partir de les execucions, de manera que sempre corresponen a les
dades registrades. Les pantalles i l'exportació fan servir aquestes funcions.
"""

import statistics

from .models import Execucio, Recuperacio


def _mitjana_desviacio(valors):
    valors = [v for v in valors if v is not None]
    if not valors:
        return None, None
    desviacio = statistics.stdev(valors) if len(valors) > 1 else 0.0
    return statistics.mean(valors), desviacio


def progres(experiment):
    """Execucions fetes (sense error) respecte de les previstes."""
    previstes = experiment.bateria.preguntes.count() * experiment.models_llm.count() * experiment.repeticions
    fetes = Execucio.objects.filter(recuperacio__experiment=experiment, error="").count()
    return fetes, previstes


def resum_recuperacio(experiment):
    """Diagnòstic de la recuperació sobre les preguntes amb fitxers font."""
    recs = Recuperacio.objects.filter(experiment=experiment, encert_top5__isnull=False)
    n = recs.count()
    if not n:
        return None
    encerts = recs.filter(encert_top5=True).count()
    mrr = sum(1 / r.rang_primer_encert for r in recs if r.rang_primer_encert) / n
    temps, _ = _mitjana_desviacio(list(recs.values_list("temps_recuperacio_s", flat=True)))
    return {"preguntes": n, "encerts": encerts, "hit_rate": encerts / n, "mrr": mrr, "temps_mitja": temps}


def resum_per_model(experiment):
    """Una fila per model amb les mesures principals de l'experiment."""
    files = []
    for model_llm in experiment.models_llm.order_by("-local", "nom"):
        execs = list(Execucio.objects.filter(recuperacio__experiment=experiment, model_llm=model_llm)
                     .select_related("recuperacio__pregunta"))
        correctes = [e for e in execs if not e.error]
        control = [e for e in correctes if e.recuperacio.pregunta.control_sense_resposta]
        principals = [e for e in correctes if not e.recuperacio.pregunta.control_sense_resposta]
        temps, temps_sd = _mitjana_desviacio([e.temps_generacio_s for e in correctes])
        total, total_sd = _mitjana_desviacio([e.temps_total_s for e in correctes])
        sortida, _ = _mitjana_desviacio([e.tokens_sortida for e in correctes])
        costos = [e.cost_estimat_eur for e in correctes if e.cost_estimat_eur is not None]
        files.append({
            "model": model_llm,
            "execucions": len(correctes),
            "errors": len(execs) - len(correctes),
            "temps": temps, "temps_sd": temps_sd,
            "temps_total": total, "temps_total_sd": total_sd,
            "tokens_sortida": sortida,
            "abstencions_control": sum(e.abstencio for e in control), "n_control": len(control),
            "abstencions_principals": sum(e.abstencio for e in principals), "n_principals": len(principals),
            "cost_mitja": (sum(costos) / len(costos)) if costos else None,
            "dispositiu": correctes[-1].dispositiu if correctes else "",
        })
    return files


def files_exportacio(experiment):
    """Una fila per execució, amb la pregunta, la recuperació i el resultat."""
    execs = (Execucio.objects.filter(recuperacio__experiment=experiment)
             .select_related("recuperacio__pregunta", "model_llm")
             .order_by("model_llm__nom", "repeticio", "recuperacio__pregunta__id"))
    for e in execs:
        p, r = e.recuperacio.pregunta, e.recuperacio
        yield {
            "experiment": experiment.pk,
            "model": e.model_llm.identificador,
            "tipus_model": e.model_llm.tipus,
            "versio_model": e.model_llm.versio,
            "repeticio": e.repeticio,
            "pregunta": p.codi,
            "tipus_pregunta": p.tipus,
            "dificultat": p.dificultat,
            "integracio": p.integracio,
            "control": p.control_sense_resposta,
            "encert_top5": r.encert_top5,
            "rang_primer_encert": r.rang_primer_encert,
            "temps_recuperacio_s": round(r.temps_recuperacio_s, 4),
            "temps_generacio_s": round(e.temps_generacio_s, 3) if e.temps_generacio_s is not None else None,
            "temps_total_s": round(e.temps_total_s, 3) if e.temps_total_s is not None else None,
            "tokens_entrada": e.tokens_entrada,
            "tokens_sortida": e.tokens_sortida,
            "tokens_pensament": e.tokens_pensament,
            "cost_estimat_eur": float(e.cost_estimat_eur) if e.cost_estimat_eur is not None else None,
            "memoria_mb": e.memoria_pic_mb,
            "dispositiu": e.dispositiu,
            "abstencio": e.abstencio,
            "error": e.error,
            "resposta": e.resposta,
        }


def _agregat(files, nom):
    """Fila resum d'un grup de models (mitjana de les mitjanes de cada model)."""
    def mitjana(clau):
        valors = [f[clau] for f in files if f[clau] is not None]
        return sum(valors) / len(valors) if valors else None
    return {
        "nom": nom,
        "models": len(files),
        "temps": mitjana("temps"),
        "temps_total": mitjana("temps_total"),
        "tokens_sortida": mitjana("tokens_sortida"),
        "abstencions_control": sum(f["abstencions_control"] for f in files),
        "n_control": sum(f["n_control"] for f in files),
        "abstencions_principals": sum(f["abstencions_principals"] for f in files),
        "n_principals": sum(f["n_principals"] for f in files),
        "cost_mitja": mitjana("cost_mitja"),
    }


def comparativa(experiment):
    """Separa els models en els dos grups que es comparen i calcula, per a cada model
    petit, la relació amb la referència dels models grans (RN-01, RN-02).

    La referència és la mitjana dels models grans de l'experiment. Les relacions de
    qualitat s'afegiran quan hi hagi les avaluacions del model jutge.
    """
    files = resum_per_model(experiment)
    grans = [f for f in files if f["model"].tipus == "gran"]
    petits = [f for f in files if f["model"].tipus == "petit"]
    ref = _agregat(grans, "Referència: models grans") if grans else None

    def relacio(valor, referencia):
        return valor / referencia if valor is not None and referencia else None

    relacions = []
    if ref:
        for f in petits:
            relacions.append({
                "model": f["model"],
                "temps_x": relacio(f["temps_total"], ref["temps_total"]),
                "cost_x": relacio(f["cost_mitja"], ref["cost_mitja"]),
                "abst_control": (f["abstencions_control"], f["n_control"]),
                "abst_principals": (f["abstencions_principals"], f["n_principals"]),
            })
    return {
        "grups": [
            {"titol": "Models grans (externs)", "files": grans,
             "agregat": ref},
            {"titol": "Models petits (locals amb RAG)", "files": petits,
             "agregat": _agregat(petits, "Mitjana dels models petits") if petits else None},
        ],
        "referencia": ref,
        "relacions": relacions,
    }
