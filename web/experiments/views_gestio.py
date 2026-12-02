"""Pantalles de gestió: projectes, corpus, configuració i execució dels experiments.

Les pantalles de resultats (views.py) només llegeixen el registre. Aquestes, en
canvi, creen projectes i experiments i llancen les tasques llargues en segon pla
(processos.py), de manera que es pot fer una prova completa sense fer servir la
línia d'ordres (RNF-01).
"""

import time
from collections import Counter

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from motor_rag import config

from . import carrega, processos, resultats, serveis
from .forms import ExperimentForm, ProjecteForm
from .models import Avaluacio, Execucio, Experiment, Projecte

MINUTS_SENSE_ACTIVITAT = 10   # si el registre d'una tasca no avança en aquest temps, es considera aturada


def _en_marxa(ruta):
    return bool(ruta) and (time.time() - ruta.stat().st_mtime) < MINUTS_SENSE_ACTIVITAT * 60


def inici(request):
    """Pantalla d'inici: projectes, experiments i creació de projectes (RF-UI-01)."""
    if request.method == "POST":
        form = ProjecteForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                projecte = form.save()
                if form.cleaned_data["usar_corpus"]:
                    try:
                        carrega.registrar_corpus(projecte)
                    except Exception as e:
                        transaction.set_rollback(True)
                        messages.error(request, f"No s'ha pogut registrar el corpus: {e}")
                        return redirect("experiments:llista")
            messages.success(request, f"S'ha creat el projecte «{projecte}».")
            return redirect("experiments:projecte", pk=projecte.pk)
    else:
        form = ProjecteForm()
    projectes = Projecte.objects.prefetch_related("corpus", "experiments")
    experiments = Experiment.objects.select_related("projecte", "bateria").prefetch_related("models_llm")
    files = [(e, *resultats.progres(e)) for e in experiments]
    return render(request, "experiments/llista.html", {"projectes": projectes, "files": files, "form": form})


def projecte(request, pk):
    projecte = get_object_or_404(Projecte, pk=pk)
    experiments = [(e, *resultats.progres(e)) for e in projecte.experiments.select_related("bateria")]
    return render(request, "experiments/projecte.html", {
        "projecte": projecte, "corpus": projecte.corpus.first(), "experiments": experiments})


def corpus(request, pk):
    """Estat del corpus i de l'índex, i reindexació (RF-UI-02, RF-UI-03, RD-02)."""
    projecte = get_object_or_404(Projecte, pk=pk)
    corpus = projecte.corpus.first()
    registre = processos.ultim_registre("indexacio")
    indexant = _en_marxa(registre)

    if request.method == "POST":
        if indexant:
            messages.error(request, "Ja hi ha una indexació en marxa.")
        elif request.POST.get("confirmo") != "1":
            messages.error(request, "Cal confirmar que es vol reconstruir l'índex.")
        elif Experiment.objects.filter(estat=Experiment.Estat.EN_CURS).exists():
            messages.error(request, "Hi ha un experiment en curs: no es pot reindexar fins que acabi.")
        else:
            processos.reindexar()
            messages.success(request, "S'ha iniciat la reconstrucció de l'índex en segon pla.")
        return redirect("experiments:corpus", pk=pk)

    fonts = []
    if corpus:
        documents = Counter(corpus.documents.values_list("font", flat=True))
        fragments = Counter()
        for font, n in corpus.documents.values_list("font", "num_fragments"):
            fragments[font] += n
        fonts = [(font, documents[font], fragments[font]) for font in sorted(documents)]
    return render(request, "experiments/corpus.html", {
        "projecte": projecte, "corpus": corpus, "fonts": fonts,
        "dir_corpus": serveis.parametres_corpus()["ruta"],
        "indexant": indexant, "registre": registre,
        "linies": processos.ultimes_linies(registre) if registre else [],
    })


def experiment_nou(request, pk):
    """Configuració d'un experiment per lots (RF-UI-04, 05, 06, 08 i 09)."""
    projecte = get_object_or_404(Projecte, pk=pk)
    corpus = projecte.corpus.first()
    if not corpus:
        messages.error(request, "Aquest projecte encara no té corpus.")
        return redirect("experiments:projecte", pk=pk)

    if request.method == "POST":
        form = ExperimentForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            experiment = Experiment.objects.create(
                projecte=projecte, corpus=corpus, bateria=d["bateria"], nom=d["nom"],
                mode=Experiment.Mode.LOT, k=d["k"], repeticions=d["repeticions"],
                temperatura=config.TEMPERATURA, max_tokens=config.MAX_TOKENS, num_ctx=config.NUM_CTX,
                versio_prompt=config.VERSIO_PROMPT, text_prompt=serveis.text_prompt(config.VERSIO_PROMPT),
            )
            experiment.models_llm.set([*d["models_grans"], *d["models_petits"]])
            messages.success(request, f"S'ha creat l'experiment «{experiment}».")
            return redirect("experiments:execucio", pk=experiment.pk)
    else:
        form = ExperimentForm(initial={"models_grans": [], "models_petits": []})
    return render(request, "experiments/experiment_nou.html", {
        "projecte": projecte, "corpus": corpus, "form": form,
        "fix": {"temperatura": config.TEMPERATURA, "max_tokens": config.MAX_TOKENS,
                "num_ctx": config.NUM_CTX, "prompt": config.VERSIO_PROMPT},
    })


def execucio(request, pk):
    """Llançament i seguiment de l'execució i de l'avaluació d'un experiment."""
    experiment = get_object_or_404(Experiment, pk=pk)
    reg_exec = processos.ultim_registre(f"exec_{pk}")
    reg_aval = processos.ultim_registre(f"avaluacio_{pk}")
    executant = experiment.estat == Experiment.Estat.EN_CURS and _en_marxa(reg_exec)
    avaluant = _en_marxa(reg_aval)

    fetes, previstes = resultats.progres(experiment)
    respostes = Execucio.objects.filter(recuperacio__experiment=experiment, error="").count()
    avaluades = Avaluacio.objects.filter(execucio__recuperacio__experiment=experiment,
                                         versio_jutge__endswith=serveis.versio_prompt_jutge()).count()

    if request.method == "POST":
        accio = request.POST.get("accio")
        if executant or avaluant:
            messages.error(request, "Ja hi ha una tasca en marxa per a aquest experiment.")
        elif accio == "executar":
            processos.executar_experiment(experiment)
            messages.success(request, "S'ha iniciat l'execució en segon pla. Comprova que Ollama està en marxa.")
        elif accio == "avaluar":
            if not respostes:
                messages.error(request, "Encara no hi ha respostes per avaluar.")
            else:
                processos.avaluar_experiment(experiment)
                messages.success(request, "S'ha iniciat l'avaluació amb el jutge en segon pla.")
        return redirect("experiments:execucio", pk=pk)

    return render(request, "experiments/execucio.html", {
        "experiment": experiment, "fetes": fetes, "previstes": previstes,
        "respostes": respostes, "avaluades": avaluades,
        "executant": executant, "avaluant": avaluant,
        "linies_exec": processos.ultimes_linies(reg_exec) if reg_exec else [],
        "linies_aval": processos.ultimes_linies(reg_aval) if reg_aval else [],
        "refrescar": executant or avaluant,
    })
