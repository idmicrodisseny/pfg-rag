"""Executa un experiment per lots i en desa tots els resultats al registre.

Fase 1, recuperació: per a cada pregunta es recuperen els k fragments una sola
vegada i es desen com a Recuperacio, compartida per tots els models.
Fase 2, generació: model a model, es carrega el model, es generen les respostes
de totes les repeticions i preguntes, i es descarrega abans de passar al següent.

Cada resultat es desa en el moment, i abans de cada pas es comprova si ja existeix.
Per això l'ordre es pot interrompre i tornar a llançar: continua on ho havia deixat.

Ús:
    python -u manage.py executar_experiment 1
    python -u manage.py executar_experiment 1 --preguntes F1 K1 --repeticions 1   (prova parcial)
"""

import subprocess

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from experiments import serveis
from experiments.models import Document, Execucio, Experiment, FragmentRecuperat, Pregunta, Recuperacio


def commit_actual():
    """Commit del repositori, amb "+canvis" si hi ha fitxers modificats sense desar."""
    arrel = settings.BASE_DIR.parent
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=arrel,
                                capture_output=True, text=True, check=True).stdout.strip()
        # El registre és el resultat que s'està generant: no compta com a canvi del codi
        canvis = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--",
                                 ".", ":!data/registre.sqlite3"], cwd=arrel,
                                capture_output=True, text=True, check=True).stdout.strip()
        return commit + ("+canvis" if canvis else "")
    except (OSError, subprocess.CalledProcessError):
        return "desconegut"


