from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import PALETAS, PerfilUsuario

CAMPO = ("w-full px-3 py-2.5 text-sm text-white placeholder-indigo-400 bg-indigo-950 border border-indigo-600 "
         "rounded-lg focus:outline-none focus:border-indigo-300 focus:ring-2 focus:ring-indigo-500/30")


class EstiloMixin:
    def estilizar(self):
        for campo in self.fields.values():
            campo.widget.attrs.setdefault("class", CAMPO)


class LoginForm(EstiloMixin, AuthenticationForm):
    username = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs={"autofocus": True,
                                                                              "placeholder": "voce@empresa.com"}))
    password = forms.CharField(label="Senha", strip=False, widget=forms.PasswordInput(attrs={"placeholder": "Sua senha"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.estilizar()

    def clean(self):
        """O backend padrão recusa contas inativas com 'credenciais inválidas'. Se a senha estiver certa e a conta
        ainda não foi confirmada, mostramos o aviso específico."""
        try:
            return super().clean()
        except ValidationError:
            texto = (self.data.get("username") or "").strip()
            senha = self.data.get("password") or ""
            usuario = (get_user_model().objects.filter(Q(username__iexact=texto) | Q(email__iexact=texto))
                       .order_by("id").first())
            if usuario and not usuario.is_active and usuario.check_password(senha):
                raise ValidationError("Confirme seu e-mail antes de entrar. Procure o link enviado no cadastro.",
                                      code="inactive")
            raise


class CadastroForm(EstiloMixin, forms.Form):
    nome = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail (será seu login)")
    telefone = forms.CharField(label="Telefone / WhatsApp", max_length=30, required=False)
    cargo = forms.CharField(label="Cargo", max_length=80, required=False)
    senha1 = forms.CharField(label="Senha", widget=forms.PasswordInput, strip=False)
    senha2 = forms.CharField(label="Repita a senha", widget=forms.PasswordInput, strip=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.estilizar()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(username__iexact=email).exists():
            raise ValidationError("Já existe uma conta com este e-mail.")
        return email

    def clean(self):
        dados = super().clean()
        if dados.get("senha1") and dados.get("senha1") != dados.get("senha2"):
            self.add_error("senha2", "As senhas não conferem.")
        if dados.get("senha1"):
            try:
                validate_password(dados["senha1"])
            except ValidationError as erro:
                self.add_error("senha1", erro)
        return dados


class MinhaContaForm(EstiloMixin, forms.ModelForm):
    nome = forms.CharField(label="Nome completo", max_length=150)
    paleta = forms.ChoiceField(label="Paleta de cores", choices=PALETAS, widget=forms.RadioSelect, required=False)

    class Meta:
        model = PerfilUsuario
        fields = ["telefone", "cargo", "paleta"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nome"].initial = self.instance.usuario.get_full_name()
        self.estilizar()
        self.fields["paleta"].widget.attrs.pop("class", None)  # rádios não recebem a classe dos campos

    def save(self, commit=True):
        perfil = super().save(commit=False)
        if self.cleaned_data.get("paleta"):
            perfil.paleta = self.cleaned_data["paleta"]  # sem paleta no envio, mantém a escolha atual
        usuario = perfil.usuario
        partes = self.cleaned_data["nome"].split(" ", 1)
        usuario.first_name = partes[0]
        usuario.last_name = partes[1] if len(partes) > 1 else ""
        if commit:
            usuario.save()
            perfil.save()
        return perfil


class ObjetivoDiarioForm(EstiloMixin, forms.ModelForm):
    class Meta:
        from .models import ObjetivoDiario
        model = ObjetivoDiario
        fields = ["ligacoes", "visitas", "agendamentos"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.estilizar()


class MetaMensalForm(EstiloMixin, forms.ModelForm):
    class Meta:
        from .models import MetaMensal
        model = MetaMensal
        fields = ["vendas_objetivo", "faturamento_objetivo"]
        labels = {"vendas_objetivo": "Vendas no mês (quantidade)", "faturamento_objetivo": "Faturamento no mês (R$)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.estilizar()
