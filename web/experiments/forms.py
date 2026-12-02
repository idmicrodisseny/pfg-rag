from django import forms

from motor_rag import config

from .models import Bateria, Experiment, ModelLLM, Projecte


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
    models_grans = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="gran").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models grans (externs)")
    models_petits = forms.ModelMultipleChoiceField(
        queryset=ModelLLM.objects.filter(tipus="petit").order_by("nom"),
        widget=forms.CheckboxSelectMultiple, required=False, label="Models petits (locals)")
    bateria = forms.ModelChoiceField(queryset=Bateria.objects.all(), label="Bateria de preguntes")
    repeticions = forms.IntegerField(min_value=1, max_value=5, initial=3, label="Repeticions (D7)")
    k = forms.IntegerField(min_value=1, max_value=10, initial=config.K, label="Fragments recuperats, k (D5)")

    def clean(self):
        dades = super().clean()
        if not dades.get("models_grans") and not dades.get("models_petits"):
            raise forms.ValidationError("Cal triar com a mínim un model.")
        return dades
