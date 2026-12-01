"""Conferência (somente leitura) do esquema do banco de teste montado a partir do
``scriptSistema.sql``: colunas, índices e chaves exigidos pela parte 3.

Estes testes não criam nem alteram tabelas: só consultam o ``INFORMATION_SCHEMA``.
Os nomes são comparados sem diferenciar maiúsculas (``lower_case_table_names=1``
no Windows).
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

import pytest

from .. import _dependencias
from .conftest import NOME_BANCO_TESTE


PREFIXO_FALHA = "O scriptSistema.sql não está atualizado (faltam as alterações da parte 3)"


def _falhar(detalhe: str) -> None:
    """Falha o teste com uma mensagem clara, sem stack trace."""
    pytest.fail(f"{PREFIXO_FALHA}: {detalhe}.", pytrace=False)


def _consultar(sql: str, parametros: tuple) -> list:
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchall()


def exigir_coluna_que_aceita_null(tabela: str, coluna: str) -> None:
    """Falha se a coluna não existir no banco de teste ou não aceitar NULL."""
    linhas = _consultar(
        "SELECT IS_NULLABLE AS nula FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s) AND LOWER(TABLE_NAME) = LOWER(%s) "
        "AND LOWER(COLUMN_NAME) = LOWER(%s)",
        (NOME_BANCO_TESTE, tabela, coluna),
    )
    if not linhas:
        _falhar(f"falta a coluna {tabela}.{coluna}")
    if linhas[0]["nula"] != "YES":
        _falhar(f"a coluna {tabela}.{coluna} deveria aceitar NULL")


def exigir_coluna_que_cabe_cpf_com_pontuacao(tabela: str, coluna: str) -> None:
    """Falha se a coluna não comportar o CPF no formato ``000.000.000-00`` (14 caracteres)."""
    linhas = _consultar(
        "SELECT CHARACTER_MAXIMUM_LENGTH AS tamanho FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s) AND LOWER(TABLE_NAME) = LOWER(%s) "
        "AND LOWER(COLUMN_NAME) = LOWER(%s)",
        (NOME_BANCO_TESTE, tabela, coluna),
    )
    if not linhas:
        _falhar(f"falta a coluna {tabela}.{coluna}")
    if (linhas[0]["tamanho"] or 0) < 14:
        _falhar(f"a coluna {tabela}.{coluna} deveria ser VARCHAR(14), para o CPF com pontuação")


def exigir_constraint(
    tabela: str,
    nome: str,
    tipo: str,
    colunas: Sequence[str],
    referencia: Optional[Tuple[str, str]] = None,
) -> None:
    """Falha se a constraint não existir com esse nome, tipo, colunas e referência."""
    linhas = _consultar(
        "SELECT CONSTRAINT_TYPE AS tipo FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS "
        "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s) AND LOWER(TABLE_NAME) = LOWER(%s) "
        "AND LOWER(CONSTRAINT_NAME) = LOWER(%s)",
        (NOME_BANCO_TESTE, tabela, nome),
    )
    if not linhas:
        _falhar(f"falta a constraint {nome} ({tipo}) em {tabela}")
    if linhas[0]["tipo"] != tipo:
        _falhar(f"a constraint {nome} deveria ser {tipo}, mas é {linhas[0]['tipo']}")
    usos = _consultar(
        "SELECT COLUMN_NAME AS coluna, REFERENCED_TABLE_NAME AS tabela_ref, "
        "REFERENCED_COLUMN_NAME AS coluna_ref FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE "
        "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s) AND LOWER(TABLE_NAME) = LOWER(%s) "
        "AND LOWER(CONSTRAINT_NAME) = LOWER(%s) ORDER BY ORDINAL_POSITION",
        (NOME_BANCO_TESTE, tabela, nome),
    )
    if [u["coluna"].lower() for u in usos] != [c.lower() for c in colunas]:
        _falhar(f"a constraint {nome} deveria usar as colunas ({', '.join(colunas)})")
    if referencia is not None:
        referenciadas = [
            ((u["tabela_ref"] or "").lower(), (u["coluna_ref"] or "").lower()) for u in usos
        ]
        if referenciadas != [(referencia[0].lower(), referencia[1].lower())]:
            _falhar(f"a constraint {nome} deveria referenciar {referencia[0]}({referencia[1]})")


ATUALIZE = r"O scriptSistema\.sql não está atualizado"


@pytest.mark.integracao
@pytest.mark.parametrize(
    "tabela, coluna, detalhe",
    [
        ("Acompanhamento", "colunaQueNaoExiste", r"falta a coluna Acompanhamento\.colunaQueNaoExiste"),
        ("Acompanhamento", "Usuario_CPF", r"Acompanhamento\.Usuario_CPF deveria aceitar NULL"),
    ],
    ids=["coluna_ausente", "coluna_not_null"],
)
def test_conferencia_de_coluna_falha_com_mensagem_clara(tabela, coluna, detalhe):
    with pytest.raises(pytest.fail.Exception, match=f"{ATUALIZE}.*{detalhe}"):
        exigir_coluna_que_aceita_null(tabela, coluna)


@pytest.mark.integracao
@pytest.mark.parametrize(
    "argumentos, detalhe",
    [
        (("Acompanhamento", "fk_que_nao_existe", "FOREIGN KEY", ["Ocorrencia_idOcorrencia"]),
         r"falta a constraint fk_que_nao_existe \(FOREIGN KEY\) em Acompanhamento"),
        (("Acompanhamento", "uq_Acompanhamento_usuario_ocorrencia", "FOREIGN KEY", ["Usuario_CPF"]),
         r"uq_Acompanhamento_usuario_ocorrencia deveria ser FOREIGN KEY"),
        (("Acompanhamento", "uq_Acompanhamento_usuario_ocorrencia", "UNIQUE", ["Usuario_CPF"]),
         r"uq_Acompanhamento_usuario_ocorrencia deveria usar as colunas \(Usuario_CPF\)"),
        (("Acompanhamento", "fk_Acompanhamento_Ocorrencia1", "FOREIGN KEY",
          ["Ocorrencia_idOcorrencia"], ("Usuario", "CPF")),
         r"fk_Acompanhamento_Ocorrencia1 deveria referenciar Usuario\(CPF\)"),
    ],
    ids=["constraint_ausente", "tipo_errado", "colunas_erradas", "referencia_errada"],
)
def test_conferencia_de_constraint_falha_com_mensagem_clara(argumentos, detalhe):
    with pytest.raises(pytest.fail.Exception, match=f"{ATUALIZE}.*{detalhe}"):
        exigir_constraint(*argumentos)


# --- itens exigidos pela parte 3 ----------------------------------------------

@pytest.mark.integracao
@pytest.mark.parametrize(
    "tabela, coluna",
    [
        ("Acompanhamento", "Ocorrencia_idOcorrencia"),
        ("AlertaRegiao", "tipoOcorrencia_idtipoOcorrencia"),
        ("Notificação", "Ocorrencia_idOcorrencia"),
    ],
    ids=["Acompanhamento", "AlertaRegiao", "Notificacao"],
)
def test_coluna_nova_existe_e_aceita_null(tabela, coluna):
    exigir_coluna_que_aceita_null(tabela, coluna)


@pytest.mark.integracao
@pytest.mark.parametrize(
    "tabela, nome, tipo, colunas, referencia",
    [
        ("Ocorrencia", "idOcorrencia_UNIQUE", "UNIQUE", ["idOcorrencia"], None),
        ("Acompanhamento", "fk_Acompanhamento_Ocorrencia1", "FOREIGN KEY",
         ["Ocorrencia_idOcorrencia"], ("Ocorrencia", "idOcorrencia")),
        ("Acompanhamento", "uq_Acompanhamento_usuario_ocorrencia", "UNIQUE",
         ["Usuario_CPF", "Ocorrencia_idOcorrencia"], None),
        ("AlertaRegiao", "fk_AlertaRegiao_tipoOcorrencia1", "FOREIGN KEY",
         ["tipoOcorrencia_idtipoOcorrencia"], ("tipoOcorrencia", "idtipoOcorrencia")),
        ("Notificação", "fk_Notificacao_Ocorrencia1", "FOREIGN KEY",
         ["Ocorrencia_idOcorrencia"], ("Ocorrencia", "idOcorrencia")),
    ],
    ids=[
        "idOcorrencia_UNIQUE",
        "fk_Acompanhamento_Ocorrencia1",
        "uq_Acompanhamento_usuario_ocorrencia",
        "fk_AlertaRegiao_tipoOcorrencia1",
        "fk_Notificacao_Ocorrencia1",
    ],
)
def test_constraint_nova_existe_com_o_nome_definido(tabela, nome, tipo, colunas, referencia):
    exigir_constraint(tabela, nome, tipo, colunas, referencia)


@pytest.mark.integracao
@pytest.mark.parametrize(
    "tabela, coluna",
    [
        ("Usuario", "CPF"),
        ("Ocorrencia", "Usuario_CPF"),
        ("Notificação", "Usuario_CPF"),
        ("Acompanhamento", "Usuario_CPF"),
        ("AlertaRegiao", "Usuario_CPF"),
    ],
    ids=["Usuario", "Ocorrencia", "Notificacao", "Acompanhamento", "AlertaRegiao"],
)
def test_colunas_de_cpf_comportam_o_formato_com_pontuacao(tabela, coluna):
    exigir_coluna_que_cabe_cpf_com_pontuacao(tabela, coluna)


@pytest.mark.integracao
def test_ocorrencia_nao_tem_trigger_de_update_que_duplique_as_notificacoes_de_status():
    """As notificações de mudança de status são criadas pela parte 3
    (``PATCH /api/ocorrencias/<id>/status``), na mesma transação do status.
    Um trigger ``AFTER UPDATE`` em ``Ocorrencia`` criaria uma segunda notificação
    para o autor e para quem não acompanha a ocorrência."""
    linhas = _consultar(
        "SELECT TRIGGER_NAME AS nome FROM INFORMATION_SCHEMA.TRIGGERS "
        "WHERE LOWER(TRIGGER_SCHEMA) = LOWER(%s) AND LOWER(EVENT_OBJECT_TABLE) = 'ocorrencia' "
        "AND EVENT_MANIPULATION = 'UPDATE'",
        (NOME_BANCO_TESTE,),
    )
    if linhas:
        nomes = ", ".join(linha["nome"] for linha in linhas)
        _falhar(f"remova o trigger de UPDATE em Ocorrencia ({nomes})")
