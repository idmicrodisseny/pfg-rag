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
    n_preguntes = experiment.bateria.preguntes.count() if experiment.bateria else 1   # consulta individual
    previstes = n_preguntes * experiment.models_llm.count() * experiment.repeticions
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


# ---------------------------------------------------------------------------
# Comparativa de qualitat: model petit respecte de la referència dels grans
# ---------------------------------------------------------------------------

MARGE_EQUIVALENCIA = 0.1   # decisió de criteri de comparabilitat (escala 0-1)
METRIQUES_QUALITAT = {"faithfulness": "Fidelitat", "answer_relevancy": "Rellevància"}
PREGUNTES_SENSE_RECUPERACIO = ("F6", "F7", "S1")   # el fitxer font no es recupera (diagnòstic)

ETIQUETES_TIPUS = {"factual": "Factual", "comparativa": "Comparativa",
                   "explicativa": "Explicativa", "sintesi": "Síntesi"}
ETIQUETES_DIFICULTAT = {"baixa": "Dificultat baixa", "mitjana": "Dificultat mitjana", "alta": "Dificultat alta"}


def _interval_bootstrap(diferencies, repeticions=2000, llavor=42):
    """Interval de confiança del 95 % de la mitjana, per remostreig (bootstrap).

    Es remostregen les preguntes, que són la unitat d'anàlisi. La llavor fixa fa
    que l'interval sigui sempre el mateix per a les mateixes dades.
    """
    import random
    rng = random.Random(llavor)
    n = len(diferencies)
    mitjanes = sorted(sum(rng.choice(diferencies) for _ in range(n)) / n for _ in range(repeticions))
    return mitjanes[int(0.025 * repeticions)], mitjanes[int(0.975 * repeticions) - 1]


MINIM_PREGUNTES = 5   # per sota, un grup no té prou preguntes per donar un veredicte


def _veredicte(mitjana, baix, alt, n, marge=MARGE_EQUIVALENCIA):
    if n < MINIM_PREGUNTES:
        return "insuficient"
    if mitjana < -marge:
        return "gran"          # el model gran és clarament millor
    if mitjana > marge:
        return "petit"         # el model petit és clarament millor
    if -marge <= baix and alt <= marge:
        return "comparable"    # la diferència és dins del marge, amb confiança
    return "no_concloent"      # la mitjana és dins del marge, però l'interval en surt


ETIQUETES_VEREDICTE = {"gran": "Millor el model gran", "petit": "Millor el model petit",
                       "comparable": "Comparable", "no_concloent": "No concloent",
                       "insuficient": "Poques preguntes"}


def _conclusio(files):
    """Resum en una frase dels grups on el model petit és comparable i on no."""
    def llista(veredicte):
        noms = [f["grup"].lower() if f["grup"] != "Total" else "el total de la bateria"
                for f in files if f["veredicte"] == veredicte]
        return ", ".join(noms[:-1]) + " i " + noms[-1] if len(noms) > 1 else (noms[0] if noms else "")
    veredictes = {f["veredicte"] for f in files}
    if len(veredictes) == 1 and veredictes <= {"gran", "petit", "comparable"}:
        return {"gran": "Millor el model gran en tots els grups de preguntes.",
                "petit": "Millor el model petit en tots els grups de preguntes.",
                "comparable": "Comparable en tots els grups de preguntes."}[veredictes.pop()]
    parts = []
    if llista("comparable"):
        parts.append(f"comparable en {llista('comparable')}")
    if llista("gran"):
        parts.append(f"millor el model gran en {llista('gran')}")
    if llista("petit"):
        parts.append(f"millor el model petit en {llista('petit')}")
    if not parts:
        return "Encara no hi ha cap grup amb un veredicte clar."
    text = "; ".join(parts)
    return text[0].upper() + text[1:] + "."


def comparativa_qualitat(experiment, metrica="faithfulness", sense_fallades=False):
    """Diferència de qualitat (model petit − referència gran) per pregunta i per grup.

    Per a cada pregunta principal es calcula la puntuació mitjana de les repeticions
    de cada model; la referència és la mitjana dels models grans en aquella mateixa
    pregunta. Com que tots els models reben el mateix context, la comparació és
    aparellada pregunta a pregunta. Retorna None si encara no hi ha avaluacions.
    """
    from collections import defaultdict
    from .models import Avaluacio

    avaluacions = (Avaluacio.objects
                   .filter(execucio__recuperacio__experiment=experiment,
                           execucio__recuperacio__pregunta__control_sense_resposta=False)
                   .exclude(**{f"{metrica}__isnull": True})
                   .select_related("execucio__model_llm", "execucio__recuperacio__pregunta"))
    if sense_fallades:
        avaluacions = avaluacions.exclude(execucio__recuperacio__pregunta__codi__in=PREGUNTES_SENSE_RECUPERACIO)

    puntuacions = defaultdict(list)    # (model_id, pregunta_id) -> llista de puntuacions
    preguntes, models_llm = {}, {}
    for a in avaluacions:
        e = a.execucio
        puntuacions[(e.model_llm_id, e.recuperacio.pregunta_id)].append(getattr(a, metrica))
        preguntes[e.recuperacio.pregunta_id] = e.recuperacio.pregunta
        models_llm[e.model_llm_id] = e.model_llm
    grans = [m for m in models_llm.values() if m.tipus == "gran"]
    petits = sorted((m for m in models_llm.values() if m.tipus == "petit"), key=lambda m: m.nom)
    if not grans or not petits:
        return None

    mitjana = lambda v: sum(v) / len(v)
    referencia = {}
    for pid in preguntes:
        valors = [mitjana(puntuacions[(g.pk, pid)]) for g in grans if puntuacions.get((g.pk, pid))]
        if valors:
            referencia[pid] = mitjana(valors)

    grups = [("Total", lambda p: True)]
    grups += [(etiqueta, lambda p, t=t: p.tipus == t) for t, etiqueta in ETIQUETES_TIPUS.items()]
    grups += [(etiqueta, lambda p, d=d: p.dificultat == d) for d, etiqueta in ETIQUETES_DIFICULTAT.items()]
    grups += [("Integració de tecnologies", lambda p: p.integracio),
              ("Una sola tecnologia", lambda p: not p.integracio)]

    resultat = []
    for model_llm in petits:
        files = []
        for etiqueta, condicio in grups:
            diferencies = [mitjana(puntuacions[(model_llm.pk, pid)]) - referencia[pid]
                           for pid, p in preguntes.items()
                           if condicio(p) and pid in referencia and puntuacions.get((model_llm.pk, pid))]
            if not diferencies:
                continue
            m = mitjana(diferencies)
            baix, alt = _interval_bootstrap(diferencies)
            v = _veredicte(m, baix, alt, len(diferencies))
            files.append({"grup": etiqueta, "n": len(diferencies), "diferencia": m,
                          "baix": baix, "alt": alt, "veredicte": v, "etiqueta": ETIQUETES_VEREDICTE[v]})
        resultat.append({"model": model_llm, "files": files, "conclusio": _conclusio(files)})
    return {"metrica": metrica, "nom_metrica": METRIQUES_QUALITAT[metrica],
            "grans": grans, "marge": MARGE_EQUIVALENCIA, "models": resultat}
