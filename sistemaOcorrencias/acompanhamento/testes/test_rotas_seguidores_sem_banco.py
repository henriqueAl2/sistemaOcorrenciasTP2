"""Testes UF das rotas de acompanhamento sem banco: id inválido e banco fora do ar."""

from __future__ import annotations

import pytest

from .. import _dependencias
from .test_rotas_seguidores import ROTAS_DE_USUARIO


@pytest.mark.parametrize("metodo", ["POST", "DELETE", "GET"])
@pytest.mark.parametrize("id_texto", ["1:1", "abc", "-1", "1.5"])
def test_id_de_ocorrencia_nao_numerico_responde_404(cliente, metodo, id_texto):
    """O ``<int:id>`` só aceita o ``idOcorrencia`` inteiro: o ``"1:1"`` de
    ``/api/occurrences`` não é aceito. Erro de roteamento: só o código é
    conferido (o Flask responde em HTML)."""
    resposta = cliente.open(f"/api/ocorrencias/{id_texto}/acompanhamento", method=metodo)
    assert resposta.status_code == 404


@pytest.mark.parametrize("metodo, url", sorted(set(ROTAS_DE_USUARIO)))
def test_rotas_de_acompanhamento_com_banco_indisponivel_respondem_503_json(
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
