"""Registre d'experiments del prototip.

Cada classe correspon a una entitat del diagrama docs/diagrama-entitats.png.
Criteri d'eliminació: les composicions del diagrama (rombe ple) fan servir
CASCADE, i les associacions fan servir PROTECT, de manera que no es pot
esborrar per error un corpus, una pregunta o un model que ja té resultats.
"""

from django.db import models


# ---------------------------------------------------------------------------
# Organització i material de partida
# ---------------------------------------------------------------------------

class Projecte(models.Model):
    nom = models.CharField(max_length=200, unique=True)
    descripcio = models.TextField(blank=True)
    data_creacio = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "projecte"
        verbose_name_plural = "projectes"
        ordering = ["-data_creacio"]

    def __str__(self):
        return self.nom


class Corpus(models.Model):
    projecte = models.ForeignKey(Projecte, on_delete=models.PROTECT, related_name="corpus")
    nom = models.CharField(max_length=200)
    ruta = models.CharField(max_length=500)
    colleccio_chroma = models.CharField(max_length=100)
    # Paràmetres d'indexació (D5)
    model_embeddings = models.CharField(max_length=200)
    mida_fragment = models.PositiveIntegerField()
    solapament = models.PositiveIntegerField()
    # Resultat de la indexació (buit fins que s'indexa)
    num_fragments = models.PositiveIntegerField(null=True, blank=True)
    data_indexacio = models.DateTimeField(null=True, blank=True)
    dispositiu = models.CharField(max_length=50, blank=True)
    temps_indexacio_s = models.FloatField(null=True, blank=True)

    class Meta:
        verbose_name = "corpus"
        verbose_name_plural = "corpus"
        constraints = [
            models.UniqueConstraint(fields=["projecte", "nom"], name="corpus_unic_per_projecte"),
        ]

    def __str__(self):
        return self.nom


class Document(models.Model):
    class Font(models.TextChoices):
        DJANGO = "django", "Django"
        DRF = "drf", "Django REST framework"
        VUE = "vue", "Vue"
        QUASAR = "quasar", "Quasar"
        DOCKER = "docker", "Docker"

    corpus = models.ForeignKey(Corpus, on_delete=models.CASCADE, related_name="documents")
    ruta_relativa = models.CharField(max_length=500)
    font = models.CharField(max_length=20, choices=Font.choices)
    hash = models.CharField(max_length=64)
    num_fragments = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "document"
        verbose_name_plural = "documents"
        constraints = [
            models.UniqueConstraint(fields=["corpus", "ruta_relativa"], name="document_unic_per_corpus"),
        ]

    def __str__(self):
        return self.ruta_relativa


class ModelLLM(models.Model):
    class Proveidor(models.TextChoices):
        OLLAMA = "ollama", "Ollama (local)"
        GOOGLE = "google", "Google AI Studio"
        GROQ = "groq", "Groq"
        OPENROUTER = "openrouter", "OpenRouter"

    class Tipus(models.TextChoices):
        PETIT = "petit", "Petit"
        GRAN = "gran", "Gran"

    nom = models.CharField(max_length=100)
    proveidor = models.CharField(max_length=20, choices=Proveidor.choices)
    identificador = models.CharField(max_length=200, unique=True)
    tipus = models.CharField(max_length=10, choices=Tipus.choices)
    local = models.BooleanField()
    versio = models.CharField(max_length=200, blank=True)
    # Tarifes públiques per milió de tokens, en la moneda en què es publiquen
    preu_entrada_1M = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    preu_sortida_1M = models.DecimalField(max_digits=10, decimal_places=4, default=0)

    class Meta:
        verbose_name = "model de llenguatge"
        verbose_name_plural = "models de llenguatge"
        ordering = ["tipus", "nom"]

    def __str__(self):
        return self.nom


class Bateria(models.Model):
    class Estat(models.TextChoices):
        ESBORRANY = "esborrany", "Esborrany"
        CONGELADA = "congelada", "Congelada"

    nom = models.CharField(max_length=200)
    versio = models.CharField(max_length=20)
    estat = models.CharField(max_length=20, choices=Estat.choices, default=Estat.ESBORRANY)
    data = models.DateField()

    class Meta:
        verbose_name = "bateria"
        verbose_name_plural = "bateries"
        constraints = [
            models.UniqueConstraint(fields=["nom", "versio"], name="bateria_unica_per_versio"),
        ]

    def __str__(self):
        return f"{self.nom} {self.versio}"


