"""Registra al projecte un corpus afegit des de la interfície, un cop indexat.

Ús:
    python manage.py registrar_corpus 1 la_meva_doc
"""

from django.core.management.base import BaseCommand, CommandError

from experiments import carrega, serveis
from experiments.models import Projecte


class Command(BaseCommand):
    help = "Registra al projecte un corpus de corpus/usuari/<nom> ja indexat a Chroma."

    def add_arguments(self, parser):
        parser.add_argument("projecte", type=int)
        parser.add_argument("nom")

    def handle(self, *args, **o):
        try:
            projecte = Projecte.objects.get(pk=o["projecte"])
        except Projecte.DoesNotExist:
            raise CommandError(f"No existeix el projecte {o['projecte']}.")
        try:
            corpus, documents = carrega.registrar_corpus(
                projecte, parametres=serveis.parametres_corpus_usuari(o["nom"]), nom=o["nom"])
        except FileNotFoundError as e:
            raise CommandError(str(e))
        self.stdout.write(f"Corpus {corpus} registrat al projecte {projecte}: "
                          f"{documents} documents i {corpus.num_fragments} fragments")
