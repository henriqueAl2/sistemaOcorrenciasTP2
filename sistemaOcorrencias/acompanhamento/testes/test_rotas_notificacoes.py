"""Testes de integração das rotas de notificações."""

from __future__ import annotations

from datetime import datetime

import pytest

from .. import _dependencias
from .conftest import CPF_OUTRO_USUARIO, CPF_USUARIO

pytestmark = pytest.mark.integracao

INSERIR = (
    "INSERT INTO `Notificação` (`idNotificação`, mensagem, dataHora, lida, Usuario_CPF, "
    "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)"
)


@pytest.fixture
def notificacoes_no_banco():
    """Notificações do usuário (1, 3, 4, 5) e do outro usuário (2)."""
    linhas = [
        (1, "Ocorrência 1 mudou para Em análise", datetime(2026, 11, 20, 8, 0), "sim", CPF_USUARIO, 1),
        (2, "De outro usuário", datetime(2026, 11, 26, 8, 0), "nao", CPF_OUTRO_USUARIO, None),
        (3, "Nova ocorrência 2 na sua região", datetime(2026, 11, 25, 9, 30, 15), "nao", CPF_USUARIO, 2),
        (4, "Ocorrência #1 antiga: fora do domínio", None, None, CPF_USUARIO, None),
        (5, "Aviso geral", datetime(2026, 11, 20, 8, 0), "nao", CPF_USUARIO, None),
    ]
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR, linhas)
    return linhas


def _lidas_no_banco():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT `idNotificação` AS id, lida FROM `Notificação` ORDER BY `idNotificação`")
        return {linha["id"]: linha["lida"] for linha in cursor.fetchall()}


#: Rotas que exigem o usuário identificado (cresce a cada rota nova).
ROTAS_DE_USUARIO = [
    ("GET", "/api/notificacoes"),
    ("GET", "/api/notificacoes/nao-lidas/total"),
    ("PATCH", "/api/notificacoes/3/lida"),
    ("PATCH", "/api/notificacoes/lidas"),
]


@pytest.mark.parametrize("metodo, url", ROTAS_DE_USUARIO)
def test_rotas_de_notificacao_sem_cabecalho_respondem_401(cliente, metodo, url):
    resposta = cliente.open(url, method=metodo)
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}


def test_get_notificacoes_responde_200_com_as_do_usuario_no_formato_documentado(
    como_usuario, notificacoes_no_banco
):
    resposta = como_usuario("GET", "/api/notificacoes")
    assert resposta.status_code == 200
    assert resposta.get_json() == [
        {"id": 3, "mensagem": "Nova ocorrência 2 na sua região",
         "data_hora": "2026-11-25T09:30:15", "lida": False, "id_ocorrencia": 2},
        {"id": 5, "mensagem": "Aviso geral",
         "data_hora": "2026-11-20T08:00:00", "lida": False, "id_ocorrencia": None},
        {"id": 1, "mensagem": "Ocorrência 1 mudou para Em análise",
         "data_hora": "2026-11-20T08:00:00", "lida": True, "id_ocorrencia": 1},
        {"id": 4, "mensagem": "Ocorrência #1 antiga: fora do domínio",
         "data_hora": None, "lida": False, "id_ocorrencia": None},
    ]


def test_get_notificacoes_sem_notificacoes_responde_lista_vazia(como_usuario):
    resposta = como_usuario("GET", "/api/notificacoes", cpf="555.666.777-88")
    assert resposta.status_code == 200
    assert resposta.get_json() == []


@pytest.mark.parametrize("filtro, ids", [("true", [1]), ("false", [3, 5, 4])])
def test_get_notificacoes_com_filtro_lida(como_usuario, notificacoes_no_banco, filtro, ids):
    resposta = como_usuario("GET", f"/api/notificacoes?lida={filtro}")
    assert resposta.status_code == 200
    assert [notificacao["id"] for notificacao in resposta.get_json()] == ids


@pytest.mark.parametrize("filtro", ["sim", "1", "True", ""])
def test_get_notificacoes_com_filtro_lida_invalido_responde_400(como_usuario, filtro):
    resposta = como_usuario("GET", f"/api/notificacoes?lida={filtro}")
    assert resposta.status_code == 400
    assert resposta.get_json() == {"erro": "Filtro lida inválido: use true ou false."}


def test_get_notificacoes_filtro_invalido_sem_cabecalho_responde_401(cliente):
    """Ordem das verificações: primeiro a identidade, depois os dados."""
    assert cliente.get("/api/notificacoes?lida=sim").status_code == 401


@pytest.mark.parametrize("cpf, total", [(CPF_USUARIO, 3), (CPF_OUTRO_USUARIO, 1), ("99988877766", 0)])
def test_get_total_de_nao_lidas_responde_200(como_usuario, notificacoes_no_banco, cpf, total):
    resposta = como_usuario("GET", "/api/notificacoes/nao-lidas/total", cpf=cpf)
    assert resposta.status_code == 200
    assert resposta.get_json() == {"total": total}


def test_patch_lida_responde_200_com_a_notificacao_e_repetir_tambem(como_usuario, notificacoes_no_banco):
    esperado = {"id": 3, "mensagem": "Nova ocorrência 2 na sua região",
                "data_hora": "2026-11-25T09:30:15", "lida": True, "id_ocorrencia": 2}
    for _ in range(2):
        resposta = como_usuario("PATCH", "/api/notificacoes/3/lida")
        assert resposta.status_code == 200
        assert resposta.get_json() == esperado
    assert _lidas_no_banco() == {1: "sim", 2: "nao", 3: "sim", 4: None, 5: "nao"}


@pytest.mark.parametrize("id_notificacao", [2, 99], ids=["de_outro_usuario", "inexistente"])
def test_patch_lida_de_outro_usuario_ou_inexistente_responde_404(
    como_usuario, notificacoes_no_banco, id_notificacao
):
    resposta = como_usuario("PATCH", f"/api/notificacoes/{id_notificacao}/lida")
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Notificação não encontrada."}
    assert _lidas_no_banco()[2] == "nao"


def test_patch_lidas_responde_200_com_atualizadas_e_so_afeta_o_usuario(como_usuario, notificacoes_no_banco):
    resposta = como_usuario("PATCH", "/api/notificacoes/lidas")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"atualizadas": 3}
    assert _lidas_no_banco() == {1: "sim", 2: "nao", 3: "sim", 4: "sim", 5: "sim"}
    repetida = como_usuario("PATCH", "/api/notificacoes/lidas")
    assert (repetida.status_code, repetida.get_json()) == (200, {"atualizadas": 0})
