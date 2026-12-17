from django import forms
from django.contrib.auth import get_user_model

from .models import Acompanhamento, Estudante, PEI


class EstudanteForm(forms.ModelForm):
    class Meta:
        model = Estudante
        fields = [
            "matricula",
            "nome",
            "data_nascimento",
            "curso",
            "necessidade",
            "ativo",
            "docentes",
        ]
        widgets = {
            "data_nascimento": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
            "docentes": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        User = get_user_model()
        self.fields["docentes"].queryset = (
            User.objects.filter(groups__name="docente")
            .order_by("username")
        )
        self.fields["data_nascimento"].input_formats = ["%Y-%m-%d"]


class PEIForm(forms.ModelForm):
    class Meta:
        model = PEI
        fields = ["estudante", "periodo", "objetivos", "adaptacoes"]
        widgets = {
            "periodo": forms.TextInput(attrs={"placeholder": "Ex.: 2026.1"}),
            "objetivos": forms.Textarea(attrs={"rows": 4}),
            "adaptacoes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["estudante"].queryset = Estudante.objects.filter(
            ativo=True
        ).order_by("nome")

    def clean_periodo(self):
        return (self.cleaned_data.get("periodo") or "").strip()

    def clean(self):
        cleaned_data = super().clean()
        estudante = cleaned_data.get("estudante")
        periodo = cleaned_data.get("periodo")

        if estudante and periodo:
            qs = PEI.objects.filter(estudante=estudante, periodo=periodo)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    "Já existe um PEI cadastrado para este estudante neste período."
                )

        return cleaned_data


class PEIEditForm(forms.ModelForm):
    class Meta:
        model = PEI
        fields = ["objetivos", "adaptacoes"]
        widgets = {
            "objetivos": forms.Textarea(attrs={"rows": 4}),
            "adaptacoes": forms.Textarea(attrs={"rows": 4}),
        }


class DevolverPEIForm(forms.Form):
    justificativa = forms.CharField(
        label="Justificativa da devolução",
        required=True,
        error_messages={
            "required": "A justificativa é obrigatória para devolver o PEI.",
        },
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": "Informe os ajustes necessários no PEI...",
            }
        ),
    )

    def clean_justificativa(self):
        justificativa = (self.cleaned_data.get("justificativa") or "").strip()
        if not justificativa:
            raise forms.ValidationError(
                "A justificativa é obrigatória para devolver o PEI."
            )
        return justificativa


class AcompanhamentoForm(forms.ModelForm):
    class Meta:
        model = Acompanhamento
        fields = ["data", "orientacao_pedagogica", "observacao_sigilosa"]
        widgets = {
            "data": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
            "orientacao_pedagogica": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Orientações pedagógicas visíveis aos docentes vinculados...",
                }
            ),
            "observacao_sigilosa": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Informações sigilosas restritas à equipe/coordenação AEE (opcional)...",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data"].input_formats = ["%Y-%m-%d"]
