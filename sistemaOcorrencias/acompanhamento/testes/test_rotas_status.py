"""Testes de integração das rotas de status."""

from __future__ import annotations

import sys

import pytest

from .. import _dependencias, rotas
from .conftest import CPF_OUTRO_USUARIO, CPF_USUARIO, CPF_USUARIO_TIPO_ADMIN
from .test_status_integracao import (
    falhar_na_gravacao_da_notificacao,
    notificacoes_no_banco,
    seguir,
    status_no_banco,
)

pytestmark = pytest.mark.integracao

URL = "/api/ocorrencias/{id}/status"


def _definir_status(id_ocorrencia, valor):
    from .. import _dependencias

    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute(
            "UPDATE Ocorrencia SET status = %s WHERE idOcorrencia = %s", (valor, id_ocorrencia)
        )


# ---------------------------------------------------------------------------
# GET /api/ocorrencias/<id>/status (público)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "id_ocorrencia, valor_no_banco, esperado",
    [(1, "Aberta", {"id": 1, "status": "Aberta", "proximos_status": ["Em análise", "Cancelada"]}),
     (2, None, {"id": 2, "status": "Aberta", "proximos_status": ["Em análise", "Cancelada"]}),
     (1, "Em análise", {"id": 1, "status": "Em análise", "proximos_status": ["Em andamento", "Cancelada"]}),
     (1, "Resolvida", {"id": 1, "status": "Resolvida", "proximos_status": []})],
    ids=["aberta", "null", "em_analise", "final"],
)
def test_get_status_e_publico_e_responde_200_com_id_status_e_proximos(
    cliente, id_ocorrencia, valor_no_banco, esperado
):
    """Sem cabeçalho de usuário e sem sessão de administrador."""
    _definir_status(id_ocorrencia, valor_no_banco)
    resposta = cliente.get(URL.format(id=id_ocorrencia))
    assert resposta.status_code == 200
    assert resposta.get_json() == esperado


def test_get_status_de_ocorrencia_inexistente_responde_404(cliente):
    resposta = cliente.get(URL.format(id=99))
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Ocorrência não encontrada."}


def test_status_gravado_em_minusculas_por_outra_parte_e_reconhecido(cliente, como_admin):
    """O registro de ocorrências grava ``'aberta'``: o GET mostra ``"Aberta"`` e o
    administrador consegue mudar o status normalmente."""
    _definir_status(1, "aberta")
    assert cliente.get(URL.format(id=1)).get_json() == {
        "id": 1, "status": "Aberta", "proximos_status": ["Em análise", "Cancelada"],
    }
    resposta = como_admin("PATCH", URL.format(id=1), json={"status": "Em análise"})
    assert resposta.status_code == 200
    assert resposta.get_json() == {"id": 1, "status_anterior": "Aberta", "status": "Em análise"}


def test_get_status_desconhecido_no_banco_responde_409_em_json(cliente):
    """O status fora da lista no banco não quebra a aplicação (nada de 500)."""
    _definir_status(1, "Fechada")
    resposta = cliente.get(URL.format(id=1))
    assert resposta.status_code == 409
    assert resposta.get_json() == {"erro": "Status atual da ocorrência é desconhecido: Fechada."}


# ---------------------------------------------------------------------------
# PATCH /api/ocorrencias/<id>/status (administrador)
# ---------------------------------------------------------------------------


def _nada_mudou():
    assert status_no_banco() == {1: "Aberta", 2: None}
    assert notificacoes_no_banco() == []


@pytest.mark.parametrize(
    "cabecalhos",
    [{}, {"X-Usuario-CPF": CPF_USUARIO}, {"X-Usuario-CPF": CPF_USUARIO_TIPO_ADMIN}],
    ids=["sem_cabecalho", "usuario_comum", "usuario_com_tipo_admin"],
)
@pytest.mark.parametrize("id_ocorrencia", [1, 99], ids=["existente", "inexistente"])
def test_patch_status_sem_sessao_de_administrador_responde_403(cliente, cabecalhos, id_ocorrencia):
    """Só a sessão ``is_admin`` do login de administrador dá acesso; o cabeçalho, nem com o
    ``tipo='admin'`` do usuário, não. O 403 vem antes de tudo."""
    seguir((CPF_USUARIO, 1))
    resposta = cliente.patch(URL.format(id=id_ocorrencia), json={"status": "Em análise"},
                             headers=cabecalhos)
    assert resposta.status_code == 403
    assert resposta.get_json() == {"erro": "Acesso restrito ao administrador."}
    _nada_mudou()


