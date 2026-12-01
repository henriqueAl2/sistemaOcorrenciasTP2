"""Testes UF de usuario_atual.py, com a busca de usuário injetada (sem banco)."""

from __future__ import annotations

import pytest
from flask import jsonify

from ..erros import NaoAutenticado
from ..usuario_atual import exigir_admin, obter_usuario_atual
from .conftest import (
    CPF_INEXISTENTE,
    CPF_USUARIO,
    CPF_USUARIO_TIPO_ADMIN,
    cabecalho_usuario,
    criar_app_teste,
    montar_app_com_rotas_temporarias,
)
from .fakes import UsuariosFalsos

AUSENTE = object()  # marca "sem is_admin na sessão"
USUARIO = {"cpf": CPF_USUARIO, "nome": "Maria Souza", "tipo": "user", "senha": "Ab1cD2"}


def _cliente(usuarios: UsuariosFalsos):
    """App de teste com ``/api/_teste/usuario``, que devolve o usuário atual."""

    def adicionar(bp):
        def usuario():
            return jsonify(obter_usuario_atual(buscar_usuario=usuarios.buscar_usuario_por_cpf))

        bp.add_url_rule("/_teste/usuario", "usuario", usuario)

    return montar_app_com_rotas_temporarias(adicionar).test_client()


def test_sem_cabecalho_x_usuario_cpf_responde_401():
    usuarios = UsuariosFalsos([USUARIO])
    resposta = _cliente(usuarios).get("/api/_teste/usuario")
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}


@pytest.mark.parametrize("cpf", ["", "abc", "1112223334", "111.222.333-4a", "111 222 333 44"])
def test_cpf_invalido_no_cabecalho_responde_401(cpf):
    usuarios = UsuariosFalsos([USUARIO])
    resposta = _cliente(usuarios).get("/api/_teste/usuario", headers=cabecalho_usuario(cpf))
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}
    assert usuarios.cpfs_buscados == []


def test_usuario_inexistente_responde_401():
    usuarios = UsuariosFalsos([USUARIO])
    resposta = _cliente(usuarios).get(
        "/api/_teste/usuario", headers=cabecalho_usuario("000.111.222-33")
    )
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}
    assert usuarios.cpfs_buscados == ["000.111.222-33"]


@pytest.mark.parametrize("cpf", ["11122233344", "111.222.333-44"], ids=["11_digitos", "formatado"])
def test_usuario_existente_devolve_cpf_nome_e_tipo_sem_senha(cpf):
    usuarios = UsuariosFalsos([USUARIO])
    resposta = _cliente(usuarios).get("/api/_teste/usuario", headers=cabecalho_usuario(cpf))
    assert resposta.status_code == 200
    assert resposta.get_json() == {"cpf": CPF_USUARIO, "nome": "Maria Souza", "tipo": "user"}


def _cliente_admin(valor_na_sessao=AUSENTE):
    """App de teste com ``/api/_teste/admin``, protegida por ``exigir_admin()``."""

    def adicionar(bp):
        def rota_de_admin():
            exigir_admin()
            return jsonify({"ok": True})

        bp.add_url_rule("/_teste/admin", "admin", rota_de_admin)

    cliente = montar_app_com_rotas_temporarias(adicionar).test_client()
    if valor_na_sessao is not AUSENTE:
        with cliente.session_transaction() as sessao:
            sessao["is_admin"] = valor_na_sessao
    return cliente


@pytest.mark.parametrize(
    "valor_na_sessao, cabecalho, codigo",
    [
        (AUSENTE, {}, 403),
        (False, {}, 403),
        (1, {}, 403),
        ("true", {}, 403),
        (AUSENTE, cabecalho_usuario(CPF_USUARIO_TIPO_ADMIN), 403),
        (True, {}, 200),
        (True, cabecalho_usuario(CPF_USUARIO), 200),
    ],
    ids=[
        "sem_sessao",
        "false",
        "um_truthy",
        "texto_true",
        "usuario_tipo_admin_sem_sessao",
        "is_admin_true_sem_cabecalho",
        "is_admin_true_com_cabecalho",
    ],
)
def test_exigir_admin_decide_so_por_session_is_admin_true(valor_na_sessao, cabecalho, codigo):
    resposta = _cliente_admin(valor_na_sessao).get("/api/_teste/admin", headers=cabecalho)
    assert resposta.status_code == codigo
    if codigo == 403:
        assert resposta.get_json() == {"erro": "Acesso restrito ao administrador."}
    else:
        assert resposta.get_json() == {"ok": True}


@pytest.mark.integracao
def test_sem_busca_injetada_o_usuario_e_buscado_no_banco_de_teste():
    app = criar_app_teste()
    with app.test_request_context(headers=cabecalho_usuario("111.222.333-44")):
        assert obter_usuario_atual() == {
            "cpf": CPF_USUARIO,
            "nome": "Maria Souza",
            "tipo": "user",
        }
    with app.test_request_context(headers=cabecalho_usuario(CPF_INEXISTENTE)):
        with pytest.raises(NaoAutenticado):
            obter_usuario_atual()
