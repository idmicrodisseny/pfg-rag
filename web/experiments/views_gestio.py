"""Pantalles de gestió: projectes, corpus, configuració i execució dels experiments.

Les pantalles de resultats (views.py) només llegeixen el registre. Aquestes, en
canvi, creen projectes i experiments i llancen les tasques llargues en segon pla
(processos.py), de manera que es pot fer una prova completa sense fer servir la
línia d'ordres (RNF-01).
"""

import json
import time
from collections import Counter

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from motor_rag import config

from . import carrega, processos, resultats, serveis
from .forms import ConsultaForm, CorpusNouForm, ExperimentForm, ProjecteForm
from .models import Avaluacio, Corpus, Execucio, Experiment, Pregunta, Projecte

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
    experiments = (Experiment.objects.filter(mode=Experiment.Mode.LOT)
                   .select_related("projecte", "bateria").prefetch_related("models_llm"))
    files = [(e, *resultats.progres(e)) for e in experiments]
    return render(request, "experiments/llista.html", {"projectes": projectes, "files": files, "form": form})


def projecte(request, pk):
    projecte = get_object_or_404(Projecte, pk=pk)
    experiments = [(e, *resultats.progres(e))
                   for e in projecte.experiments.filter(mode=Experiment.Mode.LOT).select_related("bateria")]
    return render(request, "experiments/projecte.html", {
        "projecte": projecte, "corpus_llista": projecte.corpus.all(), "experiments": experiments})


def corpus(request, pk):
    """Corpus del projecte: estat de l'índex, reindexació i corpus propis (RF-UI-02, RF-UI-03, RD-02)."""
    projecte = get_object_or_404(Projecte, pk=pk)
    registre = processos.ultim_registre("indexacio")
    indexant = _en_marxa(registre)
    form_nou = CorpusNouForm()

    if request.method == "POST" and request.POST.get("accio") == "reindexar":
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

    if request.method == "POST" and request.POST.get("accio") == "afegir":
        form_nou = CorpusNouForm(request.POST)
        fitxers = request.FILES.getlist("fitxers")
        try:
            rutes = json.loads(request.POST.get("rutes") or "[]")
        except ValueError:
            rutes = []
        if form_nou.is_valid():
            nom = form_nou.cleaned_data["nom"]
            carpeta = serveis.carpeta_usuari(nom)
            if carpeta.exists() or Corpus.objects.filter(projecte=projecte, nom=nom).exists():
                form_nou.add_error("nom", "Ja hi ha un corpus amb aquest nom.")
            elif not fitxers:
                form_nou.add_error(None, "Cal triar una carpeta amb documents.")
            else:
                desats = _desar_carpeta(carpeta, fitxers, rutes)
                if not desats:
                    form_nou.add_error(None, "La carpeta no conté cap fitxer .md, .markdown, .txt o .rst.")
                else:
                    processos.indexar_carpeta(projecte, nom)
                    messages.success(request, f"S'han desat {desats} documents a corpus/usuari/{nom} i "
                                              "se n'ha iniciat la indexació en segon pla.")
                    return redirect("experiments:corpus", pk=pk)

    llista = []
    for c in projecte.corpus.all():
        documents, fragments = Counter(), Counter()
        for font, n in c.documents.values_list("font", "num_fragments"):
            documents[font] += 1
            fragments[font] += n
        llista.append((c, [(f, documents[f], fragments[f]) for f in sorted(documents)]))
    registre_usuari = max(processos.DIR_REGISTRES.glob("indexacio_*_2*.txt"),
                          key=lambda f: f.stat().st_mtime, default=None)
    return render(request, "experiments/corpus.html", {
        "projecte": projecte, "llista": llista, "form_nou": form_nou,
        "dir_corpus": serveis.parametres_corpus()["ruta"],
        "indexant": indexant or _en_marxa(registre_usuari),
        "registre": registre, "linies": processos.ultimes_linies(registre) if registre else [],
        "linies_usuari": processos.ultimes_linies(registre_usuari) if registre_usuari else [],
    })


def _desar_carpeta(carpeta, fitxers, rutes):
    """Desa els fitxers pujats mantenint les subcarpetes. Retorna quants se n'han desat."""
    desats = 0
    for i, f in enumerate(fitxers):
        relativa = rutes[i] if i < len(rutes) else f.name
        parts = [p for p in relativa.replace("\\", "/").split("/") if p not in ("", ".", "..")]
        if len(parts) > 1:
            parts = parts[1:]   # es treu el nom de la carpeta original: la carpeta és la del nom triat
        if not parts or not parts[-1].lower().endswith(config.EXTENSIONS_CARPETA):
            continue
        desti = carpeta.joinpath(*parts)
        desti.parent.mkdir(parents=True, exist_ok=True)
        with open(desti, "wb") as sortida:
            for tros in f.chunks():
                sortida.write(tros)
        desats += 1
    return desats


