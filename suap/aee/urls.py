from django.urls import path

from . import views

app_name = "aee"

urlpatterns = [
    path("pos-login/", views.pos_login, name="pos_login"),
    path("painel/", views.painel_equipe, name="painel_equipe"),
    path("", views.lista_estudantes, name="lista_estudantes"),
    path("meus-estudantes/", views.meus_estudantes, name="meus_estudantes"),
    path("estudantes/novo/", views.cadastrar_estudante, name="cadastrar_estudante"),
    path(
        "estudantes/<int:pk>/",
        views.detalhe_estudante,
        name="detalhe_estudante",
    ),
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
    path(
        "estudantes/<int:pk>/acompanhamentos/novo/",
        views.registrar_acompanhamento_view,
        name="registrar_acompanhamento",
    ),
    path("peis/", views.lista_peis, name="lista_peis"),
    path("peis/novo/", views.cadastrar_pei, name="cadastrar_pei"),
    path("peis/<int:pk>/", views.detalhe_pei, name="detalhe_pei"),
    path("peis/<int:pk>/editar/", views.editar_pei, name="editar_pei"),
    path(
        "peis/<int:pk>/nova-versao/",
        views.nova_versao_pei_view,
        name="nova_versao_pei",
    ),
    path(
        "peis/<int:pk>/enviar-analise/",
        views.enviar_pei_para_analise_view,
        name="enviar_pei_para_analise",
    ),
    path(
        "peis/<int:pk>/aprovar/",
        views.aprovar_pei_view,
        name="aprovar_pei",
    ),
    path(
        "peis/<int:pk>/devolver/",
        views.devolver_pei_view,
        name="devolver_pei",
    ),
]
