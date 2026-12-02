from .models import Projecte


def menu(request):
    """Projectes per al menú lateral de totes les pantalles."""
    return {"menu_projectes": Projecte.objects.order_by("data_creacio")}
