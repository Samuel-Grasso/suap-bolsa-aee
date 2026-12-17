from django.urls import path

from . import views

app_name = "aee"

urlpatterns = [
    path("", views.lista_estudantes, name="lista_estudantes"),
    path("estudantes/novo/", views.cadastrar_estudante, name="cadastrar_estudante"),
    path(
        "estudantes/<int:pk>/editar/",
        views.editar_estudante,
        name="editar_estudante",
    ),
    path(
        "estudantes/<int:pk>/inativar/",
        views.inativar_estudante_view,
        name="inativar_estudante",
    ),
]
