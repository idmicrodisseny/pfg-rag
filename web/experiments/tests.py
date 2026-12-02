"""Proves automàtiques dels components del prototip.

Les proves no criden cap model ni cap API i no necessiten l'índex de Chroma: les
peces externes se substitueixen per dobles de prova (mocks), de manera que es poden
executar en qualsevol equip amb `python manage.py test experiments`.
"""

import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from motor_rag import avaluacio as motor_avaluacio
from motor_rag import config
from motor_rag.prompt import FRASE_ABSTENCIO, es_abstencio, es_abstencio_literal, missatges

from . import resultats, revisio, serveis
from .models import (Avaluacio, Bateria, Corpus, Document, Execucio, Experiment, FragmentRecuperat,
                     ModelLLM, Pregunta, Projecte, Recuperacio)


def resultat_generacio(text="Answer", temps=1.0, error="", sortida=20):
    return SimpleNamespace(text=text, temps_generacio_s=temps if not error else None, tokens_entrada=100,
                           tokens_sortida=sortida, tokens_pensament=None, memoria_mb=None,
                           dispositiu="GPU", versio_model="v1", error=error)


class Dades:
    """Dades mínimes del registre per a les proves."""

    @staticmethod
    def crear(n_preguntes=6):
        projecte = Projecte.objects.create(nom="Prova")
        corpus = Corpus.objects.create(projecte=projecte, nom="corpus_v1", ruta="corpus/raw",
                                       colleccio_chroma="corpus_v1", model_embeddings="e5",
                                       mida_fragment=400, solapament=50, num_fragments=10)
        docs = [Document.objects.create(corpus=corpus, ruta_relativa=f"django/docs/d{i}.txt", font="django",
                                        hash="x", num_fragments=2) for i in range(6)]
        gran = ModelLLM.objects.create(nom="Gran", proveidor="google", identificador="gran", tipus="gran",
                                       local=False, preu_entrada_1M=Decimal("1.5"), preu_sortida_1M=Decimal("7.5"))
        petit = ModelLLM.objects.create(nom="Petit", proveidor="ollama", identificador="petit", tipus="petit", local=True)
        bateria = Bateria.objects.create(nom="Bateria", versio="v1", estat="congelada", data=timezone.now().date())
        tipus = ["factual", "comparativa", "explicativa", "sintesi"]
        preguntes = [Pregunta.objects.create(bateria=bateria, codi=f"Q{i}", text=f"Question {i}?",
                                             tipus=tipus[i % 4], dificultat="mitjana",
                                             fitxers_font=[docs[i % 6].ruta_relativa]) for i in range(n_preguntes)]
        preguntes.append(Pregunta.objects.create(bateria=bateria, codi="K1", text="Control?",
                                                 control_sense_resposta=True))
        experiment = Experiment.objects.create(projecte=projecte, corpus=corpus, bateria=bateria, nom="Exp",
                                               mode="lot", repeticions=2, text_prompt="p")
        experiment.models_llm.set([gran, petit])
        return SimpleNamespace(projecte=projecte, corpus=corpus, docs=docs, gran=gran, petit=petit,
                               bateria=bateria, preguntes=preguntes, experiment=experiment)


# ---------------------------------------------------------------------------
# Motor: prompt i abstenció
# ---------------------------------------------------------------------------

