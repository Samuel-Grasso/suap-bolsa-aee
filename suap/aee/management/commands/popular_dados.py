from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from aee.models import Estudante, NecessidadeEspecifica


GRUPOS = (
    "equipe_aee",
    "coordenacao_aee",
    "docente",
)

USUARIOS = (
    ("aee1", "equipe_aee"),
    ("coord1", "coordenacao_aee"),
    ("prof1", "docente"),
    ("prof2", "docente"),
)

SENHA_PADRAO = "prova123"

ESTUDANTES = (
    {
        "matricula": "20261014040001",
        "nome": "Ana Beatriz Silva",
        "data_nascimento": date(2008, 3, 15),
        "curso": "Técnico em Informática",
        "necessidade": NecessidadeEspecifica.TEA,
        "ativo": True,
        "docentes": ("prof1",),
    },
    {
        "matricula": "20261014040002",
        "nome": "Bruno Henrique Costa",
        "data_nascimento": date(2007, 7, 22),
        "curso": "Técnico em Mecatrônica",
        "necessidade": NecessidadeEspecifica.TDAH,
        "ativo": True,
        "docentes": ("prof2",),
    },
    {
        "matricula": "20261014040003",
        "nome": "Carla Mendes Oliveira",
        "data_nascimento": date(2008, 11, 5),
        "curso": "Técnico em Administração",
        "necessidade": NecessidadeEspecifica.DEFICIENCIA_VISUAL,
        "ativo": True,
        "docentes": ("prof2",),
    },
    {
        "matricula": "20261014040004",
        "nome": "Diego Ferreira Santos",
        "data_nascimento": date(2007, 1, 30),
        "curso": "Técnico em Edificações",
        "necessidade": NecessidadeEspecifica.DEFICIENCIA_AUDITIVA,
        "ativo": True,
        "docentes": (),
    },
    {
        "matricula": "20261014040005",
        "nome": "Eduarda Lima Rocha",
        "data_nascimento": date(2006, 9, 12),
        "curso": "Técnico em Química",
        "necessidade": NecessidadeEspecifica.ALTAS_HABILIDADES,
        "ativo": False,
        "docentes": (),
    },
)


class Command(BaseCommand):
    help = "Cria grupos, usuários iniciais e estudantes de exemplo do AEE."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()

        grupos = {}
        for nome_grupo in GRUPOS:
            grupo, criado = Group.objects.get_or_create(name=nome_grupo)
            grupos[nome_grupo] = grupo
            status = "criado" if criado else "já existente"
            self.stdout.write(f"Grupo '{nome_grupo}': {status}")

        usuarios = {}
        for username, nome_grupo in USUARIOS:
            usuario, criado = User.objects.get_or_create(
                username=username,
                defaults={
                    "is_active": True,
                    "email": f"{username}@suap.local",
                },
            )
            if not usuario.email:
                usuario.email = f"{username}@suap.local"
            usuario.set_password(SENHA_PADRAO)
            usuario.save()
            usuario.groups.set([grupos[nome_grupo]])
            usuarios[username] = usuario

            status = "criado" if criado else "atualizado"
            self.stdout.write(
                f"Usuário '{username}' ({nome_grupo}): {status}"
            )

        for dados in ESTUDANTES:
            docentes_usernames = dados["docentes"]
            defaults = {
                "nome": dados["nome"],
                "data_nascimento": dados["data_nascimento"],
                "curso": dados["curso"],
                "necessidade": dados["necessidade"],
                "ativo": dados["ativo"],
            }
            estudante, criado = Estudante.objects.update_or_create(
                matricula=dados["matricula"],
                defaults=defaults,
            )
            estudante.full_clean()
            estudante.docentes.set(
                [usuarios[u] for u in docentes_usernames]
            )

            status = "criado" if criado else "atualizado"
            estado = "ativo" if estudante.ativo else "inativo"
            self.stdout.write(
                f"Estudante '{estudante.nome}' ({estudante.matricula}, {estado}): {status}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Grupos, usuários e estudantes iniciais populados com sucesso."
            )
        )
