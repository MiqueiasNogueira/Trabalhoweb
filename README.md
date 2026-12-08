# Sistema de Gestão de Eventos

Sistema web desenvolvido em **Django** para o gerenciamento acadêmico de eventos, contemplando o cadastro e organização de eventos, categorias, locais, programação (atividades, palestrantes e patrocinadores) e inscrições de participantes.

Projeto desenvolvido para a disciplina **Laboratório de Programação Web I (LPW I)**.

---

## Integrantes da Equipe

- **Miqueias Nogueira Santos** — Módulo `eventos` (Eventos, Categorias de Evento e Locais)
- **Ana Rode** — Módulo `palestrante` / Programação (Palestrantes, Atividades e Patrocinadores)
- **Heitor Fernandes Silva** — Módulo `participante` (Usuários Participantes e Inscrições em Eventos)

---

## Funcionalidades Implementadas

O sistema é dividido em três aplicativos Django integrados ao banco de dados MySQL, todos protegidos por autenticação e controle granular de permissões (`django.contrib.auth`):

1. **Eventos (`/eventos/`)** *(requer autenticação e permissões `eventos.*`)*
   - **Eventos:** CRUD completo + página de detalhamento individual, validação de intervalo de datas (`data_fim > data_inicio`), validação de vagas frente à capacidade máxima do local, bloqueio de seleção de categorias/locais inativos em novos eventos (preservando vínculos já existentes na edição) e proteção contra exclusão com registros vinculados (`PROTECT`).
   - **Categorias de Evento (`/eventos/categorias/`):** CRUD completo + detalhamento com listagem de eventos vinculados e proteção referencial (`PROTECT`).
   - **Locais (`/eventos/locais/`):** CRUD completo + detalhamento com endereço, capacidade máxima, proteção contra redução de capacidade abaixo do limite de vagas de eventos já associados e proteção referencial (`PROTECT`).

2. **Programação & Palestrantes (`/palestrante/`)** *(requer autenticação e permissões `palestrante.*`)*
   - **Atividades (`/palestrante/atividades/`):** CRUD completo + detalhamento, vinculadas a um `Evento` (1:N, `PROTECT`) e a um ou mais `Palestrantes` (N:N via tabela intermediária `AtividadePalestrante`), com validação `fim > inicio`.
   - **Palestrantes (`/palestrante/palestrantes/`):** CRUD completo + detalhamento com atividades vinculadas e bloqueio de exclusão caso associado a alguma atividade (`PROTECT`).
   - **Patrocinadores (`/palestrante/patrocinadores/`):** CRUD completo + detalhamento com associação múltipla a eventos patrocinados (N:N via tabela intermediária `Patrocinio` com restrição de unicidade).

3. **Participantes (`/participante/`)** *(requer autenticação e permissões `participante.*`)*
   - **Inscrição em Evento (`/participante/`):** cadastro de inscrições vinculando um `Usuario` a um `Evento` com status (`Em breve`, `Confirmado`, `Cancelado`), validação contra duplicidade (`UniqueConstraint`), controle de limite de vagas disponíveis e bloqueio de inscrições em eventos cancelados ou encerrados; inclui formulário auxiliar de cadastro de `Usuario` (com validação de CPF, matrícula e e-mail únicos e hash seguro de senha) condicionado à permissão `participante.add_usuario`.
   - **Eventos Inscritos (`/participante/inscricoes/`):** listagem das inscrições registradas com filtros por evento, matrícula/nome e status, e cancelamento/saída do evento exclusivamente via `POST` (`participante.delete_participante`).

