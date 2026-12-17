from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import EstudanteForm
from .models import Estudante, NecessidadeEspecifica
from .services import (
    inativar_estudante,
    listar_estudantes,
    pertence_equipe_aee,
    salvar_estudante,
)


def equipe_aee_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not pertence_equipe_aee(request.user):
            raise PermissionDenied(
                "Acesso permitido somente para usuários do grupo equipe_aee."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped_view


@equipe_aee_required
def lista_estudantes(request):
    busca = request.GET.get("q", "").strip()
    necessidade = request.GET.get("necessidade", "").strip()
    incluir_inativos = request.GET.get("inativos") == "1"

    estudantes_qs = listar_estudantes(
        busca=busca,
        necessidade=necessidade,
        incluir_inativos=incluir_inativos,
    )
    paginator = Paginator(estudantes_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    contexto = {
        "page_obj": page_obj,
        "estudantes": page_obj,
        "busca": busca,
        "necessidade": necessidade,
        "necessidades": NecessidadeEspecifica.choices,
        "incluir_inativos": incluir_inativos,
        "querystring": querystring,
    }
    return render(request, "aee/estudante_list.html", contexto)


@equipe_aee_required
def cadastrar_estudante(request):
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


@equipe_aee_required
def editar_estudante(request, pk):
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


@equipe_aee_required
@require_POST
def inativar_estudante_view(request, pk):
    estudante = get_object_or_404(Estudante, pk=pk)
    inativar_estudante(estudante)
    messages.success(
        request,
        f"Estudante '{estudante.nome}' inativado com sucesso.",
    )
    return redirect("aee:lista_estudantes")
