from django.urls import path

from . import views

app_name = "configuracoes"

urlpatterns = [
    path("", views.tela_preferencias, name="preferencias"),
    path("preferencias/", views.salvar_preferencias, name="salvar_preferencias"),
]