class PromptTests(TestCase):
    def test_abstencio_literal_i_variants(self):
        self.assertTrue(es_abstencio(FRASE_ABSTENCIO))
        self.assertTrue(es_abstencio_literal(FRASE_ABSTENCIO))
        variant = "The provided documentation does not contain information on configuring Celery with Redis."
        self.assertTrue(es_abstencio(variant))
        self.assertFalse(es_abstencio_literal(variant))

    def test_abstencio_seguida_de_resposta_no_compta(self):
        text = "The provided documentation does not contain information on Celery. However, you can do X."
        self.assertFalse(es_abstencio(text))

    def test_punts_de_versions_no_tallen_la_frase(self):
        self.assertTrue(es_abstencio("The provided documentation does not contain information about Django 5.2."))

    def test_resposta_normal(self):
        self.assertFalse(es_abstencio("Django 5.2 supports Python 3.10 to 3.14."))

    def test_prompt_v1_igual_que_la_plantilla(self):
        plantilla = (config.ARREL / "docs" / "template.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
        sistema_plantilla = plantilla.split("SYSTEM:\n")[1].split("\n\nUSER:")[0]
        sistema, usuari = missatges("Q?", "[1] ctx")
        self.assertEqual(sistema, sistema_plantilla)
        self.assertIn("Question: Q?", usuari)


# ---------------------------------------------------------------------------
# Motor: avaluació amb el jutge
# ---------------------------------------------------------------------------

class JutgeTests(TestCase):
    def test_abstencio_es_puntua_per_regla_sense_cridar_el_jutge(self):
        with mock.patch.object(motor_avaluacio, "_cridar_jutge") as crida:
            r = motor_avaluacio.avaluar("Q?", "ctx", FRASE_ABSTENCIO)
        crida.assert_not_called()
        self.assertEqual((r.faithfulness, r.answer_relevancy), (1.0, 0.0))

    def test_fidelitat_i_rellevancia(self):
        contingut = json.dumps({"claims": [{"claim": "a", "supported": True}, {"claim": "b", "supported": True},
                                           {"claim": "c", "supported": False}, {"claim": "d", "supported": True}],
                                "relevance": 4, "justification": "ok"})
        resposta = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=contingut))],
                                   model="deepseek-flash", system_fingerprint="fp",
                                   usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5))
        with mock.patch.object(motor_avaluacio, "_cridar_jutge", return_value=resposta):
            r = motor_avaluacio.avaluar("Q?", "ctx", "Some answer.")
        self.assertAlmostEqual(r.faithfulness, 0.75)
        self.assertAlmostEqual(r.answer_relevancy, 0.75)
        self.assertTrue(r.versio.endswith(motor_avaluacio.VERSIO_PROMPT_JUTGE))

    def test_error_del_jutge_es_retorna(self):
        with mock.patch.object(motor_avaluacio, "_cridar_jutge", side_effect=RuntimeError("caiguda")):
            r = motor_avaluacio.avaluar("Q?", "ctx", "Some answer.")
        self.assertIn("caiguda", r.error)


# ---------------------------------------------------------------------------
# Cost (D9)
# ---------------------------------------------------------------------------

class CostTests(TestCase):
    def setUp(self):
        self.d = Dades.crear()

    def test_cost_local(self):
        cost = serveis.cost_estimat_eur(self.d.petit, resultat_generacio(temps=10.0))
        esperat = config.POTENCIA_INFERENCIA_W * 10 / 3600 / 1000 * config.PREU_KWH_EUR
        self.assertAlmostEqual(float(cost), esperat, places=9)

    def test_cost_api_amb_tarifa_i_canvi(self):
        cost = serveis.cost_estimat_eur(self.d.gran, resultat_generacio(sortida=1000))
        esperat = (100 * 1.5 + 1000 * 7.5) / 1_000_000 * config.TIPUS_CANVI_USD_EUR
        self.assertAlmostEqual(float(cost), esperat, places=7)

    def test_execucio_amb_error_no_te_cost(self):
        self.assertIsNone(serveis.cost_estimat_eur(self.d.gran, resultat_generacio(error="x")))


# ---------------------------------------------------------------------------
# Criteri de comparabilitat
# ---------------------------------------------------------------------------

