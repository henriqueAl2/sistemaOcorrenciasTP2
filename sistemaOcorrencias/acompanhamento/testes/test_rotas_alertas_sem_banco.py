"""Testes UF das rotas de alertas por região sem banco: id inválido e banco fora do ar."""

from __future__ import annotations

import pytest

from .. import _dependencias, rotas
from .conftest import CPF_USUARIO

URL = "/api/alertas-regiao"
CORPO_VALIDO = {"latitude": -15.7801, "longitude": -47.9292, "raio_km": 5}
ROTAS = [("POST", URL, {"json": CORPO_VALIDO}), ("GET", URL, {}), ("DELETE", f"{URL}/1", {})]


@pytest.mark.parametrize("id_texto", ["abc", "-1", "1.5", "1:1"])
def test_id_de_alerta_nao_numerico_responde_404(cliente, id_texto):
    """Erro de roteamento: só o código é conferido (o Flask responde em HTML)."""
    resposta = cliente.open(f"{URL}/{id_texto}", method="DELETE")
    assert resposta.status_code == 404


def _banco_fora_do_ar(monkeypatch):
    # Porta 1 do próprio computador: a conexão é recusada (vira ConnectionError
    # no database.py), sem tocar em banco nenhum.
    monkeypatch.setitem(_dependencias.DB_CONFIG, "host", "127.0.0.1")
    monkeypatch.setitem(_dependencias.DB_CONFIG, "port", 1)
    monkeypatch.setitem(_dependencias.DB_CONFIG, "connection_timeout", 2)


@pytest.mark.parametrize("metodo, url, kwargs", ROTAS, ids=["post", "get", "delete"])
def test_rotas_de_alertas_com_banco_indisponivel_ao_identificar_o_usuario_respondem_503_json(
    como_usuario, monkeypatch, metodo, url, kwargs
):
    _banco_fora_do_ar(monkeypatch)
    resposta = como_usuario(metodo, url, **kwargs)
    assert resposta.status_code == 503
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}


@pytest.mark.parametrize("metodo, url, kwargs", ROTAS, ids=["post", "get", "delete"])
def test_rotas_de_alertas_com_banco_indisponivel_na_propria_transacao_respondem_503_json(
    cliente, monkeypatch, metodo, url, kwargs
):
    """Com o usuário já identificado (``obter_usuario_atual`` trocado), a falha
    vem da transação da própria rota."""
    monkeypatch.setattr(rotas, "obter_usuario_atual", lambda: {"cpf": CPF_USUARIO, "nome": "M", "tipo": "user"})
    _banco_fora_do_ar(monkeypatch)
    resposta = cliente.open(url, method=metodo, **kwargs)
    assert resposta.status_code == 503
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}
