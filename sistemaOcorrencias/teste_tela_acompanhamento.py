"""Telas da parte 3 (acompanhamento e notificações) na página do mapa.

Os testes só conferem o HTML e o JavaScript servidos pelo Flask; nenhum usa o
MySQL (a fixture ``_sem_banco`` faz qualquer conexão falhar).
"""

import pytest

import app as main_app
import database


@pytest.fixture(autouse=True)
def _sem_banco(monkeypatch):
    def recusar(*args, **kwargs):
        raise AssertionError("Este teste não deve conectar ao MySQL.")

    monkeypatch.setattr(main_app.gerenciador_db, "conectar", recusar)
    monkeypatch.setattr(database, "get_db_connection", recusar)


@pytest.fixture
def cliente():
    main_app.app.config["TESTING"] = True
    return main_app.app.test_client()


def _pagina(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    return resposta.get_data(as_text=True)


@pytest.mark.parametrize(
    "trecho",
    [
        'id="minha-area"',
        "Minha área",
        "Seu CPF",
        "Notificações",
        "Alertas por região",
        "Acompanhando",
        "Ocorrência selecionada",
    ],
)
def test_pagina_do_mapa_tem_as_areas_da_parte_3(cliente, trecho):
    assert trecho in _pagina(cliente)


def test_pagina_informa_que_o_visitante_nao_e_administrador(cliente):
    assert 'data-admin="false"' in _pagina(cliente)


def test_pagina_informa_quando_o_administrador_esta_logado(cliente):
    with cliente.session_transaction() as sessao:
        sessao["is_admin"] = True

    assert 'data-admin="true"' in _pagina(cliente)


def test_pagina_leva_ao_login_e_volta_para_o_mapa(cliente):
    assert "/login?next=/" in _pagina(cliente)


@pytest.mark.parametrize(
    "trecho",
    [
        "X-Usuario-CPF",
        "/api/notificacoes",
        "/api/notificacoes/nao-lidas/total",
        "/api/notificacoes/lidas",
        "/api/acompanhamentos",
        "/acompanhamento",
        "/status",
        "/api/alertas-regiao",
    ],
)
def test_script_da_pagina_usa_as_rotas_da_parte_3(cliente, trecho):
    resposta = cliente.get("/static/app.js")
    assert resposta.status_code == 200
    assert trecho in resposta.get_data(as_text=True)
