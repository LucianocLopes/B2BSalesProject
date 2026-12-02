from .models import preferencias_de


def preferencias(request):
    """Disponibiliza as preferências do usuário em todos os templates como `preferencias`."""
    return {"preferencias": preferencias_de(getattr(request, "user", None))}
