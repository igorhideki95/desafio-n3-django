"""Registro dos models no painel /admin do Django."""

from django.contrib import admin

from .models import Chamado, Tecnico


@admin.register(Tecnico)
class TecnicoAdmin(admin.ModelAdmin):
    """Configuração da tela de técnicos no admin."""

    list_display = ['nome', 'email', 'especialidade', 'ativo']
    search_fields = ['nome', 'email']


@admin.register(Chamado)
class ChamadoAdmin(admin.ModelAdmin):
    """Configuração da tela de chamados no admin."""

    list_display = ['titulo', 'solicitante', 'prioridade', 'status', 'tecnico']
    list_filter = ['status', 'prioridade']
    readonly_fields = ['criado_por']

    def save_model(self, request, obj, form, change):
        """Preserva a autoria de chamados antigos."""
        if not change:
            obj.criado_por = request.user
        super().save_model(request, obj, form, change)
    search_fields = ['titulo', 'solicitante']
