from django.contrib import admin

from .models import ParametroGlobal, PreferenciaUsuario


@admin.register(PreferenciaUsuario)
class PreferenciaUsuarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "tema", "cor_destaque", "itens_por_pagina", "desconto_adicional_padrao")
    search_fields = ("usuario__username",)


@admin.register(ParametroGlobal)
class ParametroGlobalAdmin(admin.ModelAdmin):
    list_display = ("chave", "valor", "descricao")
    search_fields = ("chave",)
