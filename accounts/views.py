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
    """Modal do usuário com abas: meus dados, objetivos diários e objetivo mensal.
    Objetivos são editados só por administradores; os demais veem os valores."""
    from datetime import date as _date
    from django.utils import timezone as _tz
    from .forms import MetaMensalForm, ObjetivoDiarioForm
    from .models import MetaMensal, ObjetivoDiario

    usuario = request.user
    admin = usuario.is_staff or usuario.is_superuser
    perfil = perfil_de(usuario)
    hoje = _tz.localdate()
    objetivo_dia, _ = ObjetivoDiario.objects.get_or_create(data=hoje)
    meta_mes, _ = MetaMensal.objects.get_or_create(ano=hoje.year, mes=hoje.month)

    form_dados = MinhaContaForm(instance=perfil)
    form_diario = ObjetivoDiarioForm(instance=objetivo_dia)
    form_mensal = MetaMensalForm(instance=meta_mes)
    alvo = request.POST.get("_form", "dados") if request.method == "POST" else None

    if request.method == "POST":
        if alvo == "dados":
            form_dados = MinhaContaForm(request.POST, instance=perfil)
            if form_dados.is_valid():
                form_dados.save()
                messages.success(request, "Dados atualizados.")
                return redirect("accounts:minha_conta")
        elif alvo in ("diario", "mensal") and not admin:
            messages.error(request, "Só administradores alteram objetivos.")
            return redirect("accounts:minha_conta")
        elif alvo == "diario":
            form_diario = ObjetivoDiarioForm(request.POST, instance=objetivo_dia)
            if form_diario.is_valid():
                form_diario.save()
                messages.success(request, "Objetivos do dia salvos.")
                return redirect("accounts:minha_conta")
        elif alvo == "mensal":
            form_mensal = MetaMensalForm(request.POST, instance=meta_mes)
            if form_mensal.is_valid():
                form_mensal.save()
                messages.success(request, "Objetivo do mês salvo.")
                return redirect("accounts:minha_conta")

    return render(request, "accounts/minha_conta.html", {
        "perfil": perfil, "form_dados": form_dados, "form_diario": form_diario, "form_mensal": form_mensal,
        "admin": admin, "hoje": hoje, "objetivo_dia": objetivo_dia, "meta_mes": meta_mes,
    })
