from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404

from .models import Acompanhamento, Estudante, HistoricoPEI, PEI, StatusPEI


GRUPO_EQUIPE_AEE = "equipe_aee"
GRUPO_COORDENACAO_AEE = "coordenacao_aee"
GRUPO_DOCENTE = "docente"


def pertence_equipe_aee(user):
    return (
        user.is_authenticated
        and user.groups.filter(name=GRUPO_EQUIPE_AEE).exists()
    )


def pertence_coordenacao_aee(user):
    return (
        user.is_authenticated
        and user.groups.filter(name=GRUPO_COORDENACAO_AEE).exists()
    )


def pertence_docente(user):
    return (
        user.is_authenticated
        and user.groups.filter(name=GRUPO_DOCENTE).exists()
    )


def pode_visualizar_peis(user):
    return pertence_equipe_aee(user) or pertence_coordenacao_aee(user)


def pode_acessar_painel(user):
    return pertence_equipe_aee(user) or pertence_coordenacao_aee(user)


def pode_ver_observacao_sigilosa(user):
    return pertence_equipe_aee(user) or pertence_coordenacao_aee(user)


def pode_editar_pei(pei, user):
    return (
        pertence_equipe_aee(user)
        and pei.situacao in (StatusPEI.RASCUNHO, StatusPEI.DEVOLVIDO)
    )


def pode_criar_nova_versao_pei(pei, user):
    if not pertence_equipe_aee(user):
        return False
    if pei.situacao != StatusPEI.APROVADO:
        return False
    return not PEI.objects.filter(
        estudante=pei.estudante,
        periodo=pei.periodo,
        versao__gt=pei.versao,
    ).exists()


def listar_estudantes(busca="", necessidade="", incluir_inativos=False):
    queryset = Estudante.objects.prefetch_related("docentes")

    if not incluir_inativos:
        queryset = queryset.filter(ativo=True)

    busca = (busca or "").strip()
    if busca:
        queryset = queryset.filter(
            Q(nome__icontains=busca) | Q(matricula__icontains=busca)
        )

    necessidade = (necessidade or "").strip()
    if necessidade:
        queryset = queryset.filter(necessidade=necessidade)

    return queryset.distinct()


def listar_estudantes_painel():
    return (
        Estudante.objects.filter(ativo=True, acompanhamentos__isnull=False)
        .annotate(
            total_acompanhamentos=Count("acompanhamentos", distinct=True),
            ultimo_acompanhamento=Max("acompanhamentos__data"),
        )
        .prefetch_related("docentes")
        .order_by("-ultimo_acompanhamento", "nome")
    )


def listar_estudantes_do_docente(user):
    if not pertence_docente(user):
        raise PermissionDenied("Acesso permitido somente para docentes.")
    return Estudante.objects.filter(docentes=user).prefetch_related("docentes")


def obter_estudante_para_visualizacao(user, pk):
    estudante = get_object_or_404(
        Estudante.objects.prefetch_related("docentes"),
        pk=pk,
    )

    if pertence_equipe_aee(user) or pertence_coordenacao_aee(user):
        return estudante

    if pertence_docente(user) and estudante.docentes.filter(pk=user.pk).exists():
        return estudante

    raise PermissionDenied(
        "Você não tem permissão para acessar os dados deste estudante."
    )


def listar_acompanhamentos_para_usuario(estudante, user):
    queryset = (
        Acompanhamento.objects.filter(estudante=estudante)
        .select_related("autor")
        .order_by("-data", "-id")
    )
    if not pode_ver_observacao_sigilosa(user):
        queryset = queryset.defer("observacao_sigilosa")
    return queryset


@transaction.atomic
def registrar_acompanhamento(
    *,
    estudante,
    data,
    orientacao_pedagogica,
    observacao_sigilosa="",
    autor,
):
    if not pertence_equipe_aee(autor):
        raise PermissionDenied(
            "Somente a equipe AEE pode registrar acompanhamentos."
        )

    acompanhamento = Acompanhamento(
        estudante=estudante,
        data=data,
        autor=autor,
        orientacao_pedagogica=orientacao_pedagogica,
        observacao_sigilosa=observacao_sigilosa or "",
    )
    acompanhamento.full_clean()
    acompanhamento.save()
    return acompanhamento


@transaction.atomic
def salvar_estudante(form):
    return form.save()


@transaction.atomic
def inativar_estudante(estudante):
    estudante.ativo = False
    estudante.save(update_fields=["ativo"])
    return estudante


def listar_peis():
    return PEI.objects.select_related("estudante", "autor")


