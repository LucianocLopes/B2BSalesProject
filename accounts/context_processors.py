from .models import APPS_LIBERAVEIS
from .services import apps_do_usuario, perfil_de


def _versao():
    from B2BSales.versao import COMMIT
    return COMMIT if COMMIT and not COMMIT.startswith("$") else "desenvolvimento"


def navegacao(request):
    """Menu lateral e dados do usuário logado, disponíveis em todos os templates."""
    usuario = getattr(request, "user", None)
    if not usuario or not usuario.is_authenticated:
        return {}
    liberados = apps_do_usuario(usuario)
    nomes = dict(APPS_LIBERAVEIS)
    menu = [{"codigo": "painel", "nome": "Painel", "url": "accounts:dashboard", "ns": "accounts", "icone": "home"}]
    if "crm" in liberados:
        menu.append({"codigo": "crm", "nome": "CRM de clientes", "url": "crm:lista", "ns": "crm", "icone": "users"})
    if "stok" in liberados:
        menu.append({"codigo": "stok", "nome": "Estoque", "url": "stok:estoque", "ns": "stok", "icone": "car"})
        menu.append({"codigo": "propostas", "nome": "Propostas", "url": "stok:propostas", "ns": "stok", "icone": "file"})
    perfil = perfil_de(usuario)
    return {"menu_apps": menu, "nomes_apps": nomes, "perfil_usuario": perfil, "paleta_usuario": perfil.paleta,
            "versao_sistema": _versao(),
            "papel_usuario": "Administrador" if (usuario.is_staff or usuario.is_superuser) else "Usuário"}
