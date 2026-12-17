from django import forms
from django.contrib.auth import get_user_model

from .models import Estudante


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
