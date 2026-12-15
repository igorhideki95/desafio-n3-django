"""Testes unitários do app chamados. Rodar com: python manage.py test"""

from django.contrib.auth.models import User
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from .forms import ChamadoForm
from .models import Chamado, Tecnico


class TecnicoModelTest(TestCase):
    """Testes do model Tecnico."""

    def setUp(self):
        self.tecnico = Tecnico.objects.create(
            nome='Ana Souza', email='ana@empresa.com', especialidade='Redes',
        )

    def test_str(self):
        """O __str__ mostra nome e especialidade."""
        self.assertEqual(str(self.tecnico), 'Ana Souza (Redes)')

    def test_ativo_por_padrao(self):
        """Todo técnico novo começa ativo."""
        self.assertTrue(self.tecnico.ativo)


class ChamadoModelTest(TestCase):
    """Testes do model Chamado e do relacionamento com Tecnico."""

    def setUp(self):
        self.tecnico = Tecnico.objects.create(
            nome='Bruno Lima', email='bruno@empresa.com',
            especialidade='Hardware',
        )
        self.chamado = Chamado.objects.create(
            titulo='Impressora não liga',
            descricao='A impressora do RH não liga.',
            solicitante='Carla',
            tecnico=self.tecnico,
        )

    def test_str(self):
        """O __str__ mostra o número e o título."""
        self.assertEqual(
            str(self.chamado), f'#{self.chamado.pk} - Impressora não liga'
        )

    def test_valores_padrao(self):
        """Chamado novo começa como aberto e com prioridade média."""
        self.assertEqual(self.chamado.status, 'aberto')
        self.assertEqual(self.chamado.prioridade, 'media')

    def test_relacionamento(self):
        """O técnico consegue acessar seus chamados pelo related_name."""
        self.assertIn(self.chamado, self.tecnico.chamados.all())

    def test_protect_ao_excluir_tecnico(self):
        """Não deixa excluir técnico que tem chamado (on_delete=PROTECT)."""
        with self.assertRaises(ProtectedError):
            self.tecnico.delete()


class ChamadoFormTest(TestCase):
    """Testes das validações do formulário de chamado."""

    def test_titulo_curto_invalido(self):
        """Título com menos de 5 letras não é aceito."""
        form = ChamadoForm(data={
            'titulo': 'Oi', 'descricao': 'teste', 'solicitante': 'Ana',
            'prioridade': 'baixa', 'status': 'aberto',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('titulo', form.errors)

    def test_fechado_sem_tecnico_invalido(self):
        """Regra de negócio: não fecha chamado sem técnico."""
        form = ChamadoForm(data={
            'titulo': 'Computador lento', 'descricao': 'teste',
            'solicitante': 'Ana', 'prioridade': 'baixa', 'status': 'fechado',
        })
        self.assertFalse(form.is_valid())


class AdminTestCase(TestCase):
    """Autentica o operador dos testes de gestão."""

    def setUp(self):
        self.client.force_login(User.objects.create_superuser('gestor'))


class ChamadoViewTest(AdminTestCase):
    """Testes das views de chamados."""

    def setUp(self):
        super().setUp()
        self.tecnico = Tecnico.objects.create(
            nome='Diego Alves', email='diego@empresa.com',
            especialidade='Software',
        )
        self.chamado = Chamado.objects.create(
            titulo='Erro no sistema', descricao='Tela azul.',
            solicitante='Eva',
        )

    def test_lista_carrega(self):
        """A listagem abre com status 200 e mostra o chamado."""
        resposta = self.client.get(reverse('chamado_lista'))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Erro no sistema')
        self.assertTemplateUsed(resposta, 'base.html')

    def test_filtro_por_status(self):
        """O filtro por status esconde chamados de outro status."""
        resposta = self.client.get(
            reverse('chamado_lista'), {'status': 'fechado'}
        )
        self.assertNotContains(resposta, 'Erro no sistema')

    def test_detalhe_inexistente_da_404(self):
        """get_object_or_404 retorna 404 e não erro 500."""
        resposta = self.client.get(reverse('chamado_detalhe', args=[999]))
        self.assertEqual(resposta.status_code, 404)

    def test_criar_chamado(self):
        """Um POST válido cria o chamado e redireciona."""
        resposta = self.client.post(reverse('chamado_criar'), {
            'titulo': 'Sem internet', 'descricao': 'Wi-fi caiu.',
            'solicitante': 'Fábio', 'prioridade': 'alta',
            'status': 'andamento', 'tecnico': self.tecnico.pk,
        })
        self.assertRedirects(resposta, reverse('chamado_lista'))
        self.assertTrue(Chamado.objects.filter(titulo='Sem internet').exists())

    def test_criar_invalido_nao_salva(self):
        """Um POST inválido volta para o formulário sem salvar."""
        resposta = self.client.post(reverse('chamado_criar'), {'titulo': ''})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Chamado.objects.count(), 1)

    def test_editar_chamado(self):
        """Editar altera os dados do chamado."""
        self.client.post(
            reverse('chamado_editar', args=[self.chamado.pk]), {
                'titulo': 'Erro no sistema ERP', 'descricao': 'Tela azul.',
                'solicitante': 'Eva', 'prioridade': 'alta',
                'status': 'aberto',
            },
        )
        self.chamado.refresh_from_db()
        self.assertEqual(self.chamado.titulo, 'Erro no sistema ERP')

    def test_excluir_chamado(self):
        """O POST na tela de exclusão apaga o chamado."""
        self.client.post(reverse('chamado_excluir', args=[self.chamado.pk]))
        self.assertFalse(Chamado.objects.filter(pk=self.chamado.pk).exists())


class TecnicoViewTest(AdminTestCase):
    """Testes das views de técnicos."""

    def test_excluir_tecnico_com_chamado_nao_da_erro_500(self):
        """Excluir técnico com chamado mostra aviso em vez de erro 500."""
        tecnico = Tecnico.objects.create(
            nome='Gabi Rocha', email='gabi@empresa.com', especialidade='Redes',
        )
        Chamado.objects.create(
            titulo='Switch queimado', descricao='-', solicitante='Hugo',
            tecnico=tecnico,
        )
        resposta = self.client.post(
            reverse('tecnico_excluir', args=[tecnico.pk]), follow=True,
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'Não é possível excluir')
        self.assertTrue(Tecnico.objects.filter(pk=tecnico.pk).exists())
