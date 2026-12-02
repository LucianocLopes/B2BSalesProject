from django import forms

from .models import PreferenciaUsuario


class PreferenciaForm(forms.ModelForm):
    class Meta:
        model = PreferenciaUsuario
        fields = ["tema", "cor_destaque", "itens_por_pagina", "desconto_adicional_padrao", "compacto"]
