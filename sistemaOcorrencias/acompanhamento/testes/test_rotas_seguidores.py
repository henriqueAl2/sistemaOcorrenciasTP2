"""Testes de integração das rotas de acompanhamento."""

from __future__ import annotations

from datetime import date

import pytest

from .. import _dependencias
from .conftest import CPF_OUTRO_USUARIO, CPF_USUARIO

pytestmark = pytest.mark.integracao

URL = "/api/ocorrencias/{id}/acompanhamento"

INSERIR = (
    "INSERT INTO Acompanhamento (idAcompanhamento, dataInicio, Usuario_CPF, "
    "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s)"
)


def _inserir(*linhas):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR, linhas)


def _acompanhamentos_no_banco():
    """``(id, dataInicio, CPF, ocorrência)`` de cada linha, por id."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT idAcompanhamento, dataInicio, Usuario_CPF, Ocorrencia_idOcorrencia "
            "FROM Acompanhamento ORDER BY idAcompanhamento"
        )
        return [tuple(linha.values()) for linha in cursor.fetchall()]


#: Rotas que exigem o usuário identificado (cresce a cada rota nova). A
#: ocorrência 99 não existe: o 401 vem antes do 404.
ROTAS_DE_USUARIO = [
    ("POST", URL.format(id=1)),
    ("POST", URL.format(id=99)),
    ("DELETE", URL.format(id=1)),
    ("GET", URL.format(id=1)),
    ("GET", "/api/acompanhamentos"),
]


@pytest.mark.parametrize("metodo, url", ROTAS_DE_USUARIO)
def test_rotas_de_acompanhamento_sem_cabecalho_respondem_401(cliente, metodo, url):
    resposta = cliente.open(url, method=metodo)
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}
    assert _acompanhamentos_no_banco() == []


def test_post_acompanhamento_responde_201_com_ocorrencia_e_data_de_hoje(como_usuario):
    antes = date.today()
    resposta = como_usuario("POST", URL.format(id=1))
    depois = date.today()
    assert resposta.status_code == 201
    corpo = resposta.get_json()
    assert corpo["id_ocorrencia"] == 1
    assert corpo["data_inicio"] in {antes.isoformat(), depois.isoformat()}
    assert set(corpo) == {"id_ocorrencia", "data_inicio"}
    assert _acompanhamentos_no_banco() == [
        (1, date.fromisoformat(corpo["data_inicio"]), CPF_USUARIO, 1)
    ]


def test_post_acompanhamento_de_ocorrencia_inexistente_responde_404(como_usuario):
    resposta = como_usuario("POST", URL.format(id=99))
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Ocorrência não encontrada."}
    assert _acompanhamentos_no_banco() == []


def test_post_acompanhamento_que_ja_segue_responde_409(como_usuario):
    _inserir((1, date(2026, 11, 1), CPF_USUARIO, 1))
    resposta = como_usuario("POST", URL.format(id=1))
    assert resposta.status_code == 409
    assert resposta.get_json() == {"erro": "Você já acompanha esta ocorrência."}
    assert _acompanhamentos_no_banco() == [(1, date(2026, 11, 1), CPF_USUARIO, 1)]


def test_post_duplicado_que_escapa_da_conferencia_do_servico_responde_409_e_nao_503(
    como_usuario, monkeypatch
):
    """Condição de corrida: a conferência do serviço não vê o acompanhamento que
    outra requisição acabou de gravar; o índice UNIQUE barra o segundo INSERT."""
    from .. import repositorios

    monkeypatch.setattr(
        repositorios.RepositorioAcompanhamentos, "acompanhamento_existe",
        lambda self, cpf, id_ocorrencia: False,
    )
    assert como_usuario("POST", URL.format(id=1)).status_code == 201
    resposta = como_usuario("POST", URL.format(id=1))
    assert resposta.status_code == 409
    assert resposta.get_json() == {"erro": "Você já acompanha esta ocorrência."}
    assert len(_acompanhamentos_no_banco()) == 1


def test_delete_acompanhamento_responde_204_sem_corpo_e_remove_so_o_vinculo(como_usuario):
    _inserir(
        (1, date(2026, 11, 1), CPF_USUARIO, 1),
        (2, date(2026, 11, 1), CPF_OUTRO_USUARIO, 1),
        (3, date(2026, 11, 1), CPF_USUARIO, 2),
    )
    resposta = como_usuario("DELETE", URL.format(id=1))
    assert resposta.status_code == 204
    assert resposta.data == b""
    assert [linha[0] for linha in _acompanhamentos_no_banco()] == [2, 3]


@pytest.mark.parametrize("id_ocorrencia", [2, 99], ids=["nao_segue", "ocorrencia_inexistente"])
def test_delete_acompanhamento_que_nao_segue_responde_404(como_usuario, id_ocorrencia):
    _inserir((1, date(2026, 11, 1), CPF_OUTRO_USUARIO, 2))
    resposta = como_usuario("DELETE", URL.format(id=id_ocorrencia))
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Você não acompanha esta ocorrência."}
    assert len(_acompanhamentos_no_banco()) == 1


@pytest.mark.parametrize(
    "cpf, id_ocorrencia, esperado",
    [(CPF_USUARIO, 1, True), (CPF_USUARIO, 2, False), (CPF_OUTRO_USUARIO, 1, False)],
    ids=["segue", "nao_segue", "outro_usuario"],
)
def test_get_acompanhamento_responde_200_com_true_ou_false(como_usuario, cpf, id_ocorrencia, esperado):
    _inserir((1, date(2026, 11, 1), CPF_USUARIO, 1))
    resposta = como_usuario("GET", URL.format(id=id_ocorrencia), cpf=cpf)
    assert resposta.status_code == 200
    assert resposta.get_json() == {"acompanhando": esperado}


def test_get_acompanhamento_de_ocorrencia_inexistente_responde_404(como_usuario):
    resposta = como_usuario("GET", URL.format(id=99))
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Ocorrência não encontrada."}


def test_get_acompanhamentos_lista_as_ocorrencias_seguidas_no_formato_documentado(como_usuario):
    _inserir(
        (1, date(2026, 11, 20), CPF_USUARIO, 1),
        (2, None, CPF_USUARIO, None),                # linha antiga, sem ocorrência
        (3, date(2026, 11, 26), CPF_OUTRO_USUARIO, 2),  # de outro usuário
        (4, date(2026, 11, 25), CPF_USUARIO, 2),
    )
    resposta = como_usuario("GET", "/api/acompanhamentos")
    assert resposta.status_code == 200
    assert resposta.get_json() == [
        {"id_ocorrencia": 2, "tipo": "Poste apagado", "descricao": "Poste sem luz",
         "status": "Aberta", "endereco": "Quadra 1, Brasília", "data_inicio": "2026-11-25"},
        {"id_ocorrencia": 1, "tipo": "Buraco", "descricao": "Buraco grande na via",
         "status": "Aberta", "endereco": "Quadra 1, Brasília", "data_inicio": "2026-11-20"},
    ]


def test_get_acompanhamentos_sem_nenhum_responde_lista_vazia(como_usuario):
    _inserir((1, None, CPF_USUARIO, None), (2, date(2026, 11, 26), CPF_OUTRO_USUARIO, 2))
    resposta = como_usuario("GET", "/api/acompanhamentos")
    assert resposta.status_code == 200
    assert resposta.get_json() == []