class Pregunta(models.Model):
    class Tipus(models.TextChoices):
        FACTUAL = "factual", "Factual"
        COMPARATIVA = "comparativa", "Comparativa"
        EXPLICATIVA = "explicativa", "Explicativa"
        SINTESI = "sintesi", "Síntesi"

    class Dificultat(models.TextChoices):
        BAIXA = "baixa", "Baixa"
        MITJANA = "mitjana", "Mitjana"
        ALTA = "alta", "Alta"

    # Buida per a les consultes individuals (RF-UI-07)
    bateria = models.ForeignKey(
        Bateria, on_delete=models.CASCADE, null=True, blank=True, related_name="preguntes"
    )
    codi = models.CharField(max_length=20, blank=True)
    text = models.TextField()
    # Buits a les preguntes de control i a les consultes individuals
    tipus = models.CharField(max_length=20, choices=Tipus.choices, blank=True)
    dificultat = models.CharField(max_length=10, choices=Dificultat.choices, blank=True)
    tecnologies = models.JSONField(default=list, blank=True)
    integracio = models.BooleanField(default=False)
    cas_real = models.BooleanField(default=False)
    control_sense_resposta = models.BooleanField(default=False)
    resposta_referencia = models.TextField(blank=True)
    punts_clau = models.JSONField(default=list, blank=True)
    fitxers_font = models.JSONField(default=list, blank=True)
    idioma = models.CharField(max_length=5, default="en")
    nota = models.TextField(blank=True)

    class Meta:
        verbose_name = "pregunta"
        verbose_name_plural = "preguntes"
        constraints = [
            models.UniqueConstraint(
                fields=["bateria", "codi"],
                condition=models.Q(bateria__isnull=False),
                name="codi_unic_per_bateria",
            ),
        ]

    def __str__(self):
        return self.codi or self.text[:60]


# ---------------------------------------------------------------------------
# Execució
# ---------------------------------------------------------------------------

class Experiment(models.Model):
    class Mode(models.TextChoices):
        INDIVIDUAL = "individual", "Consulta individual"
        LOT = "lot", "Bateria per lots"

    class Estat(models.TextChoices):
        PENDENT = "pendent", "Pendent"
        EN_CURS = "en_curs", "En curs"
        ACABAT = "acabat", "Acabat"
        ERROR = "error", "Error"

    projecte = models.ForeignKey(Projecte, on_delete=models.PROTECT, related_name="experiments")
    corpus = models.ForeignKey(Corpus, on_delete=models.PROTECT, related_name="experiments")
    bateria = models.ForeignKey(
        Bateria, on_delete=models.PROTECT, null=True, blank=True, related_name="experiments"
    )
    models_llm = models.ManyToManyField(ModelLLM, related_name="experiments")
    nom = models.CharField(max_length=200)
    mode = models.CharField(max_length=20, choices=Mode.choices)
    # Configuració de la prova (D5, D7, D8 i prompt v1)
    k = models.PositiveSmallIntegerField(default=5)
    repeticions = models.PositiveSmallIntegerField(default=3)
    temperatura = models.FloatField(default=0.0)
    max_tokens = models.PositiveIntegerField(default=512)
    num_ctx = models.PositiveIntegerField(default=4096)
    versio_prompt = models.CharField(max_length=20, default="v1")
    text_prompt = models.TextField()
    estat = models.CharField(max_length=20, choices=Estat.choices, default=Estat.PENDENT)
    # Commit del codi i de la bateria amb què s'ha executat ("+canvis" si hi havia canvis sense desar)
    commit_codi = models.CharField(max_length=60, blank=True)
    data_creacio = models.DateTimeField(auto_now_add=True)
    data_inici = models.DateTimeField(null=True, blank=True)
    data_fi = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "experiment"
        verbose_name_plural = "experiments"
        ordering = ["-data_creacio"]

    def __str__(self):
        return self.nom


