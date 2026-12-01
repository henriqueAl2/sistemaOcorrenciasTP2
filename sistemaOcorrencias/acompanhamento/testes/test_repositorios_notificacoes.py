"""Testes de integração do SQL de notificações (tabela `Notificação`)."""

from __future__ import annotations

from datetime import datetime

import mysql.connector
import pytest

from .. import _dependencias, notificacoes, repositorios
from ..erros import Conflito, NaoEncontrado
from .conftest import CPF_INEXISTENTE, CPF_OUTRO_USUARIO, CPF_USUARIO

pytestmark = pytest.mark.integracao

AGORA = datetime(2026, 11, 27, 15, 30, 0)

SELECT_NOTIFICACOES = (
    "SELECT `idNotificação` AS id, mensagem, dataHora, lida, Usuario_CPF, "
    "Ocorrencia_idOcorrencia FROM `Notificação` ORDER BY `idNotificação`"
)


def _linhas_no_banco():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(SELECT_NOTIFICACOES)
        return cursor.fetchall()


@pytest.mark.parametrize("id_ocorrencia", [1, None], ids=["com_ocorrencia", "sem_ocorrencia"])
def test_inserir_notificacao_grava_na_tabela_com_acento(id_ocorrencia):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        primeiro = repositorios.inserir_notificacao(
            cursor, CPF_USUARIO, "Ocorrência 1 mudou para Em análise", AGORA, "nao", id_ocorrencia
        )
        segundo = repositorios.inserir_notificacao(
            cursor, CPF_OUTRO_USUARIO, "Nova ocorrência 1 na sua região", AGORA, "nao", None
        )
    assert (primeiro, segundo) == (1, 2)
    assert _linhas_no_banco() == [
        {"id": 1, "mensagem": "Ocorrência 1 mudou para Em análise", "dataHora": AGORA,
         "lida": "nao", "Usuario_CPF": CPF_USUARIO, "Ocorrencia_idOcorrencia": id_ocorrencia},
        {"id": 2, "mensagem": "Nova ocorrência 1 na sua região", "dataHora": AGORA,
         "lida": "nao", "Usuario_CPF": CPF_OUTRO_USUARIO, "Ocorrencia_idOcorrencia": None},
    ]


@pytest.mark.parametrize(
    "cpf, id_ocorrencia, mensagem_erro",
    [(CPF_INEXISTENTE, None, "Usuário não encontrado"), (CPF_USUARIO, 99, "Ocorrência não encontrada")],
    ids=["usuario_inexistente", "ocorrencia_inexistente"],
)
def test_inserir_notificacao_com_fk_inexistente_gera_nao_encontrado(cpf, id_ocorrencia, mensagem_erro):
    with pytest.raises(NaoEncontrado, match=mensagem_erro):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_notificacao(cursor, cpf, "Teste", AGORA, "nao", id_ocorrencia)
    assert _linhas_no_banco() == []


def test_inserir_notificacao_com_id_duplicado_gera_conflito(monkeypatch):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repositorios.inserir_notificacao(cursor, CPF_USUARIO, "Primeira", AGORA, "nao", None)
    monkeypatch.setattr(repositorios, "proximo_id", lambda cursor, tabela: 1)
    with pytest.raises(Conflito):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_notificacao(cursor, CPF_USUARIO, "Segunda", AGORA, "nao", None)
    assert [linha["mensagem"] for linha in _linhas_no_banco()] == ["Primeira"]


def test_inserir_notificacao_outro_erro_de_integridade_nao_e_convertido():
    """Ex.: CPF NULL (erro 1048) continua ``IntegrityError`` e vira 503 na API."""
    with pytest.raises(mysql.connector.IntegrityError) as erro:
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_notificacao(cursor, None, "Teste", AGORA, "nao", None)
    assert erro.value.errno == 1048
    assert erro.value.__cause__ is not erro.value


INSERIR_BRUTO = (
    "INSERT INTO `Notificação` (`idNotificação`, mensagem, dataHora, lida, Usuario_CPF, "
    "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)"
)


