from django import forms
from django.core.exceptions import ValidationError
from django.forms import BaseInlineFormSet

from .models import EscalaQuantidade, FaixaTempoPatio, Metrica, Veiculo


class DecimalBRField(forms.DecimalField):
    """Número decimal que aceita vírgula ou ponto ('2000,50' ou '2000.50'), sem o limite de percentual."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip()
            if "," in value:
                value = value.replace(".", "").replace(",", ".")
        return super().to_python(value)


class PercentualField(DecimalBRField):
    """Percentual de 0 a 100 que aceita vírgula ou ponto decimal ('3,5' ou '3.5').

    O formato brasileiro usa ',' como decimal e '.' como milhar. Só removemos o '.' quando há ','
    no valor; assim '3.5' continua valendo 3,5 e '1.234,5' vira 1234,5.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("max_digits", 5)
        kwargs.setdefault("decimal_places", 2)
        kwargs.setdefault("min_value", 0)
        kwargs.setdefault("max_value", 100)
        super().__init__(**kwargs)

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip()
            if "," in value:
                value = value.replace(".", "").replace(",", ".")
        return super().to_python(value)


class ImportForm(forms.Form):
    arquivo = forms.FileField(label="Arquivo do estoque (.xlsx ou .csv)")
    substituir = forms.BooleanField(required=False, label="Desativar veículos que não estão no arquivo")


class VeiculoObsForm(forms.ModelForm):
    class Meta:
        model = Veiculo
        fields = ["observacoes_gerais"]
        widgets = {"observacoes_gerais": forms.Textarea(attrs={"rows": 3})}


class MetricaForm(forms.ModelForm):
    desconto_tp_curto = PercentualField(label="Desconto máximo (%) para TP até o limite")
    desconto_tp_longo = PercentualField(label="Desconto máximo (%) para TP acima do limite")

    class Meta:
        model = Metrica
        fields = ["limite_tp", "desconto_tp_curto", "desconto_tp_longo", "escalonado_para_todos", "observacao"]
        labels = {
            "limite_tp": "Limite de tempo de pátio (dias)",
            "escalonado_para_todos": "Escalonamento por quantidade vale também para TP até o limite",
            "observacao": "Observação para a equipe",
        }


class EscalaForm(forms.ModelForm):
    acrescimo = PercentualField(label="Acréscimo (%)")

    class Meta:
        model = EscalaQuantidade
        fields = ["qtd_minima", "acrescimo"]
        labels = {"qtd_minima": "A partir de (veículos no lote)"}


class FaixaForm(forms.ModelForm):
    acrescimo = PercentualField(label="Acréscimo (%)")

    class Meta:
        model = FaixaTempoPatio
        fields = ["descricao", "tp_min", "tp_max", "acrescimo", "entra_no_escalonamento"]


class BaseEscalaFormSet(BaseInlineFormSet):
    """Impede duas escalas com a mesma quantidade, com mensagem clara (antes aparecia como erro de unicidade)."""

    def clean(self):
        # Checa a duplicidade ANTES da validação padrão do Django, que levantaria outra mensagem.
        vistas = set()
        for form in self.forms:
            if not hasattr(form, "cleaned_data") or (self.can_delete and self._should_delete_form(form)):
                continue
            qtd = form.cleaned_data.get("qtd_minima")
            if qtd is None:
                continue
            if qtd in vistas:
                raise ValidationError(f"A escala para {qtd} veículo(s) foi informada mais de uma vez.")
            vistas.add(qtd)
        super().clean()


EscalaFormSet = forms.inlineformset_factory(Metrica, EscalaQuantidade, form=EscalaForm, formset=BaseEscalaFormSet,
                                            extra=1, can_delete=True)
FaixaFormSet = forms.inlineformset_factory(Metrica, FaixaTempoPatio, form=FaixaForm, extra=1, can_delete=True)


class PropostaForm(forms.Form):
    """Dados da proposta. Todos os campos são opcionais: a proposta pode sair sem cliente cadastrado."""
    cliente = forms.ModelChoiceField(queryset=None, required=False, label="Cliente cadastrado",
                                     empty_label="— sem vínculo —")
    cliente_nome = forms.CharField(max_length=150, required=False, label="Nome do cliente (sem cadastro)")
    validade = forms.DateField(required=False, label="Válida até", widget=forms.DateInput(attrs={"type": "date"}))
    forma_pagamento = forms.CharField(max_length=60, required=False, label="Forma de pagamento")
    observacoes = forms.CharField(required=False, label="Observações", widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, **kwargs):
        from crm.models import Cliente
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.filter(ativo=True)


from .models import AvaliacaoItem, MidiaVeiculo  # noqa: E402


class AvaliacaoItemForm(forms.ModelForm):
    gasto_previsto = DecimalBRField(max_digits=12, decimal_places=2, min_value=0, label="Gasto previsto (R$)")

    class Meta:
        model = AvaliacaoItem
        fields = ["estado", "gasto_previsto", "observacao"]
        labels = {"gasto_previsto": "Gasto previsto (R$)", "observacao": "Observações"}
        widgets = {"observacao": forms.TextInput(attrs={"placeholder": "Ex.: risco na porta do motorista"})}


AvaliacaoFormSet = forms.inlineformset_factory(Veiculo, AvaliacaoItem, form=AvaliacaoItemForm, extra=0, can_delete=False)


class MidiaForm(forms.ModelForm):
    class Meta:
        model = MidiaVeiculo
        fields = ["tipo", "arquivo", "legenda"]
        labels = {"legenda": "Legenda (opcional)"}
        widgets = {"arquivo": forms.ClearableFileInput(attrs={"accept": "image/*,video/*", "capture": "environment"})}


class ResultadoPropostaForm(forms.ModelForm):
    """Resultado da proposta: venda (status), faturamento realizado e situação da entrega."""

    faturamento_realizado = DecimalBRField(max_digits=14, decimal_places=2, required=False,
                                           label="Faturamento realizado (R$)")

    class Meta:
        from .models import Proposta
        model = Proposta
        fields = ["status", "faturamento_realizado", "entrega_status"]
        labels = {"status": "Situação da proposta", "faturamento_realizado": "Faturamento realizado (R$)",
                  "entrega_status": "Entrega do veículo"}
        widgets = {"status": forms.Select(), "entrega_status": forms.Select()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault("class", "w-full px-3 py-2 text-xs text-white bg-indigo-950 border border-indigo-600 rounded-lg focus:outline-none focus:border-indigo-300")
        self.fields["faturamento_realizado"].required = False

    def clean(self):
        dados = super().clean()
        if dados.get("status") == "aceita" and not dados.get("faturamento_realizado"):
            self.add_error("faturamento_realizado", "Informe o faturamento realizado para propostas aceitas.")
        return dados
