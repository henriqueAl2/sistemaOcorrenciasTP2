"""Testes de integração de ``notificar_nova_ocorrencia`` (versão pública e com cursor)."""

from __future__ import annotations

import sys
from datetime import datetime

import mysql.connector
import pytest

from .. import _dependencias, alertas_regiao, repositorios
from .conftest import CPF_OUTRO_USUARIO, CPF_USUARIO, CPF_USUARIO_TIPO_ADMIN

pytestmark = pytest.mark.integracao

AGORA = datetime(2026, 11, 27, 21, 30, 0)
MENSAGEM_1 = "Nova ocorrência 1 na sua região"


def _criar_alertas(*linhas):
    """``(id, CPF, raio, tipo)`` de cada alerta, todos centrados no Local 1."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(
            "INSERT INTO AlertaRegiao (idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, "
            "Usuario_CPF, tipoOcorrencia_idtipoOcorrencia) VALUES (%s, '-15.7801', '-47.9292', %s, %s, %s)",
            [(id_, raio, cpf, tipo) for id_, cpf, raio, tipo in linhas],
        )


def _cenario_com_dois_avisados():
    """Ocorrência 1 (tipo 1, autora CPF_USUARIO, Local 1): avisa os outros dois usuários."""
    _criar_alertas(
        (1, CPF_OUTRO_USUARIO, 5, None), (2, CPF_USUARIO_TIPO_ADMIN, 5, 1),
        (3, CPF_USUARIO, 5, None), (4, CPF_OUTRO_USUARIO, 50, 2), (5, CPF_OUTRO_USUARIO, 50, 1),
    )


def notificacoes_no_banco():
    """``(id, mensagem, dataHora, lida, CPF, ocorrência)`` de cada notificação confirmada."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT `idNotificação`, mensagem, dataHora, lida, Usuario_CPF, Ocorrencia_idOcorrencia "
            "FROM `Notificação` ORDER BY `idNotificação`"
        )
        return [tuple(linha.values()) for linha in cursor.fetchall()]


def test_versao_com_cursor_grava_as_notificacoes_na_transacao_aberta_sem_confirmar():
    _cenario_com_dois_avisados()
    with _dependencias.get_db_cursor(commit=True) as cursor:
        criadas = alertas_regiao.notificar_nova_ocorrencia_com_cursor(cursor, 1, agora=AGORA)
        assert notificacoes_no_banco() == []  # outra conexão: nada confirmado ainda
    assert criadas == 2
    assert notificacoes_no_banco() == [
        (1, MENSAGEM_1, AGORA, "nao", CPF_OUTRO_USUARIO, 1),
        (2, MENSAGEM_1, AGORA, "nao", CPF_USUARIO_TIPO_ADMIN, 1),
    ]


def test_funcao_publica_abre_e_confirma_a_propria_transacao_e_devolve_o_total():
    _cenario_com_dois_avisados()
    antes = datetime.now().replace(microsecond=0)
    assert alertas_regiao.notificar_nova_ocorrencia(1) == 2
    depois = datetime.now()
    linhas = notificacoes_no_banco()  # outra conexão: só vê o que foi confirmado
    assert [(l[1], l[3], l[4], l[5]) for l in linhas] == [
        (MENSAGEM_1, "nao", CPF_OUTRO_USUARIO, 1), (MENSAGEM_1, "nao", CPF_USUARIO_TIPO_ADMIN, 1),
    ]
    assert all(antes <= linha[2] <= depois for linha in linhas)


