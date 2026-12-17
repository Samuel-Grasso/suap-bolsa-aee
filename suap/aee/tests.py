from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Acompanhamento, Estudante, HistoricoPEI, PEI, StatusPEI
from .services import (
    aprovar_pei,
    atualizar_pei,
    criar_nova_versao_pei,
    criar_pei,
    devolver_pei,
    enviar_pei_para_analise,
    registrar_acompanhamento,
)


class CriacaoPEITestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("popular_dados", stdout=StringIO())
        User = get_user_model()
        cls.aee1 = User.objects.get(username="aee1")
        cls.coord1 = User.objects.get(username="coord1")
        cls.prof1 = User.objects.get(username="prof1")
        cls.estudante = Estudante.objects.filter(ativo=True).first()

    def test_equipe_cria_pei_rascunho_versao_1_via_view(self):
        self.client.force_login(self.aee1)
        response = self.client.post(
            reverse("aee:cadastrar_pei"),
            {
                "estudante": self.estudante.pk,
                "periodo": "2026.1",
                "objetivos": "Desenvolver autonomia em sala de aula.",
                "adaptacoes": "Tempo estendido em avaliações.",
            },
        )
        pei = PEI.objects.get(estudante=self.estudante, periodo="2026.1")
        self.assertRedirects(response, reverse("aee:detalhe_pei", args=[pei.pk]))
        self.assertEqual(pei.situacao, StatusPEI.RASCUNHO)
        self.assertEqual(pei.versao, 1)
        self.assertEqual(pei.autor, self.aee1)

    def test_segundo_pei_mesmo_estudante_e_periodo_rejeitado_no_form(self):
        criar_pei(
            estudante=self.estudante,
            periodo="2026.1",
            objetivos="Objetivo inicial",
            adaptacoes="Adaptação inicial",
            autor=self.aee1,
        )

        self.client.force_login(self.aee1)
        response = self.client.post(
            reverse("aee:cadastrar_pei"),
            {
                "estudante": self.estudante.pk,
                "periodo": "2026.1",
                "objetivos": "Outro objetivo",
                "adaptacoes": "Outra adaptação",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Já existe um PEI cadastrado para este estudante neste período.",
        )
        self.assertEqual(PEI.objects.count(), 1)

    def test_segundo_pei_mesmo_estudante_e_periodo_rejeitado_no_service(self):
        criar_pei(
            estudante=self.estudante,
            periodo="2026.1",
            objetivos="Objetivo 1",
            adaptacoes="Adaptação 1",
            autor=self.aee1,
        )

        with self.assertRaises(ValidationError):
            criar_pei(
                estudante=self.estudante,
                periodo="2026.1",
                objetivos="Objetivo 2",
                adaptacoes="Adaptação 2",
                autor=self.aee1,
            )

    def test_mesmo_estudante_em_periodo_diferente_permitido(self):
        criar_pei(
            estudante=self.estudante,
            periodo="2026.1",
            objetivos="Objetivo 2026.1",
            adaptacoes="Adaptação 2026.1",
            autor=self.aee1,
        )
        pei_2 = criar_pei(
            estudante=self.estudante,
            periodo="2026.2",
            objetivos="Objetivo 2026.2",
            adaptacoes="Adaptação 2026.2",
            autor=self.aee1,
        )
        self.assertEqual(pei_2.situacao, StatusPEI.RASCUNHO)
        self.assertEqual(pei_2.versao, 1)
        self.assertEqual(PEI.objects.count(), 2)

    def test_usuario_fora_equipe_aee_nao_pode_criar_pei(self):
        for usuario in (self.coord1, self.prof1):
            self.client.force_login(usuario)
            response = self.client.get(reverse("aee:cadastrar_pei"))
            self.assertEqual(response.status_code, 403)

            with self.assertRaises(PermissionDenied):
                criar_pei(
                    estudante=self.estudante,
                    periodo="2026.1",
                    objetivos="Objetivo",
                    adaptacoes="Adaptação",
                    autor=usuario,
                )


class TramitacaoPEITestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("popular_dados", stdout=StringIO())
        User = get_user_model()
        cls.aee1 = User.objects.get(username="aee1")
        cls.coord1 = User.objects.get(username="coord1")
        cls.prof1 = User.objects.get(username="prof1")
        cls.estudante = Estudante.objects.filter(ativo=True).first()

    def setUp(self):
        self.pei = criar_pei(
            estudante=self.estudante,
            periodo="2026.1",
            objetivos="Objetivos iniciais",
            adaptacoes="Adaptações iniciais",
            autor=self.aee1,
        )

    def test_equipe_envia_rascunho_e_devolvido_para_em_analise(self):
        self.client.force_login(self.aee1)
        resp = self.client.post(
            reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
        )
        self.assertRedirects(resp, reverse("aee:detalhe_pei", args=[self.pei.pk]))
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.EM_ANALISE)

        devolver_pei(self.pei, self.coord1, "Detalhar adaptações avaliativas.")
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.DEVOLVIDO)

        resp2 = self.client.post(
            reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
        )
        self.assertRedirects(resp2, reverse("aee:detalhe_pei", args=[self.pei.pk]))
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.EM_ANALISE)

    def test_so_equipe_envia_para_analise(self):
        for usuario in (self.coord1, self.prof1):
            self.client.force_login(usuario)
            resp = self.client.post(
                reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
            )
            self.assertEqual(resp.status_code, 403)
            with self.assertRaises(PermissionDenied):
                enviar_pei_para_analise(self.pei, usuario)

    def test_coordenacao_aprova_pei_em_analise(self):
        enviar_pei_para_analise(self.pei, self.aee1)

        self.client.force_login(self.coord1)
        resp = self.client.post(reverse("aee:aprovar_pei", args=[self.pei.pk]))
        self.assertRedirects(resp, reverse("aee:detalhe_pei", args=[self.pei.pk]))
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.APROVADO)

    def test_coordenacao_devolve_pei_em_analise_com_justificativa(self):
        enviar_pei_para_analise(self.pei, self.aee1)

        self.client.force_login(self.coord1)
        resp = self.client.post(
            reverse("aee:devolver_pei", args=[self.pei.pk]),
            {"justificativa": "Faltou especificar os recursos de acessibilidade."},
        )
        self.assertRedirects(resp, reverse("aee:detalhe_pei", args=[self.pei.pk]))
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.DEVOLVIDO)

        ultimo_historico = HistoricoPEI.objects.filter(pei=self.pei).first()
        self.assertEqual(ultimo_historico.situacao_anterior, StatusPEI.EM_ANALISE)
        self.assertEqual(ultimo_historico.situacao_nova, StatusPEI.DEVOLVIDO)
        self.assertEqual(ultimo_historico.usuario, self.coord1)
        self.assertIsNotNone(ultimo_historico.data_hora)
        self.assertEqual(
            ultimo_historico.justificativa,
            "Faltou especificar os recursos de acessibilidade.",
        )

    def test_devolucao_sem_justificativa_rejeitada(self):
        enviar_pei_para_analise(self.pei, self.aee1)

        self.client.force_login(self.coord1)
        resp = self.client.post(
            reverse("aee:devolver_pei", args=[self.pei.pk]),
            {"justificativa": "   "},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(
            resp,
            "A justificativa é obrigatória para devolver o PEI.",
        )
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.EM_ANALISE)

        with self.assertRaises(ValidationError):
            devolver_pei(self.pei, self.coord1, "")

    def test_so_coordenacao_aprova_ou_devolve(self):
        enviar_pei_para_analise(self.pei, self.aee1)

        for usuario in (self.aee1, self.prof1):
            self.client.force_login(usuario)
            self.assertEqual(
                self.client.post(
                    reverse("aee:aprovar_pei", args=[self.pei.pk])
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    reverse("aee:devolver_pei", args=[self.pei.pk]),
                    {"justificativa": "Teste"},
                ).status_code,
                403,
            )
            with self.assertRaises(PermissionDenied):
                aprovar_pei(self.pei, usuario)
            with self.assertRaises(PermissionDenied):
                devolver_pei(self.pei, usuario, "Teste")

    def test_requisicoes_get_nao_alteram_situacao_nem_criam_versao(self):
        self.client.force_login(self.aee1)
        resp = self.client.get(
            reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
        )
        self.assertEqual(resp.status_code, 405)
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.RASCUNHO)
        self.assertEqual(HistoricoPEI.objects.count(), 0)

        enviar_pei_para_analise(self.pei, self.aee1)
        self.client.force_login(self.coord1)
        self.assertEqual(
            self.client.get(
                reverse("aee:aprovar_pei", args=[self.pei.pk])
            ).status_code,
            405,
        )
        self.assertEqual(
            self.client.get(
                reverse("aee:devolver_pei", args=[self.pei.pk])
            ).status_code,
            405,
        )
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.EM_ANALISE)
        self.assertEqual(HistoricoPEI.objects.count(), 1)

        aprovar_pei(self.pei, self.coord1)
        self.client.force_login(self.aee1)
        self.assertEqual(
            self.client.get(
                reverse("aee:nova_versao_pei", args=[self.pei.pk])
            ).status_code,
            405,
        )
        self.assertEqual(PEI.objects.count(), 1)

    def test_transicoes_invalidas_recusadas_mesmo_por_requisicao_direta(self):
        # Coordenação tentando aprovar ou devolver RASCUNHO via POST direto
        self.client.force_login(self.coord1)
        resp_aprovar = self.client.post(
            reverse("aee:aprovar_pei", args=[self.pei.pk])
        )
        self.assertEqual(resp_aprovar.status_code, 400)

        resp_devolver = self.client.post(
            reverse("aee:devolver_pei", args=[self.pei.pk]),
            {"justificativa": "Tentativa direta"},
        )
        self.assertEqual(resp_devolver.status_code, 400)
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.RASCUNHO)
        self.assertEqual(HistoricoPEI.objects.count(), 0)

        # Equipe tentando reenviar EM_ANALISE e APROVADO via POST direto
        enviar_pei_para_analise(self.pei, self.aee1)
        self.client.force_login(self.aee1)
        resp_reenvio = self.client.post(
            reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
        )
        self.assertEqual(resp_reenvio.status_code, 400)
        self.assertEqual(HistoricoPEI.objects.count(), 1)

        aprovar_pei(self.pei, self.coord1)
        resp_reenvio_aprovado = self.client.post(
            reverse("aee:enviar_pei_para_analise", args=[self.pei.pk])
        )
        self.assertEqual(resp_reenvio_aprovado.status_code, 400)
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.APROVADO)
        self.assertEqual(HistoricoPEI.objects.count(), 2)

    def test_cada_transicao_registra_historico_completo(self):
        enviar_pei_para_analise(self.pei, self.aee1)
        devolver_pei(self.pei, self.coord1, "Ajustar metas.")
        enviar_pei_para_analise(self.pei, self.aee1)
        aprovar_pei(self.pei, self.coord1)

        registros = list(
            HistoricoPEI.objects.filter(pei=self.pei).order_by("id")
        )
        self.assertEqual(len(registros), 4)

        esperado = [
            (StatusPEI.RASCUNHO, StatusPEI.EM_ANALISE, self.aee1, ""),
            (StatusPEI.EM_ANALISE, StatusPEI.DEVOLVIDO, self.coord1, "Ajustar metas."),
            (StatusPEI.DEVOLVIDO, StatusPEI.EM_ANALISE, self.aee1, ""),
            (StatusPEI.EM_ANALISE, StatusPEI.APROVADO, self.coord1, ""),
        ]
        for reg, (ant, nova, user, just) in zip(registros, esperado):
            self.assertEqual(reg.situacao_anterior, ant)
            self.assertEqual(reg.situacao_nova, nova)
            self.assertEqual(reg.usuario, user)
            self.assertEqual(reg.justificativa, just)
            self.assertIsNotNone(reg.data_hora)

    def test_pei_aprovado_nao_pode_ser_editado(self):
        # Em RASCUNHO pode editar
        self.client.force_login(self.aee1)
        resp_ok = self.client.post(
            reverse("aee:editar_pei", args=[self.pei.pk]),
            {
                "objetivos": "Objetivos revisados no rascunho",
                "adaptacoes": "Adaptações revisadas no rascunho",
            },
        )
        self.assertRedirects(resp_ok, reverse("aee:detalhe_pei", args=[self.pei.pk]))
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.objetivos, "Objetivos revisados no rascunho")

        # Após APROVADO não pode editar (nem GET, nem POST, nem service)
        enviar_pei_para_analise(self.pei, self.aee1)
        aprovar_pei(self.pei, self.coord1)

        resp_get = self.client.get(reverse("aee:editar_pei", args=[self.pei.pk]))
        self.assertEqual(resp_get.status_code, 400)

        resp_post = self.client.post(
            reverse("aee:editar_pei", args=[self.pei.pk]),
            {
                "objetivos": "Tentativa indevida",
                "adaptacoes": "Tentativa indevida",
            },
        )
        self.assertEqual(resp_post.status_code, 400)

        with self.assertRaises(ValidationError):
            atualizar_pei(
                self.pei,
                objetivos="Tentativa via service",
                adaptacoes="Tentativa via service",
                usuario=self.aee1,
            )

        self.pei.refresh_from_db()
        self.assertEqual(self.pei.objetivos, "Objetivos revisados no rascunho")

    def test_nova_versao_cria_rascunho_seguinte_e_preserva_anterior(self):
        # Antes de aprovar, nova versão é recusada
        self.client.force_login(self.aee1)
        resp_antes = self.client.post(
            reverse("aee:nova_versao_pei", args=[self.pei.pk])
        )
        self.assertEqual(resp_antes.status_code, 400)
        self.assertEqual(PEI.objects.count(), 1)

        # Aprova v1
        enviar_pei_para_analise(self.pei, self.aee1)
        aprovar_pei(self.pei, self.coord1)

        # Perfil fora de equipe_aee recebe 403
        self.client.force_login(self.coord1)
        self.assertEqual(
            self.client.post(
                reverse("aee:nova_versao_pei", args=[self.pei.pk])
            ).status_code,
            403,
        )

        # Equipe cria nova versão (v2)
        self.client.force_login(self.aee1)
        resp_nv = self.client.post(
            reverse("aee:nova_versao_pei", args=[self.pei.pk])
        )
        nova = PEI.objects.get(
            estudante=self.estudante,
            periodo="2026.1",
            versao=2,
        )
        self.assertRedirects(resp_nv, reverse("aee:detalhe_pei", args=[nova.pk]))
        self.assertEqual(nova.situacao, StatusPEI.RASCUNHO)
        self.assertEqual(nova.versao, 2)
        self.assertEqual(nova.objetivos, self.pei.objetivos)
        self.assertEqual(nova.adaptacoes, self.pei.adaptacoes)

        # Versão anterior permanece preservada e aprovada
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.situacao, StatusPEI.APROVADO)
        self.assertEqual(self.pei.versao, 1)

        # Editar a v2 não altera a v1
        atualizar_pei(
            nova,
            objetivos="Novos objetivos v2",
            adaptacoes="Novas adaptações v2",
            usuario=self.aee1,
        )
        self.pei.refresh_from_db()
        self.assertEqual(self.pei.objetivos, "Objetivos iniciais")

        # Clicar "Nova versão" de novo na v1 enquanto v2 existe é recusado
        with self.assertRaises(ValidationError):
            criar_nova_versao_pei(self.pei, self.aee1)


class AcompanhamentoSigiloTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("popular_dados", stdout=StringIO())
        User = get_user_model()
        cls.aee1 = User.objects.get(username="aee1")
        cls.coord1 = User.objects.get(username="coord1")
        cls.prof1 = User.objects.get(username="prof1")
        cls.prof2 = User.objects.get(username="prof2")
        cls.estudante_prof1 = Estudante.objects.get(matricula="20261014040001")
        cls.estudante_prof2 = Estudante.objects.get(matricula="20261014040002")

    def test_equipe_registra_acompanhamento_com_autor_automatico(self):
        hoje = timezone.localdate()
        self.client.force_login(self.aee1)
        resp = self.client.post(
            reverse(
                "aee:registrar_acompanhamento",
                args=[self.estudante_prof1.pk],
            ),
            {
                "data": hoje.isoformat(),
                "orientacao_pedagogica": "Usar apoio visual nas explicações.",
                "observacao_sigilosa": "Relato clínico confidencial da família.",
            },
        )
        self.assertRedirects(
            resp,
            reverse("aee:detalhe_estudante", args=[self.estudante_prof1.pk]),
        )

        acomp = Acompanhamento.objects.get(estudante=self.estudante_prof1)
        self.assertEqual(acomp.autor, self.aee1)
        self.assertEqual(acomp.data, hoje)

        # Equipe vê tanto a orientação quanto a observação sigilosa
        detalhe = self.client.get(
            reverse("aee:detalhe_estudante", args=[self.estudante_prof1.pk])
        )
        self.assertContains(detalhe, "Usar apoio visual nas explicações.")
        self.assertContains(detalhe, "Relato clínico confidencial da família.")

    def test_data_futura_rejeitada_no_form_e_no_service(self):
        amanha = timezone.localdate() + timedelta(days=1)
        self.client.force_login(self.aee1)
        resp = self.client.post(
            reverse(
                "aee:registrar_acompanhamento",
                args=[self.estudante_prof1.pk],
            ),
            {
                "data": amanha.isoformat(),
                "orientacao_pedagogica": "Orientação futura inválida.",
                "observacao_sigilosa": "",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(
            resp,
            "A data do acompanhamento não pode ser uma data futura.",
        )
        self.assertEqual(Acompanhamento.objects.count(), 0)

        with self.assertRaises(ValidationError):
            registrar_acompanhamento(
                estudante=self.estudante_prof1,
                data=amanha,
                orientacao_pedagogica="Orientação futura",
                autor=self.aee1,
            )

    def test_somente_equipe_aee_pode_registrar_acompanhamento(self):
        hoje = timezone.localdate()
        for usuario in (self.coord1, self.prof1, self.prof2):
            self.client.force_login(usuario)
            resp = self.client.post(
                reverse(
                    "aee:registrar_acompanhamento",
                    args=[self.estudante_prof1.pk],
                ),
                {
                    "data": hoje.isoformat(),
                    "orientacao_pedagogica": "Tentativa indevida",
                    "observacao_sigilosa": "",
                },
            )
            self.assertEqual(resp.status_code, 403)
            with self.assertRaises(PermissionDenied):
                registrar_acompanhamento(
                    estudante=self.estudante_prof1,
                    data=hoje,
                    orientacao_pedagogica="Tentativa indevida",
                    autor=usuario,
                )

    def test_pagina_estudante_lista_acompanhamentos_do_mais_recente_ao_mais_antigo(
        self,
    ):
        hoje = timezone.localdate()
        registrar_acompanhamento(
            estudante=self.estudante_prof1,
            data=hoje - timedelta(days=10),
            orientacao_pedagogica="ACOMP_ANTIGO",
            autor=self.aee1,
        )
        registrar_acompanhamento(
            estudante=self.estudante_prof1,
            data=hoje,
            orientacao_pedagogica="ACOMP_RECENTE",
            autor=self.aee1,
        )
        registrar_acompanhamento(
            estudante=self.estudante_prof1,
            data=hoje - timedelta(days=5),
            orientacao_pedagogica="ACOMP_INTERMEDIARIO",
            autor=self.aee1,
        )

        self.client.force_login(self.prof1)
        resp = self.client.get(
            reverse("aee:detalhe_estudante", args=[self.estudante_prof1.pk])
        )
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        pos_recente = html.index("ACOMP_RECENTE")
        pos_intermediario = html.index("ACOMP_INTERMEDIARIO")
        pos_antigo = html.index("ACOMP_ANTIGO")
        self.assertTrue(pos_recente < pos_intermediario < pos_antigo)

    def test_docente_vinculado_ve_orientacao_e_nao_ve_sigilo_no_html(self):
        hoje = timezone.localdate()
        segredo = "DIAGNOSTICO_SIGILOSO_NAO_EXIBIR_12345"
        orientacao = "Permitir pausas curtas durante a aula."
        registrar_acompanhamento(
            estudante=self.estudante_prof1,
            data=hoje,
            orientacao_pedagogica=orientacao,
            observacao_sigilosa=segredo,
            autor=self.aee1,
        )

        self.client.force_login(self.prof1)
        resp_lista = self.client.get(reverse("aee:meus_estudantes"))
        self.assertEqual(resp_lista.status_code, 200)
        self.assertContains(resp_lista, self.estudante_prof1.nome)
        self.assertNotContains(resp_lista, self.estudante_prof2.nome)

        resp_detalhe = self.client.get(
            reverse("aee:detalhe_estudante", args=[self.estudante_prof1.pk])
        )
        self.assertEqual(resp_detalhe.status_code, 200)
        html = resp_detalhe.content.decode("utf-8")
        self.assertIn(orientacao, html)
        self.assertNotIn(segredo, html)
        self.assertNotIn("Observação Sigilosa", html)

    def test_docente_nao_vinculado_recebe_403_mesmo_digitando_url(self):
        self.client.force_login(self.prof1)
        resp = self.client.get(
            reverse("aee:detalhe_estudante", args=[self.estudante_prof2.pk])
        )
        self.assertEqual(resp.status_code, 403)

        self.client.force_login(self.prof2)
        resp2 = self.client.get(
            reverse("aee:detalhe_estudante", args=[self.estudante_prof1.pk])
        )
        self.assertEqual(resp2.status_code, 403)

    def test_login_docente_redireciona_e_mostra_apenas_meus_estudantes(self):
        resp_login = self.client.post(
            reverse("login"),
            {"username": "prof1", "password": "prova123"},
            follow=True,
        )
        self.assertRedirects(
            resp_login,
            reverse("aee:meus_estudantes"),
        )
        html = resp_login.content.decode("utf-8")
        self.assertIn("Meus Estudantes", html)
        self.assertNotIn(f'href="{reverse("aee:lista_peis")}"', html)
        self.assertNotIn(f'href="{reverse("aee:lista_estudantes")}"', html)

    def test_pos_login_redireciona_cada_perfil(self):
        self.client.force_login(self.aee1)
        self.assertRedirects(
            self.client.get(reverse("aee:pos_login")),
            reverse("aee:lista_estudantes"),
        )

        self.client.force_login(self.coord1)
        self.assertRedirects(
            self.client.get(reverse("aee:pos_login")),
            reverse("aee:lista_peis"),
        )

        self.client.force_login(self.prof1)
        self.assertRedirects(
            self.client.get(reverse("aee:pos_login")),
            reverse("aee:meus_estudantes"),
        )


class PainelEquipeTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("popular_dados", stdout=StringIO())
        User = get_user_model()
        cls.aee1 = User.objects.get(username="aee1")
        cls.coord1 = User.objects.get(username="coord1")
        cls.prof1 = User.objects.get(username="prof1")
        cls.prof2 = User.objects.get(username="prof2")
        cls.sem_grupo = User.objects.create_user(
            username="visitante",
            password="prova123",
        )
        cls.ativo_com_acomp_1 = Estudante.objects.get(matricula="20261014040001")
        cls.ativo_com_acomp_2 = Estudante.objects.get(matricula="20261014040002")
        cls.ativo_sem_acomp = Estudante.objects.get(matricula="20261014040003")
        cls.inativo_com_acomp = Estudante.objects.get(matricula="20261014040005")

    def test_so_equipe_e_coordenacao_acessam_painel(self):
        # Anônimo redireciona para login
        resp_anon = self.client.get(reverse("aee:painel_equipe"))
        self.assertEqual(resp_anon.status_code, 302)

        # Equipe e coordenação acessam com 200
        for usuario in (self.aee1, self.coord1):
            self.client.force_login(usuario)
            resp = self.client.get(reverse("aee:painel_equipe"))
            self.assertEqual(resp.status_code, 200)

        # Docentes e usuário sem grupo recebem 403
        for usuario in (self.prof1, self.prof2, self.sem_grupo):
            self.client.force_login(usuario)
            resp = self.client.get(reverse("aee:painel_equipe"))
            self.assertEqual(resp.status_code, 403)

    def test_painel_mostra_apenas_estudantes_ativos_com_acompanhamentos(self):
        hoje = timezone.localdate()
        # Ativo 1 recebe 2 acompanhamentos (deve aparecer apenas 1 vez)
        registrar_acompanhamento(
            estudante=self.ativo_com_acomp_1,
            data=hoje - timedelta(days=3),
            orientacao_pedagogica="Orientação 1",
            autor=self.aee1,
        )
        registrar_acompanhamento(
            estudante=self.ativo_com_acomp_1,
            data=hoje,
            orientacao_pedagogica="Orientação 2",
            autor=self.aee1,
        )
        # Inativo recebe acompanhamento (NÃO deve aparecer)
        registrar_acompanhamento(
            estudante=self.inativo_com_acomp,
            data=hoje,
            orientacao_pedagogica="Orientação de inativo",
            autor=self.aee1,
        )

        self.client.force_login(self.aee1)
        resp = self.client.get(reverse("aee:painel_equipe"))
        self.assertEqual(resp.status_code, 200)

        estudantes_ctx = list(resp.context["estudantes"])
        self.assertEqual(estudantes_ctx, [self.ativo_com_acomp_1])
        self.assertEqual(estudantes_ctx[0].total_acompanhamentos, 2)
        self.assertEqual(estudantes_ctx[0].ultimo_acompanhamento, hoje)

        self.assertContains(resp, self.ativo_com_acomp_1.nome)
        self.assertNotContains(resp, self.ativo_sem_acomp.nome)
        self.assertNotContains(resp, self.inativo_com_acomp.nome)

    def test_painel_sem_queries_n_mais_1(self):
        hoje = timezone.localdate()
        registrar_acompanhamento(
            estudante=self.ativo_com_acomp_1,
            data=hoje,
            orientacao_pedagogica="Orientação A",
            autor=self.aee1,
        )
        self.client.force_login(self.aee1)
        with self.assertNumQueries(6) as ctx_1:
            resp_1 = self.client.get(reverse("aee:painel_equipe"))
        self.assertEqual(resp_1.status_code, 200)

        # Adicionando outro estudante com acompanhamento, o número de queries não cresce
        registrar_acompanhamento(
            estudante=self.ativo_com_acomp_2,
            data=hoje,
            orientacao_pedagogica="Orientação B",
            autor=self.aee1,
        )
        with self.assertNumQueries(len(ctx_1)):
            resp_2 = self.client.get(reverse("aee:painel_equipe"))
        self.assertEqual(resp_2.status_code, 200)
        self.assertEqual(len(resp_2.context["estudantes"]), 2)