class ComparabilitatTests(TestCase):
    def test_veredictes(self):
        v = resultats._veredicte
        self.assertEqual(v(-0.2, -0.3, -0.1, 10), "gran")
        self.assertEqual(v(0.2, 0.1, 0.3, 10), "petit")
        self.assertEqual(v(0.0, -0.05, 0.05, 10), "comparable")
        self.assertEqual(v(-0.05, -0.15, 0.05, 10), "no_concloent")
        self.assertEqual(v(0.0, -0.05, 0.05, 3), "insuficient")

    def test_interval_es_reproduible(self):
        dades = [0.1, -0.2, 0.05, 0.0, 0.3, -0.1]
        self.assertEqual(resultats._interval_bootstrap(dades), resultats._interval_bootstrap(dades))

    def _avaluar(self, d, diferencia):
        """Puntuacions: el gran sempre 0,9; el petit 0,9 + diferència."""
        for p in d.preguntes:
            if p.control_sense_resposta:
                continue
            r = Recuperacio.objects.create(experiment=d.experiment, pregunta=p, temps_recuperacio_s=0.1)
            for model, valor in ((d.gran, 0.9), (d.petit, 0.9 + diferencia)):
                e = Execucio.objects.create(recuperacio=r, model_llm=model, repeticio=1, resposta="x")
                Avaluacio.objects.create(execucio=e, faithfulness=valor, answer_relevancy=valor, model_jutge="j")

    def test_model_petit_comparable(self):
        d = Dades.crear(n_preguntes=8)
        self._avaluar(d, -0.02)
        total = resultats.comparativa_qualitat(d.experiment)["models"][0]["files"][0]
        self.assertEqual((total["grup"], total["veredicte"]), ("Total", "comparable"))

    def test_model_gran_millor(self):
        d = Dades.crear(n_preguntes=8)
        self._avaluar(d, -0.3)
        total = resultats.comparativa_qualitat(d.experiment)["models"][0]["files"][0]
        self.assertEqual(total["veredicte"], "gran")

    def test_sense_models_grans_no_hi_ha_comparativa(self):
        d = Dades.crear()
        d.experiment.models_llm.set([d.petit])
        self.assertIsNone(resultats.comparativa_qualitat(d.experiment))


# ---------------------------------------------------------------------------
# Execució per lots
# ---------------------------------------------------------------------------

class ExecucioTests(TestCase):
    def setUp(self):
        self.d = Dades.crear(n_preguntes=3)
        fragments = [(doc.ruta_relativa, f"text {i}", 0.9 - i / 100) for i, doc in enumerate(self.d.docs[:5])]
        self.pegats = [
            mock.patch.object(serveis, "obrir_index", return_value="index"),
            mock.patch.object(serveis, "tancar_index"),
            mock.patch.object(serveis, "recuperar", return_value=(0.05, fragments, "ctx")),
            mock.patch.object(serveis, "preparar_model", return_value=None),
            mock.patch.object(serveis, "alliberar_model"),
            # git status sobre tot el repositori és lent i no és el que es prova aquí
            mock.patch("experiments.management.commands.executar_experiment.commit_actual", return_value="prova"),
        ]
        for p in self.pegats:
            p.start()
        self.addCleanup(mock.patch.stopall)

    def executar(self, **opcions):
        import io
        call_command("executar_experiment", self.d.experiment.pk, stdout=io.StringIO(), **opcions)

    def test_execucio_completa_i_reprenible(self):
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio()) as generar:
            self.executar()
            self.assertEqual(Recuperacio.objects.count(), 4)
            self.assertEqual(FragmentRecuperat.objects.count(), 20)
            self.assertEqual(Execucio.objects.count(), 4 * 2 * 2)   # preguntes × models × repeticions
            crides = generar.call_count
            self.executar()                                        # tornar-la a llançar no duplica res
            self.assertEqual(generar.call_count, crides)
        self.d.experiment.refresh_from_db()
        self.assertEqual(self.d.experiment.estat, Experiment.Estat.ACABAT)

    def test_tots_els_models_reben_el_mateix_context(self):
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio()) as generar:
            self.executar(preguntes=["Q0"], repeticions=1)
        contextos = {c.args[2] for c in generar.call_args_list}
        self.assertEqual(len(contextos), 1)

    def test_si_el_servei_no_respon_s_atura_sense_desar_errors(self):
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio(error="ConnectionError: x")):
            with self.assertRaises(CommandError):
                self.executar()
        self.assertEqual(Execucio.objects.count(), 0)
        self.d.experiment.refresh_from_db()
        self.assertEqual(self.d.experiment.estat, Experiment.Estat.PENDENT)

    def test_execucions_amb_error_es_repeteixen(self):
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio(error="RateLimit")):
            self.executar(preguntes=["Q0"], repeticions=1)
        self.assertEqual(Execucio.objects.exclude(error="").count(), 2)
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio()):
            self.executar(preguntes=["Q0"], repeticions=1)
        self.assertEqual(Execucio.objects.exclude(error="").count(), 0)
        self.assertEqual(Execucio.objects.count(), 2)

    def test_abstencio_es_detecta(self):
        with mock.patch.object(serveis, "generar", return_value=resultat_generacio(text=FRASE_ABSTENCIO)):
            self.executar(preguntes=["K1"], repeticions=1)
        self.assertTrue(all(Execucio.objects.values_list("abstencio", flat=True)))


