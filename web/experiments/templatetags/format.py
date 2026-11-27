from django import template

register = template.Library()


@register.filter
def num(valor, decimals=1):
    """Número amb coma decimal, o un guió si no hi ha valor."""
    if valor is None:
        return "–"
    return f"{valor:.{int(decimals)}f}".replace(".", ",")


@register.filter
def pct(valor):
    return "–" if valor is None else f"{100 * valor:.0f} %"
