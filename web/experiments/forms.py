from django import forms
from django.core.validators import RegexValidator

from motor_rag import config

from .models import Bateria, Corpus, Experiment, ModelLLM, Projecte


class ProjecteForm(forms.ModelForm):
    usar_corpus = forms.BooleanField(
        required=False, initial=True,
        label="Fer servir el corpus indexat actual (documentació de Django, DRF, Vue, Quasar i Docker)")

    class Meta:
        model = Projecte
        fields = ["nom", "descripcio"]
        labels = {"nom": "Nom", "descripcio": "Descripció"}
        widgets = {"descripcio": forms.Textarea(attrs={"rows": 3})}


class ExperimentForm(forms.Form):
    """Configuració d'un experiment per lots (RF-UI-04, 05, 06 i 08)."""

    nom = forms.CharField(max_length=200)
    corpus = forms.ModelChoiceField(queryset=Corpus.objects.none(), label="Corpus")
    models_grans = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="gran").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models grans (externs)")
    models_petits = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="petit").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models petits (locals)")
    bateria = forms.ModelChoiceField(queryset=Bateria.objects.all(), label="Bateria de preguntes")
    repeticions = forms.IntegerField(min_value=1, max_value=5, initial=3, label="Repeticions (D7)")
    k = forms.IntegerField(min_value=1, max_value=10, initial=config.K, label="Fragments recuperats, k (D5)")

    def __init__(self, *args, projecte=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["corpus"].queryset = Corpus.objects.filter(projecte=projecte)
        self.fields["corpus"].initial = self.fields["corpus"].queryset.first()

    def clean(self):
        dades = super().clean()
        if not dades.get("models_grans") and not dades.get("models_petits"):
            raise forms.ValidationError("Cal triar com a mínim un model.")
        return dades


class ConsultaForm(forms.Form):
    """Consulta individual de demostració (RF-UI-07), fora de l'avaluació."""

    corpus = forms.ModelChoiceField(queryset=Corpus.objects.none(), label="Documentació")
    pregunta = forms.CharField(widget=forms.Textarea(attrs={"rows": 3, "style": "width:100%"}), max_length=2000,
                               label="Pregunta sobre la documentació")
    models_grans = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="gran").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models grans (externs)")
    models_petits = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="petit").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models petits (locals)")

    def __init__(self, *args, projecte=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["corpus"].queryset = Corpus.objects.filter(projecte=projecte)
        self.fields["corpus"].initial = self.fields["corpus"].queryset.first()

    def clean(self):
        dades = super().clean()
        if not dades.get("models_grans") and not dades.get("models_petits"):
            raise forms.ValidationError("Cal triar com a mínim un model.")
        return dades


class CorpusNouForm(forms.Form):
    """Carpeta de documentació pròpia que s'afegeix com a corpus nou del projecte."""

    nom = forms.CharField(
        max_length=50, label="Nom del corpus",
        help_text="Només lletres minúscules, xifres i guió baix. Es fa servir com a nom de carpeta i de col·lecció.",
        validators=[RegexValidator(r"^[a-z0-9_]+$", "Només lletres minúscules sense accents, xifres i guió baix.")])
