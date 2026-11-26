"""Carrega al registre les dades de partida dels experiments.

Crea (o actualitza, si ja existeixen) el projecte, el corpus amb els seus
documents, el catàleg de models de llenguatge i la bateria de preguntes.
Es pot executar tantes vegades com calgui: no duplica cap registre.

Ús:
    python manage.py carregar_dades_inicials
    python manage.py carregar_dades_inicials --bateria ../evaluation/bateria/preguntes_v1.json
"""

import hashlib
import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from experiments import serveis
from experiments.models import Bateria, Corpus, Document, ModelLLM, Pregunta, Projecte

ARREL = Path(settings.BASE_DIR).parent
BATERIA_PER_DEFECTE = ARREL / "evaluation" / "bateria" / "preguntes_v1.json"
CATALEG_MODELS = Path(__file__).resolve().parents[2] / "dades" / "models_llm.json"

NOM_PROJECTE = "Comparativa de models grans i petits amb RAG"
DESCRIPCIO_PROJECTE = (
    "Comparació de models de llenguatge grans externs i petits locals en un sistema RAG "
    "sobre documentació tècnica de Django, Django REST framework, Vue, Quasar i Docker."
)


def hash_fitxer(ruta):
    """Resum SHA-256 del contingut d'un fitxer, per detectar si canvia."""
    resum = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloc in iter(lambda: f.read(65536), b""):
            resum.update(bloc)
    return resum.hexdigest()


class Command(BaseCommand):
    help = "Carrega el projecte, el corpus, els models i la bateria de preguntes al registre."

    def add_arguments(self, parser):
        parser.add_argument("--bateria", type=Path, default=BATERIA_PER_DEFECTE,
                            help="Fitxer JSON de la bateria de preguntes.")
        parser.add_argument("--temps-indexacio", type=float, default=None,
                            help="Durada de la indexació en segons, si es vol registrar.")

    @transaction.atomic
    def handle(self, *args, **opcions):
        projecte = self.carregar_projecte()
        self.carregar_corpus(projecte, opcions["temps_indexacio"])
        self.carregar_models()
        self.carregar_bateria(opcions["bateria"])

    def carregar_projecte(self):
        projecte, creat = Projecte.objects.get_or_create(
            nom=NOM_PROJECTE, defaults={"descripcio": DESCRIPCIO_PROJECTE}
        )
        self.stdout.write(f"Projecte: {projecte} ({'creat' if creat else 'ja existia'})")
        return projecte

    def carregar_corpus(self, projecte, temps_indexacio):
        parametres = serveis.parametres_corpus()
        total, per_fitxer, data_index = serveis.estat_index()

        valors = {**parametres, "num_fragments": total, "data_indexacio": data_index}
        if temps_indexacio is not None:
            valors["temps_indexacio_s"] = temps_indexacio
        corpus, _ = Corpus.objects.update_or_create(
            projecte=projecte, nom=parametres["colleccio_chroma"], defaults=valors
        )

        for ruta_relativa, num_fragments in sorted(per_fitxer.items()):
            ruta = serveis.ruta_document(ruta_relativa)
            if not ruta.exists():
                raise CommandError(f"El fitxer {ruta_relativa} és a l'índex però no al corpus.")
            Document.objects.update_or_create(
                corpus=corpus, ruta_relativa=ruta_relativa,
                defaults={
                    "font": ruta_relativa.split("/", 1)[0],
                    "hash": hash_fitxer(ruta),
                    "num_fragments": num_fragments,
                },
            )

        self.stdout.write(
            f"Corpus: {corpus} amb {len(per_fitxer)} documents i {total} fragments"
        )
        return corpus

    def carregar_models(self):
        cataleg = json.loads(CATALEG_MODELS.read_text(encoding="utf-8"))
        for dades in cataleg["models"]:
            identificador = dades.pop("identificador")
            ModelLLM.objects.update_or_create(identificador=identificador, defaults=dades)
        self.stdout.write(f"Models de llenguatge: {len(cataleg['models'])}")

    def carregar_bateria(self, ruta):
        if not ruta.exists():
            raise CommandError(f"No es troba la bateria {ruta}")
        dades = json.loads(ruta.read_text(encoding="utf-8"))

        bateria, _ = Bateria.objects.update_or_create(
            nom="Bateria principal", versio=dades["versio"],
            defaults={"estat": dades["estat"], "data": date.fromisoformat(dades["data"])},
        )

        for p in dades["preguntes"]:
            notes = [p[camp] for camp in ("verificacio", "nota") if p.get(camp)]
            Pregunta.objects.update_or_create(
                bateria=bateria, codi=p["id"],
                defaults={
                    "text": p["pregunta"],
                    "tipus": p.get("tipus") or "",
                    "dificultat": p.get("dificultat") or "",
                    "tecnologies": p.get("tecnologies", []),
                    "integracio": p.get("integracio", False),
                    "cas_real": p.get("cas_real", False),
                    "control_sense_resposta": p.get("control_sense_resposta", False),
                    "resposta_referencia": p.get("resposta_referencia", ""),
                    "punts_clau": p.get("punts_clau", []),
                    "fitxers_font": p.get("fitxers_font", []),
                    "idioma": "en",
                    "nota": "\n".join(notes),
                },
            )

        self.stdout.write(f"Bateria: {bateria} amb {len(dades['preguntes'])} preguntes")