4. **Autenticação, Auto-Cadastro, Perfis e Administração (`/accounts/cadastro/`, `/accounts/login/` e `/admin/`)**
   - Login, logout (`POST`) e gerenciamento de sessão nativos com `django.contrib.auth`.
   - **Auto-cadastro com perfis de acesso (`/accounts/cadastro/`):** criação de conta escolhendo o perfil (**Participante**, **Palestrante** ou **Gerente**), com atribuição automática ao grupo `django.contrib.auth.models.Group` correspondente (sincronizado automaticamente via sinal `post_migrate` em `core/roles.py`) e criação automática do registro associado em `participante.Usuario` ou `palestrante.Palestrante`.
   - **Interface adaptada por permissão:** a página inicial (`home.html`) e a barra de navegação (`base.html`) exibem apenas os módulos permitidos ao perfil autenticado, com página personalizada `403.html` para acesso negado.
   - Painel administrativo Django (`/admin/`, exibido na navegação apenas para usuários `is_staff`) com todos os 10 models registrados e proteção de hash seguro para senhas de `UsuarioAdmin`.

---

## Diagrama de Classes

O diagrama de classes UML fiel aos 10 models próprios implementados e à camada de autenticação/perfis (`django.contrib.auth`: `User` e `Group`), com atributos, tipos, PKs, FKs, chaves únicas, multiplicidades, tabelas intermediárias e relações entre aplicações, está disponível em:

- **Imagem principal (PNG):** [docs/diagrama_classes.png](docs/diagrama_classes.png)
- **Versão vetorial (SVG):** [docs/diagrama_classes.svg](docs/diagrama_classes.svg)

![Diagrama de Classes — Sistema de Gestão de Eventos](docs/diagrama_classes.png)

---

## Tecnologias Utilizadas

- **Linguagem:** Python 3.12+ (`Django==6.1.4` exige `Python >= 3.12`; container oficial em `python:3.13-slim`)
- **Framework Web:** Django `6.1.4` (exclusivamente Function-Based Views nas 36 views próprias do projeto — zero CBVs)
- **Banco de Dados:** MySQL `8.4` (driver `mysqlclient>=2.2.7`)
- **Framework CSS/JS:** Hummingbird UI (`@hummingbirdui/hummingbird` `1.4.1`) + Tailwind CSS (`4.3.3`) a partir do bundle em `templates/hummingbird-ui-kit-v1.0.0/hummingbird-ui-kit/dist/` + folha complementar `web2/static/css/complemento.css`
- **Fuso horário / Localização:** `tzdata>=2025.2` (`LANGUAGE_CODE = 'pt-br'`, `TIME_ZONE = 'America/Sao_Paulo'`)
- **Containerização:** Docker e Docker Compose

---

## Estrutura do Projeto

```text
.
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── README.md
├── docker/
│   └── mysql/
│       └── init/
│           └── 01-grant-test-db.sh   # Concede ao usuário da app permissão restrita no banco de testes
├── docs/
│   ├── diagrama_classes.png          # Diagrama de Classes UML (arquivo principal)
│   └── diagrama_classes.svg          # Vetor SVG de origem
├── templates/
│   └── hummingbird-ui-kit-v1.0.0/hummingbird-ui-kit/dist/   # Assets estáticos (CSS/JS/favicon)
└── web2/
    ├── manage.py
    ├── core/                         # Configurações globais, perfis (roles.py), cadastro (views.py/forms.py) e testes
    ├── static/css/complemento.css    # Classes utilitárias e badges complementares do projeto
    ├── templates/                    # base.html, home.html, 403.html, registration/login.html e cadastro.html
    ├── eventos/                      # App de Eventos, Categorias e Locais
    ├── palestrante/                  # App de Programação (Atividades, Palestrantes, Patrocinadores)
    └── participante/                 # App de Participantes e Inscrições
```

---

## Pré-requisitos

Escolha uma das duas formas de execução abaixo:

### Para execução com Docker Compose (Recomendado)
- **Git**
- **Docker** e **Docker Compose** (plugin `docker compose`)

### Para execução local com Ambiente Virtual Python (Linux)
- **Git**
- **Python 3.12+** (com módulos `venv` e `pip`)
- **Servidor MySQL 8.x** em execução (localmente na porta `3306` ou via container `db` na porta `3307`)
- **Bibliotecas de sistema para compilar o `mysqlclient`** (Debian/Ubuntu):
  ```bash
  sudo apt-get update
  sudo apt-get install -y build-essential default-libmysqlclient-dev pkg-config
  ```

---

