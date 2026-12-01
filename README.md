# AlertaDF — Sistema de Registro e Acompanhamento de Ocorrências

AlertaDF reúne, numa aplicação Flask, Vue e MySQL:
- o mapa de ocorrências e o registro com GPS;
- o acompanhamento de ocorrências, as notificações e os alertas por região;
- a administração de tipos e status;
- os relatórios.

Há duas formas de executar:

- **[Opção 1 — Docker](#opção-1--docker)**: é a mais simples, porque não exige instalar Python nem MySQL.
- **[Opção 2 — Python e MySQL no computador](#opção-2--python-e-mysql-no-computador)**: é a forma usada para desenvolver e rodar os testes.

---

## Opção 1 — Docker

1. Instale o Docker Desktop, ou o Docker Engine com o Docker Compose v2.
2. Na pasta do projeto, execute:

   ```sh
   docker compose up --build -d
   ```

3. Abra <http://localhost:8001>.

No primeiro início, o Docker cria o banco MySQL, aplica o esquema e carrega os [dados de demonstração](#dados-de-demonstração). Não é preciso criar `.env`.

Para parar:

```sh
docker compose down
```

Para apagar o banco de demonstração e recriá-lo do zero (isso apaga os dados salvos):

```sh
docker compose down -v
docker compose up --build -d
```

---

## Opção 2 — Python e MySQL no computador

### Pré-requisitos

- **Python 3.9 ou superior.** O GitHub Actions testa com o 3.12.
- **MySQL Server 8.0**, com o **MySQL Workbench**.
- **Git.**

Os comandos abaixo são do **PowerShell (Windows)**. No Mac e no Linux, as diferenças estão indicadas em cada passo.

### 1. Clonar o repositório

```powershell
git clone https://github.com/henriqueAl2/sistemaOcorrenciasTP2.git
cd sistemaOcorrenciasTP2
```

### 2. Criar e ativar o ambiente virtual

Na raiz do repositório:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

- **Mac e Linux:** use `python3 -m venv .venv` e depois `source .venv/bin/activate`.
- **Confirmação:** com o ambiente ativado, o terminal mostra `(.venv)` no começo da linha. Ative o ambiente sempre que abrir um terminal novo.
- **Ativação bloqueada no PowerShell:** se ele recusar a ativação por política de execução, rode `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, que vale só para aquele terminal, e ative de novo.

### 3. Instalar as dependências

```powershell
python -m pip install -r requirements-dev.txt
```

O `requirements-dev.txt` inclui o `requirements.txt` (Flask, conector MySQL, ReportLab etc.) e o pytest.

### 4. Criar o `.env`

O `.env` guarda a senha do MySQL e a senha do administrador. Ele fica na **raiz do repositório** e **nunca vai para o Git**, porque o `.gitignore` já o ignora.

Copie o arquivo de exemplo:

```powershell
Copy-Item .env.example .env
```

No Mac e no Linux, use `cp .env.example .env`. No prompt de comando (cmd), use `copy .env.example .env`.

Abra o `.env` e ajuste:

| Variável | O que colocar |
| --- | --- |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` | Os valores do exemplo servem para um MySQL local: `127.0.0.1`, `3306`, `sistemaOcorrencias` e `root` |
| `DB_PASSWORD` | **A senha do seu MySQL**, a mesma usada no Workbench |
| `ALERTADF_SECRET_KEY` | Um texto aleatório. Para gerar um, rode `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ALERTADF_ADMIN_PASSWORD_HASH` | Deixe **vazio**. Se for preenchido, ele passa a valer no lugar da linha de baixo |
| `ALERTADF_ADMIN_PASSWORD` | A senha da página de administrador. O exemplo usa `admin12345` |
| `PORT`, `FLASK_DEBUG` | Deixe `8001` e `0` |

Regras de escrita:
- sem espaços em volta do `=`;
- aspas só são necessárias se o valor tiver espaço ou `#`.

Erros comuns:
- **Arquivo salvo como `.env.txt`.** O Bloco de Notas pode fazer isso, e o Explorer esconde a extensão. Confira com `dir .env*`.
- **Nomes antigos.** O sistema lê `DB_HOST`, `DB_PASSWORD` etc., e não os antigos `ALERTADF_DB_*`.

### 5. Criar o banco de dados

> **Atenção:** este passo **apaga** o banco `sistemaOcorrencias` que já existir, com todos os dados. Também é preciso refazê-lo sempre que o `scriptSistema.sql` ou o `demo-seed.sql` mudarem. O script não altera tabelas que já existem, e o seed usa números fixos, que podem já estar ocupados por dados de testes.

No **MySQL Workbench**, conectado ao servidor local:

1. Numa aba de consulta, execute:
   ```sql
   DROP DATABASE IF EXISTS sistemaOcorrencias;
   ```
2. Vá em **File → Open SQL Script…**, abra `sistemaOcorrencias/BancoDados/scriptSistema.sql` e execute o **arquivo inteiro**: use o raio **sem** cursor ou **Ctrl+Shift+Enter**. O raio com cursor, ou Ctrl+Enter, executa só a linha atual.
3. Faça o mesmo com `sistemaOcorrencias/BancoDados/demo-seed.sql`, que carrega os [dados de demonstração](#dados-de-demonstração). Se o arquivo já estava aberto no Workbench antes de uma atualização do código, feche a aba e abra de novo.
4. Para conferir, execute:
   ```sql
   SELECT
     (SELECT COUNT(*) FROM sistemaOcorrencias.Usuario) AS usuarios,
     (SELECT COUNT(*) FROM sistemaOcorrencias.tipoOcorrencia) AS tipos,
     (SELECT COUNT(*) FROM sistemaOcorrencias.Ocorrencia) AS ocorrencias;
   ```
   O resultado esperado é 2 usuários, 3 tipos e 6 ocorrências.

Sem o Workbench, pelo terminal do Mac ou do Linux:

```sh
mysql -u root -p -e "DROP DATABASE IF EXISTS sistemaOcorrencias;"
mysql -u root -p < sistemaOcorrencias/BancoDados/scriptSistema.sql
mysql -u root -p < sistemaOcorrencias/BancoDados/demo-seed.sql
```

No Windows, o PowerShell não aceita o `<`. Use o Workbench, ou envolva cada comando em `cmd /c "..."`.

### 6. Executar

```powershell
cd sistemaOcorrencias
python app.py
```

Abra <http://127.0.0.1:8001>. No canto da página deve aparecer **"Sistema conectado"**. Para parar o servidor, aperte **Ctrl+C** no terminal.

---

## Dados de demonstração

O `demo-seed.sql` carrega:

- **2 usuários:** o usuário de demonstração e a "vizinha", usada para testar alertas e acompanhamentos.
- **3 tipos de ocorrência:** Buraco na via, Iluminação pública e Descarte irregular.
- **6 ocorrências** em regiões diferentes do DF, com datas dos últimos 20 dias. Duas estão abertas, e há uma em cada um dos outros status: Em análise, Em andamento, Resolvida e Cancelada.

O seed não cria notificações, acompanhamentos nem alertas por região. Eles são criados pelo site.

| O quê | Valor |
| --- | --- |
| Senha do administrador (página `/login`) | `admin12345`, ou a definida em `ALERTADF_ADMIN_PASSWORD` |
| Usuário de demonstração | CPF `529.982.247-25` |
| Vizinha | CPF `111.444.777-35` |

Para ter outros usuários, use um CPF **válido**, com os dígitos verificadores certos, no formato `000.000.000-00`.

O sistema não tem login de usuário comum. O CPF digitado em **Minha área** só identifica quem está usando a página.

Essas credenciais existem só para a demonstração local. Não publique esta configuração num servidor público.

---

## Como testar pelo site

Com o sistema aberto em <http://127.0.0.1:8001>. Depois de atualizar o código, recarregue com **Ctrl+F5**.

1. **Identifique-se:** em **Minha área**, abaixo do mapa, entre com o CPF `111.444.777-35`.
2. **Crie um alerta:** em **Alertas por região**, clique em **Usar minha localização**, permita a localização no navegador e clique em **Criar alerta**. Um círculo aparece no mapa.
3. **Registre uma ocorrência como outra pessoa:** no formulário **Registrar ocorrência**, use o CPF `529.982.247-25`, porque quem registra não recebe aviso da própria ocorrência. Clique em **Usar minha localização** e envie.
4. **Veja a notificação:** em **Notificações**, clique em **Atualizar**, ou espere até 30 segundos. Deve aparecer "Nova ocorrência N na sua região", com um selo em **Minha área** no topo da página.
5. **Acompanhe a ocorrência:** clique na notificação. O mapa vai até a ocorrência e abre o quadro **Ocorrência selecionada**; clique em **Acompanhar**.
6. **Mude o status:** no quadro, clique em **entre como administrador** e faça o login. De volta ao mapa, selecione a ocorrência na lista **Acompanhando**, escolha **Em análise** e clique em **Alterar status**. Chega a notificação "Ocorrência N mudou para Em análise".
7. **Teste o resto:** marcar como lida, marcar todas como lidas, deixar de acompanhar, excluir o alerta e trocar o CPF.

Para cadastrar mais tipos de ocorrência, entre como administrador e use **Tipos de ocorrência**.

---

## O que está integrado

- **Página inicial em Vue:**
  - mapa, filtros e registro de ocorrência com GPS;
  - **Minha área**, com notificações, ocorrências acompanhadas e alertas por região;
  - quadro da ocorrência selecionada, para acompanhar e, se for administrador, mudar o status.
- **API Flask:** ocorrências, tipos, estatísticas, acompanhamento, notificações, status e alertas por região.
- **Status:** segue o fluxo `Aberta → Em análise → Em andamento → Resolvida`, e a ocorrência pode ser `Cancelada` antes do fim. Só o administrador muda o status, e quem acompanha a ocorrência é notificado.
- **Administração:** login local, cadastro e gerenciamento de tipos de ocorrência.
- **Relatórios:** filtros por período, tipo, status e local; indicadores; exportação em CSV e PDF.
- **MySQL:** esquema, views, trigger e dados de demonstração.
- **Arquivos do mapa:** o Vue 3.5.13 e o Leaflet 1.9.4 ficam no próprio repositório. Não é preciso Node.js nem CDN.

## Rotas principais

| Rota | Uso |
| --- | --- |
| `/` | Página inicial, mapa e Minha área |
| `/api/occurrences` | Consultar ou registrar ocorrências |
| `/api/occurrence-types` | Consultar os tipos disponíveis |
| `/api/notificacoes` | Listar as notificações do usuário¹ |
| `/api/notificacoes/nao-lidas/total` | Total de notificações não lidas¹ |
| `PATCH /api/notificacoes/<id>/lida` e `/api/notificacoes/lidas` | Marcar uma ou todas como lidas¹ |
| `POST`, `DELETE` e `GET /api/ocorrencias/<id>/acompanhamento` | Acompanhar, deixar de acompanhar ou consultar¹ |
| `/api/acompanhamentos` | Ocorrências acompanhadas pelo usuário¹ |
| `GET /api/ocorrencias/<id>/status` | Status atual e próximos status permitidos |
| `PATCH /api/ocorrencias/<id>/status` | Mudar o status (requer login de administrador) |
| `POST`, `GET /api/alertas-regiao` e `DELETE /api/alertas-regiao/<id>` | Criar, listar ou excluir alertas por região¹ |
| `/admin/tipos` | Gerenciar tipos de ocorrência (requer login) |
| `/relatorios/` | Indicadores e filtros (requer login) |
| `/relatorios/exportar.csv` e `/relatorios/exportar.pdf` | Exportar o relatório filtrado |
| `/api/statistics/summary`, `/types`, `/regions` e `/timeline?period=mes` | Estatísticas |
| `/api/statistics/users`, `/searches`, `/api/reports/csv` e `/api/reports/pdf` | Estatísticas e exportações administrativas (requer login) |
| `/healthz` | Verificar a aplicação e a conexão com o MySQL |

¹ Identifica o usuário pelo cabeçalho `X-Usuario-CPF`. A página envia esse cabeçalho com o CPF digitado em Minha área.

---

## Testes

Com o ambiente virtual ativado e o `.env` criado:

```powershell
cd sistemaOcorrencias
python -m pytest -q -o "python_files=teste_*.py test_*.py"
```

- **Quais testes rodam:** esse comando roda os testes do grupo (`teste_*.py`) e os da parte de acompanhamento (`acompanhamento/testes/test_*.py`).
- **Onde os testes de acompanhamento rodam:** eles criam e usam um banco separado, o `sistemaocorrencias_teste`, e nunca gravam no `sistemaOcorrencias`. Para isso, o usuário do `.env` precisa ter permissão de criar bancos; o `root` tem.
- **`skipped` no resultado:** quase sempre indica que os testes não conseguiram conectar ao MySQL. Confira o `DB_PASSWORD` no `.env`.
- **No GitHub Actions:** a cada push e PR, os testes `teste_*.py` rodam com um MySQL limpo, em Python 3.12. Um segundo job sobe o sistema pelo Docker e confere se o mapa recebeu as 6 ocorrências e os 3 tipos do seed.

---

## Problemas comuns

| Sintoma | Causa provável e solução |
| --- | --- |
| `ModuleNotFoundError` (por exemplo, `reportlab`) | O ambiente virtual não está ativado, ou o passo 3 não foi feito |
| Erro de conexão com o MySQL, ou "Sistema conectado" não aparece | Confira o `DB_PASSWORD` no `.env` e se o serviço do MySQL está rodando |
| `Table 'sistemaOcorrencias.Notificação' doesn't exist`, ou colunas faltando | O banco foi criado com um script antigo. Refaça o passo 5 |
| Ao registrar: erro de chave estrangeira em `Usuario_CPF` | O CPF digitado não está cadastrado. Use `529.982.247-25` ou `111.444.777-35` |
| "Não foi possível carregar os tipos" e o formulário fica sem tipos | Algum tipo está sem descrição ou sem local, e a lista de tipos não aceita isso. Ao cadastrar tipos, preencha sempre a descrição. Para corrigir o banco, preencha a descrição desse tipo ou recrie o banco |
| Minha área ou os quadros novos não aparecem | O navegador está usando o JavaScript antigo. Recarregue com **Ctrl+F5** |
| "Não foi possível obter a localização" | Permita a localização para `127.0.0.1` nas configurações do navegador |
