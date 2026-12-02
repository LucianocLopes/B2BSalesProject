from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import (LoginView, LogoutView, PasswordResetCompleteView, PasswordResetConfirmView,
                                       PasswordResetDoneView, PasswordResetView)
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_GET

from . import indicadores
from .forms import CadastroForm, LoginForm, MinhaContaForm
from .models import APPS_PADRAO_NOVO_USUARIO
from .services import perfil_de


class EntrarView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class SairView(LogoutView):
    next_page = "accounts:login"


def _enviar_confirmacao(request, usuario):
    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    link = request.build_absolute_uri(reverse("accounts:confirmar", args=[uid, token]))
    corpo = render_to_string("accounts/email/confirmacao.txt", {"nome": usuario.first_name or usuario.username,
                                                                "link": link})
    send_mail("Confirme seu cadastro no B2B Sales", corpo, settings.DEFAULT_FROM_EMAIL, [usuario.email])


def cadastro(request):
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        partes = dados["nome"].split(" ", 1)
        usuario = get_user_model().objects.create_user(
            username=dados["email"], email=dados["email"], password=dados["senha1"], is_active=False,
            first_name=partes[0], last_name=partes[1] if len(partes) > 1 else "")
        perfil_de(usuario)
        perfil = usuario.perfil
        perfil.telefone = dados["telefone"]
        perfil.cargo = dados["cargo"]
        perfil.apps_liberados = list(APPS_PADRAO_NOVO_USUARIO)
        perfil.save()
        _enviar_confirmacao(request, usuario)
        return redirect("accounts:cadastro_enviado")
    return render(request, "accounts/cadastro.html", {"form": form})


def cadastro_enviado(request):
    return render(request, "accounts/cadastro_enviado.html")


def confirmar_email(request, uidb64, token):
    try:
        usuario = get_user_model().objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, get_user_model().DoesNotExist):
        usuario = None
    if usuario is not None and default_token_generator.check_token(usuario, token):
        usuario.is_active = True
        usuario.save(update_fields=["is_active"])
        perfil = perfil_de(usuario)
        perfil.email_confirmado = True
        perfil.save(update_fields=["email_confirmado"])
        messages.success(request, "E-mail confirmado. Agora é só entrar.")
        return redirect("accounts:login")
    return render(request, "accounts/confirmacao_invalida.html", status=400)


class SenhaEsqueciView(PasswordResetView):
    template_name = "accounts/senha_esqueci.html"
    email_template_name = "accounts/email/senha_reset.txt"
    subject_template_name = "accounts/email/senha_reset_assunto.txt"
    success_url = "/contas/senha/enviada/"


class SenhaEnviadaView(PasswordResetDoneView):
    template_name = "accounts/senha_enviada.html"


class SenhaRedefinirView(PasswordResetConfirmView):
    template_name = "accounts/senha_redefinir.html"
    success_url = "/contas/senha/concluida/"


class SenhaConcluidaView(PasswordResetCompleteView):
    template_name = "accounts/senha_concluida.html"


@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html", {"ind": indicadores.calcular(request.user)})


@login_required
def minha_conta(request):
    perfil = perfil_de(request.user)
    form = MinhaContaForm(request.POST or None, instance=perfil)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dados atualizados.")
        return redirect("accounts:minha_conta")
    return render(request, "accounts/minha_conta.html", {"form": form, "perfil": perfil})
