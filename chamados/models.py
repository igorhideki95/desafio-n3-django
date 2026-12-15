"""Models do sistema de Controle de Chamados de TI."""

from django.conf import settings
from django.db import models


class Tecnico(models.Model):
    """Técnico de TI que pode ser responsável por atender chamados."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='perfil_tecnico',
        verbose_name='Conta de acesso',
    )
    nome = models.CharField('Nome', max_length=100)
    email = models.EmailField('E-mail', unique=True)
    especialidade = models.CharField('Especialidade', max_length=100)
    ativo = models.BooleanField('Ativo', default=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Técnico'
        verbose_name_plural = 'Técnicos'

    def __str__(self):
        return f'{self.nome} ({self.especialidade})'


class Chamado(models.Model):
    """Chamado (ticket) aberto por um usuário pedindo suporte de TI."""

    # choices evitam erro de digitação: só aceita esses valores
    PRIORIDADE_CHOICES = [
        ('baixa', 'Baixa'),
        ('media', 'Média'),
        ('alta', 'Alta'),
    ]
    STATUS_CHOICES = [
        ('aberto', 'Aberto'),
        ('andamento', 'Em andamento'),
        ('fechado', 'Fechado'),
    ]

    titulo = models.CharField('Título', max_length=150)
    descricao = models.TextField('Descrição')
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='pedidos',
        verbose_name='Criado por',
    )
    solicitante = models.CharField('Solicitante', max_length=100)
    prioridade = models.CharField(
        'Prioridade', max_length=10, choices=PRIORIDADE_CHOICES,
        default='media',
    )
    status = models.CharField(
        'Status', max_length=10, choices=STATUS_CHOICES, default='aberto',
    )
    # Relacionamento: um técnico pode ter vários chamados (1 para N).
    # PROTECT impede apagar um técnico que ainda tem chamados,
    # assim o histórico de atendimentos não se perde.
    tecnico = models.ForeignKey(
        Tecnico,
        on_delete=models.PROTECT,
        related_name='chamados',
        null=True,
        blank=True,
        verbose_name='Técnico responsável',
    )
    data_abertura = models.DateTimeField('Aberto em', auto_now_add=True)
    data_atualizacao = models.DateTimeField('Atualizado em', auto_now=True)

    class Meta:
        ordering = ['-data_abertura']
        verbose_name = 'Chamado'
        verbose_name_plural = 'Chamados'

    def __str__(self):
        return f'#{self.pk} - {self.titulo}'


class Registro(models.Model):
    """Anotação ou alteração registrada no histórico de um chamado."""

    chamado = models.ForeignKey(
        Chamado, on_delete=models.CASCADE, related_name='registros',
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT,
    )
    texto = models.TextField('Anotação', max_length=1000)
    automatico = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em', '-pk']

    def __str__(self):
        return f'#{self.chamado_id} - {self.texto[:60]}'
