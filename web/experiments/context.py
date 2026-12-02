from .models import Experiment


def menu(request):
    """Experiments per lots per al menú lateral de totes les pantalles."""
    return {
        "menu_experiments": Experiment.objects.filter(mode=Experiment.Mode.LOT).order_by("pk"),
        "pantalles_experiment": ("experiment", "execucio", "pregunta", "revisio_llista", "revisio"),
    }
