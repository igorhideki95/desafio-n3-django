"""Permissões do sistema de chamados."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q

from .models import Chamado


def tecnico_ativo(user):
    """Retorna o perfil de atendimento apenas enquanto estiver ativo."""
    tecnico = getattr(user, 'perfil_tecnico', None)
    return tecnico if tecnico and tecnico.ativo else None


def perfil(request):
    """Identifica o perfil usando a conta autenticada."""
    user = request.user
    tecnico = tecnico_ativo(user) if user.is_authenticated else None
    nome = 'Solicitante'
    if user.is_superuser:
        nome = 'Administrador'
    elif tecnico:
        nome = 'Técnico'
    return {'perfil': nome, 'atendente': tecnico}


def visiveis(user):
    """Aplica o mesmo escopo aos indicadores, à busca e aos detalhes."""
    qs = Chamado.objects.select_related('tecnico', 'criado_por')
    if user.is_superuser:
        return qs
    tecnico = tecnico_ativo(user)
    escopo = Q(criado_por=user)
    if tecnico:
        escopo |= Q(tecnico=tecnico) | Q(tecnico=None, status='aberto')
    return qs.filter(escopo)


def administrador(view):
    """Restringe a gestão de cadastros e exclusões ao administrador."""
    @login_required
    @wraps(view)
    def protegida(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return protegida
