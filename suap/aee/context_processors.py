from .services import (
    pertence_coordenacao_aee,
    pertence_docente,
    pertence_equipe_aee,
    pode_visualizar_peis,
)


def perfis_usuario(request):
    user = request.user
    return {
        "is_equipe_aee": pertence_equipe_aee(user),
        "is_coordenacao_aee": pertence_coordenacao_aee(user),
        "is_docente": pertence_docente(user),
        "pode_ver_peis": pode_visualizar_peis(user),
    }
