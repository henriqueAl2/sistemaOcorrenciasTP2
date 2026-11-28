"""Testes da função pública ``criar_notificacao`` e da versão com cursor."""

from __future__ import annotations

from datetime import datetime

import pytest

from .. import _dependencias, notificacoes
from ..erros import NaoEncontrado
from .conftest import CPF_INEXISTENTE, CPF_USUARIO

AGORA = datetime(2026, 11, 27, 15, 30, 0)


def _notificacoes_no_banco():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT `idNotificação` AS id, mensagem, dataHora, lida, Usuario_CPF, "
            "Ocorrencia_idOcorrencia FROM `Notificação` ORDER BY `idNotificação`"
        )
        return cursor.fetchall()


@pytest.mark.integracao
def test_criar_notificacao_publica_abre_e_confirma_a_propria_transacao():
    antes = datetime.now().replace(microsecond=0)
    notificacao = notificacoes.criar_notificacao("111.222.333-44", "Ocorrência 1 mudou para Resolvida", 1)
    depois = datetime.now()
    linhas = _notificacoes_no_banco()  # outra conexão: só vê o que foi confirmado
    assert len(linhas) == 1
    linha = linhas[0]
    assert (linha["id"], linha["mensagem"], linha["lida"], linha["Usuario_CPF"],
            linha["Ocorrencia_idOcorrencia"]) == (1, "Ocorrência 1 mudou para Resolvida", "nao",
                                                  CPF_USUARIO, 1)
    assert antes <= linha["dataHora"] <= depois
    assert notificacao == {
        "id": 1, "mensagem": "Ocorrência 1 mudou para Resolvida",
        "data_hora": linha["dataHora"], "lida": False, "id_ocorrencia": 1,
    }


class FalhaDepois(Exception):
    """Falha simulada da operação externa, depois de gravar a notificação."""


@pytest.mark.integracao
def test_criar_notificacao_com_cursor_e_desfeita_se_a_transacao_externa_falhar():
    with pytest.raises(FalhaDepois):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            notificacoes.criar_notificacao_com_cursor(cursor, CPF_USUARIO, "Teste", 1, agora=AGORA)
            notificacoes.criar_notificacao_com_cursor(cursor, CPF_USUARIO, "Teste 2", agora=AGORA)
            raise FalhaDepois()
    assert _notificacoes_no_banco() == []


@pytest.mark.integracao
def test_criar_notificacao_com_cursor_confirma_junto_com_a_transacao_externa():
    with _dependencias.get_db_cursor(commit=True) as cursor:
        primeira = notificacoes.criar_notificacao_com_cursor(cursor, CPF_USUARIO, "Teste", 1, agora=AGORA)
        segunda = notificacoes.criar_notificacao_com_cursor(cursor, CPF_USUARIO, "Teste 2", agora=AGORA)
    assert (primeira["id"], segunda["id"]) == (1, 2)
    assert [(l["id"], l["dataHora"]) for l in _notificacoes_no_banco()] == [(1, AGORA), (2, AGORA)]


@pytest.mark.integracao
@pytest.mark.parametrize(
    "cpf, id_ocorrencia, mensagem_erro",
    [(CPF_INEXISTENTE, None, "Usuário não encontrado"), (CPF_USUARIO, 99, "Ocorrência não encontrada")],
    ids=["usuario_inexistente", "ocorrencia_inexistente"],
)
def test_criar_notificacao_publica_com_usuario_ou_ocorrencia_inexistente_gera_nao_encontrado(
    cpf, id_ocorrencia, mensagem_erro
):
    with pytest.raises(NaoEncontrado, match=mensagem_erro):
        notificacoes.criar_notificacao(cpf, "Teste", id_ocorrencia)
    assert _notificacoes_no_banco() == []


def test_criar_notificacao_e_exportada_pelo_pacote_da_parte3():
    from .. import __all__ as exportados
    from .. import criar_notificacao

    assert criar_notificacao is notificacoes.criar_notificacao
    assert "criar_notificacao" in exportados
