from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


validar_matricula = RegexValidator(
    regex=r"^\d{14}$",
    message="A matrícula deve conter exatamente 14 dígitos numéricos.",
)


def validar_data_nascimento(value):
    if value > timezone.localdate():
        raise ValidationError("A data de nascimento não pode ser uma data futura.")


def validar_data_acompanhamento(value):
    if value > timezone.localdate():
        raise ValidationError(
            "A data do acompanhamento não pode ser uma data futura."
        )


class NecessidadeEspecifica(models.TextChoices):
    TEA = "TEA", "Transtorno do Espectro Autista (TEA)"
    TDAH = "TDAH", "Transtorno do Déficit de Atenção com Hiperatividade (TDAH)"
    DEFICIENCIA_VISUAL = "DEFICIENCIA_VISUAL", "Deficiência Visual"
    DEFICIENCIA_AUDITIVA = "DEFICIENCIA_AUDITIVA", "Deficiência Auditiva"
    DEFICIENCIA_FISICA = "DEFICIENCIA_FISICA", "Deficiência Física"
    DEFICIENCIA_INTELECTUAL = "DEFICIENCIA_INTELECTUAL", "Deficiência Intelectual"
    ALTAS_HABILIDADES = "ALTAS_HABILIDADES", "Altas Habilidades / Superdotação"
    OUTRA = "OUTRA", "Outra"


class StatusPEI(models.TextChoices):
    RASCUNHO = "RASCUNHO", "Rascunho"
    EM_ANALISE = "EM_ANALISE", "Em análise"
    DEVOLVIDO = "DEVOLVIDO", "Devolvido"
    APROVADO = "APROVADO", "Aprovado"
    CONCLUIDO = "CONCLUIDO", "Concluído"


class Estudante(models.Model):
    nome = models.CharField(max_length=150, verbose_name="Nome")
    matricula = models.CharField(
        max_length=14,
        unique=True,
        validators=[validar_matricula],
        verbose_name="Matrícula",
    )
    data_nascimento = models.DateField(
        validators=[validar_data_nascimento],
        verbose_name="Data de Nascimento",
    )
    curso = models.CharField(max_length=100, verbose_name="Curso")
    necessidade = models.CharField(
        max_length=30,
        choices=NecessidadeEspecifica.choices,
        verbose_name="Necessidade Específica",
    )
    ativo = models.BooleanField(default=True, verbose_name="Ativo")
    docentes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="estudantes",
        blank=True,
        verbose_name="Docentes",
    )
    criado_em = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")

    class Meta:
        verbose_name = "Estudante"
        verbose_name_plural = "Estudantes"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.matricula})"


class PEI(models.Model):
    estudante = models.ForeignKey(
        Estudante,
        on_delete=models.PROTECT,
        related_name="peis",
        verbose_name="Estudante",
    )
    periodo = models.CharField(max_length=20, verbose_name="Período")
    objetivos = models.TextField(verbose_name="Objetivos")
    adaptacoes = models.TextField(verbose_name="Adaptações")
    situacao = models.CharField(
        max_length=20,
        choices=StatusPEI.choices,
        default=StatusPEI.RASCUNHO,
        verbose_name="Situação",
    )
    versao = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name="Versão",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="peis_criados",
        verbose_name="Autor",
    )

    class Meta:
        verbose_name = "PEI"
        verbose_name_plural = "PEIs"
        ordering = ["-periodo", "-versao"]
        constraints = [
            models.UniqueConstraint(
                fields=["estudante", "periodo", "versao"],
                name="unique_pei_estudante_periodo_versao",
            ),
        ]

    def __str__(self):
        return f"PEI {self.estudante.nome} - {self.periodo} (v{self.versao})"


class HistoricoPEI(models.Model):
    pei = models.ForeignKey(
        PEI,
        on_delete=models.CASCADE,
        related_name="historico",
        verbose_name="PEI",
    )
    situacao_anterior = models.CharField(
        max_length=20,
        choices=StatusPEI.choices,
        blank=True,
        default="",
        verbose_name="Situação Anterior",
    )
    situacao_nova = models.CharField(
        max_length=20,
        choices=StatusPEI.choices,
        verbose_name="Situação Nova",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="historico_peis",
        verbose_name="Usuário",
    )
    data_hora = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Data e Hora",
    )
    justificativa = models.TextField(
        blank=True,
        default="",
        verbose_name="Justificativa",
    )

    class Meta:
        verbose_name = "Histórico de PEI"
        verbose_name_plural = "Históricos de PEI"
        ordering = ["-data_hora", "-id"]

    def __str__(self):
        anterior = self.get_situacao_anterior_display() or "Inicial"
        return f"{self.pei} | {anterior} -> {self.get_situacao_nova_display()}"


class Acompanhamento(models.Model):
    estudante = models.ForeignKey(
        Estudante,
        on_delete=models.PROTECT,
        related_name="acompanhamentos",
        verbose_name="Estudante",
    )
    data = models.DateField(
        validators=[validar_data_acompanhamento],
        verbose_name="Data do Acompanhamento",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="acompanhamentos_criados",
        verbose_name="Autor",
    )
    orientacao_pedagogica = models.TextField(verbose_name="Orientação Pedagógica")
    observacao_sigilosa = models.TextField(
        blank=True,
        default="",
        verbose_name="Observação Sigilosa",
    )

    class Meta:
        verbose_name = "Acompanhamento"
        verbose_name_plural = "Acompanhamentos"
        ordering = ["-data", "-id"]

    def __str__(self):
        return f"Acompanhamento de {self.estudante.nome} em {self.data:%d/%m/%Y}"