def _inserir_bruto(*linhas):
    """Insere linhas direto no banco, inclusive antigas e fora do domínio."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR_BRUTO, linhas)


def _linha(id_, mensagem, data_hora, lida, cpf, id_ocorrencia):
    """Linha no formato devolvido pelo repositório."""
    return {"id": id_, "mensagem": mensagem, "data_hora": data_hora, "lida": lida,
            "cpf": cpf, "id_ocorrencia": id_ocorrencia}


def test_buscar_notificacao_so_encontra_a_do_dono():
    _inserir_bruto(
        (1, "Ocorrência 1 mudou para Resolvida", AGORA, "sim", CPF_USUARIO, 1),
        (2, "Ocorrência #2 antiga: fora do domínio", None, None, CPF_USUARIO, None),
        (3, "De outro usuário", AGORA, "nao", CPF_OUTRO_USUARIO, None),
    )
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_notificacao(cursor, 1, CPF_USUARIO) == _linha(
            1, "Ocorrência 1 mudou para Resolvida", AGORA, "sim", CPF_USUARIO, 1)
        assert repositorios.buscar_notificacao(cursor, 2, CPF_USUARIO) == _linha(
            2, "Ocorrência #2 antiga: fora do domínio", None, None, CPF_USUARIO, None)
        assert repositorios.buscar_notificacao(cursor, 3, CPF_USUARIO) is None
        assert repositorios.buscar_notificacao(cursor, 99, CPF_USUARIO) is None


def test_listar_notificacoes_devolve_so_as_do_usuario_inclusive_antigas():
    _inserir_bruto(
        (1, "Ocorrência 1 mudou para Resolvida", AGORA, "sim", CPF_USUARIO, 1),
        (2, "De outro usuário", AGORA, "nao", CPF_OUTRO_USUARIO, None),
        (3, "Ocorrência #2 antiga: fora do domínio", None, None, CPF_USUARIO, None),
        (4, None, AGORA, "nao", CPF_USUARIO, 2),
    )
    with _dependencias.get_db_cursor() as cursor:
        linhas = repositorios.listar_notificacoes(cursor, CPF_USUARIO)
    assert sorted(linhas, key=lambda linha: linha["id"]) == [
        _linha(1, "Ocorrência 1 mudou para Resolvida", AGORA, "sim", CPF_USUARIO, 1),
        _linha(3, "Ocorrência #2 antiga: fora do domínio", None, None, CPF_USUARIO, None),
        _linha(4, None, AGORA, "nao", CPF_USUARIO, 2),
    ]


def test_contar_nao_lidas_conta_nao_e_null_so_do_usuario():
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.contar_nao_lidas(cursor, CPF_USUARIO) == 0
    _inserir_bruto(
        (1, "Lida", AGORA, "sim", CPF_USUARIO, None),
        (2, "Não lida", AGORA, "nao", CPF_USUARIO, 1),
        (3, "Antiga", None, None, CPF_USUARIO, None),
        (4, "De outro usuário", AGORA, "nao", CPF_OUTRO_USUARIO, None),
    )
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.contar_nao_lidas(cursor, CPF_USUARIO) == 2
        assert repositorios.contar_nao_lidas(cursor, CPF_OUTRO_USUARIO) == 1


def test_marcar_notificacao_lida_so_altera_a_do_dono():
    _inserir_bruto(
        (1, "Minha", AGORA, "nao", CPF_USUARIO, 1),
        (2, "Minha antiga", None, None, CPF_USUARIO, None),
        (3, "De outro usuário", AGORA, "nao", CPF_OUTRO_USUARIO, None),
    )
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.marcar_notificacao_lida(cursor, 1, CPF_USUARIO) == 1
        assert repositorios.marcar_notificacao_lida(cursor, 2, CPF_USUARIO) == 1
        assert repositorios.marcar_notificacao_lida(cursor, 3, CPF_USUARIO) == 0
        assert repositorios.marcar_notificacao_lida(cursor, 99, CPF_USUARIO) == 0
    assert [(linha["id"], linha["lida"]) for linha in _linhas_no_banco()] == [
        (1, "sim"), (2, "sim"), (3, "nao"),
    ]


def test_marcar_todas_lidas_devolve_as_atualizadas_e_so_afeta_o_usuario():
    _inserir_bruto(
        (1, "Lida", AGORA, "sim", CPF_USUARIO, None),
        (2, "Não lida", AGORA, "nao", CPF_USUARIO, 1),
        (3, "Antiga", None, None, CPF_USUARIO, None),
        (4, "De outro usuário", AGORA, "nao", CPF_OUTRO_USUARIO, None),
    )
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.marcar_todas_lidas(cursor, CPF_USUARIO) == 2
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.marcar_todas_lidas(cursor, CPF_USUARIO) == 0
    assert [(linha["id"], linha["lida"]) for linha in _linhas_no_banco()] == [
        (1, "sim"), (2, "sim"), (3, "sim"), (4, "nao"),
    ]


def test_repositorio_de_notificacoes_liga_o_servico_ao_banco():
    """O adaptador com cursor cumpre a mesma interface do fake (testes/fakes.py)."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repo = repositorios.RepositorioNotificacoes(cursor)
        assert repo.usuario_existe(CPF_USUARIO) is True
        assert repo.usuario_existe(CPF_INEXISTENTE) is False
        assert repo.ocorrencia_existe(1) is True
        assert repo.ocorrencia_existe(99) is False
        novo = notificacoes.registrar_notificacao(
            repo, CPF_USUARIO, "Ocorrência 1 mudou para Em análise", 1, agora=AGORA
        )
        notificacoes.registrar_notificacao(repo, CPF_USUARIO, "Aviso geral", agora=AGORA)
        assert notificacoes.contar_nao_lidas(repo, CPF_USUARIO) == 2
        assert notificacoes.marcar_como_lida(repo, CPF_USUARIO, novo["id"])["lida"] is True
        assert [n["id"] for n in notificacoes.listar_notificacoes(repo, CPF_USUARIO, lida=False)] == [2]
        assert notificacoes.marcar_todas_como_lidas(repo, CPF_USUARIO) == 1
    assert [linha["lida"] for linha in _linhas_no_banco()] == ["sim", "sim"]
