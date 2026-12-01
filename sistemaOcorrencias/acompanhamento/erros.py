"""Exceções da parte 3 e tratamentos de erro do Blueprint."""

from __future__ import annotations

from typing import Tuple

import mysql.connector
from flask import Blueprint, Response, current_app, jsonify

# Mensagens usadas em mais de um módulo da parte 3 (um único texto para cada).
MENSAGEM_BANCO_INDISPONIVEL = "Banco de dados indisponível."
MENSAGEM_CORPO_NAO_E_OBJETO_JSON = "O corpo da requisição deve ser um objeto JSON."
MENSAGEM_OCORRENCIA_NAO_ENCONTRADA = "Ocorrência não encontrada."
MENSAGEM_USUARIO_NAO_ENCONTRADO = "Usuário não encontrado."
MENSAGEM_TIPO_NAO_ENCONTRADO = "Tipo de ocorrência não encontrado."
MENSAGEM_ID_OCORRENCIA_INVALIDO = "id_ocorrencia deve ser um número inteiro."
MENSAGEM_JA_ACOMPANHA = "Você já acompanha esta ocorrência."


class ErroParte3(Exception):
    """Base das exceções da parte 3; ``codigo`` é o status HTTP da resposta."""

    codigo: int = 500


class DadosInvalidos(ErroParte3):
    """Dados inválidos ou corpo que não é JSON (400)."""

    codigo = 400


class NaoAutenticado(ErroParte3):
    """Usuário não identificado (401)."""

    codigo = 401


class SemPermissao(ErroParte3):
    """Não é administrador (403)."""

    codigo = 403


class NaoEncontrado(ErroParte3):
    """Não encontrado, inclusive recurso de outro usuário (404)."""

    codigo = 404


class Conflito(ErroParte3):
    """Conflito com o estado atual (409)."""

    codigo = 409


def registrar_tratamentos_de_erro(blueprint: Blueprint) -> None:
    """Registra no Blueprint os tratamentos que respondem ``{"erro": ...}``."""

    @blueprint.errorhandler(ErroParte3)
    def _tratar_erro_da_parte3(erro: ErroParte3) -> Tuple[Response, int]:
        return jsonify({"erro": str(erro)}), erro.codigo

    def _tratar_erro_de_banco(erro: Exception) -> Tuple[Response, int]:
        # O detalhe (com o stack trace) vai só para o log, nunca para a resposta.
        current_app.logger.exception(
            "Parte 3: falha ao acessar o banco de dados.", exc_info=erro
        )
        return jsonify({"erro": MENSAGEM_BANCO_INDISPONIVEL}), 503

    # database.py converte a falha de conexão em ConnectionError (builtin).
    for excecao in (mysql.connector.Error, ConnectionError):
        blueprint.register_error_handler(excecao, _tratar_erro_de_banco)
