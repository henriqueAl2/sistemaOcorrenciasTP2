"""Testes de integração de status.py: transação única e atomicidade (MySQL de teste)."""

from __future__ import annotations

from datetime import date, datetime

import mysql.connector
import pytest

from .. import _dependencias, repositorios, status
from .conftest import CPF_OUTRO_USUARIO, CPF_USUARIO, CPF_USUARIO_TIPO_ADMIN

pytestmark = pytest.mark.integracao

AGORA = datetime(2026, 11, 27, 18, 30, 0)


def seguir(*pares):
    """Grava acompanhamentos ``(cpf, id_ocorrencia)`` diretamente no banco."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(
            "INSERT INTO Acompanhamento (idAcompanhamento, dataInicio, Usuario_CPF, "
            "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s)",
            [(i, date(2026, 11, 20), cpf, id_) for i, (cpf, id_) in enumerate(pares, start=1)],
        )


def notificacoes_no_banco():
    """``(CPF, mensagem, ocorrência, lida, dataHora)`` de cada notificação confirmada."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT Usuario_CPF, mensagem, Ocorrencia_idOcorrencia, lida, dataHora "
            "FROM `Notificação` ORDER BY `idNotificação`"
        )
        return [tuple(linha.values()) for linha in cursor.fetchall()]


def status_no_banco():
    """``{idOcorrencia: status}`` confirmado no banco."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT idOcorrencia, status FROM Ocorrencia")
        return {linha["idOcorrencia"]: linha["status"] for linha in cursor.fetchall()}


def test_alterar_status_com_cursor_muda_o_status_e_notifica_os_seguidores_na_mesma_transacao():
    seguir((CPF_OUTRO_USUARIO, 1), (CPF_USUARIO, 1), (CPF_USUARIO_TIPO_ADMIN, 2))
    with _dependencias.get_db_cursor(commit=True) as cursor:
        resultado = status.alterar_status_com_cursor(cursor, 1, "Em análise", agora=AGORA)
        # Outra conexão ainda não vê nada: só o commit do fim confirma tudo junto.
        assert notificacoes_no_banco() == []
        assert status_no_banco()[1] == "Aberta"
    assert resultado == {"id": 1, "status_anterior": "Aberta", "status": "Em análise"}
    assert status_no_banco() == {1: "Em análise", 2: None}
    mensagem = "Ocorrência 1 mudou para Em análise"
    assert notificacoes_no_banco() == [
        (CPF_USUARIO, mensagem, 1, "nao", AGORA),
        (CPF_OUTRO_USUARIO, mensagem, 1, "nao", AGORA),
    ]


def falhar_na_gravacao_da_notificacao(monkeypatch, numero=2):
    """Faz a ``numero``-ésima gravação de notificação falhar com erro de banco.

    As anteriores são gravadas de verdade (no cursor da transação).
    """
    original = repositorios.inserir_notificacao
    chamadas = []

    def inserir_com_falha(cursor, *args, **kwargs):
        chamadas.append(args)
        if len(chamadas) == numero:
            raise mysql.connector.errors.DatabaseError(msg="falha simulada na notificação")
        return original(cursor, *args, **kwargs)

    monkeypatch.setattr(repositorios, "inserir_notificacao", inserir_com_falha)
    return chamadas


def test_falha_ao_gravar_uma_notificacao_desfaz_o_status_e_as_outras_notificacoes(monkeypatch):
    seguir((CPF_USUARIO, 1), (CPF_OUTRO_USUARIO, 1), (CPF_USUARIO_TIPO_ADMIN, 1))
    chamadas = falhar_na_gravacao_da_notificacao(monkeypatch, numero=2)
    with pytest.raises(mysql.connector.Error, match="falha simulada"):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            status.alterar_status_com_cursor(cursor, 1, "Cancelada", agora=AGORA)
    assert len(chamadas) == 2  # a primeira notificação chegou a ser gravada no cursor
    assert status_no_banco() == {1: "Aberta", 2: None}  # rollback: o status não mudou
    assert notificacoes_no_banco() == []  # nem a primeira notificação ficou
