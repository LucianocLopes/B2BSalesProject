FAIXAS_VALOR = [
    ("ate_50k", "Até 50k"),
    ("50k_90k", "50k a 90k"),
    ("90k_150k", "90k a 150k"),
    ("acima_150k", "Acima de 150k"),
]

MODELOS_OPCOES = [
    ("populares", "Populares"),
    ("utilitarios", "Utilitários"),
    ("suvs", "SUVs"),
    ("pickup", "Pick-up"),
    ("van", "Van"),
]

FAIXAS_ANO = [
    ("menor_2020", "Menor 2020"),
    ("2021", "2021"),
    ("2022", "2022"),
    ("2023", "2023"),
    ("2024", "2024"),
    ("2025", "2025"),
    ("2026", "2026"),
]

FREQUENCIAS_MENSAL = [
    ("esporadica", "Esporádica (sob demanda)"),
    ("1_2_mes", "1 a 2 unidades / mês"),
    ("3_5_mes", "3 a 5 unidades / mês"),
    ("6_10_mes", "6 a 10 unidades / mês"),
    ("acima_10_mes", "Acima de 10 unidades / mês"),
]




from django import forms

from .models import Cliente, ClienteDocumento, ContatoDecisor, Interacao, Socio

CAMPO = "w-full px-3 py-2 text-xs text-white placeholder-indigo-400 bg-indigo-950 border border-indigo-600 rounded-lg focus:outline-none focus:border-indigo-300"


class ClienteForm(forms.ModelForm):
    """Cadastro do cliente. Perfil de compra (faixa, frequência, modelos e ano) é opcional e gravado em perfil_detalhe."""

    faixa_valor = forms.ChoiceField(label="Faixa de valor", choices=FAIXAS_VALOR, required=False)
    frequencia_mensal = forms.ChoiceField(label="Frequência mensal", choices=FREQUENCIAS_MENSAL, required=False)
    modelos = forms.MultipleChoiceField(label="Modelos de interesse", choices=MODELOS_OPCOES,
                                        widget=forms.CheckboxSelectMultiple, required=False)
    faixa_ano = forms.MultipleChoiceField(label="Faixa de ano", choices=FAIXAS_ANO,
                                          widget=forms.CheckboxSelectMultiple, required=False)

    class Meta:
        model = Cliente
        fields = ["nome", "razao_social", "nome_fantasia", "cnpj", "inscricao_estadual", "logradouro", "numero",
                  "complemento", "bairro", "cidade", "uf", "cep", "regiao", "telefone_comercial", "email",
                  "comprador", "whatsapp_direto", "margem_desejada", "etapa",
                  "status_whatsapp", "proxima_acao", "objecao", "data_ultimo_contato", "ativo"]
        widgets = {
            "data_ultimo_contato": forms.DateInput(attrs={"type": "date"}),
            "objecao": forms.Textarea(attrs={"rows": 3}),
        }

    CAMPOS_PERFIL = ("faixa_valor", "frequencia_mensal", "modelos", "faixa_ano")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            if isinstance(campo.widget, forms.CheckboxInput):
                campo.widget.attrs.update({"class": "rounded bg-indigo-950 border-indigo-600 text-indigo-500"})
            else:
                campo.widget.attrs.setdefault("class", CAMPO)
        detalhe = self.instance.perfil_detalhe or {}
        for chave in self.CAMPOS_PERFIL:
            if chave in detalhe:
                self.initial[chave] = detalhe[chave]

    def save(self, commit=True):
        """Grava o perfil nos campos de texto do modelo (para listas e PDF) e em perfil_detalhe (para edição)."""
        cliente = super().save(commit=False)
        dados = {"faixa_valor": self.cleaned_data.get("faixa_valor") or "",
                 "frequencia_mensal": self.cleaned_data.get("frequencia_mensal") or "",
                 "modelos": list(self.cleaned_data.get("modelos") or []),
                 "faixa_ano": list(self.cleaned_data.get("faixa_ano") or [])}
        cliente.perfil_detalhe = dados
        cliente.frequencia_compra = dict(FREQUENCIAS_MENSAL).get(dados["frequencia_mensal"], "")
        faixa_ano = ", ".join(dict(FAIXAS_ANO).get(a, a) for a in dados["faixa_ano"])
        cliente.faixa_preco_ano = " · ".join(x for x in (dict(FAIXAS_VALOR).get(dados["faixa_valor"], ""), faixa_ano) if x)
        cliente.perfil_compra = ", ".join(dict(MODELOS_OPCOES).get(m, m) for m in dados["modelos"])
        if commit:
            cliente.save()
            self.save_m2m()
        return cliente

    def clean_cnpj(self):
        cnpj = self.cleaned_data.get("cnpj", "")
        if cnpj:
            outro = Cliente.objects.exclude(cnpj="").exclude(pk=self.instance.pk).filter(cnpj=cnpj).first()
            if outro:
                raise forms.ValidationError(f"Este CNPJ já está cadastrado no cliente “{outro.nome}”.")
        return cnpj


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


