from django.urls import path
from django.contrib.auth import views as auth_views

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("contas/entrar/", views.EntrarView.as_view(), name="login"),
    path("contas/sair/", views.SairView.as_view(), name="logout"),
    path("contas/cadastro/", views.cadastro, name="cadastro"),
    path("contas/cadastro/enviado/", views.cadastro_enviado, name="cadastro_enviado"),
    path("contas/confirmar/<uidb64>/<token>/", views.confirmar_email, name="confirmar"),
    path("contas/senha/esqueci/", views.SenhaEsqueciView.as_view(), name="senha_esqueci"),
    path("contas/senha/enviada/", views.SenhaEnviadaView.as_view(), name="senha_enviada"),
    path("contas/senha/redefinir/<uidb64>/<token>/", views.SenhaRedefinirView.as_view(), name="senha_redefinir"),
    path("contas/senha/concluida/", views.SenhaConcluidaView.as_view(), name="senha_concluida"),
    path("contas/minha-conta/", views.minha_conta, name="minha_conta"),
]
