"""Formulários do app chamados (validam os dados antes de salvar)."""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db.models import Q

from .models import Chamado, Tecnico


class TecnicoForm(forms.ModelForm):
    """Formulário de cadastro e edição de técnicos."""

    class Meta:
        model = Tecnico
        fields = ['nome', 'email', 'especialidade', 'ativo', 'usuario']
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'especialidade': forms.TextInput(attrs={'class': 'form-control'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        disponivel = Q(perfil_tecnico__isnull=True)
        if self.instance.pk:
            disponivel |= Q(perfil_tecnico=self.instance)
        campo = self.fields['usuario']
        campo.queryset = User.objects.filter(disponivel, is_superuser=False)
        campo.widget.attrs['class'] = 'form-select'
        campo.empty_label = 'Sem conta vinculada'
        campo.help_text = 'Vincule apenas uma conta verificada do técnico.'

    def clean_nome(self):
        """Não deixa salvar um nome só com espaços ou muito curto."""
        nome = self.cleaned_data['nome'].strip()
        if len(nome) < 3:
            raise forms.ValidationError(
                'O nome precisa ter pelo menos 3 letras.'
            )
        return nome


class ChamadoForm(forms.ModelForm):
    """Formulário de abertura e edição de chamados."""

    class Meta:
        model = Chamado
        fields = [
            'titulo', 'descricao', 'solicitante',
            'prioridade', 'status', 'tecnico',
        ]
        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control'}),
            'descricao': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 4}
            ),
            'solicitante': forms.TextInput(attrs={'class': 'form-control'}),
            'prioridade': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'tecnico': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Só mostra técnicos ativos na lista de opções.
        # Na edição, mantém também o técnico atual (mesmo se foi desativado),
        # senão o formulário daria erro ao salvar.
        tecnicos = Tecnico.objects.filter(ativo=True)
        if self.instance.tecnico_id:
            tecnicos = tecnicos | Tecnico.objects.filter(
                pk=self.instance.tecnico_id
            )
        self.fields['tecnico'].queryset = tecnicos
        self.fields['tecnico'].empty_label = 'Nenhum (ainda não atribuído)'

    def clean_titulo(self):
        """O título precisa ter pelo menos 5 caracteres."""
        titulo = self.cleaned_data['titulo'].strip()
        if len(titulo) < 5:
            raise forms.ValidationError(
                'O título precisa ter pelo menos 5 caracteres.'
            )
        return titulo

    def clean(self):
        """Regra de negócio: chamado fechado precisa ter um técnico."""
        dados = super().clean()
        status = dados.get('status')
        tecnico = dados.get('tecnico')
        if status in ('andamento', 'fechado') and not tecnico:
            raise forms.ValidationError(
                'Para colocar o chamado em andamento ou fechar, '
                'escolha um técnico responsável.'
            )
        return dados


class AnotacaoForm(forms.Form):
    """Valida o relato antes de adicioná-lo ao histórico."""

    texto = forms.CharField(
        label='Anotação de atendimento', max_length=1000,
        widget=forms.Textarea(attrs={
            'class': 'form-control', 'rows': 3,
            'placeholder': 'O que foi feito? Qual é o próximo passo?',
        }),
    )


class CadastroForm(UserCreationForm):
    """Cria somente solicitantes, sem aceitar privilégios pelo formulário."""

    first_name = forms.CharField(label='Nome', max_length=100)

    class Meta(UserCreationForm.Meta):
        fields = ('first_name', 'username')


class PedidoForm(ChamadoForm):
    """Solicitantes não definem identidade, técnico nem status."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ('tecnico', 'solicitante', 'status'):
            del self.fields[campo]
