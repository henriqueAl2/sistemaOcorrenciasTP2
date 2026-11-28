"""Testes UF das rotas de status sem banco: id inválido e banco fora do ar."""

from __future__ import annotations

import pytest

from .. import _dependencias


@pytest.mark.parametrize("metodo", ["GET", "PATCH"])
@pytest.mark.parametrize("id_texto", ["1:1", "abc", "-1", "1.5"])
def test_id_de_ocorrencia_nao_numerico_responde_404_nas_rotas_de_status(como_admin, metodo, id_texto):
    """O ``<int:id>`` só aceita o ``idOcorrencia`` inteiro (o ``"1:1"`` de
    ``/api/occurrences`` não). Erro de roteamento: só o código é conferido."""
    resposta = como_admin(metodo, f"/api/ocorrencias/{id_texto}/status", json={"status": "Cancelada"})
    assert resposta.status_code == 404


@pytest.mark.parametrize("metodo", ["GET", "PATCH"])
def test_rotas_de_status_com_banco_indisponivel_respondem_503_json(como_admin, monkeypatch, metodo):
    # Porta 1 do próprio computador: a conexão é recusada (vira ConnectionError
    # no database.py), sem tocar em banco nenhum.
    monkeypatch.setitem(_dependencias.DB_CONFIG, "host", "127.0.0.1")
    monkeypatch.setitem(_dependencias.DB_CONFIG, "port", 1)
    monkeypatch.setitem(_dependencias.DB_CONFIG, "connection_timeout", 2)
    resposta = como_admin(metodo, "/api/ocorrencias/1/status", json={"status": "Em análise"})
    assert resposta.status_code == 503
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}


def test_patch_status_sem_admin_responde_403_sem_tocar_no_banco(cliente, monkeypatch):
    """O 403 vem antes de qualquer acesso ao banco: com o banco fora do ar, ainda é 403."""
    monkeypatch.setitem(_dependencias.DB_CONFIG, "port", 1)
    resposta = cliente.patch("/api/ocorrencias/1/status", json={"status": "Em análise"},
                             headers={"X-Usuario-CPF": "11122233344"})
    assert resposta.status_code == 403
