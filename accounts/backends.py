from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOuUsuarioBackend(ModelBackend):
    """Entra com o e-mail ou o nome de usuário, sem diferenciar maiúsculas e minúsculas.
    A senha continua diferenciando maiúsculas e minúsculas."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if not username or password is None:
            return None
        texto = username.strip()
        usuario = (get_user_model().objects
                   .filter(Q(username__iexact=texto) | Q(email__iexact=texto))
                   .order_by("id").first())
        if usuario is None:
            return None
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
