# Sistema de Registro e Acompanhamento de Ocorrências

Aplicação Flask e MySQL para registrar ocorrências, consultar dados do mapa e disponibilizar recursos administrativos e relatórios.

## Executar localmente

1. Instale Python 3.9 ou superior e MySQL.
2. Na pasta do projeto, crie e ative um ambiente virtual:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Instale as dependências e configure o arquivo local:

   ```sh
   pip install -r requirements.txt
   cp .env.example .env
   ```

4. Configure as variáveis `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD` no `.env`. Prepare o banco com `sistemaOcorrencias/BancoDados/scriptSistema.sql`.

5. Gere um hash para a senha local do painel administrativo:

   ```sh
   python -c 'from getpass import getpass; from dotenv import set_key; from werkzeug.security import generate_password_hash; set_key(".env", "ALERTADF_ADMIN_PASSWORD_HASH", generate_password_hash(getpass("Senha administrativa: "), method="pbkdf2:sha256"))'
   ```

6. Inicie o servidor, a partir da pasta `sistemaOcorrencias`:

   ```sh
   python app.py
   ```

O servidor fica disponível em `http://127.0.0.1:8001`. O script SQL deve ser aplicado manualmente; a aplicação não altera o esquema automaticamente. Use `scriptTesteSistema.sql` somente em um banco descartável, pois ele recria dados de teste.

## Recursos

- `GET /api/occurrences` — lista ocorrências para o mapa, com filtros opcionais.
- `POST /api/occurrences` — registra uma ocorrência com coordenadas GPS.
- `GET /api/statistics` — consulta o resumo administrativo existente no banco.
- `/login` — acesso local ao painel administrativo.
- `/admin/tipos` — cadastro, edição e exclusão de tipos de ocorrência.
- `/relatorios` — filtros, indicadores, agrupamentos e exportação CSV.
- `GET /api/statistics/overview` — resumo em JSON para o painel.
- `GET /api/reports/occurrences` — ocorrências filtradas em JSON, sem identificadores de usuários.

O acesso administrativo por hash é provisório e ainda precisa ser alinhado à autenticação final do grupo. Consulte [README_ADMIN.md](README_ADMIN.md) para os detalhes do módulo de relatórios.

## Testes

Instale as dependências de desenvolvimento com `pip install -r requirements-dev.txt`. A partir da pasta `sistemaOcorrencias`, execute:

```sh
pytest -q teste_api_relatorios.py teste_persistencia.py
```

Os testes de integração que usam MySQL devem rodar apenas em um banco descartável.
