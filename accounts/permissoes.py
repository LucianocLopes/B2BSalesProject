from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .services import pode_acessar


def acesso_app(codigo):
    """Exige login e liberação do app. Sem liberação, responde 403 (a tela não aparece para o usuário)."""

    def decorador(view):
        @wraps(view)
        def envolvida(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not pode_acessar(request.user, codigo):
                raise PermissionDenied("Este app não está liberado para o seu usuário.")
            return view(request, *args, **kwargs)
        return envolvida
    return decorador
