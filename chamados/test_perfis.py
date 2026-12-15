"""Testes da separação de perfis e do histórico de atendimento."""

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import Chamado, Tecnico


class PerfisTest(TestCase):
    """Exercita as permissões também com envios diretos às rotas."""

    @classmethod
    def setUpTestData(cls):
        cls.rafael = User.objects.create_user('rafael', first_name='Rafael')
        cls.ana = User.objects.create_user('ana')
        cls.outro = User.objects.create_user('outro', first_name='Rafael')
        cls.tecnico = Tecnico.objects.create(
            usuario=cls.ana, nome='Ana Souza', email='ana@example.org',
            especialidade='Redes',
        )
        cls.pedido = Chamado.objects.create(
            criado_por=cls.rafael, solicitante='Rafael', titulo='Sem internet',
            descricao='Sem conexão', prioridade='alta',
        )
        cls.detalhe = reverse('chamado_detalhe', args=[cls.pedido.pk])
        cls.assumir = reverse('assumir', args=[cls.pedido.pk])
        cls.concluir = reverse('concluir', args=[cls.pedido.pk])

    def test_acesso_anonimo_restrito(self):
        """Sem autenticação não há fila nem seleção de perfis."""
        self.assertRedirects(self.client.get('/'), '/entrar/?next=/')
        self.assertEqual(self.client.post('/demonstrar/').status_code, 404)
        self.assertNotContains(self.client.get('/entrar/'), 'Sem internet')

    def test_cadastro_e_login(self):
        """Uma conta nova não recebe privilégios da requisição."""
        senha = 'Chamada-local-92!teste'
        resposta = self.client.post(reverse('cadastro'), {
            'username': 'nova', 'first_name': 'Lia', 'is_superuser': 'on',
            'password1': senha, 'password2': senha,
        })
        self.assertRedirects(resposta, '/')
        self.assertFalse(User.objects.get(username='nova').is_superuser)
        self.client.post(reverse('logout'))
        resposta = self.client.post(reverse('login'), {
            'username': 'nova', 'password': senha,
        })
        self.assertRedirects(resposta, '/')

    def test_solicitante_nao_define_status_nem_autor(self):
        """A sessão determina a autoria do pedido."""
        self.client.force_login(self.rafael)
        self.client.post(reverse('chamado_criar'), {
            'titulo': 'Acessar sistema', 'descricao': 'Erro',
            'status': 'fechado',
            'prioridade': 'media', 'tecnico': self.tecnico.pk,
            'solicitante': 'Outra pessoa', 'criado_por': self.outro.pk,
        })
        novo = Chamado.objects.get(titulo='Acessar sistema')
        self.assertEqual(novo.criado_por, self.rafael)
        self.assertEqual(novo.solicitante, 'Rafael')
        self.assertEqual(novo.status, 'aberto')
        self.assertIsNone(novo.tecnico)

    def test_homonimo_nao_ve_pedido(self):
        """Nomes iguais não compartilham chamados."""
        self.client.force_login(self.outro)
        self.assertEqual(self.client.get('/').context['total'], 0)
        self.assertNotContains(self.client.get('/chamados/'), 'Sem internet')
        self.assertEqual(self.client.get(self.detalhe).status_code, 404)
        self.assertEqual(self.client.post(self.detalhe).status_code, 404)

    def test_gestao_restrita(self):
        """O solicitante não pode modificar cadastros nem atender."""
        self.client.force_login(self.rafael)
        for url in [
            self.assumir, self.concluir, reverse('tecnico_lista'),
            reverse('tecnico_criar'),
            reverse('chamado_excluir', args=[self.pedido.pk]),
            reverse('chamado_editar', args=[self.pedido.pk]),
        ]:
            self.assertEqual(self.client.post(url).status_code, 403)

    def test_atendimento(self):
        """O solicitante acompanha a solução e a autoria dos registros."""
        self.client.force_login(self.ana)
        self.client.post(self.assumir)
        self.client.post(self.concluir, {'texto': '   '})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, 'andamento')
        self.client.post(self.detalhe, {'texto': 'Testando rede'})
        self.client.post(self.concluir, {'texto': 'Cabo substituído'})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, 'fechado')
        registros = self.pedido.registros.filter(autor=self.ana)
        self.assertEqual(registros.count(), 3)
        self.client.force_login(self.rafael)
        self.assertContains(self.client.get(self.detalhe), 'Cabo substituído')
        self.assertEqual(self.client.post(self.detalhe).status_code, 403)

    def test_nao_toma_chamado_atribuido(self):
        """O segundo técnico não assume nem fecha o chamado do primeiro."""
        self.client.force_login(self.ana)
        self.client.post(self.assumir)
        Tecnico.objects.create(usuario=self.outro, nome='Outro técnico',
                               email='outro@example.org', especialidade='TI')
        self.client.force_login(self.outro)
        self.client.post(self.assumir)
        self.client.post(self.concluir, {'texto': 'Resolvido'})
        self.assertEqual(self.client.get(self.detalhe).status_code, 404)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.tecnico, self.tecnico)
        self.assertEqual(self.pedido.status, 'andamento')
        self.assertEqual(self.pedido.registros.count(), 1)

    def test_inativo_perde_acesso(self):
        """Desativar um técnico suspende o atendimento mesmo com sessão."""
        self.client.force_login(self.ana)
        self.tecnico.ativo = False
        self.tecnico.save()
        self.assertEqual(self.client.post(self.assumir).status_code, 403)
        self.assertEqual(self.client.get(self.detalhe).status_code, 404)

    def test_csrf(self):
        """Assumir e concluir exigem POST com token."""
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.ana)
        for url in (self.assumir, self.concluir):
            self.assertEqual(cliente.get(url).status_code, 405)
            self.assertEqual(cliente.post(url).status_code, 403)

    def test_fila_e_busca(self):
        """Ordena por prioridade e respeita os filtros combinados."""
        Chamado.objects.create(titulo='Teclado', solicitante='Eva',
                               descricao='Erro', prioridade='baixa')
        self.client.force_login(self.ana)
        url = reverse('chamado_lista')
        fila = self.client.get(url, {'tecnico': 'sem'}).context['chamados']
        self.assertEqual(fila.first(), self.pedido)
        for busca in ('Rafael', f'#{self.pedido.pk}'):
            resposta = self.client.get(url, {
                'busca': busca, 'prioridade': 'alta', 'tecnico': 'sem',
            })
            self.assertEqual(list(resposta.context['chamados']), [self.pedido])
