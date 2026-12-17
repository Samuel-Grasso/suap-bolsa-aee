from .services import (
    GRUPO_COORDENACAO_AEE,
    GRUPO_DOCENTE,
    GRUPO_EQUIPE_AEE,
)


def perfis_usuario(request):
    user = request.user
    if not user.is_authenticated:
        return {
            "is_equipe_aee": False,
            "is_coordenacao_aee": False,
            "is_docente": False,
            "pode_ver_peis": False,
            "pode_ver_painel": False,
        }

    grupos = set(user.groups.values_list("name", flat=True))
    is_equipe = GRUPO_EQUIPE_AEE in grupos
    is_coordenacao = GRUPO_COORDENACAO_AEE in grupos
    is_docente = GRUPO_DOCENTE in grupos
    pode_gestao = is_equipe or is_coordenacao

    return {
        "is_equipe_aee": is_equipe,
        "is_coordenacao_aee": is_coordenacao,
        "is_docente": is_docente,
        "pode_ver_peis": pode_gestao,
        "pode_ver_painel": pode_gestao,
    }
