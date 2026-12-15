"""Rotas do app chamados. Cada rota tem nome para usar no {% url %}."""

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('entrar/', LoginView.as_view(
        template_name='chamados/login.html', redirect_authenticated_user=True,
    ), name='login'),
    path('sair/', LogoutView.as_view(next_page='login'), name='logout'),
    path('cadastro/', views.cadastro, name='cadastro'),
    path('chamados/<int:pk>/assumir/', views.assumir, name='assumir'),
    path('chamados/<int:pk>/concluir/', views.concluir, name='concluir'),
    path('', views.inicio, name='inicio'),

    path('chamados/', views.chamado_lista, name='chamado_lista'),
    path('chamados/novo/', views.chamado_criar, name='chamado_criar'),
    path('chamados/<int:pk>/', views.chamado_detalhe, name='chamado_detalhe'),
    path(
        'chamados/<int:pk>/editar/', views.chamado_editar,
        name='chamado_editar',
    ),
    path(
        'chamados/<int:pk>/excluir/', views.chamado_excluir,
        name='chamado_excluir',
    ),

    path('tecnicos/', views.tecnico_lista, name='tecnico_lista'),
    path('tecnicos/novo/', views.tecnico_criar, name='tecnico_criar'),
    path(
        'tecnicos/<int:pk>/editar/', views.tecnico_editar,
        name='tecnico_editar',
    ),
    path(
        'tecnicos/<int:pk>/excluir/', views.tecnico_excluir,
        name='tecnico_excluir',
    ),
]
