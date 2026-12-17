from django.db import transaction
from django.db.models import Q

from .models import Estudante


GRUPO_EQUIPE_AEE = "equipe_aee"


def pertence_equipe_aee(user):
    return (
        user.is_authenticated
        and user.groups.filter(name=GRUPO_EQUIPE_AEE).exists()
    )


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


@transaction.atomic
def salvar_estudante(form):
    return form.save()


@transaction.atomic
def inativar_estudante(estudante):
    estudante.ativo = False
    estudante.save(update_fields=["ativo"])
    return estudante
