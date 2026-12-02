from django import template

register = template.Library()


@register.filter
def primeiro_nome(usuario):
    """Apenas o primeiro nome do usuário (ou a parte antes do @ do login, se o nome não estiver cadastrado)."""
    if not usuario or not getattr(usuario, "is_authenticated", False):
        return ""
    nome = (usuario.first_name or "").strip()
    if nome:
        return nome.split()[0]
    return usuario.get_username().split("@")[0].split(".")[0].capitalize()
