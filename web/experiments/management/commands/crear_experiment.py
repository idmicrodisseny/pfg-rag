"""Crea un experiment al registre amb la configuració de les decisions tancades.

Mentre no hi hagi la pantalla de configuració, aquesta ordre fa el mateix paper:
fixa la bateria, els models i els paràmetres de la prova (RF-UI-04 a RF-UI-06, RD-03).

Ús:
    python manage.py crear_experiment --nom "Prova locals"
    python manage.py crear_experiment --nom "Experiment complet" --models llama3.2:3b gemini-3.8-flash
"""

from django.core.management.base import BaseCommand, CommandError

from experiments import serveis
from experiments.models import Bateria, Corpus, Experiment, ModelLLM, Projecte
from motor_rag import config


class Command(BaseCommand):
    help = "Crea un experiment per lots amb la configuració per defecte (D5, D7, D8, prompt v1)."

    def add_arguments(self, parser):
        parser.add_argument("--nom", required=True)
        parser.add_argument("--models", nargs="+",
                            help="Identificadors dels models. Per defecte, els quatre locals.")
        parser.add_argument("--bateria", default="v1", help="Versió de la bateria (per defecte v1).")
        parser.add_argument("--repeticions", type=int, default=3)
        parser.add_argument("--k", type=int, default=config.K)

    def handle(self, *args, **o):
        projecte = Projecte.objects.order_by("data_creacio").first()
        corpus = Corpus.objects.filter(projecte=projecte).first()
        if not projecte or not corpus:
            raise CommandError("Primer cal executar carregar_dades_inicials.")

        try:
            bateria = Bateria.objects.get(versio=o["bateria"])
        except Bateria.DoesNotExist:
            raise CommandError(f"No hi ha cap bateria amb la versió {o['bateria']}.")

        if o["models"]:
            models_llm = list(ModelLLM.objects.filter(identificador__in=o["models"]))
            falten = set(o["models"]) - {m.identificador for m in models_llm}
            if falten:
                raise CommandError(f"Models que no són al catàleg: {', '.join(sorted(falten))}")
        else:
            models_llm = list(ModelLLM.objects.filter(local=True))

        experiment = Experiment.objects.create(
            projecte=projecte, corpus=corpus, bateria=bateria, nom=o["nom"],
            mode=Experiment.Mode.LOT, k=o["k"], repeticions=o["repeticions"],
            temperatura=config.TEMPERATURA, max_tokens=config.MAX_TOKENS, num_ctx=config.NUM_CTX,
            versio_prompt=config.VERSIO_PROMPT, text_prompt=serveis.text_prompt(config.VERSIO_PROMPT),
        )
        experiment.models_llm.set(models_llm)

        n = bateria.preguntes.count()
        self.stdout.write(
            f"Experiment {experiment.pk} «{experiment}» creat: {n} preguntes × "
            f"{len(models_llm)} models × {experiment.repeticions} repeticions = "
            f"{n * len(models_llm) * experiment.repeticions} execucions"
        )
        self.stdout.write(f"Per executar-lo: python -u manage.py executar_experiment {experiment.pk}")
