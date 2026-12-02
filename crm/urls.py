from django.urls import path

from . import views

app_name = "crm"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nova/", views.criar, name="nova"),
    path("<int:pk>/", views.detalhe, name="detalhe"),
    path("<int:pk>/editar/", views.editar, name="editar"),
    path("<int:pk>/interacao/", views.registrar_interacao, name="interacao"),
    path("cadencia/", views.cadencia, name="cadencia"),
    path("rotina/", views.rotina, name="rotina"),
]
