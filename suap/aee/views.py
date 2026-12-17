from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from .forms import EstudanteForm
from .models import Estudante
from .services import (
    listar_estudantes_para_usuario,
    pode_gerenciar_estudantes,
    salvar_estudante,
)


@login_required
def lista_estudantes(request):
    busca = request.GET.get("q", "")
    somente_ativos = request.GET.get("ativos") == "1"
    estudantes = listar_estudantes_para_usuario(
        request.user,
        busca=busca,
        somente_ativos=somente_ativos,
    )
    contexto = {
        "estudantes": estudantes,
        "busca": busca,
        "somente_ativos": somente_ativos,
        "pode_gerenciar": pode_gerenciar_estudantes(request.user),
    }
    return render(request, "aee/estudante_list.html", contexto)


@login_required
def cadastrar_estudante(request):
    if not pode_gerenciar_estudantes(request.user):
        raise PermissionDenied("Você não tem permissão para cadastrar estudantes.")

    if request.method == "POST":
        form = EstudanteForm(request.POST)
        if form.is_valid():
            estudante = salvar_estudante(form)
            messages.success(
                request,
                f"Estudante '{estudante.nome}' cadastrado com sucesso.",
            )
            return redirect("aee:lista_estudantes")
    else:
        form = EstudanteForm()

    return render(
        request,
        "aee/estudante_form.html",
        {"form": form, "titulo": "Cadastrar Estudante"},
    )


@login_required
def editar_estudante(request, pk):
    if not pode_gerenciar_estudantes(request.user):
        raise PermissionDenied("Você não tem permissão para editar estudantes.")

    estudante = get_object_or_404(Estudante, pk=pk)

    if request.method == "POST":
        form = EstudanteForm(request.POST, instance=estudante)
        if form.is_valid():
            estudante = salvar_estudante(form)
            messages.success(
                request,
                f"Estudante '{estudante.nome}' atualizado com sucesso.",
            )
            return redirect("aee:lista_estudantes")
    else:
        form = EstudanteForm(instance=estudante)

    return render(
        request,
        "aee/estudante_form.html",
        {"form": form, "titulo": f"Editar Estudante: {estudante.nome}"},
    )