## Instalação e Execução

### Opção 1: Com Docker Compose (Recomendado)

Esta é a forma mais direta e validada para avaliação: provisiona automaticamente o **MySQL 8.4** (já com permissões restritas para o banco principal e para o banco de testes `test_projetoweb2`) e o servidor **Django** (sem expor `MYSQL_ROOT_PASSWORD` ao container da aplicação), executando as migrations automaticamente.

1. **Clonar o repositório e acessar a pasta raiz:**
   ```bash
   git clone https://github.com/MiqueiasNogueira/Trabalhoweb.git
   cd Trabalhoweb
   ```

2. **Configurar o arquivo de variáveis de ambiente `.env`:**
   ```bash
   cp .env.example .env
   ```
   *(O arquivo `.env` está protegido no `.gitignore` para não ser versionado; ajuste senhas locais se desejar antes de subir os containers.)*

3. **Construir e iniciar os containers (`db` e `app-main`):**
   ```bash
   docker compose up -d --build
   ```
   > O serviço `app-main` aguarda o `db` ficar saudável (`healthy`), executa automaticamente `python manage.py migrate --noinput` e inicia o servidor em `http://localhost:8001/` (porta definida em `DJANGO_HOST_PORT=8001` no `.env`).

4. **Confirmar que os serviços estão saudáveis:**
   ```bash
   docker compose ps
   ```

5. **Criar o superusuário para acesso ao sistema:**
   ```bash
   docker compose exec app-main python manage.py createsuperuser
   ```

6. **Acessar no navegador:**
   - Aplicação: `http://localhost:8001/`

7. **Para parar os serviços preservando os dados do banco:**
   ```bash
   docker compose stop
   ```
   *(Não utilize `docker compose down -v`, pois a opção `-v` apaga o volume `mysql_data`.)*

---

### Opção 2: Ambiente Virtual Python no Linux (sem container da aplicação)

> **Importante:** `web2/core/settings.py` lê as credenciais do MySQL diretamente de `os.environ` (com padrão `MYSQL_HOST=db`). Fora do Docker, carregue o `.env` na sessão e aponte `MYSQL_HOST=127.0.0.1`.

1. **Clonar o repositório e entrar na pasta raiz:**
   ```bash
   git clone https://github.com/MiqueiasNogueira/Trabalhoweb.git
   cd Trabalhoweb
   ```

2. **Criar e ativar o ambiente virtual:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Instalar as dependências:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configurar o banco MySQL e exportar as variáveis de ambiente:**
   - **Usando apenas o serviço `db` via Docker** (exposto em `127.0.0.1:3307`):
     ```bash
     test -f .env || cp .env.example .env
     docker compose up -d db
     set -a && source .env && set +a
     export MYSQL_HOST=127.0.0.1
     export MYSQL_PORT="${MYSQL_HOST_PORT:-3307}"
     ```
   - **Usando um MySQL local instalado na máquina** (crie o banco `projetoweb2` e conceda ao usuário privilégios em `projetoweb2.*` e `test_projetoweb2.*`):
     ```bash
     export MYSQL_DATABASE=projetoweb2
     export MYSQL_USER=<SEU_USUARIO_MYSQL>
     export MYSQL_PASSWORD=<SUA_SENHA_MYSQL>
     export MYSQL_HOST=127.0.0.1
     export MYSQL_PORT=3306
     ```

5. **Aplicar as migrations em `web2/`:**
   ```bash
   cd web2
   python manage.py migrate
   ```

6. **Criar um superusuário:**
   ```bash
   python manage.py createsuperuser
   ```

7. **Iniciar o servidor:**
   ```bash
   python manage.py runserver
   ```

8. **Acessar no navegador:**
   - Aplicação: `http://127.0.0.1:8000/`

---

## Acesso às Páginas Principais e Credenciais de Teste

Não existem usuários pré-cadastrados no banco inicial. Você pode testar o sistema de duas formas:

