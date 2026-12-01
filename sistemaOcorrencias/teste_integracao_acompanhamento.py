"""Integração do app.py com a parte 3 (acompanhamento e notificações).

Nenhum teste deste arquivo usa o MySQL: a fixture ``_sem_banco`` faz qualquer
conexão não simulada falhar, para que estes testes nunca toquem no banco
apontado pelo ``DB_NAME`` do .env.
"""

from unittest.mock import MagicMock

import pytest
from werkzeug.exceptions import MethodNotAllowed, NotFound

import app as main_app
import database
from dominios import Data, TextoCurto, TextoLongo
from entidades import Ocorrencia


class ConexaoNaoSimulada(AssertionError):
    """O teste tentou abrir uma conexão real com o banco."""


@pytest.fixture(autouse=True)
def _sem_banco(monkeypatch):
    def recusar(*args, **kwargs):
        raise ConexaoNaoSimulada("Este teste não deve conectar ao MySQL.")

    monkeypatch.setattr(main_app.gerenciador_db, "conectar", recusar)
    monkeypatch.setattr(database, "get_db_connection", recusar)


@pytest.fixture
def cliente():
    main_app.app.config["TESTING"] = True
    return main_app.app.test_client()


def _conexao_simulada(cursor):
    """Conexão no formato usado pelo app.py: ``with conectar() as c``, ``with c.cursor() as cur``."""
    conexao = MagicMock()
    conexao.__enter__.return_value = conexao
    conexao.cursor.return_value.__enter__.return_value = cursor
    return conexao


def _rota(caminho, metodo):
    return main_app.app.url_map.bind("localhost").match(caminho, method=metodo)[0]


# --- rotas registradas -------------------------------------------------------


@pytest.mark.parametrize(
    "metodo, caminho",
    [
        ("GET", "/api/notificacoes"),
        ("GET", "/api/notificacoes/nao-lidas/total"),
        ("PATCH", "/api/notificacoes/1/lida"),
        ("PATCH", "/api/notificacoes/lidas"),
        ("POST", "/api/ocorrencias/1/acompanhamento"),
        ("DELETE", "/api/ocorrencias/1/acompanhamento"),
        ("GET", "/api/ocorrencias/1/acompanhamento"),
        ("GET", "/api/acompanhamentos"),
        ("GET", "/api/ocorrencias/1/status"),
        ("PATCH", "/api/ocorrencias/1/status"),
        ("POST", "/api/alertas-regiao"),
        ("GET", "/api/alertas-regiao"),
        ("DELETE", "/api/alertas-regiao/1"),
    ],
)
def test_app_registra_as_rotas_de_acompanhamento_e_notificacoes(metodo, caminho):
    assert _rota(caminho, metodo).startswith("acompanhamento.")


@pytest.mark.parametrize(
    "metodo, caminho",
    [("POST", "/api/follow"), ("GET", "/api/notifications/529.982.247-25")],
)
def test_rotas_antigas_de_acompanhamento_e_notificacao_foram_removidas(metodo, caminho):
    """Substituídas por POST /api/ocorrencias/<id>/acompanhamento e GET /api/notificacoes."""
    with pytest.raises((NotFound, MethodNotAllowed)):
        _rota(caminho, metodo)


def test_nenhuma_rota_e_registrada_duas_vezes_com_o_mesmo_metodo():
    vistas = {}
    repetidas = []
    for regra in main_app.app.url_map.iter_rules():
        for metodo in regra.methods - {"HEAD", "OPTIONS"}:
            chave = (regra.rule, metodo)
            if chave in vistas:
                repetidas.append((chave, vistas[chave], regra.endpoint))
            vistas[chave] = regra.endpoint
    assert repetidas == []


# --- POST /api/occurrences avisa os alertas por região --------------------


CORPO_OCORRENCIA = {
    "usuario_cpf": "529.982.247-25",
    "tipo": "Buraco na via",
    "descricao": "Buraco grande na pista da direita",
    "endereco": "Asa Norte",
    "data": "2026-11-30",
    "latitude": -15.7571,
    "longitude": -47.8825,
    "tipo_ocorrencia_id": 1,
}


