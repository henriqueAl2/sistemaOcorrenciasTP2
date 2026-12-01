"""Testes UF de erros.py, com rotas temporárias registradas só no app de teste."""

from __future__ import annotations

import logging

import mysql.connector
import pytest

from ..erros import Conflito, DadosInvalidos, NaoAutenticado, NaoEncontrado, SemPermissao
from .conftest import montar_app_com_rotas_temporarias


def _cliente_que_lanca(excecao: BaseException, preparar_app=None):
    """Cliente de um app de teste cuja rota ``/api/_teste/erro`` lança ``excecao``.

    ``PROPAGATE_EXCEPTIONS=False`` faz o app se comportar como em produção:
    exceção sem tratamento vira 500 em HTML, em vez de subir para o teste.
    """

    def adicionar(bp):
        def lancar():
            raise excecao

        bp.add_url_rule("/_teste/erro", "erro", lancar)

    def preparar(app):
        app.config["PROPAGATE_EXCEPTIONS"] = False
        if preparar_app is not None:
            preparar_app(app)

    return montar_app_com_rotas_temporarias(adicionar, preparar).test_client()


@pytest.mark.parametrize(
    "excecao, codigo",
    [
        (DadosInvalidos("Campo x inválido."), 400),
        (NaoAutenticado("Usuário não identificado."), 401),
        (SemPermissao("Acesso restrito ao administrador."), 403),
        (NaoEncontrado("Ocorrência não encontrada."), 404),
        (Conflito("Status já é Aberta."), 409),
    ],
)
def test_excecao_da_parte3_gera_codigo_e_corpo_json(excecao, codigo):
    resposta = _cliente_que_lanca(excecao).get("/api/_teste/erro")
    assert resposta.status_code == codigo
    assert resposta.is_json
    assert resposta.get_json() == {"erro": str(excecao)}


def _handler_global_html_da_parte5(app):
    """Imita o ``@app.errorhandler(mysql.connector.Error)`` do painel administrativo (HTML 503)."""

    @app.errorhandler(mysql.connector.Error)
    def _erro_de_banco_em_html(_erro):
        return "<h1>Banco de dados indisponível</h1>", 503, {"Content-Type": "text/html"}


@pytest.mark.parametrize(
    "preparar_app",
    [None, _handler_global_html_da_parte5],
    ids=["sem_handler_global", "com_handler_global_html"],
)
def test_mysql_error_gera_503_em_json(preparar_app):
    excecao = mysql.connector.Error(msg="SELECT senha FROM Usuario WHERE 1=1", errno=2013)
    resposta = _cliente_que_lanca(excecao, preparar_app).get("/api/_teste/erro")
    assert resposta.status_code == 503
    assert resposta.is_json
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}


def test_connection_error_gera_503_em_json():
    excecao = ConnectionError("Erro ao conectar ao banco de dados MySQL: 2003 (HY000)")
    resposta = _cliente_que_lanca(excecao).get("/api/_teste/erro")
    assert resposta.status_code == 503
    assert resposta.is_json
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}


@pytest.mark.parametrize(
    "excecao",
    [
        mysql.connector.Error(msg="SELECT senha FROM Usuario", errno=1064),
        ConnectionError("Erro ao conectar ao banco de dados MySQL"),
    ],
    ids=["mysql_error", "connection_error"],
)
def test_erro_de_banco_e_registrado_no_log_com_stack_trace(excecao, caplog):
    with caplog.at_level(logging.ERROR):
        resposta = _cliente_que_lanca(excecao).get("/api/_teste/erro")
    assert resposta.status_code == 503
    registros = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(registros) == 1
    assert registros[0].exc_info is not None
    assert registros[0].exc_info[1] is excecao
    assert b"Traceback" not in resposta.data
    assert b"SELECT" not in resposta.data
