from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    AcompanhamentoForm,
    DevolverPEIForm,
    EstudanteForm,
    PEIEditForm,
    PEIForm,
)
from .models import Estudante, NecessidadeEspecifica, PEI, StatusPEI
from .services import (
    aprovar_pei,
    atualizar_pei,
    criar_nova_versao_pei,
    criar_pei,
    devolver_pei,
    enviar_pei_para_analise,
    inativar_estudante,
    listar_acompanhamentos_para_usuario,
    listar_estudantes,
    listar_estudantes_do_docente,
    listar_estudantes_painel,
    listar_peis,
    obter_estudante_para_visualizacao,
    pertence_coordenacao_aee,
    pertence_docente,
    pertence_equipe_aee,
    pode_acessar_painel,
    pode_criar_nova_versao_pei,
    pode_editar_pei,
    pode_ver_observacao_sigilosa,
    pode_visualizar_peis,
    registrar_acompanhamento,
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


def coordenacao_aee_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not pertence_coordenacao_aee(request.user):
            raise PermissionDenied(
                "Acesso permitido somente para usuários do grupo coordenacao_aee."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped_view


def docente_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not pertence_docente(request.user):
            raise PermissionDenied(
                "Acesso permitido somente para usuários do grupo docente."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped_view


def visualizacao_pei_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not pode_visualizar_peis(request.user):
            raise PermissionDenied(
                "Acesso permitido somente para equipe_aee ou coordenacao_aee."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped_view


def painel_aee_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not pode_acessar_painel(request.user):
            raise PermissionDenied(
                "Acesso ao painel permitido somente para equipe_aee ou coordenacao_aee."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped_view


@login_required
def pos_login(request):
    if pertence_equipe_aee(request.user):
        return redirect("aee:lista_estudantes")
    if pertence_coordenacao_aee(request.user):
        return redirect("aee:lista_peis")
    if pertence_docente(request.user):
        return redirect("aee:meus_estudantes")
    raise PermissionDenied("Usuário sem perfil de acesso no módulo AEE.")


@painel_aee_required
def painel_equipe(request):
    estudantes = list(listar_estudantes_painel())
    contexto = {
        "estudantes": estudantes,
        "total_estudantes": len(estudantes),
    }
    return render(request, "aee/painel.html", contexto)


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


@docente_required
def meus_estudantes(request):
    estudantes = listar_estudantes_do_docente(request.user)
    return render(
        request,
        "aee/meus_estudantes.html",
        {"estudantes": estudantes},
    )


def _contexto_detalhe_estudante(request, estudante, acompanhamento_form=None):
    pode_ver_sigilo = pode_ver_observacao_sigilosa(request.user)
    pode_registrar = pertence_equipe_aee(request.user)
    return {
        "estudante": estudante,
        "acompanhamentos": listar_acompanhamentos_para_usuario(
            estudante, request.user
        ),
        "pode_ver_sigilo": pode_ver_sigilo,
        "pode_registrar_acompanhamento": pode_registrar,
        "pode_gerenciar_estudante": pode_registrar,
        "eh_docente": pertence_docente(request.user),
        "acompanhamento_form": (
            acompanhamento_form or AcompanhamentoForm()
            if pode_registrar
            else None
        ),
    }


@login_required
def detalhe_estudante(request, pk):
    estudante = obter_estudante_para_visualizacao(request.user, pk)
    return render(
        request,
        "aee/estudante_detail.html",
        _contexto_detalhe_estudante(request, estudante),
    )


@equipe_aee_required
def registrar_acompanhamento_view(request, pk):
    estudante = get_object_or_404(Estudante, pk=pk)

    if request.method == "POST":
        form = AcompanhamentoForm(request.POST)
        if form.is_valid():
            try:
                registrar_acompanhamento(
                    estudante=estudante,
                    data=form.cleaned_data["data"],
                    orientacao_pedagogica=form.cleaned_data[
                        "orientacao_pedagogica"
                    ],
                    observacao_sigilosa=form.cleaned_data[
                        "observacao_sigilosa"
                    ],
                    autor=request.user,
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(
                    request,
                    "Acompanhamento registrado com sucesso.",
                )
                return redirect("aee:detalhe_estudante", pk=estudante.pk)

        return render(
            request,
            "aee/estudante_detail.html",
            _contexto_detalhe_estudante(
                request, estudante, acompanhamento_form=form
            ),
        )

    form = AcompanhamentoForm()
    return render(
        request,
        "aee/acompanhamento_form.html",
        {"form": form, "estudante": estudante},
    )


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


@visualizacao_pei_required
def lista_peis(request):
    peis = listar_peis()
    contexto = {
        "peis": peis,
        "pode_criar_pei": pertence_equipe_aee(request.user),
    }
    return render(request, "aee/pei_list.html", contexto)


@equipe_aee_required
def cadastrar_pei(request):
    if request.method == "POST":
        form = PEIForm(request.POST)
        if form.is_valid():
            try:
                pei = criar_pei(
                    estudante=form.cleaned_data["estudante"],
                    periodo=form.cleaned_data["periodo"],
                    objetivos=form.cleaned_data["objetivos"],
                    adaptacoes=form.cleaned_data["adaptacoes"],
                    autor=request.user,
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(
                    request,
                    f"PEI de '{pei.estudante.nome}' ({pei.periodo}) criado em Rascunho (v{pei.versao}).",
                )
                return redirect("aee:detalhe_pei", pk=pei.pk)
    else:
        form = PEIForm()

    return render(
        request,
        "aee/pei_form.html",
        {
            "form": form,
            "titulo": "Elaborar Novo PEI",
            "cancelar_url": "aee:lista_peis",
        },
    )


def _contexto_detalhe_pei(request, pei, devolver_form=None):
    return {
        "pei": pei,
        "historico": pei.historico.select_related("usuario").all(),
        "pode_editar": pode_editar_pei(pei, request.user),
        "pode_criar_nova_versao": pode_criar_nova_versao_pei(pei, request.user),
        "pode_enviar_analise": (
            pertence_equipe_aee(request.user)
            and pei.situacao in (StatusPEI.RASCUNHO, StatusPEI.DEVOLVIDO)
        ),
        "pode_analisar": (
            pertence_coordenacao_aee(request.user)
            and pei.situacao == StatusPEI.EM_ANALISE
        ),
        "devolver_form": devolver_form or DevolverPEIForm(),
    }


@visualizacao_pei_required
def detalhe_pei(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    return render(
        request,
        "aee/pei_detail.html",
        _contexto_detalhe_pei(request, pei),
    )


@equipe_aee_required
def editar_pei(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )

    if not pode_editar_pei(pei, request.user):
        mensagem = (
            "PEI aprovado não pode ser editado. Utilize a ação 'Nova versão'."
            if pei.situacao == StatusPEI.APROVADO
            else "Somente PEIs em Rascunho ou Devolvido podem ser editados."
        )
        messages.error(request, mensagem)
        return render(
            request,
            "aee/pei_detail.html",
            _contexto_detalhe_pei(request, pei),
            status=400,
        )

    if request.method == "POST":
        form = PEIEditForm(request.POST, instance=pei)
        if form.is_valid():
            try:
                atualizar_pei(
                    pei,
                    objetivos=form.cleaned_data["objetivos"],
                    adaptacoes=form.cleaned_data["adaptacoes"],
                    usuario=request.user,
                )
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
                return render(
                    request,
                    "aee/pei_detail.html",
                    _contexto_detalhe_pei(request, pei),
                    status=400,
                )
            messages.success(request, "PEI atualizado com sucesso.")
            return redirect("aee:detalhe_pei", pk=pei.pk)
    else:
        form = PEIEditForm(instance=pei)

    return render(
        request,
        "aee/pei_form.html",
        {
            "form": form,
            "pei": pei,
            "titulo": f"Editar PEI — {pei.estudante.nome} ({pei.periodo} v{pei.versao})",
        },
    )


@equipe_aee_required
@require_POST
def nova_versao_pei_view(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    try:
        nova_versao = criar_nova_versao_pei(pei, request.user)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return render(
            request,
            "aee/pei_detail.html",
            _contexto_detalhe_pei(request, pei),
            status=400,
        )

    messages.success(
        request,
        f"Nova versão (v{nova_versao.versao}) criada em Rascunho. A versão anterior (v{pei.versao}) foi preservada.",
    )
    return redirect("aee:detalhe_pei", pk=nova_versao.pk)


@equipe_aee_required
@require_POST
def enviar_pei_para_analise_view(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    try:
        enviar_pei_para_analise(pei, request.user)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return render(
            request,
            "aee/pei_detail.html",
            _contexto_detalhe_pei(request, pei),
            status=400,
        )

    messages.success(request, "PEI enviado para análise com sucesso.")
    return redirect("aee:detalhe_pei", pk=pei.pk)


@coordenacao_aee_required
@require_POST
def aprovar_pei_view(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    try:
        aprovar_pei(pei, request.user)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return render(
            request,
            "aee/pei_detail.html",
            _contexto_detalhe_pei(request, pei),
            status=400,
        )

    messages.success(request, "PEI aprovado com sucesso.")
    return redirect("aee:detalhe_pei", pk=pei.pk)


@coordenacao_aee_required
@require_POST
def devolver_pei_view(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    if pei.situacao != StatusPEI.EM_ANALISE:
        messages.error(request, "Somente PEIs Em análise podem ser devolvidos.")
        return render(
            request,
            "aee/pei_detail.html",
            _contexto_detalhe_pei(request, pei),
            status=400,
        )

    form = DevolverPEIForm(request.POST)
    if form.is_valid():
        try:
            devolver_pei(
                pei,
                request.user,
                justificativa=form.cleaned_data["justificativa"],
            )
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return render(
                request,
                "aee/pei_detail.html",
                _contexto_detalhe_pei(request, pei, devolver_form=form),
                status=400,
            )
        messages.success(request, "PEI devolvido para ajustes com sucesso.")
        return redirect("aee:detalhe_pei", pk=pei.pk)

    return render(
        request,
        "aee/pei_detail.html",
        _contexto_detalhe_pei(request, pei, devolver_form=form),
    )