def test_patch_status_com_is_admin_diferente_de_true_responde_403(cliente):
    with cliente.session_transaction() as sessao:
        sessao["is_admin"] = "true"
    resposta = cliente.patch(URL.format(id=1), json={"status": "Em análise"})
    assert resposta.status_code == 403
    _nada_mudou()


CORPOS_INVALIDOS = [
    ({}, "O corpo da requisição deve ser um objeto JSON."),  # sem corpo
    ({"data": "status=Resolvida", "content_type": "text/plain"},
     "O corpo da requisição deve ser um objeto JSON."),
    ({"data": "{status: Resolvida", "content_type": "application/json"},
     "O corpo da requisição deve ser um objeto JSON."),  # JSON malformado
    ({"json": ["Resolvida"]}, "O corpo da requisição deve ser um objeto JSON."),
    ({"json": "Em análise"}, "O corpo da requisição deve ser um objeto JSON."),
    ({"json": {}}, "Informe o campo status."),
    ({"json": {"novo_status": "Em análise"}}, "Informe o campo status."),
]


@pytest.mark.parametrize("corpo, mensagem", CORPOS_INVALIDOS,
                         ids=["sem_corpo", "texto", "json_malformado", "lista", "texto_json",
                              "objeto_vazio", "chave_errada"])
@pytest.mark.parametrize("id_ocorrencia", [1, 99], ids=["existente", "inexistente"])
def test_patch_status_com_corpo_que_nao_e_json_ou_sem_status_responde_400(
    como_admin, corpo, mensagem, id_ocorrencia
):
    """O 400 vem antes do 404."""
    seguir((CPF_USUARIO, 1))
    resposta = como_admin("PATCH", URL.format(id=id_ocorrencia), **corpo)
    assert resposta.status_code == 400
    assert resposta.get_json() == {"erro": mensagem}
    _nada_mudou()


def test_patch_status_com_sucesso_responde_200_e_cada_seguidor_recebe_a_notificacao(
    como_admin, como_usuario
):
    """As notificações aparecem em ``GET /api/notificacoes`` de cada seguidor; quem
    não segue a ocorrência não recebe nada."""
    seguir((CPF_USUARIO, 2), (CPF_OUTRO_USUARIO, 2), (CPF_USUARIO_TIPO_ADMIN, 1))
    resposta = como_admin("PATCH", URL.format(id=2), json={"status": "Em análise"})
    assert resposta.status_code == 200
    assert resposta.get_json() == {"id": 2, "status_anterior": "Aberta", "status": "Em análise"}
    assert status_no_banco() == {1: "Aberta", 2: "Em análise"}
    for cpf in (CPF_USUARIO, CPF_OUTRO_USUARIO):
        lista = como_usuario("GET", "/api/notificacoes", cpf=cpf).get_json()
        assert [(n["mensagem"], n["id_ocorrencia"], n["lida"]) for n in lista] == [
            ("Ocorrência 2 mudou para Em análise", 2, False)
        ]
        assert lista[0]["data_hora"] is not None
    assert como_usuario("GET", "/api/notificacoes", cpf=CPF_USUARIO_TIPO_ADMIN).get_json() == []
    assert como_usuario("GET", URL.format(id=2)).get_json()["status"] == "Em análise"


def test_patch_status_percorre_o_fluxo_ate_resolvida(como_admin):
    for anterior, novo in [("Aberta", "Em análise"), ("Em análise", "Em andamento"),
                           ("Em andamento", "Resolvida")]:
        resposta = como_admin("PATCH", URL.format(id=1), json={"status": novo, "outra": "ignorada"})
        assert (resposta.status_code, resposta.get_json()) == (
            200, {"id": 1, "status_anterior": anterior, "status": novo}
        )
    assert status_no_banco()[1] == "Resolvida"


@pytest.mark.parametrize("valor", ["Concluída", "aberta", "", " Em análise", None, 3, True, ["Aberta"]],
                         ids=repr)