class Command(BaseCommand):
    help = "Executa un experiment per lots: recuperació i generació, amb registre de cada resultat."

    def add_arguments(self, parser):
        parser.add_argument("experiment", type=int)
        parser.add_argument("--preguntes", nargs="+", help="Limita l'execució a aquests codis de pregunta.")
        parser.add_argument("--repeticions", type=int, help="Limita el nombre de repeticions (prova parcial).")
        parser.add_argument("--pregunta", type=int, help="Consulta individual: identificador de la pregunta.")

    def handle(self, *args, **o):
        try:
            experiment = Experiment.objects.get(pk=o["experiment"])
        except Experiment.DoesNotExist:
            raise CommandError(f"No existeix l'experiment {o['experiment']}.")

        if o["pregunta"]:   # consulta individual (fora de la bateria)
            preguntes = list(Pregunta.objects.filter(pk=o["pregunta"]))
            if not preguntes:
                raise CommandError(f"No existeix la pregunta {o['pregunta']}.")
        else:
            preguntes = list(experiment.bateria.preguntes.order_by("id"))
        if o["preguntes"]:
            preguntes = [p for p in preguntes if p.codi in o["preguntes"]]
        repeticions = min(o["repeticions"] or experiment.repeticions, experiment.repeticions)
        models_llm = list(experiment.models_llm.order_by("-local", "nom"))
        parcial = (bool(o["preguntes"]) or repeticions < experiment.repeticions) and not o["pregunta"]

        experiment.estat = Experiment.Estat.EN_CURS
        experiment.data_inici = experiment.data_inici or timezone.now()
        experiment.commit_codi = commit_actual()
        experiment.save()
        self.stdout.write(f"Experiment {experiment.pk} «{experiment}» · commit {experiment.commit_codi}")
        self.stdout.write(f"{len(preguntes)} preguntes × {len(models_llm)} models × {repeticions} repeticions")

        try:
            recuperacions = self.fase_recuperacio(experiment, preguntes)
            errors = self.fase_generacio(experiment, models_llm, recuperacions, repeticions)
        except KeyboardInterrupt:
            experiment.estat = Experiment.Estat.PENDENT
            experiment.save()
            self.stdout.write("\nInterromput. Torna a llançar l'ordre per continuar.")
            return
        except CommandError:
            experiment.estat = Experiment.Estat.PENDENT   # es pot reprendre
            experiment.save()
            raise
        except Exception:
            experiment.estat = Experiment.Estat.ERROR
            experiment.save()
            raise

        if parcial:
            experiment.estat = Experiment.Estat.PENDENT
        else:
            experiment.estat = Experiment.Estat.ACABAT
            experiment.data_fi = timezone.now()
        experiment.save()
        self.stdout.write(f"\nFet. Execucions amb error: {errors}. Estat: {experiment.get_estat_display()}")

    # -------------------------------------------------------------------
    def fase_recuperacio(self, experiment, preguntes):
        self.stdout.write("\n== Fase 1: recuperació")
        recuperacions = {r.pregunta_id: r for r in experiment.recuperacions.filter(pregunta__in=preguntes)}
        pendents = [p for p in preguntes if p.pk not in recuperacions]
        if not pendents:
            self.stdout.write("Totes les recuperacions ja estaven fetes.")
            return [recuperacions[p.pk] for p in preguntes]

        documents = dict(Document.objects.filter(corpus=experiment.corpus)
                         .values_list("ruta_relativa", "pk"))
        index = serveis.obrir_index(experiment.corpus.colleccio_chroma)
        for pregunta in pendents:
            temps, fragments, _ = serveis.recuperar(index, pregunta.text, experiment.k)
            fonts = set(pregunta.fitxers_font)
            rang = next((i for i, (fitxer, _, _) in enumerate(fragments, start=1) if fitxer in fonts), None)
            with transaction.atomic():
                recuperacio = Recuperacio.objects.create(
                    experiment=experiment, pregunta=pregunta, temps_recuperacio_s=temps,
                    encert_top5=(rang is not None) if fonts else None,
                    rang_primer_encert=rang,
                )
                FragmentRecuperat.objects.bulk_create([
                    FragmentRecuperat(recuperacio=recuperacio, document_id=documents[fitxer],
                                      ordre=i, text=text, puntuacio=puntuacio)
                    for i, (fitxer, text, puntuacio) in enumerate(fragments, start=1)
                ])
            recuperacions[pregunta.pk] = recuperacio
            self.stdout.write(f"{pregunta.codi:4} {temps:.2f} s · rang {rang or '-'}")
        serveis.tancar_index(index)
        return [recuperacions[p.pk] for p in preguntes]

    # -------------------------------------------------------------------
    def fase_generacio(self, experiment, models_llm, recuperacions, repeticions):
        self.stdout.write("\n== Fase 2: generació")
        errors = 0
        for model_llm in models_llm:
            # Les execucions que van acabar en error es tornen a fer
            fetes = set(Execucio.objects.filter(recuperacio__in=recuperacions, model_llm=model_llm, error="")
                        .values_list("recuperacio_id", "repeticio"))
            pendents = [(rep, r) for rep in range(1, repeticions + 1) for r in recuperacions
                        if (r.pk, rep) not in fetes]
            self.stdout.write(f"\n-- {model_llm.identificador}: {len(pendents)} execucions pendents")
            if not pendents:
                continue

            try:
                carrega = serveis.preparar_model(model_llm, experiment.num_ctx)
            except Exception as e:
                raise CommandError(f"No es pot carregar {model_llm.identificador} ({e}). "
                                   "Comprova que Ollama està en marxa i torna a llançar l'ordre.")
            if carrega is not None:
                self.stdout.write(f"Càrrega del model: {carrega:.1f} s")

            contextos = {}
            for rep, recuperacio in pendents:
                if recuperacio.pk not in contextos:
                    contextos[recuperacio.pk] = serveis.context_de(recuperacio)
                pregunta = recuperacio.pregunta
                r = serveis.generar(model_llm, pregunta.text, contextos[recuperacio.pk], experiment)
                if r.error.startswith("ConnectionError"):
                    # Si el servei no respon, no es desa cap error: s'atura i es reprèn després
                    raise CommandError(f"{model_llm.identificador} no respon ({r.error[:120]}). "
                                       "Torna a llançar l'ordre quan el servei estigui disponible.")
                total = (recuperacio.temps_recuperacio_s + r.temps_generacio_s
                         if r.temps_generacio_s is not None else None)
                Execucio.objects.update_or_create(
                    recuperacio=recuperacio, model_llm=model_llm, repeticio=rep, defaults=dict(
                    resposta=r.text, temps_generacio_s=r.temps_generacio_s, temps_total_s=total,
                    tokens_entrada=r.tokens_entrada, tokens_sortida=r.tokens_sortida,
                    tokens_pensament=r.tokens_pensament,
                    cost_estimat_eur=serveis.cost_estimat_eur(model_llm, r),
                    memoria_pic_mb=r.memoria_mb, dispositiu=r.dispositiu,
                    abstencio=serveis.es_abstencio(r.text) if not r.error else False,
                    error=r.error,
                ))
                if r.versio_model and not model_llm.versio:
                    model_llm.versio = r.versio_model
                    model_llm.save(update_fields=["versio"])
                if r.error:
                    errors += 1
                    self.stdout.write(f"rep {rep} · {pregunta.codi:4} ERROR {r.error[:150]}")
                else:
                    self.stdout.write(f"rep {rep} · {pregunta.codi:4} {r.temps_generacio_s:5.1f} s · "
                                      f"{r.tokens_sortida} tokens{' · abstenció' if serveis.es_abstencio(r.text) else ''}")

            serveis.alliberar_model(model_llm)
        return errors
