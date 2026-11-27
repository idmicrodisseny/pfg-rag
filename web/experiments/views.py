"""Pantalles de consulta dels resultats (només lectura).

Aquestes vistes no executen res: llegeixen el registre. L'execució dels
experiments es fa amb l'ordre executar_experiment o, més endavant, des de la
pantalla de configuració i execució.
"""

import csv
import json

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render

from . import grafics, resultats
from .models import Execucio, Experiment, Pregunta


def llista_experiments(request):
    experiments = Experiment.objects.select_related("projecte", "bateria").prefetch_related("models_llm")
    files = [(e, *resultats.progres(e)) for e in experiments]
    return render(request, "experiments/llista.html", {"files": files})


def detall_experiment(request, pk):
    experiment = get_object_or_404(Experiment, pk=pk)
    recuperacions = {r.pregunta_id: r for r in experiment.recuperacions.all()}
    preguntes = [(p, recuperacions.get(p.pk)) for p in experiment.bateria.preguntes.order_by("id")]
    fetes, previstes = resultats.progres(experiment)

    # Comparativa de qualitat: mètrica i opció d'excloure les preguntes sense recuperació
    metrica = request.GET.get("metrica", "faithfulness")
    if metrica not in resultats.METRIQUES_QUALITAT:
        metrica = "faithfulness"
    sense_fallades = request.GET.get("sense_fallades") == "1"
    qualitat = resultats.comparativa_qualitat(experiment, metrica, sense_fallades)
    grafics_qualitat = []
    if qualitat:
        domini = grafics.domini_comu(qualitat["models"], qualitat["marge"])
        grafics_qualitat = [(m, grafics.grafic_divergent(m, qualitat["marge"], domini)) for m in qualitat["models"]]

    return render(request, "experiments/experiment.html", {
        "experiment": experiment,
        "fetes": fetes, "previstes": previstes,
        "comparativa": resultats.comparativa(experiment),
        "qualitat": qualitat, "grafics": grafics_qualitat,
        "metrica": metrica, "metriques": resultats.METRIQUES_QUALITAT,
        "sense_fallades": sense_fallades, "fallades": resultats.PREGUNTES_SENSE_RECUPERACIO,
        "recuperacio": resultats.resum_recuperacio(experiment),
        "preguntes": preguntes,
    })


def detall_pregunta(request, pk, codi):
    experiment = get_object_or_404(Experiment, pk=pk)
    pregunta = get_object_or_404(Pregunta, bateria=experiment.bateria, codi=codi)
    recuperacio = experiment.recuperacions.filter(pregunta=pregunta).first()
    try:
        repeticio = int(request.GET.get("rep", 1))
    except ValueError:
        repeticio = 1

    # Respostes agrupades: primer els models grans (referència), després els petits
    grups = []
    for tipus, titol in (("gran", "Models grans (referència)"), ("petit", "Models petits (locals amb RAG)")):
        respostes = []
        for model_llm in experiment.models_llm.filter(tipus=tipus).order_by("nom"):
            execucio = (Execucio.objects.filter(recuperacio=recuperacio, model_llm=model_llm, repeticio=repeticio).first()
                        if recuperacio else None)
            respostes.append((model_llm, execucio))
        if respostes:
            grups.append((titol, respostes))

    codis = list(experiment.bateria.preguntes.order_by("id").values_list("codi", flat=True))
    i = codis.index(codi)
    return render(request, "experiments/pregunta.html", {
        "experiment": experiment, "pregunta": pregunta, "recuperacio": recuperacio,
        "fragments": recuperacio.fragments.select_related("document").order_by("ordre") if recuperacio else [],
        "grups": grups, "repeticio": repeticio,
        "repeticions": range(1, experiment.repeticions + 1),
        "anterior": codis[i - 1] if i > 0 else None,
        "seguent": codis[i + 1] if i + 1 < len(codis) else None,
    })


def exportar(request, pk, format):
    """Exportació dels resultats d'un experiment (RF-UI-13): una fila per execució."""
    experiment = get_object_or_404(Experiment, pk=pk)
    files = list(resultats.files_exportacio(experiment))
    nom = f"experiment_{experiment.pk}"

    if format == "csv":
        resposta = HttpResponse(content_type="text/csv; charset=utf-8")
        resposta["Content-Disposition"] = f'attachment; filename="{nom}.csv"'
        resposta.write("﻿")  # perquè Excel llegeixi bé els accents
        if files:
            escriptor = csv.DictWriter(resposta, fieldnames=list(files[0]), delimiter=";")
            escriptor.writeheader()
            escriptor.writerows(files)
        return resposta

    if format == "json":
        dades = {
            "experiment": {
                "id": experiment.pk, "nom": experiment.nom, "estat": experiment.estat,
                "commit_codi": experiment.commit_codi,
                "corpus": experiment.corpus.nom, "bateria": str(experiment.bateria),
                "models": [m.identificador for m in experiment.models_llm.all()],
                "k": experiment.k, "repeticions": experiment.repeticions,
                "temperatura": experiment.temperatura, "max_tokens": experiment.max_tokens,
                "num_ctx": experiment.num_ctx, "versio_prompt": experiment.versio_prompt,
                "text_prompt": experiment.text_prompt,
                "data_inici": experiment.data_inici, "data_fi": experiment.data_fi,
            },
            "execucions": files,
        }
        resposta = JsonResponse(dades, json_dumps_params={"ensure_ascii": False, "indent": 2})
        resposta["Content-Disposition"] = f'attachment; filename="{nom}.json"'
        return resposta

    raise Http404("Format no admès")
