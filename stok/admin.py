from django.contrib import admin
from . import models


@admin.register(models.Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ("placa", "marca", "modelo", "categoria", "loja", "tempo_patio", "valor_chamada",
                    "desconto_tecnico", "valor_chamada_com_desconto", "ativo")
    list_filter = ("ativo", "empresa", "categoria", "marca", "loja")
    search_fields = ("placa", "modelo", "codigo_fipe")
    readonly_fields = ("valor_chamada_com_desconto",)


@admin.register(models.StatusLaudo)
class StatusLaudoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "descricao", "cor_hex", "ordem")
    list_editable = ("descricao", "cor_hex", "ordem")
