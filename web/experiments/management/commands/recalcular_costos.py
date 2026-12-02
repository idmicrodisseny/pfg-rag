"""Recalcula el cost estimat de les execucions d'un experiment (D9).

El cost no depèn del model sinó de les hipòtesis (potència, preu del kWh, tarifes
de les API i tipus de canvi), de manera que es pot recalcular en qualsevol moment
a partir dels temps i dels tokens desats, sense tornar a executar res.

Ús:
    python manage.py recalcular_costos 1
"""

from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError

from experiments import serveis
from experiments.models import Execucio, Experiment


class Command(BaseCommand):
    help = "Recalcula el cost estimat de totes les execucions d'un experiment amb les hipòtesis actuals."

    def add_arguments(self, parser):
        parser.add_argument("experiment", type=int)

    def handle(self, *args, **o):
        if not Experiment.objects.filter(pk=o["experiment"]).exists():
            raise CommandError(f"No existeix l'experiment {o['experiment']}.")
        execucions = Execucio.objects.filter(recuperacio__experiment_id=o["experiment"]).select_related("model_llm")
        canviades, sense = 0, 0
        for e in execucions:
            r = SimpleNamespace(error=e.error, temps_generacio_s=e.temps_generacio_s,
                                tokens_entrada=e.tokens_entrada, tokens_sortida=e.tokens_sortida,
                                tokens_pensament=e.tokens_pensament)
            cost = serveis.cost_estimat_eur(e.model_llm, r)
            if cost is None:
                sense += 1
            if cost != e.cost_estimat_eur:
                e.cost_estimat_eur = cost
                e.save(update_fields=["cost_estimat_eur"])
                canviades += 1
        self.stdout.write(f"{execucions.count()} execucions · {canviades} actualitzades · {sense} sense cost "
                          "(falten hipòtesis o tarifes)")
