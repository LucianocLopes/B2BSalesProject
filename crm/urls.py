from django.urls import path

from . import views

app_name = "crm"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("clientes/", views.cliente_lista, name="cliente_lista"),
    path("clientes/novo/", views.cliente_form, name="nova"),
    path("clientes/<int:pk>/", views.cliente_detalhe, name="cliente_detalhe"),
    path("clientes/<int:pk>/editar/", views.cliente_form, name="editar"),
    path("<int:pk>/", views.detalhe, name="detalhe"),
    path("<int:pk>/interacao/", views.registrar_interacao, name="interacao"),
    path("<int:cliente_pk>/socios/novo/", views.socio_novo, name="socio_novo"),
    path("socios/<int:pk>/editar/", views.socio_editar, name="socio_editar"),
    path("socios/<int:pk>/excluir/", views.socio_excluir, name="socio_excluir"),
    path("<int:cliente_pk>/documentos/novo/", views.documento_novo, name="documento_novo"),
    path("documentos/<int:pk>/excluir/", views.documento_excluir, name="documento_excluir"),
    path("<int:cliente_pk>/decisores/novo/", views.decisor_novo, name="decisor_novo"),
    path("decisores/<int:pk>/editar/", views.decisor_editar, name="decisor_editar"),
    path("decisores/<int:pk>/excluir/", views.decisor_excluir, name="decisor_excluir"),
    path("cadencia/", views.cadencia, name="cadencia"),
    path("rotina/", views.rotina, name="rotina"),
]
