from django import forms

from .models import Cliente, Interacao

CAMPO = "w-full px-3 py-2 text-xs text-white placeholder-indigo-400 bg-indigo-950 border border-indigo-600 rounded-lg focus:outline-none focus:border-indigo-300"


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["nome", "regiao", "documento", "telefone_comercial", "email", "comprador", "whatsapp_direto",
                  "perfil_compra", "margem_desejada", "frequencia_compra", "faixa_preco_ano", "etapa",
                  "status_whatsapp", "proxima_acao", "objecao", "data_ultimo_contato", "ativo"]
        widgets = {
            "data_ultimo_contato": forms.DateInput(attrs={"type": "date"}),
            "objecao": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            if isinstance(campo.widget, forms.CheckboxInput):
                campo.widget.attrs.update({"class": "rounded bg-indigo-950 border-indigo-600 text-indigo-500"})
            else:
                campo.widget.attrs.setdefault("class", CAMPO)


class InteracaoForm(forms.ModelForm):
    proxima_acao = forms.CharField(required=False, max_length=200, label="Próxima ação",
                                   widget=forms.TextInput(attrs={"class": CAMPO,
                                                                 "placeholder": "Ex.: enviar laudo do Onix na quinta"}))

    class Meta:
        model = Interacao
        fields = ["canal", "resumo", "resultado"]
        widgets = {"resumo": forms.Textarea(attrs={"rows": 3, "class": CAMPO}),
                   "resultado": forms.TextInput(attrs={"class": CAMPO, "placeholder": "Ex.: pediu tabela"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["canal"].widget.attrs.update({"class": CAMPO})
