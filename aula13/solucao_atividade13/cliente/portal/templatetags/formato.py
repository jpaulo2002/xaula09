from django import template

register = template.Library()


@register.filter
def reais(centavos):
    try:
        valor = int(centavos) / 100
        texto = f"{valor:,.2f}"
        return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"