def experiment_nou(request, pk):
    """Configuració d'un experiment per lots (RF-UI-04, 05, 06, 08 i 09)."""
    projecte = get_object_or_404(Projecte, pk=pk)
    if not projecte.corpus.exists():
        messages.error(request, "Aquest projecte encara no té corpus.")
        return redirect("experiments:projecte", pk=pk)

    if request.method == "POST":
        form = ExperimentForm(request.POST, projecte=projecte)
        if form.is_valid():
            d = form.cleaned_data
            experiment = Experiment.objects.create(
                projecte=projecte, corpus=d["corpus"], bateria=d["bateria"], nom=d["nom"],
                mode=Experiment.Mode.LOT, k=d["k"], repeticions=d["repeticions"],
                temperatura=config.TEMPERATURA, max_tokens=config.MAX_TOKENS, num_ctx=config.NUM_CTX,
                versio_prompt=config.VERSIO_PROMPT, text_prompt=serveis.text_prompt(config.VERSIO_PROMPT),
            )
            experiment.models_llm.set([*d["models_grans"], *d["models_petits"]])
            messages.success(request, f"S'ha creat l'experiment «{experiment}».")
            return redirect("experiments:execucio", pk=experiment.pk)
    else:
        form = ExperimentForm(projecte=projecte)
    return render(request, "experiments/experiment_nou.html", {
        "projecte": projecte, "form": form,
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


def consulta(request, pk):
    """Consulta individual de demostració (RF-UI-07).

    No forma part de l'experiment: la pregunta no té resposta de referència ni
    fitxers font, i les respostes no s'avaluen. Es desa com un experiment de tipus
    «consulta individual», amb una sola pregunta i una sola repetició.
    """
    projecte = get_object_or_404(Projecte, pk=pk)
    if request.method == "POST":
        form = ConsultaForm(request.POST, projecte=projecte)
        if form.is_valid():
            d = form.cleaned_data
            with transaction.atomic():
                pregunta = Pregunta.objects.create(text=d["pregunta"].strip(), idioma="",
                                                   nota="Consulta individual de demostració")
                experiment = Experiment.objects.create(
                    projecte=projecte, corpus=d["corpus"], bateria=None, mode=Experiment.Mode.INDIVIDUAL,
                    nom=f"Consulta: {pregunta.text[:80]}", k=config.K, repeticions=1,
                    temperatura=config.TEMPERATURA, max_tokens=config.MAX_TOKENS, num_ctx=config.NUM_CTX,
                    versio_prompt=config.VERSIO_PROMPT, text_prompt=serveis.text_prompt(config.VERSIO_PROMPT),
                )
                experiment.models_llm.set([*d["models_grans"], *d["models_petits"]])
            processos.consulta(experiment, pregunta)
            return redirect("experiments:consulta_resultat", pk=experiment.pk)
    else:
        form = ConsultaForm(projecte=projecte)
    anteriors = projecte.experiments.filter(mode=Experiment.Mode.INDIVIDUAL).order_by("-data_creacio")[:15]
    return render(request, "experiments/consulta.html", {"projecte": projecte, "form": form, "anteriors": anteriors})


def consulta_resultat(request, pk):
    experiment = get_object_or_404(Experiment, pk=pk, mode=Experiment.Mode.INDIVIDUAL)
    recuperacio = experiment.recuperacions.select_related("pregunta").first()
    pregunta = recuperacio.pregunta if recuperacio else None
    grups = []
    for tipus, titol in (("gran", "Models grans"), ("petit", "Models petits (locals amb RAG)")):
        respostes = [(m, Execucio.objects.filter(recuperacio=recuperacio, model_llm=m).first() if recuperacio else None)
                     for m in experiment.models_llm.filter(tipus=tipus).order_by("nom")]
        if respostes:
            grups.append((titol, respostes))
    fetes, previstes = resultats.progres(experiment)
    registre = processos.ultim_registre(f"consulta_{pk}")
    pendent = fetes < previstes and _en_marxa(registre)
    return render(request, "experiments/consulta_resultat.html", {
        "experiment": experiment, "pregunta": pregunta, "recuperacio": recuperacio,
        "fragments": recuperacio.fragments.select_related("document").order_by("ordre") if recuperacio else [],
        "grups": grups, "fetes": fetes, "previstes": previstes, "pendent": pendent,
        "linies": processos.ultimes_linies(registre, 6) if registre and not pendent and fetes < previstes else [],
    })