class Recuperacio(models.Model):
    """Context recuperat una sola vegada per experiment i pregunta,
    compartit per les execucions de tots els models."""

    experiment = models.ForeignKey(Experiment, on_delete=models.CASCADE, related_name="recuperacions")
    pregunta = models.ForeignKey(Pregunta, on_delete=models.PROTECT, related_name="recuperacions")
    temps_recuperacio_s = models.FloatField()
    # Diagnòstic de la recuperació; buit si la pregunta no té fitxers font
    encert_top5 = models.BooleanField(null=True, blank=True)
    rang_primer_encert = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "recuperació"
        verbose_name_plural = "recuperacions"
        constraints = [
            models.UniqueConstraint(fields=["experiment", "pregunta"], name="una_recuperacio_per_pregunta"),
        ]

    def __str__(self):
        return f"{self.experiment} · {self.pregunta}"


class FragmentRecuperat(models.Model):
    recuperacio = models.ForeignKey(Recuperacio, on_delete=models.CASCADE, related_name="fragments")
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="fragments_recuperats")
    ordre = models.PositiveSmallIntegerField()
    text = models.TextField()
    puntuacio = models.FloatField()

    class Meta:
        verbose_name = "fragment recuperat"
        verbose_name_plural = "fragments recuperats"
        ordering = ["recuperacio", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["recuperacio", "ordre"], name="ordre_unic_per_recuperacio"),
        ]

    def __str__(self):
        return f"[{self.ordre}] {self.document}"


class Execucio(models.Model):
    recuperacio = models.ForeignKey(Recuperacio, on_delete=models.CASCADE, related_name="execucions")
    model_llm = models.ForeignKey(ModelLLM, on_delete=models.PROTECT, related_name="execucions")
    repeticio = models.PositiveSmallIntegerField()
    resposta = models.TextField(blank=True)
    # Temps en segons (RNF-02: resolució mínima de 0,1 s)
    temps_generacio_s = models.FloatField(null=True, blank=True)
    temps_total_s = models.FloatField(null=True, blank=True)
    tokens_entrada = models.PositiveIntegerField(null=True, blank=True)
    tokens_sortida = models.PositiveIntegerField(null=True, blank=True)
    # Raonament intern que alguns models externs fan i facturen com a sortida
    tokens_pensament = models.PositiveIntegerField(null=True, blank=True)
    # Cost (D9)
    cost_estimat_eur = models.DecimalField(max_digits=14, decimal_places=8, null=True, blank=True)
    memoria_pic_mb = models.FloatField(null=True, blank=True)
    dispositiu = models.CharField(max_length=50, blank=True)
    abstencio = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "execució"
        verbose_name_plural = "execucions"
        constraints = [
            models.UniqueConstraint(
                fields=["recuperacio", "model_llm", "repeticio"], name="execucio_unica"
            ),
        ]

    def __str__(self):
        return f"{self.recuperacio} · {self.model_llm} · rep. {self.repeticio}"


# ---------------------------------------------------------------------------
# Avaluació
# ---------------------------------------------------------------------------

class Avaluacio(models.Model):
    execucio = models.OneToOneField(Execucio, on_delete=models.CASCADE, related_name="avaluacio")
    faithfulness = models.FloatField(null=True, blank=True)
    answer_relevancy = models.FloatField(null=True, blank=True)
    model_jutge = models.CharField(max_length=200)
    versio_jutge = models.CharField(max_length=200, blank=True)
    resposta_bruta_jutge = models.TextField(blank=True)
    cost_jutge = models.DecimalField(max_digits=14, decimal_places=8, null=True, blank=True)
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "avaluació"
        verbose_name_plural = "avaluacions"

    def __str__(self):
        return f"Avaluació de {self.execucio}"


class RevisioManual(models.Model):
    """Revisió manual d'una resposta per validar el model jutge (D10).

    Es fa a cegues: qui revisa posa la seva puntuació abans de veure la del jutge.
    """
    avaluacio = models.OneToOneField(Avaluacio, on_delete=models.CASCADE, related_name="revisio_manual")
    fidelitat_manual = models.FloatField(help_text="Proporció d'afirmacions sostingudes pel context (0-1)")
    rellevancia_manual = models.FloatField(help_text="Rellevància normalitzada (0-1) a partir d'una escala d'1 a 5")
    coincideix_amb_jutge = models.BooleanField(help_text="Les dues mètriques difereixen com a màxim 0,25 de les del jutge")
    comentari = models.TextField(blank=True)
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "revisió manual"
        verbose_name_plural = "revisions manuals"

    def __str__(self):
        return f"Revisió de {self.avaluacio.execucio}"
