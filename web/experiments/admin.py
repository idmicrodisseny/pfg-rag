from django.contrib import admin

from . import models


@admin.register(models.Projecte)
class ProjecteAdmin(admin.ModelAdmin):
    list_display = ["nom", "data_creacio"]


@admin.register(models.Corpus)
class CorpusAdmin(admin.ModelAdmin):
    list_display = ["nom", "projecte", "model_embeddings", "num_fragments", "data_indexacio"]


@admin.register(models.Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["ruta_relativa", "font", "num_fragments", "corpus"]
    list_filter = ["font", "corpus"]
    search_fields = ["ruta_relativa"]


@admin.register(models.ModelLLM)
class ModelLLMAdmin(admin.ModelAdmin):
    list_display = ["nom", "identificador", "proveidor", "tipus", "local"]
    list_filter = ["tipus", "proveidor"]


@admin.register(models.Bateria)
class BateriaAdmin(admin.ModelAdmin):
    list_display = ["nom", "versio", "estat", "data"]


@admin.register(models.Pregunta)
class PreguntaAdmin(admin.ModelAdmin):
    list_display = ["codi", "tipus", "dificultat", "integracio", "control_sense_resposta", "bateria"]
    list_filter = ["bateria", "tipus", "dificultat", "integracio", "control_sense_resposta"]
    search_fields = ["codi", "text"]


@admin.register(models.Experiment)
class ExperimentAdmin(admin.ModelAdmin):
    list_display = ["nom", "projecte", "mode", "estat", "data_creacio"]
    list_filter = ["estat", "mode"]


@admin.register(models.Recuperacio)
class RecuperacioAdmin(admin.ModelAdmin):
    list_display = ["experiment", "pregunta", "temps_recuperacio_s", "encert_top5", "rang_primer_encert"]
    list_filter = ["experiment"]


@admin.register(models.FragmentRecuperat)
class FragmentRecuperatAdmin(admin.ModelAdmin):
    list_display = ["recuperacio", "ordre", "document", "puntuacio"]


@admin.register(models.Execucio)
class ExecucioAdmin(admin.ModelAdmin):
    list_display = ["recuperacio", "model_llm", "repeticio", "temps_total_s", "abstencio"]
    list_filter = ["model_llm", "abstencio"]


@admin.register(models.Avaluacio)
class AvaluacioAdmin(admin.ModelAdmin):
    list_display = ["execucio", "faithfulness", "answer_relevancy", "model_jutge"]


@admin.register(models.RevisioManual)
class RevisioManualAdmin(admin.ModelAdmin):
    list_display = ["avaluacio", "fidelitat_manual", "rellevancia_manual", "coincideix_amb_jutge"]