@pytest.mark.parametrize("id_ocorrencia", [1, 99], ids=["existente", "inexistente"])
def test_patch_com_status_invalido_responde_400(como_admin, valor, id_ocorrencia):
    seguir((CPF_USUARIO, 1))
    resposta = como_admin("PATCH", URL.format(id=id_ocorrencia), json={"status": valor})
    assert resposta.status_code == 400
    assert resposta.get_json() == {
        "erro": "Status inválido: use Aberta, Em análise, Em andamento, Resolvida ou Cancelada."
    }
    _nada_mudou()


@pytest.mark.parametrize(
    "valor_no_banco, novo, mensagem",
    [("Aberta", "Aberta", "A ocorrência já está com o status Aberta."),
     (None, "Aberta", "A ocorrência já está com o status Aberta."),
     ("Aberta", "Resolvida", "Transição não permitida: de Aberta para Resolvida."),
     ("Cancelada", "Em análise", "Transição não permitida: de Cancelada para Em análise."),
     ("Fechada", "Cancelada", "Status atual da ocorrência é desconhecido: Fechada.")],
    ids=["mesmo", "mesmo_null", "pula_etapas", "final", "desconhecido"],
)
def test_patch_com_transicao_nao_permitida_responde_409(como_admin, valor_no_banco, novo, mensagem):
    _definir_status(1, valor_no_banco)
    seguir((CPF_USUARIO, 1))
    resposta = como_admin("PATCH", URL.format(id=1), json={"status": novo})
    assert resposta.status_code == 409
    assert resposta.get_json() == {"erro": mensagem}
    assert status_no_banco() == {1: valor_no_banco, 2: None}
    assert notificacoes_no_banco() == []


def test_patch_status_de_ocorrencia_inexistente_responde_404(como_admin):
    resposta = como_admin("PATCH", URL.format(id=99), json={"status": "Em análise"})
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Ocorrência não encontrada."}
    _nada_mudou()



# ---------------------------------------------------------------------------
# Atomicidade e transação única
# ---------------------------------------------------------------------------


def test_patch_com_falha_ao_gravar_uma_notificacao_responde_503_e_nao_altera_nada(
    como_admin, monkeypatch
):
    seguir((CPF_USUARIO, 1), (CPF_OUTRO_USUARIO, 1))
    chamadas = falhar_na_gravacao_da_notificacao(monkeypatch, numero=2)
    resposta = como_admin("PATCH", URL.format(id=1), json={"status": "Em análise"})
    assert resposta.status_code == 503
    assert resposta.get_json() == {"erro": "Banco de dados indisponível."}
    assert len(chamadas) == 2
    _nada_mudou()  # rollback: nem o status nem a 1ª notificação ficaram


def test_patch_usa_uma_unica_transacao_com_commit_para_o_status_e_as_notificacoes(
    como_admin, monkeypatch
):
    """Espiões em ``rotas.get_db_cursor`` e no ``get_db_connection`` do
    ``database.py``: a requisição abre uma só conexão e confirma uma só vez."""
    seguir((CPF_USUARIO, 1), (CPF_OUTRO_USUARIO, 1), (CPF_USUARIO_TIPO_ADMIN, 1))
    modulo_database = sys.modules[_dependencias.get_db_cursor.__module__]
    conexoes = []
    commits = []
    conectar_original = modulo_database.get_db_connection

    def conectar_contando():
        conexao = conectar_original()
        conexoes.append(conexao)
        confirmar = conexao.commit

        def commit_contando():
            commits.append(len(conexoes))
            confirmar()

        conexao.commit = commit_contando
        return conexao

    pedidos_de_cursor = []
    cursor_original = rotas.get_db_cursor

    def cursor_espiao(*args, **kwargs):
        pedidos_de_cursor.append(kwargs)
        return cursor_original(*args, **kwargs)

    # monkeypatch.context(): desfaz só os espiões (o DB_CONFIG do conftest fica).
    with monkeypatch.context() as espioes:
        espioes.setattr(modulo_database, "get_db_connection", conectar_contando)
        espioes.setattr(rotas, "get_db_cursor", cursor_espiao)
        resposta = como_admin("PATCH", URL.format(id=1), json={"status": "Cancelada"})
    assert resposta.status_code == 200
    assert pedidos_de_cursor == [{"commit": True}]
    assert len(conexoes) == 1 and commits == [1]  # uma conexão, um commit
    assert status_no_banco()[1] == "Cancelada"
    assert len(notificacoes_no_banco()) == 3