@pytest.mark.parametrize(
    "id_ocorrencia, criadas",
    [(2, 1), (3, 0)],
    ids=["tipo_2_autor_outro_usuario", "local_com_coordenadas_invalidas"],
)
def test_funcao_publica_aplica_tipo_autor_e_coordenadas_do_banco(id_ocorrencia, criadas):
    """Ocorrência 2 (tipo 2, autor CPF_OUTRO_USUARIO): só o alerta sem tipo do
    CPF_USUARIO vale. Ocorrência 3 (Local 2, ``"abc"``/NULL): ninguém, sem erro."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute(
            "INSERT INTO Ocorrencia (idOcorrencia, tipo, descricao, data, hora, status, Usuario_CPF, "
            "Local_codigo, tipoOcorrencia_idtipoOcorrencia) VALUES (3, 'Buraco', 'x', NULL, NULL, NULL, %s, 2, 1)",
            (CPF_USUARIO_TIPO_ADMIN,),
        )
    _cenario_com_dois_avisados()
    assert alertas_regiao.notificar_nova_ocorrencia(id_ocorrencia) == criadas
    esperado = [(CPF_USUARIO, id_ocorrencia)] if criadas else []
    assert [(linha[4], linha[5]) for linha in notificacoes_no_banco()] == esperado


def test_funcao_publica_com_ocorrencia_inexistente_gera_nao_encontrado_e_nao_grava():
    from ..erros import NaoEncontrado

    _cenario_com_dois_avisados()
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        alertas_regiao.notificar_nova_ocorrencia(99)
    assert notificacoes_no_banco() == []


# ---------------------------------------------------------------------------
# Atomicidade e transação única
# ---------------------------------------------------------------------------


def _falhar_na_gravacao_da_notificacao(monkeypatch, numero):
    """A ``numero``-ésima gravação de notificação lança um erro de banco simulado;
    as anteriores são gravadas de verdade (no cursor da transação)."""
    original = repositorios.inserir_notificacao
    chamadas = []

    def inserir_ou_falhar(cursor, *args, **kwargs):
        chamadas.append(args)
        if len(chamadas) == numero:
            raise mysql.connector.errors.DatabaseError(msg="Falha simulada ao gravar a notificação.")
        return original(cursor, *args, **kwargs)

    monkeypatch.setattr(repositorios, "inserir_notificacao", inserir_ou_falhar)
    return chamadas


@pytest.mark.parametrize("numero", [1, 2], ids=["primeira", "segunda"])
def test_se_uma_notificacao_falha_nenhuma_e_gravada(monkeypatch, numero):
    _cenario_com_dois_avisados()
    chamadas = _falhar_na_gravacao_da_notificacao(monkeypatch, numero)
    with pytest.raises(mysql.connector.errors.DatabaseError, match="Falha simulada"):
        alertas_regiao.notificar_nova_ocorrencia(1)
    assert len(chamadas) == numero
    assert notificacoes_no_banco() == []  # rollback: nem a 1ª ficou


def test_funcao_publica_usa_uma_unica_transacao_com_commit():
    """Espiões em ``alertas_regiao.get_db_cursor`` e no ``get_db_connection`` do
    ``database.py``: uma conexão, um pedido de cursor com ``commit=True`` e um commit."""
    _cenario_com_dois_avisados()
    modulo_database = sys.modules[_dependencias.get_db_cursor.__module__]
    conexoes, commits, pedidos_de_cursor = [], [], []
    conectar_original = modulo_database.get_db_connection
    cursor_original = alertas_regiao.get_db_cursor

    def conectar_contando():
        conexao = conectar_original()
        conexoes.append(conexao)
        confirmar = conexao.commit

        def commit_contando():
            commits.append(len(conexoes))
            confirmar()

        conexao.commit = commit_contando
        return conexao

    def cursor_espiao(*args, **kwargs):
        pedidos_de_cursor.append(kwargs)
        return cursor_original(*args, **kwargs)

    # monkeypatch.context(): desfaz só os espiões (o DB_CONFIG do conftest fica).
    with pytest.MonkeyPatch.context() as espioes:
        espioes.setattr(modulo_database, "get_db_connection", conectar_contando)
        espioes.setattr(alertas_regiao, "get_db_cursor", cursor_espiao)
        assert alertas_regiao.notificar_nova_ocorrencia(1) == 2
    assert pedidos_de_cursor == [{"commit": True}]
    assert len(conexoes) == 1 and commits == [1]
    assert len(notificacoes_no_banco()) == 2
