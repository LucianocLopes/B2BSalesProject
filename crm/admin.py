from django.contrib import admin

from .models import Cliente, Interacao


class InteracaoInline(admin.TabularInline):
    model = Interacao
    extra = 0


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("nome", "regiao", "comprador", "etapa", "status_whatsapp", "data_ultimo_contato")
    list_filter = ("etapa", "status_whatsapp", "ativo")
    search_fields = ("nome", "regiao", "comprador", "documento")
    inlines = [InteracaoInline]
