# Integração rápida — Estatísticas + Relatórios

**Este ZIP contém somente arquivos novos.** Não substitua os arquivos `calculos.py`, `adaptadores.py`, `app.py`, `database.py`, `persistencia.py`, `entidades.py` do grupo.

## Instalação na branch `feature/estatisticas-relatorios`

1. Copie os arquivos nas pastas correspondentes em `estatisticas_relatorios/`.
2. Ative `.venv`: `source estatisticas_relatorios/.venv/bin/activate` (se estiver na raiz).
3. Instale `pip install flask mysql-connector-python reportlab pytest pytest-cov`.
4. Execute testes a partir da pasta `estatisticas_relatorios`: `python -m pytest tests/ -v`.
5. **Adicione ao `app.py` do grupo somente após revisar a autenticação:**

```python
from database import get_db_cursor
from estatisticas.rotas import criar_blueprint

# Implemente a função baseada na autenticação REAL do grupo.
# Exemplo de assinatura: def usuario_e_admin(): return ...
app.register_blueprint(criar_blueprint(get_db_cursor, autorizar_admin=usuario_e_admin))
```

**Não invente uma verificação de admin.** Enquanto não tiver `usuario_e_admin` segura, registre com:

```python
app.register_blueprint(criar_blueprint(get_db_cursor))
```

Nesse caso, `/api/statistics/users`, `/api/statistics/searches`, `/api/reports/csv`, `/api/reports/pdf` respondem **403**, por segurança. As quatro rotas de estatísticas de ocorrências podem ser consultadas conforme requisitos públicos do projeto.

A importação `from estatisticas.rotas ...` pressupõe executar `app.py` com `estatisticas_relatorios` no PYTHONPATH ou rodar a partir da pasta adequada. Uma opção na raiz do projeto é executar:

```bash
PYTHONPATH=estatisticas_relatorios python app.py
```

O ideal final é o grupo definir a estrutura de pacotes e importações.

## Endpoints

- `/api/statistics/summary`
- `/api/statistics/types`
- `/api/statistics/regions` (agrupa por **endereço + coordenadas**, não por bairros)
- `/api/statistics/timeline?period=dia` ou `period=mes`
- `/api/statistics/users` (admin)
- `/api/statistics/searches` (admin)
- `/api/reports/csv` (admin)
- `/api/reports/pdf` (admin)

## Pontos a alinhar

- Há **duas infraestruturas**: `database.py` fornece `get_db_cursor`; `persistencia.py` define `ConexaoMySQL` e repositórios. Esta entrega usa `get_db_cursor` para obter registros completos com status, autor, endereço e coordenadas, pois os métodos atuais `OcorrenciaRepositorio.listar_todas()` não incluem status nem CPF do autor. **Não duplica credenciais.**
- `LocalRepositorio.criar/atualizar()` atualmente atribuem `str(local.coordenadas)` tanto a latitude como a longitude: revisar com responsável pelo banco antes de produzir mapas ou estatísticas geográficas reais.
- `PesquisaRepositorio` registra pesquisas; **não há prova de que toda busca HTTP do usuário chame `PesquisaRepositorio.criar`**. Até isso existir, métricas de pesquisas refletem apenas registros efetivamente gravados.
- Não há registro de sessão/acesso suficiente para medir usuários ativos ou total de acessos. O módulo contabiliza cadastrados e autores distintos, **não** "usuários ativos".
- A taxa de resolução usa os status `Resolvida`/`resolvida` (e equivalentes) normalizados. Alinhar com equipe o conjunto de status definitivo.
- `Usuario.para_dicionario()` inclui `senha`: não exponha diretamente em rotas administrativas. Nossa API retorna **apenas agregados**.
- A SQL existente permite datas e campos opcionais nulos. Nas ocorrências, valores fundamentais inválidos geram erro; devem ser saneados na origem ou receber regra de negócio acordada.
- Testes fornecidos são isolados: precisam ser executados no repositório real para validar também os testes anteriores. Ainda faltam testes de integração contra um MySQL de testes e testes de rotas Flask autenticadas.

## Commits orientados a teste

Se ainda não escreveu os novos arquivos na branch, copie inicialmente **somente** `tests/test_integracao_nova.py`, execute o teste (RED) e faça `git add ... && git commit -m 'test: cobre integracao e exportacao de relatorios'`. Em seguida copie os novos módulos, rode a suíte completa (GREEN), faça commit `feat: integra estatisticas e exporta CSV e PDF` e publique `git push`. Não reescreva seu histórico de commits.
