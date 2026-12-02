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
    path("propostas/<int:pk>/resultado/", v.proposta_resultado, name="proposta_resultado"),
    path("<int:pk>/", v.veiculo_detalhe, name="veiculo_detalhe"),
    path("veiculo/<int:pk>/calcular/", v.veiculo_calcular, name="veiculo_calcular"),
    path("<int:pk>/avaliacao/", v.veiculo_avaliacao, name="veiculo_avaliacao"),
    path("<int:pk>/nota/", v.veiculo_nota, name="veiculo_nota"),
    path("<int:pk>/laudo-ia/", v.veiculo_laudo_ia, name="veiculo_laudo_ia"),
    path("<int:pk>/laudo-upload/", v.veiculo_laudo_upload, name="veiculo_laudo_upload"),
    path("<int:pk>/midia/", v.veiculo_midia, name="veiculo_midia"),
    path("<int:pk>/midia/<int:midia_pk>/excluir/", v.veiculo_midia_excluir, name="veiculo_midia_excluir"),
]
