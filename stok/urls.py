from django.urls import path
from . import views as v

app_name = "stok"

urlpatterns = [
    path("", v.estoque_lista, name="estoque"),
    path("pdf/", v.estoque_pdf, name="estoque_pdf"),
    path("metrica/", v.metrica_nova, name="metrica_nova"),
    path("importar/", v.estoque_importar, name="estoque_importar"),
    path("lote/", v.lote_simular, name="lote"),
    path("proposta/nova/", v.proposta_nova, name="proposta_nova"),
    path("propostas/", v.proposta_lista, name="propostas"),
    path("propostas/<int:pk>/", v.proposta_detalhe, name="proposta_detalhe"),
    path("<int:pk>/", v.veiculo_detalhe, name="veiculo_detalhe"),
    path("veiculo/<int:pk>/calcular/", v.veiculo_calcular, name="veiculo_calcular"),
]
