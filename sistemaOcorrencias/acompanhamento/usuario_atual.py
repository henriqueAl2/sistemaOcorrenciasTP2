"""Identificação de quem chama a API.

Só este módulo sabe como o usuário é identificado.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from flask import request, session

from . import repositorios
from ._dependencias import get_db_cursor
from .conversores import normalizar_cpf
from .erros import DadosInvalidos, NaoAutenticado, SemPermissao

BuscarUsuario = Callable[[str], Optional[Dict[str, Any]]]

CABECALHO_CPF = "X-Usuario-CPF"
MENSAGEM_NAO_IDENTIFICADO = "Usuário não identificado."
MENSAGEM_SEM_PERMISSAO = "Acesso restrito ao administrador."
#: Dados do usuário expostos à parte 3. A senha nunca sai deste módulo.
CAMPOS_DO_USUARIO = ("cpf", "nome", "tipo")


def buscar_usuario_no_banco(cpf: str) -> Optional[Dict[str, Any]]:
    """Busca padrão: consulta o usuário no banco, em uma transação só de leitura."""
    with get_db_cursor() as cursor:
        return repositorios.buscar_usuario_por_cpf(cursor, cpf)


def obter_usuario_atual(
    buscar_usuario: Optional[BuscarUsuario] = None,
) -> Dict[str, Any]:
    """Devolve ``{"cpf", "nome", "tipo"}`` do usuário que chama a API.

    Identificação **provisória**, pelo cabeçalho ``X-Usuario-CPF`` (11 dígitos
    ou ``000.000.000-00``). Lança ``NaoAutenticado`` (401) se o cabeçalho
    faltar, for inválido ou o usuário não existir. ``buscar_usuario(cpf)``
    recebe o CPF no formato ``000.000.000-00`` e devolve o usuário ou ``None``; se não for
    informada, usa ``buscar_usuario_no_banco``.
    """
    if buscar_usuario is None:
        buscar_usuario = buscar_usuario_no_banco
    cabecalho = request.headers.get(CABECALHO_CPF)
    if cabecalho is None:
        raise NaoAutenticado(MENSAGEM_NAO_IDENTIFICADO)
    try:
        cpf = normalizar_cpf(cabecalho)
    except DadosInvalidos as erro:
        raise NaoAutenticado(MENSAGEM_NAO_IDENTIFICADO) from erro
    usuario = buscar_usuario(cpf)
    if usuario is None:
        raise NaoAutenticado(MENSAGEM_NAO_IDENTIFICADO)
    return {campo: usuario.get(campo) for campo in CAMPOS_DO_USUARIO}


def exigir_admin() -> None:
    """Lança ``SemPermissao`` (403) se a sessão não for de administrador.

    O administrador é quem tem ``session["is_admin"] is True``, gravado pelo
    login de administrador. O cabeçalho ``X-Usuario-CPF`` e o ``tipo`` do usuário
    não concedem acesso de administrador.
    """
    if session.get("is_admin") is not True:
        raise SemPermissao(MENSAGEM_SEM_PERMISSAO)