1. **Auto-cadastro rápido pelo navegador:** acesse `/accounts/cadastro/` e crie contas com os perfis **Participante**, **Palestrante** ou **Gerente** (os grupos e permissões já são criados automaticamente após `migrate`).
2. **Superusuário administrativo:** crie via `createsuperuser` para acesso irrestrito a todos os módulos e ao painel `/admin/`.

| Página | URL (Docker — porta 8001) | URL (venv local — porta 8000) | Acesso |
| :--- | :--- | :--- | :--- |
| Página inicial | `http://localhost:8001/` | `http://127.0.0.1:8000/` | Público (módulos filtrados por perfil) |
| Criar Conta (Auto-cadastro) | `http://localhost:8001/accounts/cadastro/` | `http://127.0.0.1:8000/accounts/cadastro/` | Público (`Participante`, `Palestrante`, `Gerente`) |
| Login | `http://localhost:8001/accounts/login/` | `http://127.0.0.1:8000/accounts/login/` | Público |
| Logout (`POST` via botão **Sair**) | `http://localhost:8001/accounts/logout/` | `http://127.0.0.1:8000/accounts/logout/` | Autenticado |
| Painel Administrativo | `http://localhost:8001/admin/` | `http://127.0.0.1:8000/admin/` | `is_staff` / Superuser |
| Módulo Eventos | `http://localhost:8001/eventos/` | `http://127.0.0.1:8000/eventos/` | `eventos.view_evento` |
| Módulo Categorias | `http://localhost:8001/eventos/categorias/` | `http://127.0.0.1:8000/eventos/categorias/` | `eventos.view_categoriaevento` |
| Módulo Locais | `http://localhost:8001/eventos/locais/` | `http://127.0.0.1:8000/eventos/locais/` | `eventos.view_local` |
| Módulo Programação (Atividades) | `http://localhost:8001/palestrante/atividades/` | `http://127.0.0.1:8000/palestrante/atividades/` | `palestrante.view_atividade` |
| Módulo Palestrantes | `http://localhost:8001/palestrante/palestrantes/` | `http://127.0.0.1:8000/palestrante/palestrantes/` | `palestrante.view_palestrante` |
| Módulo Patrocinadores | `http://localhost:8001/palestrante/patrocinadores/` | `http://127.0.0.1:8000/palestrante/patrocinadores/` | `palestrante.view_patrocinador` |
| Módulo Participantes (Inscrição) | `http://localhost:8001/participante/` | `http://127.0.0.1:8000/participante/` | `participante.add_participante` (+ `add_usuario` p/ cadastro de usuário) |
| Módulo Participantes (Inscritos) | `http://localhost:8001/participante/inscricoes/` | `http://127.0.0.1:8000/participante/inscricoes/` | `participante.view_participante` |

> **Sobre permissões:** O superusuário criado via `createsuperuser` possui acesso irrestrito a todos os módulos. Para usuários comuns cadastrados no `/admin/`, atribua explicitamente as permissões (`view_*`, `add_*`, `change_*`, `delete_*`) dos apps `eventos`, `palestrante` e `participante`; sem a permissão correspondente, o Django retorna `403 Forbidden`.

---

## Verificações e Testes Automatizados

### Com Docker Compose

O script `docker/mysql/init/01-grant-test-db.sh` concede automaticamente ao usuário da aplicação (`django_user`) privilégios restritos apenas ao banco principal (`projetoweb2`) e ao banco temporário de testes (`test_projetoweb2`), sem expor `MYSQL_ROOT_PASSWORD` ao container Django.

```bash
# Validar sintaxe do Docker Compose
docker compose config --quiet

# Verificação de configurações do Django
docker compose exec app-main python manage.py check

# Verificação de migrations pendentes
docker compose exec app-main python manage.py makemigrations --check --dry-run

# Status das migrations aplicadas
docker compose exec app-main python manage.py showmigrations

# Execução completa dos testes automatizados (92 testes)
docker compose exec app-main python manage.py test -v 2
```

### Em ambiente virtual local (`web2/`)

Com o ambiente virtual ativo e as variáveis `MYSQL_*` exportadas (conforme o passo 4 da Opção 2):

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py test -v 2
```
