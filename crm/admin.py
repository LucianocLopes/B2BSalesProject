from django.contrib import admin

from .models import Agendamento, Cliente, Interacao


class InteracaoInline(admin.TabularInline):
    model = Interacao
    extra = 0


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("nome", "regiao", "comprador", "etapa", "status_whatsapp", "data_ultimo_contato")
    list_filter = ("etapa", "status_whatsapp", "ativo")
    search_fields = ("nome", "regiao", "comprador", "documento")
    inlines = [InteracaoInline]


@admin.register(Agendamento)
class AgendamentoAdmin(admin.ModelAdmin):
    list_display = ("cliente", "tipo", "data_hora", "status", "responsavel")
    list_filter = ("tipo", "status")
    search_fields = ("cliente__nome",)
