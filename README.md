# Sistema de Controle de Chamados de TI

Projeto do **Desafio Individual N3** do curso Técnico em Desenvolvimento de Sistemas (SENAI).

É um sistema web feito com **Python + Django + Bootstrap 5** para registrar chamados de suporte de TI
(ex.: "impressora não liga", "sem internet") e acompanhar qual técnico está atendendo cada um.

## Perfis de acesso

- **Solicitante** cria uma conta em `/cadastro/`, abre chamados em seu nome e acompanha seus próprios pedidos. Pode incluir informações enquanto o chamado estiver em aberto ou em atendimento.
- **Técnico ativo** vê também a fila sem responsável e seus atendimentos. Pode assumir um chamado livre, adicionar anotações e fechar com uma solução. Cada conta técnica pode também abrir pedidos próprios.
- **Administrador** é o superusuário do Django. Gerencia técnicos, redistribui chamados, edita e exclui registros. Somente ele acessa a lista completa de chamados.

Para configurar a primeira conta administrativa, rode `python manage.py createsuperuser` após migrar. Para liberar um técnico, confirme seu nome de usuário, entre como administrador e escolha a conta no cadastro de Técnicos. Desativar o técnico retira o acesso à fila. Chamados antigos sem conta de origem permanecem com o nome informado e sem associação automática por nome.

As anotações são visíveis ao solicitante e ao responsável. O modelo Registro guarda a autoria e a data das anotações e das mudanças de atendimento feitas pela interface do sistema. Excluir o chamado apaga também seus registros.

## Funcionalidades

- Painel inicial com o total de chamados abertos, em andamento e fechados
- CRUD de **Técnicos**: listar, cadastrar, editar e excluir
- CRUD de **Chamados**: listar, abrir, ver detalhes, editar e excluir
- Busca por título, solicitante ou número e filtros por status, prioridade e técnico
- Mensagens de feedback (sucesso/erro) com `django.contrib.messages`
- Regras de negócio:
  - um chamado só pode ficar **Em andamento** ou **Fechado** se tiver técnico responsável;
  - só técnicos **ativos** aparecem para serem escolhidos;
  - não é possível excluir um técnico que tem chamados (o sistema mostra um aviso, sem erro 500).

## Models

| Model | Campos | Observação |
|-------|--------|------------|
| `Registro` | chamado, autor, texto, automatico, criado_em | Histórico por chamado |
| `Tecnico` | nome, email (único), especialidade, ativo, usuario | `__str__` mostra "Nome (Especialidade)" |
| `Chamado` | titulo, descricao, solicitante, criado_por, prioridade, status, tecnico, data_abertura, data_atualizacao | `__str__` mostra "#id - título" |

**Relacionamento:** `Chamado.tecnico` é uma `ForeignKey` para `Tecnico` (um técnico tem vários chamados).
Usei `on_delete=models.PROTECT` para não perder o histórico de chamados se alguém tentar apagar o técnico.
`prioridade` e `status` usam `choices` para não aceitar valores digitados errado.

## Estrutura

```
desafio-n3-django/
├── setup/              # configurações do projeto (settings.py, urls.py)
├── chamados/           # app principal
│   ├── models.py       # Tecnico, Chamado e Registro
│   ├── forms.py        # formulários com validação
│   ├── views.py        # lógica das páginas (CRUD)
│   ├── urls.py         # rotas nomeadas
│   ├── tests.py        # testes unitários
│   └── templates/chamados/   # páginas HTML
├── templates/base.html # layout base (menu, mensagens, Bootstrap)
├── requirements.txt
└── manage.py
```

## Execução do projeto com login no Windows

```powershell
# 1. Criar e ativar o ambiente virtual
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Instalar as dependências
pip install -r requirements.txt

# 3. Criar o banco de dados
python manage.py migrate

# 4. Criar o administrador do sistema
python manage.py createsuperuser

# 5. Rodar o servidor
python manage.py runserver
```

Depois é só abrir http://127.0.0.1:8000 no navegador.

## Testes

```powershell
python manage.py test
```

São 26 testes que verificam os models (`__str__`, valores padrão, relacionamento e `PROTECT`),
permissões, histórico, validações do formulário e as views (listagem, filtro, 404, criar, editar e excluir).

## Tecnologias

- Python 3.15 (versão usada nos testes)
- Django 6.1
- Bootstrap 5.3 (via CDN) e Bootstrap Icons
- SQLite (banco padrão do Django)

## Configuração local

O projeto usa uma chave temporária por processo quando a variável de ambiente `DJANGO_SECRET_KEY` não está definida. Para manter sessões entre reinicializações, defina essa variável com uma chave privada estável. O modo de depuração é para desenvolvimento local.
