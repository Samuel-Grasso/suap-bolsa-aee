from django.contrib import admin
from .models import Estudante, PEI, HistoricoPEI, NecessidadeEspecifica, StatusPEI
# Register your models here.
admin.site.register(Estudante)
admin.site.register(PEI)
admin.site.register(HistoricoPEI)

