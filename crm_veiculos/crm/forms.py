from django import forms
from .models import Decisor, Empresa, EscalaQuantidade, FaixaTempoPatio, Interacao, Metrica, Visita

DATA = lambda: forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        exclude = ["criado_em"]
        widgets = {"observacoes": forms.Textarea(attrs={"rows": 3})}


class DecisorForm(forms.ModelForm):
    class Meta:
        model = Decisor
        exclude = ["empresa"]
        widgets = {"observacoes": forms.Textarea(attrs={"rows": 3})}


class _ComDecisor(forms.ModelForm):
    def __init__(self, *a, empresa=None, **k):
        super().__init__(*a, **k)
        if empresa:
            self.fields["decisor"].queryset = empresa.decisores.all()


class InteracaoForm(_ComDecisor):
    class Meta:
        model = Interacao
        fields = ["decisor", "tipo", "resumo", "resposta_cliente", "proximo_contato"]
        widgets = {"proximo_contato": DATA(), "resumo": forms.Textarea(attrs={"rows": 3}),
                   "resposta_cliente": forms.Textarea(attrs={"rows": 3})}


class VisitaForm(_ComDecisor):
    class Meta:
        model = Visita
        fields = ["decisor", "data", "latitude", "longitude", "espaco_fisico", "veiculos_observados", "referencias",
                  "necessidades", "resumo", "proximo_contato"]
        widgets = {"data": DATA(), "proximo_contato": DATA(),
                   "latitude": forms.HiddenInput(), "longitude": forms.HiddenInput(),
                   **{f: forms.Textarea(attrs={"rows": 3}) for f in
                      ["espaco_fisico", "veiculos_observados", "referencias", "necessidades", "resumo"]}}


class MetricaForm(forms.ModelForm):
    class Meta:
        model = Metrica
        fields = ["limite_tp", "desconto_tp_curto", "desconto_tp_longo", "escalonado_para_todos", "observacao"]


class EscalaForm(forms.ModelForm):
    class Meta:
        model = EscalaQuantidade
        fields = ["qtd_minima", "acrescimo"]


class FaixaForm(forms.ModelForm):
    class Meta:
        model = FaixaTempoPatio
        fields = ["descricao", "tp_min", "tp_max", "acrescimo", "entra_no_escalonamento"]


EscalaFormSet = forms.inlineformset_factory(Metrica, EscalaQuantidade, form=EscalaForm, extra=1, can_delete=True)
FaixaFormSet = forms.inlineformset_factory(Metrica, FaixaTempoPatio, form=FaixaForm, extra=1, can_delete=True)


class ImportForm(forms.Form):
    arquivo = forms.FileField(label="Arquivo do estoque (.xlsx ou .csv)")
    substituir = forms.BooleanField(required=False, label="Desativar veículos que não estão no arquivo")


class AtendimentoForm(forms.Form):
    """Formulário montado dinamicamente a partir das perguntas do roteiro."""
    def __init__(self, *a, empresa, roteiro, **k):
        super().__init__(*a, **k)
        self.perguntas = list(roteiro.perguntas.all())
        self.fields["decisor"] = forms.ModelChoiceField(empresa.decisores.all(), required=False, label="Falou com")
        for p in self.perguntas:
            if p.tipo == "sim_nao":
                f = forms.ChoiceField(choices=[("Sim", "Sim"), ("Não", "Não")], widget=forms.RadioSelect, required=p.obrigatoria)
            elif p.tipo == "opcoes":
                f = forms.ChoiceField(choices=[("", "— selecione —")] + [(o, o) for o in p.lista_opcoes()], required=p.obrigatoria)
            else:
                f = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=p.obrigatoria)
            f.label, f.help_text = f"{p.ordem}. {p.texto}", p.dica
            self.fields[f"p_{p.pk}"] = f
        self.fields["observacoes"] = forms.CharField(label="Observações da conversa", required=False,
                                                     widget=forms.Textarea(attrs={"rows": 4}))
        self.fields["proximo_contato"] = forms.DateField(label="Agendar próximo contato", required=False, widget=DATA())


from .models import AvaliacaoItem, ItemAvaliacao, MidiaVeiculo, Veiculo  # noqa: E402


class AvaliacaoItemForm(forms.ModelForm):
    class Meta:
        model = AvaliacaoItem
        fields = ["estado", "gasto_previsto", "observacao"]
        widgets = {"observacao": forms.Textarea(attrs={"rows": 2})}


AvaliacaoFormSet = forms.inlineformset_factory(Veiculo, AvaliacaoItem, form=AvaliacaoItemForm, extra=0, can_delete=False)


class MidiaForm(forms.ModelForm):
    class Meta:
        model = MidiaVeiculo
        fields = ["tipo", "arquivo", "legenda"]
        widgets = {"arquivo": forms.ClearableFileInput(attrs={"accept": "image/*,video/*", "capture": "environment"})}


class VeiculoObsForm(forms.ModelForm):
    class Meta:
        model = Veiculo
        fields = ["observacoes_gerais"]
        widgets = {"observacoes_gerais": forms.Textarea(attrs={"rows": 3})}


class NegociacaoForm(forms.Form):
    percentual = forms.DecimalField(max_digits=6, decimal_places=2, min_value=0, label="Desconto (%)")
    motivo = forms.CharField(max_length=200, required=False, label="Motivo do ajuste")


class PropostaForm(forms.Form):
    decisor = forms.ModelChoiceField(queryset=None, required=False, label="Falou com")
    validade = forms.DateField(required=False, label="Válida até", widget=forms.DateInput(attrs={"type": "date"}))
    forma_pagamento = forms.CharField(max_length=60, required=False, label="Forma de pagamento")
    condicoes = forms.CharField(required=False, label="Condições gerais", widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *a, empresa, **k):
        super().__init__(*a, **k)
        self.fields["decisor"].queryset = empresa.decisores.all()
