"""Teste UF das rotas de notificações com o banco fora do ar (sem MySQL)."""

from __future__ import annotations

import pytest

from .. import _dependencias
from .test_rotas_notificacoes import ROTAS_DE_USUARIO


@pytest.mark.parametrize("metodo, url", ROTAS_DE_USUARIO)
def test_rotas_de_notificacao_com_banco_indisponivel_respondem_503_json(
    como_usuario, monkeypatch, metodo, url
):
    # Porta 1 do próprio computador: a conexão é recusada (vira ConnectionError
    # no database.py), sem tocar em banco nenhum.
    monkeypatch.setitem(_dependencias.DB_CONFIG, "host", "127.0.0.1")
    monkeypatch.setitem(_dependencias.DB_CONFIG, "port", 1)
    monkeypatch.setitem(_dependencias.DB_CONFIG, "connection_timeout", 2)
    resposta = como_usuario(metodo, url)
    assert resposta.status_code == 503
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}
