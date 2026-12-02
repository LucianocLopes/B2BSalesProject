from django.contrib import admin

from .models import MetaMensal, PerfilUsuario


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "cargo", "telefone", "email_confirmado")
    list_filter = ("email_confirmado",)
    search_fields = ("usuario__username", "usuario__first_name", "cargo")


@admin.register(MetaMensal)
class MetaMensalAdmin(admin.ModelAdmin):
    list_display = ("ano", "mes", "vendas_objetivo", "faturamento_objetivo")