# ---------------------------------------------------------------------------
# Revisió manual del jutge
# ---------------------------------------------------------------------------

class RevisioTests(TestCase):
    def test_coincidencia_amb_tolerancia(self):
        a = SimpleNamespace(faithfulness=0.8, answer_relevancy=1.0)
        self.assertTrue(revisio.coincideix(a, 0.6, 0.75))
        self.assertFalse(revisio.coincideix(a, 0.5, 1.0))

    def test_mostra_fixa_i_sense_abstencions(self):
        d = Dades.crear(n_preguntes=8)
        for p in d.preguntes:
            r = Recuperacio.objects.create(experiment=d.experiment, pregunta=p, temps_recuperacio_s=0.1)
            for model in (d.gran, d.petit):
                e = Execucio.objects.create(recuperacio=r, model_llm=model, repeticio=1, resposta="x")
                versio = "regla d'abstenció" if p.codi == "Q1" else "deepseek · jutge-v2"
                Avaluacio.objects.create(execucio=e, faithfulness=0.5, answer_relevancy=0.5, model_jutge="j",
                                         versio_jutge=versio)
        mostra = revisio.mostra(d.experiment)
        self.assertEqual([a.pk for a in mostra], [a.pk for a in revisio.mostra(d.experiment)])
        self.assertFalse(any(a.versio_jutge.startswith("regla") for a in mostra))


# ---------------------------------------------------------------------------
# Pantalles
# ---------------------------------------------------------------------------

class PantallesTests(TestCase):
    def setUp(self):
        self.d = Dades.crear()

    def test_pantalles_responen(self):
        pk, pr = self.d.experiment.pk, self.d.projecte.pk
        for url in ["/", f"/projecte/{pr}/", f"/projecte/{pr}/experiment/nou/", f"/projecte/{pr}/consulta/",
                    f"/experiment/{pk}/", f"/experiment/{pk}/execucio/", f"/experiment/{pk}/pregunta/Q0/",
                    f"/experiment/{pk}/revisio/", f"/experiment/{pk}/exportar.csv", f"/experiment/{pk}/exportar.json"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_crear_experiment_des_de_la_web(self):
        resposta = self.client.post(f"/projecte/{self.d.projecte.pk}/experiment/nou/", {
            "nom": "Nou", "corpus": self.d.corpus.pk, "models_grans": [self.d.gran.pk],
            "models_petits": [self.d.petit.pk], "bateria": self.d.bateria.pk, "repeticions": 3, "k": 5})
        nou = Experiment.objects.get(nom="Nou")
        self.assertRedirects(resposta, f"/experiment/{nou.pk}/execucio/")
        self.assertEqual(nou.temperatura, config.TEMPERATURA)
        self.assertEqual(nou.models_llm.count(), 2)

    def test_consulta_individual_queda_fora_dels_experiments(self):
        with mock.patch("experiments.processos.llancar") as llancar:
            self.client.post(f"/projecte/{self.d.projecte.pk}/consulta/", {
                "corpus": self.d.corpus.pk, "pregunta": "How?", "models_petits": [self.d.petit.pk]})
        consulta = Experiment.objects.get(mode=Experiment.Mode.INDIVIDUAL)
        self.assertIsNone(consulta.bateria)
        self.assertIn("--pregunta", llancar.call_args.args[0])
        self.assertNotContains(self.client.get("/"), "How?")

    def test_pujada_de_carpeta_ignora_rutes_perilloses(self):
        from .views_gestio import _desar_carpeta
        import tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        with tempfile.TemporaryDirectory() as tmp:
            desti = Path(tmp) / "doc"
            fitxers = [SimpleUploadedFile("a.md", b"# A"), SimpleUploadedFile("b.md", b"# B"),
                       SimpleUploadedFile("c.exe", b"x")]
            n = _desar_carpeta(desti, fitxers, ["arrel/a.md", "arrel/../../fora/b.md", "arrel/c.exe"])
            self.assertEqual(n, 2)
            self.assertFalse((Path(tmp) / "fora").exists())
            self.assertTrue((desti / "a.md").exists())
