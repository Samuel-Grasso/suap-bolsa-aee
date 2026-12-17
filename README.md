# SUAP — Módulo AEE (`suap-bolsa-aee`)

Aplicação web em Django para gestão de Atendimento Educacional Especializado (AEE), inspirada no funcionamento do SUAP, com controle de acesso por perfil (`equipe_aee`, `coordenacao_aee` e `docente`).

## Funcionalidades

* **HU01 — Cadastro de Estudantes**: listagem (ativos por padrão, busca por nome/matrícula, filtro por necessidade, paginação de 10 em 10), cadastro, edição e inativação sem exclusão do registro, restrito ao grupo `equipe_aee`.
* **HU02 — Fluxo e Análise de PEIs**: criação em `Rascunho` v1, tramitação (`RASCUNHO`/`DEVOLVIDO` -> `EM_ANALISE` -> `APROVADO`/`DEVOLVIDO` com justificativa obrigatória), histórico completo (`HistoricoPEI`), bloqueio de edição de PEI aprovado e criação de **Nova versão** preservando a anterior.
* **HU03 — Acompanhamentos com Sigilo**: registro pela equipe AEE com autor automático e rejeição de data futura; docentes vinculados visualizam apenas as orientações pedagógicas (observação sigilosa ausente do HTML); docentes não vinculados recebem `403`.
* **HU04 — Painel da Equipe**: painel acessível e sem queries N+1 para `equipe_aee` e `coordenacao_aee`, exibindo apenas estudantes ativos com acompanhamentos.

---

## Como executar localmente

### 1. Instalar dependências

```bash
# Criar e ativar ambiente virtual
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Windows (Git Bash)
source .venv/Scripts/activate

# Linux / macOS
source .venv/bin/activate

# Instalar dependências
pip install -r requirements.txt
```

### 2. Aplicar migrações

```bash
python suap/manage.py migrate
```

### 3. Popular o banco de dados

```bash
python suap/manage.py popular_dados
```

O comando cria (de forma idempotente) os grupos, 4 usuários iniciais (todos com senha **`prova123`**) e 5 estudantes (4 ativos e 1 inativo, com `prof1` vinculado a apenas 1 estudante):

| Usuário | Grupo | Senha | Página inicial após login |
| :--- | :--- | :--- | :--- |
| `aee1` | `equipe_aee` | `prova123` | `/` (Estudantes) |
| `coord1` | `coordenacao_aee` | `prova123` | `/peis/` (PEIs) |
| `prof1` | `docente` | `prova123` | `/meus-estudantes/` |
| `prof2` | `docente` | `prova123` | `/meus-estudantes/` |

### 4. Executar os testes automatizados

```bash
python suap/manage.py test aee -v 2
```

### 5. Executar o servidor local

```bash
python suap/manage.py runserver
```

Acesse `http://127.0.0.1:8000/contas/login/`.

---

## Deploy no Render.com

O repositório já está configurado com `render.yaml`, `build.sh`, `requirements.txt`, WhiteNoise e suporte a PostgreSQL via `DATABASE_URL`.

### Opção 1 — Blueprint (recomendado)
1. Envie o repositório para o GitHub.
2. No painel do Render, clique em **New** -> **Blueprint** e selecione este repositório.
3. O Render lerá automaticamente o `render.yaml`, criará o banco PostgreSQL (`suap-aee-db`), executará `bash build.sh` (instalação, `collectstatic`, `migrate` e `popular_dados`) e iniciará a aplicação com Gunicorn.

### Opção 2 — Web Service manual
* **Runtime**: Python 3 (`PYTHON_VERSION=3.11.9`)
* **Build Command**: `bash build.sh`
* **Start Command**: `gunicorn --chdir suap suap.wsgi:application`
* **Variáveis de ambiente**:
  * `SECRET_KEY`: chave segura gerada no Render
  * `DEBUG`: `False`
  * `DATABASE_URL`: connection string do PostgreSQL do Render (opcional; se omitida, usa SQLite)