@transaction.atomic
def criar_pei(*, estudante, periodo, objetivos, adaptacoes, autor):
    if not pertence_equipe_aee(autor):
        raise PermissionDenied("Somente a equipe AEE pode elaborar um PEI.")

    periodo_normalizado = (periodo or "").strip()
    if PEI.objects.filter(
        estudante=estudante,
        periodo=periodo_normalizado,
    ).exists():
        raise ValidationError(
            "Já existe um PEI cadastrado para este estudante neste período."
        )

    pei = PEI(
        estudante=estudante,
        periodo=periodo_normalizado,
        objetivos=objetivos,
        adaptacoes=adaptacoes,
        situacao=StatusPEI.RASCUNHO,
        versao=1,
        autor=autor,
    )
    pei.full_clean()
    pei.save()
    return pei


@transaction.atomic
def atualizar_pei(pei, *, objetivos, adaptacoes, usuario):
    if not pertence_equipe_aee(usuario):
        raise PermissionDenied("Somente a equipe AEE pode editar um PEI.")

    if pei.situacao == StatusPEI.APROVADO:
        raise ValidationError(
            "PEI aprovado não pode ser editado. Utilize a ação 'Nova versão'."
        )

    if pei.situacao not in (StatusPEI.RASCUNHO, StatusPEI.DEVOLVIDO):
        raise ValidationError(
            "Somente PEIs em Rascunho ou Devolvido podem ser editados."
        )

    pei.objetivos = objetivos
    pei.adaptacoes = adaptacoes
    pei.full_clean()
    pei.save(update_fields=["objetivos", "adaptacoes"])
    return pei


@transaction.atomic
def criar_nova_versao_pei(pei, usuario):
    if not pertence_equipe_aee(usuario):
        raise PermissionDenied(
            "Somente a equipe AEE pode criar uma nova versão de PEI."
        )

    if pei.situacao != StatusPEI.APROVADO:
        raise ValidationError(
            "Somente um PEI aprovado pode gerar uma nova versão."
        )

    if PEI.objects.filter(
        estudante=pei.estudante,
        periodo=pei.periodo,
        versao__gt=pei.versao,
    ).exists():
        raise ValidationError(
            "Já existe uma versão mais recente para este estudante neste período."
        )

    nova_versao = PEI(
        estudante=pei.estudante,
        periodo=pei.periodo,
        objetivos=pei.objetivos,
        adaptacoes=pei.adaptacoes,
        situacao=StatusPEI.RASCUNHO,
        versao=pei.versao + 1,
        autor=usuario,
    )
    nova_versao.full_clean()
    nova_versao.save()
    return nova_versao


@transaction.atomic
def enviar_pei_para_analise(pei, usuario):
    if not pertence_equipe_aee(usuario):
        raise PermissionDenied(
            "Somente a equipe AEE pode enviar o PEI para análise."
        )

    if pei.situacao not in (StatusPEI.RASCUNHO, StatusPEI.DEVOLVIDO):
        raise ValidationError(
            "Somente PEIs em Rascunho ou Devolvido podem ser enviados para análise."
        )

    situacao_anterior = pei.situacao
    pei.situacao = StatusPEI.EM_ANALISE
    pei.save(update_fields=["situacao"])

    HistoricoPEI.objects.create(
        pei=pei,
        situacao_anterior=situacao_anterior,
        situacao_nova=StatusPEI.EM_ANALISE,
        usuario=usuario,
        justificativa="",
    )
    return pei


@transaction.atomic
def aprovar_pei(pei, usuario):
    if not pertence_coordenacao_aee(usuario):
        raise PermissionDenied(
            "Somente a coordenação AEE pode aprovar um PEI."
        )

    if pei.situacao != StatusPEI.EM_ANALISE:
        raise ValidationError(
            "Somente PEIs Em análise podem ser aprovados."
        )

    situacao_anterior = pei.situacao
    pei.situacao = StatusPEI.APROVADO
    pei.save(update_fields=["situacao"])

    HistoricoPEI.objects.create(
        pei=pei,
        situacao_anterior=situacao_anterior,
        situacao_nova=StatusPEI.APROVADO,
        usuario=usuario,
        justificativa="",
    )
    return pei


@transaction.atomic
def devolver_pei(pei, usuario, justificativa):
    if not pertence_coordenacao_aee(usuario):
        raise PermissionDenied(
            "Somente a coordenação AEE pode devolver um PEI."
        )

    if pei.situacao != StatusPEI.EM_ANALISE:
        raise ValidationError(
            "Somente PEIs Em análise podem ser devolvidos."
        )

    justificativa_limpa = (justificativa or "").strip()
    if not justificativa_limpa:
        raise ValidationError(
            "A justificativa é obrigatória para devolver o PEI."
        )

    situacao_anterior = pei.situacao
    pei.situacao = StatusPEI.DEVOLVIDO
    pei.save(update_fields=["situacao"])

    HistoricoPEI.objects.create(
        pei=pei,
        situacao_anterior=situacao_anterior,
        situacao_nova=StatusPEI.DEVOLVIDO,
        usuario=usuario,
        justificativa=justificativa_limpa,
    )
    return pei
