"""Views do app chamados: listagem, cadastro, edição e exclusão (CRUD)."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Case, Count, ProtectedError, Q, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .acesso import administrador, tecnico_ativo, visiveis
from .forms import (
    AnotacaoForm, CadastroForm, ChamadoForm, PedidoForm, TecnicoForm,
)
from .models import Chamado, Tecnico


def cadastro(request):
    """Registra um solicitante e inicia a sessão."""
    if request.user.is_authenticated:
        return redirect('inicio')
    form = CadastroForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.save())
        return redirect('inicio')
    return render(request, 'chamados/login.html', {
        'form': form, 'cadastro': True,
    })


@login_required
@require_POST
@transaction.atomic
def assumir(request, pk):
    """Atribui uma única vez, mesmo se dois técnicos abrirem a mesma fila."""
    tecnico = tecnico_ativo(request.user)
    if not tecnico:
        raise PermissionDenied
    alterados = Chamado.objects.filter(
        pk=pk, tecnico=None, status='aberto',
    ).update(tecnico=tecnico, status='andamento',
             data_atualizacao=timezone.now())
    if not alterados:
        messages.warning(request, 'Este chamado já saiu da fila.')
        return redirect('chamado_lista')
    tecnico.chamados.get(pk=pk).registros.create(
        autor=request.user, automatico=True,
        texto=f'{tecnico.nome} assumiu o chamado e iniciou o atendimento.',
    )
    return redirect('chamado_detalhe', pk=pk)


@login_required
@require_POST
@transaction.atomic
def concluir(request, pk):
    """Encerra o atendimento do próprio técnico com uma solução registrada."""
    tecnico = tecnico_ativo(request.user)
    if not tecnico:
        raise PermissionDenied
    form = AnotacaoForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Informe a solução com até 1.000 caracteres.')
        return redirect('chamado_detalhe', pk=pk)
    alterados = Chamado.objects.filter(
        pk=pk, tecnico=tecnico, status__in=['aberto', 'andamento'],
    ).update(status='fechado', data_atualizacao=timezone.now())
    if not alterados:
        messages.warning(request, 'Este atendimento não está mais disponível.')
        return redirect('chamado_lista')
    tecnico.chamados.get(pk=pk).registros.create(
        autor=request.user, automatico=True,
        texto='Chamado fechado. Solução: ' + form.cleaned_data['texto'],
    )
    return redirect('chamado_detalhe', pk=pk)


@login_required
def inicio(request):
    """Resume a fila em uma consulta e exibe os cinco últimos chamados."""
    base = visiveis(request.user)
    contexto = base.aggregate(
        total=Count('pk'),
        abertos=Count('pk', filter=Q(status='aberto')),
        andamento=Count('pk', filter=Q(status='andamento')),
        fechados=Count('pk', filter=Q(status='fechado')),
        fila=Count('pk', filter=Q(status='aberto', tecnico=None)),
    )
    contexto['ultimos'] = base[:5]
    return render(request, 'chamados/inicio.html', contexto)


@login_required
def chamado_lista(request):
    """Combina busca e filtros com ordenação especial para a fila de espera."""
    chamados = visiveis(request.user)
    busca = request.GET.get('busca', '').strip()
    status = request.GET.get('status', '')
    prioridade = request.GET.get('prioridade', '')
    tecnico = request.GET.get('tecnico', '')
    tecnicos = Tecnico.objects.all()
    if not request.user.is_superuser:
        tecnicos = tecnicos.filter(pk__in=chamados.values('tecnico'))
    tecnicos = list(tecnicos)
    if busca:
        filtro = Q(titulo__icontains=busca) | Q(solicitante__icontains=busca)
        numero = busca.removeprefix('#')
        if numero.isdecimal() and len(numero) <= 18:
            filtro |= Q(pk=int(numero))
        chamados = chamados.filter(filtro)
    if status:
        chamados = chamados.filter(status=status)
    if prioridade:
        chamados = chamados.filter(prioridade=prioridade)
    if tecnico == 'sem':
        chamados = chamados.filter(tecnico=None).order_by(
            Case(When(prioridade='alta', then=0),
                 When(prioridade='media', then=1), default=2),
            'data_abertura', 'pk',
        )
    elif tecnico in {str(t.pk) for t in tecnicos}:
        chamados = chamados.filter(tecnico_id=int(tecnico))
    else:
        tecnico = ''

    return render(request, 'chamados/chamado_lista.html', {
        'chamados': chamados, 'busca': busca, 'status_atual': status,
        'status_opcoes': Chamado.STATUS_CHOICES, 'tecnicos': tecnicos,
        'prioridade_opcoes': Chamado.PRIORIDADE_CHOICES,
        'prioridade_atual': prioridade, 'tecnico_atual': tecnico,
    })


@login_required
def chamado_detalhe(request, pk):
    """Exibe a linha do tempo e recebe anotações sem alterar o status."""
    chamado = get_object_or_404(visiveis(request.user), pk=pk)
    tecnico = tecnico_ativo(request.user)
    responsavel = tecnico is not None and chamado.tecnico_id == tecnico.pk
    pode_anotar = (
        chamado.status != 'fechado' and
        (request.user.is_superuser or responsavel or
         chamado.criado_por_id == request.user.pk)
    )
    if request.method == 'POST' and not pode_anotar:
        raise PermissionDenied
    form = AnotacaoForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            chamado.registros.create(
                autor=request.user, texto=form.cleaned_data['texto'],
            )
            chamado.save(update_fields=['data_atualizacao'])
        messages.success(request, 'Anotação adicionada ao histórico.')
        return redirect('chamado_detalhe', pk=pk)
    return render(request, 'chamados/chamado_detalhe.html', {
        'chamado': chamado, 'form': form, 'responsavel': responsavel,
        'pode_anotar': pode_anotar,
        'registros': chamado.registros.select_related('autor'),
    })


def dados_atendimento(chamado):
    """Captura os valores antes que o ModelForm atualize a instância."""
    return {
        'Status': chamado.get_status_display(),
        'Prioridade': chamado.get_prioridade_display(),
        'Técnico': str(chamado.tecnico or 'Não atribuído'),
    }


@login_required
def chamado_criar(request):
    """Identifica o autor pela sessão e valida os campos do perfil."""
    classe = ChamadoForm if request.user.is_superuser else PedidoForm
    if request.method == 'POST':
        form = classe(request.POST)
        if form.is_valid():
            chamado = form.save(commit=False)
            chamado.criado_por = request.user
            if not request.user.is_superuser:
                nome = request.user.get_full_name() or request.user.username
                chamado.solicitante = nome[:100]
            chamado.save()
            messages.success(request, f'Chamado {chamado} aberto com sucesso!')
            return redirect('chamado_lista')
        messages.error(request, 'Corrija os erros do formulário.')
    else:
        form = classe()
    return render(
        request, 'chamados/form.html',
        {'form': form, 'titulo_pagina': 'Abrir chamado',
         'voltar': 'chamado_lista'},
    )


@administrador
def chamado_editar(request, pk):
    """Edita um chamado que já existe."""
    chamado = get_object_or_404(Chamado, pk=pk)
    if request.method == 'POST':
        antes = dados_atendimento(chamado)
        form = ChamadoForm(request.POST, instance=chamado)
        if form.is_valid():
            depois = dados_atendimento(form.instance)
            mudancas = [
                f'{campo} de “{valor}” para “{depois[campo]}”.'
                for campo, valor in antes.items()
                if valor != depois[campo]
            ]
            with transaction.atomic():
                form.save()
                if mudancas:
                    chamado.registros.create(
                        texto='\n'.join(mudancas), automatico=True,
                        autor=request.user,
                    )
            messages.success(request, 'Chamado atualizado com sucesso!')
            return redirect('chamado_detalhe', pk=chamado.pk)
        messages.error(request, 'Corrija os erros do formulário.')
    else:
        form = ChamadoForm(instance=chamado)
    return render(
        request, 'chamados/form.html',
        {'form': form, 'titulo_pagina': f'Editar chamado {chamado}',
         'voltar': 'chamado_lista'},
    )


@administrador
def chamado_excluir(request, pk):
    """Pede confirmação e exclui o chamado."""
    chamado = get_object_or_404(Chamado, pk=pk)
    if request.method == 'POST':
        chamado.delete()
        messages.success(request, 'Chamado excluído.')
        return redirect('chamado_lista')
    return render(
        request, 'chamados/confirmar_exclusao.html',
        {'objeto': chamado, 'voltar': 'chamado_lista'},
    )


# ---------- Técnicos ----------

@administrador
def tecnico_lista(request):
    """Lista os técnicos cadastrados."""
    tecnicos = Tecnico.objects.all()
    return render(
        request, 'chamados/tecnico_lista.html', {'tecnicos': tecnicos}
    )


@administrador
def tecnico_criar(request):
    """Cadastra um novo técnico."""
    if request.method == 'POST':
        form = TecnicoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Técnico cadastrado com sucesso!')
            return redirect('tecnico_lista')
        messages.error(request, 'Corrija os erros do formulário.')
    else:
        form = TecnicoForm()
    return render(
        request, 'chamados/form.html',
        {'form': form, 'titulo_pagina': 'Cadastrar técnico',
         'voltar': 'tecnico_lista'},
    )


@administrador
def tecnico_editar(request, pk):
    """Edita os dados de um técnico."""
    tecnico = get_object_or_404(Tecnico, pk=pk)
    if request.method == 'POST':
        form = TecnicoForm(request.POST, instance=tecnico)
        if form.is_valid():
            form.save()
            messages.success(request, 'Técnico atualizado com sucesso!')
            return redirect('tecnico_lista')
        messages.error(request, 'Corrija os erros do formulário.')
    else:
        form = TecnicoForm(instance=tecnico)
    return render(
        request, 'chamados/form.html',
        {'form': form, 'titulo_pagina': f'Editar técnico {tecnico.nome}',
         'voltar': 'tecnico_lista'},
    )


@administrador
def tecnico_excluir(request, pk):
    """Exclui um técnico, se ele não tiver chamados vinculados."""
    tecnico = get_object_or_404(Tecnico, pk=pk)
    if request.method == 'POST':
        try:
            tecnico.delete()
            messages.success(request, 'Técnico excluído.')
        except ProtectedError:
            # Por causa do on_delete=PROTECT o Django não deixa apagar.
            # Em vez de dar erro 500, mostramos um aviso amigável.
            messages.error(
                request,
                'Não é possível excluir: este técnico tem chamados '
                'vinculados. Desative-o em vez de excluir.',
            )
        return redirect('tecnico_lista')
    return render(
        request, 'chamados/confirmar_exclusao.html',
        {'objeto': tecnico, 'voltar': 'tecnico_lista'},
    )
