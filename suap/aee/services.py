from django.db import transaction
from django.db.models import Q

from .models import Estudante


GRUPOS_GESTAO_AEE = ("equipe_aee", "coordenacao_aee")


def pode_gerenciar_estudantes(user):
    if not user.is_authenticated:
        return False
    return (
        user.is_superuser
        or user.groups.filter(name__in=GRUPOS_GESTAO_AEE).exists()
    )


def listar_estudantes_para_usuario(user, busca="", somente_ativos=False):
    queryset = Estudante.objects.prefetch_related("docentes")

    if pode_gerenciar_estudantes(user):
        pass
    elif user.groups.filter(name="docente").exists():
        queryset = queryset.filter(docentes=user)
    else:
        return Estudante.objects.none()

    if somente_ativos:
        queryset = queryset.filter(ativo=True)

    busca = (busca or "").strip()
    if busca:
        queryset = queryset.filter(
            Q(nome__icontains=busca)
            | Q(matricula__icontains=busca)
            | Q(curso__icontains=busca)
        )

    return queryset.distinct()


@transaction.atomic
def salvar_estudante(form):
    return form.save()