@pytest.fixture
def banco_do_post(monkeypatch):
    """Simula o Local e as duas conexões do POST; conta os commits."""
    cursor = MagicMock()
    cursor.lastrowid = 42
    conexao = _conexao_simulada(cursor)
    monkeypatch.setattr(main_app.gerenciador_db, "conectar", lambda: conexao)
    monkeypatch.setattr(main_app.local_repo, "criar", lambda **kwargs: 7)
    return conexao


def test_post_ocorrencia_avisa_os_alertas_por_regiao_depois_de_gravar(
    cliente, banco_do_post, monkeypatch
):
    chamadas = []

    def notificar(id_ocorrencia):
        chamadas.append((id_ocorrencia, banco_do_post.commit.call_count))
        return 1

    monkeypatch.setattr(main_app, "notificar_nova_ocorrencia", notificar)

    resposta = cliente.post("/api/occurrences", json=CORPO_OCORRENCIA)

    assert resposta.status_code == 201
    assert resposta.get_json()["id"] == 42
    assert resposta.get_json()["status"] == "aberta"
    # Chamada uma vez, com o ID novo, depois dos 2 commits (Local e Ocorrencia).
    assert chamadas == [(42, 2)]


def test_post_ocorrencia_continua_201_se_o_aviso_dos_alertas_falhar(
    cliente, banco_do_post, monkeypatch, caplog
):
    def notificar_com_falha(id_ocorrencia):
        raise ConnectionError("MySQL fora do ar")

    monkeypatch.setattr(main_app, "notificar_nova_ocorrencia", notificar_com_falha)

    resposta = cliente.post("/api/occurrences", json=CORPO_OCORRENCIA)

    assert resposta.status_code == 201
    assert resposta.get_json()["id"] == 42
    assert "alertas por região da ocorrência 42" in caplog.text


def test_post_ocorrencia_invalida_nao_avisa_ninguem(cliente, monkeypatch):
    chamadas = []
    monkeypatch.setattr(main_app, "notificar_nova_ocorrencia", chamadas.append)

    resposta = cliente.post("/api/occurrences", json={**CORPO_OCORRENCIA, "usuario_cpf": "123"})

    assert resposta.status_code == 400
    assert chamadas == []


# --- PUT /api/occurrences/<id> não muda mais o status --------------------


def test_put_ocorrencia_com_status_responde_400_e_indica_a_rota_de_status(cliente):
    resposta = cliente.put("/api/occurrences/1", json={"descricao": "Nova", "status": "resolvida"})

    assert resposta.status_code == 400
    assert "/api/ocorrencias/1/status" in resposta.get_json()["erro"]


def test_put_ocorrencia_sem_status_mantem_o_status_atual(cliente, monkeypatch):
    atual = Ocorrencia(
        tipo=TextoCurto("Buraco na via"),
        descricao=TextoLongo("Descrição antiga da ocorrência"),
        data=Data("30/11/2026"),
        localizacao=TextoCurto("Asa Norte"),
    )
    monkeypatch.setattr(main_app.ocorrencia_repo, "buscar_por_id", lambda *args: atual)
    cursor = MagicMock()
    cursor.fetchone.return_value = {"status": "Em análise"}
    monkeypatch.setattr(main_app.gerenciador_db, "conectar", lambda: _conexao_simulada(cursor))
    gravados = []

    def atualizar(id_ocorrencia, id_tipo_ocorrencia, ocorrencia, status=None):
        gravados.append((id_ocorrencia, str(ocorrencia.descricao), str(status)))
        return True

    monkeypatch.setattr(main_app.ocorrencia_repo, "atualizar", atualizar)

    resposta = cliente.put("/api/occurrences/1", json={"descricao": "Descrição nova da ocorrência"})

    assert resposta.status_code == 200
    assert resposta.get_json() == {"id": 1, "status": "Em análise"}
    assert gravados == [(1, "Descrição nova da ocorrência", "Em análise")]


def test_put_ocorrencia_inexistente_continua_404(cliente, monkeypatch):
    monkeypatch.setattr(main_app.ocorrencia_repo, "buscar_por_id", lambda *args: None)

    resposta = cliente.put("/api/occurrences/99", json={"descricao": "Qualquer descrição"})

    assert resposta.status_code == 404