class SocioForm(forms.ModelForm):
    """Sócio ou administrador legal. A participação dos administradores não pode passar de 100%."""

    class Meta:
        model = Socio
        fields = ["nome", "papel", "cpf", "rg", "orgao_expedidor", "data_nascimento", "estado_civil", "endereco",
                  "email", "telefone", "administrador", "porcentagem_empresa", "grau_influencia", "decisor"]
        widgets = {"data_nascimento": forms.DateInput(attrs={"type": "date"}),
                   "porcentagem_empresa": forms.NumberInput(attrs={"step": "0.01", "min": "0", "max": "100"})}

    def __init__(self, *args, cliente=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.cliente = cliente or getattr(self.instance, "cliente", None)
        for campo in self.fields.values():
            if isinstance(campo.widget, forms.CheckboxInput):
                campo.widget.attrs.update({"class": "rounded bg-indigo-950 border-indigo-600 text-indigo-500"})
            else:
                campo.widget.attrs.setdefault("class", CAMPO)

    def clean(self):
        dados = super().clean()
        if dados.get("porcentagem_empresa") is None:
            dados["porcentagem_empresa"] = 0
        if not dados.get("grau_influencia"):
            dados["grau_influencia"] = "MEDIO"
        if dados.get("administrador") and self.cliente:
            outros = Socio.objects.filter(cliente=self.cliente, administrador=True).exclude(pk=self.instance.pk)
            total = sum(s.porcentagem_empresa for s in outros) + (dados.get("porcentagem_empresa") or 0)
            if total > 100:
                self.add_error("porcentagem_empresa",
                               f"A soma das participações dos administradores passaria de 100% ({total}%).")
        return dados


class ContatoDecisorForm(forms.ModelForm):
    class Meta:
        model = ContatoDecisor
        fields = ["nome", "telefone", "email", "observacoes"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault("class", CAMPO)


class ClienteDocumentoForm(forms.ModelForm):
    """Documento do cliente. Pode ser vinculado a um administrador (ex.: CNH de um sócio)."""

    EXTENSOES = (".pdf", ".jpg", ".jpeg", ".png", ".webp")

    class Meta:
        model = ClienteDocumento
        fields = ["tipo", "administrador", "arquivo", "descricao"]

    def __init__(self, *args, cliente=None, **kwargs):
        super().__init__(*args, **kwargs)
        cliente = cliente or getattr(self.instance, "cliente", None)
        self.fields["administrador"].queryset = (Socio.objects.filter(cliente=cliente, administrador=True)
                                                 if cliente else Socio.objects.none())
        self.fields["administrador"].label = "Administrador vinculado (opcional)"
        for campo in self.fields.values():
            campo.widget.attrs.setdefault("class", CAMPO)
        self.fields["arquivo"].widget.attrs.update({"accept": ".pdf,.jpg,.jpeg,.png,.webp"})

    def clean_arquivo(self):
        arquivo = self.cleaned_data.get("arquivo")
        if arquivo and not arquivo.name.lower().endswith(self.EXTENSOES):
            raise forms.ValidationError("Use PDF, JPG, PNG ou WEBP.")
        if arquivo and arquivo.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Arquivo maior que 10 MB.")
        return arquivo


from django import forms
from .models import Cliente
