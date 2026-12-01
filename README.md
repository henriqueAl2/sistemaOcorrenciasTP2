# AlertaDF — Sistema de Registro e Acompanhamento de Ocorrências

AlertaDF reúne o mapa de ocorrências, registro com GPS, administração de tipos e relatórios em uma aplicação Flask, Vue e MySQL.

## Iniciar após clonar

1. Instale Docker Desktop (ou Docker Engine com Docker Compose v2).
2. Na pasta do projeto, execute:

   ```sh
   docker compose up --build -d
   ```

3. Abra <http://localhost:8001>.

O primeiro início cria o banco MySQL, aplica o esquema e adiciona uma ocorrência de demonstração para o mapa. Não é necessário criar `.env`, instalar Node.js ou instalar o MySQL no computador.

### Acesso de demonstração

- Painel administrativo: abra **Relatórios** ou **Administração** e entre com `admin12345`.
- Usuário de demonstração para registrar: CPF `529.982.247-25` (a página formata o CPF enquanto você digita).
- O mapa inicial já mostra uma ocorrência de exemplo em Brasília.

Essas credenciais existem somente para a demonstração local. Não publique esta configuração em um servidor público.

### Parar ou reiniciar

```sh
docker compose down
```

Para apagar o banco local de demonstração e recriá-lo do zero:

```sh
docker compose down -v
docker compose up --build -d
```

A remoção do volume apaga os dados salvos localmente.

## O que está integrado

- **Página inicial em Vue:** mapa, filtros, consulta de tipos, localização GPS e registro de ocorrência.
- **API Flask:** ocorrências, tipos, estatísticas, acompanhamento e notificações.
- **Administração:** login local, cadastro e gerenciamento de tipos de ocorrência.
- **Relatórios:** filtros por período, tipo, status e local; indicadores e exportação em CSV e PDF.
- **MySQL:** esquema, views, triggers e dados de demonstração inicializados automaticamente no primeiro início.
- **Arquivos do mapa:** Vue 3.5.13 e Leaflet 1.9.4 ficam no próprio repositório, evitando instalação de Node e dependência de CDN.

## Rotas principais

| Rota | Uso |
| --- | --- |
| `/` | Página inicial e mapa Vue |
| `/api/occurrences` | Consultar ou registrar ocorrências |
| `/api/occurrence-types` | Consultar tipos disponíveis |
| `/admin/tipos` | Gerenciar tipos de ocorrência (requer login) |
| `/relatorios/` | Indicadores e filtros (requer login) |
| `/relatorios/exportar.csv` | Exportar as ocorrências filtradas em CSV |
| `/relatorios/exportar.pdf` | Exportar os indicadores filtrados em PDF |
| `/api/statistics/summary` | Resumo estatístico |
| `/api/statistics/types` | Contagem por tipo |
| `/api/statistics/regions` | Contagem por local |
| `/api/statistics/timeline?period=mes` | Evolução por dia ou mês |
| `/api/statistics/users` | Indicadores de usuários (requer login) |
| `/api/statistics/searches` | Indicadores de pesquisas (requer login) |
| `/api/reports/csv` e `/api/reports/pdf` | Exportar o relatório analítico (requer login) |
| `/healthz` | Verificar a aplicação e a conexão com o MySQL |

## Testes

Com Python 3.9 ou superior:

```sh
python -m pip install -r requirements-dev.txt
cd sistemaOcorrencias
python -m pytest -q teste_*.py
```

Os mesmos testes são executados no GitHub Actions com MySQL limpo e Python 3.9 e 3.12.

## Execução sem Docker

Também é possível executar Flask e MySQL instalados localmente. Crie um ambiente virtual, instale `requirements.txt`, copie `.env.example` para `.env`, configure a conexão MySQL, aplique `sistemaOcorrencias/BancoDados/scriptSistema.sql` e `demo-seed.sql`, e então execute `python app.py` dentro de `sistemaOcorrencias`.
