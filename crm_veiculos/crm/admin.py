from django.contrib import admin
from . import models


class PerguntaInline(admin.TabularInline):
    model = models.Pergunta
    extra = 1


@admin.register(models.Roteiro)
class RoteiroAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo_negocio", "ciclo", "canal", "ativo")
    inlines = [PerguntaInline]


class RespostaInline(admin.TabularInline):
    model = models.Resposta
    extra = 0


@admin.register(models.Atendimento)
class AtendimentoAdmin(admin.ModelAdmin):
    inlines = [RespostaInline]


class EscalaInline(admin.TabularInline):
    model = models.EscalaQuantidade
    extra = 1


class FaixaInline(admin.TabularInline):
    model = models.FaixaTempoPatio
    extra = 1


@admin.register(models.Metrica)
class MetricaAdmin(admin.ModelAdmin):
    list_display = ("data", "limite_tp", "desconto_tp_curto", "desconto_tp_longo", "escalonado_para_todos")
    inlines = [EscalaInline, FaixaInline]


@admin.register(models.Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ("placa", "marca", "modelo", "categoria", "loja", "tempo_patio", "valor_chamada",
                    "desconto_tecnico", "valor_chamada_com_desconto", "ativo")
    list_filter = ("ativo", "empresa", "categoria", "marca", "loja")
    search_fields = ("placa", "modelo", "codigo_fipe")
    readonly_fields = ("valor_chamada_com_desconto",)


for m in (models.Empresa, models.Decisor, models.Interacao, models.Visita, models.FotoVisita, models.AnaliseIA,
          models.EmpresaEstoque, models.Categoria, models.Marca, models.Loja, models.ItemAvaliacao, models.NotaTecnica,
          models.MidiaVeiculo, models.Proposta, models.ItemProposta, models.HistoricoNegociacao):
    admin.site.register(m)


@admin.register(models.StatusLaudo)
class StatusLaudoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "descricao", "cor_hex", "ordem")
    list_editable = ("descricao", "cor_hex", "ordem")
