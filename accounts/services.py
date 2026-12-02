from .models import APPS_LIBERAVEIS, APPS_PADRAO_NOVO_USUARIO, PerfilUsuario

CODIGOS = [codigo for codigo, _ in APPS_LIBERAVEIS]


def perfil_de(usuario):
    """Perfil do usuário, criado na primeira consulta com as liberações padrão."""
    perfil, _ = PerfilUsuario.objects.get_or_create(
        usuario=usuario, defaults={"apps_liberados": list(APPS_PADRAO_NOVO_USUARIO)})
    return perfil


def apps_do_usuario(usuario):
    """Códigos dos apps que o usuário pode abrir. Administradores (staff ou superusuário) abrem todos."""
    if not usuario.is_authenticated:
        return []
    if usuario.is_staff or usuario.is_superuser:
        return list(CODIGOS)
    liberados = perfil_de(usuario).apps_liberados or []
    return [c for c in CODIGOS if c in liberados]


def pode_acessar(usuario, codigo):
    return codigo in apps_do_usuario(usuario)
