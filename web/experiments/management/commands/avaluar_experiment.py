"""Avalua amb el model jutge totes les respostes d'un experiment (D10).

Per a cada execució sense error i encara sense avaluació, envia al jutge la
pregunta, el context recuperat (el mateix que va rebre el model) i la resposta,
i desa la fidelitat i la rellevància. Com l'ordre d'execució, es pot interrompre
i tornar a llançar: només avalua el que falta.

Ús:
    python -u manage.py avaluar_experiment 1
    python -u manage.py avaluar_experiment 1 --limit 10          (prova)
    python -u manage.py avaluar_experiment 1 --fils 4            (peticions en paral·lel)
"""

import json
from concurrent.futures import ThreadPoolExecutor

from django.core.management.base import BaseCommand, CommandError

from experiments import serveis
from experiments.models import Avaluacio, Execucio, Experiment


class Command(BaseCommand):
    help = "Avalua amb el model jutge les respostes d'un experiment (fidelitat i rellevància)."

    def add_arguments(self, parser):
        parser.add_argument("experiment", type=int)
        parser.add_argument("--limit", type=int, help="Avalua com a màxim aquest nombre de respostes.")
        parser.add_argument("--fils", type=int, default=4, help="Peticions simultànies al jutge (per defecte 4).")
        parser.add_argument("--models", nargs="+", help="Avalua només aquests models.")

    def handle(self, *args, **o):
        try:
            experiment = Experiment.objects.get(pk=o["experiment"])
        except Experiment.DoesNotExist:
            raise CommandError(f"No existeix l'experiment {o['experiment']}.")

        # Pendents: sense avaluació, o avaluades amb una versió anterior del prompt del jutge
        versio = serveis.versio_prompt_jutge()
        pendents = (Execucio.objects
                    .filter(recuperacio__experiment=experiment, error="")
                    .exclude(avaluacio__versio_jutge__endswith=versio)
                    .select_related("recuperacio__pregunta", "model_llm")
                    .order_by("model_llm__nom", "repeticio", "recuperacio__pregunta__id"))
        if o["models"]:
            pendents = pendents.filter(model_llm__identificador__in=o["models"])
        pendents = list(pendents[: o["limit"]] if o["limit"] else pendents)
        self.stdout.write(f"Experiment {experiment.pk} «{experiment}»: {len(pendents)} respostes per avaluar "
                          f"amb {serveis.model_jutge()}")
        if not pendents:
            return

        contextos = {}
        for e in pendents:
            if e.recuperacio_id not in contextos:
                contextos[e.recuperacio_id] = serveis.context_de(e.recuperacio)

        def tasca(e):
            return e, serveis.avaluar(e.recuperacio.pregunta.text, contextos[e.recuperacio_id], e.resposta)

        errors = 0
        with ThreadPoolExecutor(max_workers=o["fils"]) as pool:
            for i, (e, r) in enumerate(pool.map(tasca, pendents), start=1):
                etiqueta = f"[{i}/{len(pendents)}] {e.model_llm.identificador:22} rep {e.repeticio} · {e.recuperacio.pregunta.codi:4}"
                if r.error:
                    errors += 1
                    self.stdout.write(f"{etiqueta} ERROR {r.error[:150]}")
                    if "AuthenticationError" in r.error or "Insufficient Balance" in r.error:
                        raise CommandError("El jutge rebutja la clau o no hi ha saldo. Revisa DEEPSEEK_API_KEY i el saldo.")
                    continue
                Avaluacio.objects.update_or_create(execucio=e, defaults=dict(
                    faithfulness=r.faithfulness, answer_relevancy=r.answer_relevancy,
                    model_jutge=serveis.model_jutge(), versio_jutge=r.versio,
                    resposta_bruta_jutge=json.dumps({
                        "resposta": r.resposta_bruta, "afirmacions": r.afirmacions,
                        "justificacio": r.justificacio, "tokens_entrada": r.tokens_entrada,
                        "tokens_sortida": r.tokens_sortida, "temps_s": r.temps_s,
                    }, ensure_ascii=False),
                ))
                self.stdout.write(f"{etiqueta} fidelitat {r.faithfulness:.2f} · rellevància {r.answer_relevancy:.2f}")

        self.stdout.write(f"\nFet. Errors: {errors} (es tornaran a provar en llançar l'ordre de nou).")
