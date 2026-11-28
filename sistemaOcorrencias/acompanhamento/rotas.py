"""Rotas da parte 3 (Blueprint ``acompanhamento``, prefixo ``/api``).

Rotas finas: leem a entrada, chamam o serviço e convertem o resultado em JSON.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Callable, Iterator, TypeVar

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from . import alertas_regiao, notificacoes, seguidores, status
from ._dependencias import get_db_cursor
from .conversores import (
    acompanhamento_para_json,
    alerta_para_json,
    consulta_de_status_para_json,
    dados_de_alerta_do_corpo,
    filtro_lida_da_query,
    inicio_de_acompanhamento_para_json,
    mudanca_de_status_para_json,
    notificacao_para_json,
    novo_status_do_corpo,
)
from .erros import registrar_tratamentos_de_erro
from .repositorios import (
    RepositorioAcompanhamentos,
    RepositorioAlertas,
    RepositorioNotificacoes,
    RepositorioStatus,
)
from .usuario_atual import exigir_admin, obter_usuario_atual

NOME_BLUEPRINT = "acompanhamento"
PREFIXO_URL = "/api"

Repositorio = TypeVar("Repositorio")


@contextmanager
def _repositorio(
    classe: Callable[[Any], Repositorio], commit: bool = False
) -> Iterator[Repositorio]:
    """Repositório ``classe(cursor)`` ligado a uma transação (``commit`` só ao gravar)."""
    with get_db_cursor(commit=commit) as cursor:
        yield classe(cursor)


def _registrar_rotas_de_notificacoes(blueprint: Blueprint) -> None:
    """Rotas de notificações do usuário identificado.

    Ordem das verificações: usuário (401), filtro (400), existência (404).
    """

    @blueprint.get("/notificacoes")
    def listar_notificacoes() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        lida = filtro_lida_da_query(request.args.get("lida"))
        with _repositorio(RepositorioNotificacoes) as repo:
            lista = notificacoes.listar_notificacoes(repo, usuario["cpf"], lida=lida)
        return jsonify([notificacao_para_json(notificacao) for notificacao in lista])

    @blueprint.get("/notificacoes/nao-lidas/total")
    def total_de_nao_lidas() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioNotificacoes) as repo:
            total = notificacoes.contar_nao_lidas(repo, usuario["cpf"])
        return jsonify({"total": total})

    @blueprint.patch("/notificacoes/<int:id_notificacao>/lida")
    def marcar_notificacao_como_lida(id_notificacao: int) -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioNotificacoes, commit=True) as repo:
            notificacao = notificacoes.marcar_como_lida(repo, usuario["cpf"], id_notificacao)
        return jsonify(notificacao_para_json(notificacao))

    @blueprint.patch("/notificacoes/lidas")
    def marcar_todas_como_lidas() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioNotificacoes, commit=True) as repo:
            atualizadas = notificacoes.marcar_todas_como_lidas(repo, usuario["cpf"])
        return jsonify({"atualizadas": atualizadas})


def _registrar_rotas_de_acompanhamento(blueprint: Blueprint) -> None:
    """Rotas de acompanhamento de ocorrências do usuário identificado (HU3).

    O ``<id>`` é o ``idOcorrencia`` inteiro. Ordem das verificações:
    usuário (401), ocorrência ou acompanhamento (404), já segue (409).
    """

    @blueprint.post("/ocorrencias/<int:id_ocorrencia>/acompanhamento")
    def seguir_ocorrencia(id_ocorrencia: int) -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAcompanhamentos, commit=True) as repo:
            resultado = seguidores.seguir(repo, usuario["cpf"], id_ocorrencia)
        return jsonify(inicio_de_acompanhamento_para_json(resultado)), 201

    @blueprint.delete("/ocorrencias/<int:id_ocorrencia>/acompanhamento")
    def deixar_de_seguir_ocorrencia(id_ocorrencia: int) -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAcompanhamentos, commit=True) as repo:
            seguidores.deixar_de_seguir(repo, usuario["cpf"], id_ocorrencia)
        return "", 204

    @blueprint.get("/ocorrencias/<int:id_ocorrencia>/acompanhamento")
    def consultar_acompanhamento(id_ocorrencia: int) -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAcompanhamentos) as repo:
            acompanhando = seguidores.esta_acompanhando(repo, usuario["cpf"], id_ocorrencia)
        return jsonify({"acompanhando": acompanhando})

    @blueprint.get("/acompanhamentos")
    def listar_acompanhamentos() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAcompanhamentos) as repo:
            lista = seguidores.listar_acompanhamentos(repo, usuario["cpf"])
        return jsonify([acompanhamento_para_json(item) for item in lista])


def _registrar_rotas_de_status(blueprint: Blueprint) -> None:
    """Rotas de status de ocorrência (HU3). O ``<id>`` é o
    ``idOcorrencia`` inteiro.

    A consulta é pública. A mudança exige o administrador; ordem das
    verificações: administrador (403), corpo e status (400), ocorrência
    (404), transição (409).
    """

    @blueprint.get("/ocorrencias/<int:id_ocorrencia>/status")
    def consultar_status(id_ocorrencia: int) -> ResponseReturnValue:
        with _repositorio(RepositorioStatus) as repo:
            resultado = status.consultar_status(repo, id_ocorrencia)
        return jsonify(consulta_de_status_para_json(resultado))

    @blueprint.patch("/ocorrencias/<int:id_ocorrencia>/status")
    def alterar_status(id_ocorrencia: int) -> ResponseReturnValue:
        exigir_admin()
        novo_status = novo_status_do_corpo(request.get_json(silent=True))
        # Uma única transação: status + notificações confirmados juntos, ou nada.
        with get_db_cursor(commit=True) as cursor:
            resultado = status.alterar_status_com_cursor(cursor, id_ocorrencia, novo_status)
        return jsonify(mudanca_de_status_para_json(resultado))


def _registrar_rotas_de_alertas(blueprint: Blueprint) -> None:
    """Rotas de alertas por região do usuário identificado (HU4).

    Ordem das verificações: usuário (401), corpo e dados (400), alerta
    (404).
    """

    @blueprint.post("/alertas-regiao")
    def criar_alerta() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        dados = dados_de_alerta_do_corpo(request.get_json(silent=True))
        with _repositorio(RepositorioAlertas, commit=True) as repo:
            alerta = alertas_regiao.criar_alerta(repo, usuario["cpf"], **dados)
        return jsonify(alerta_para_json(alerta)), 201

    @blueprint.get("/alertas-regiao")
    def listar_alertas() -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAlertas) as repo:
            lista = alertas_regiao.listar_alertas(repo, usuario["cpf"])
        return jsonify([alerta_para_json(alerta) for alerta in lista])

    @blueprint.delete("/alertas-regiao/<int:id_alerta>")
    def remover_alerta(id_alerta: int) -> ResponseReturnValue:
        usuario = obter_usuario_atual()
        with _repositorio(RepositorioAlertas, commit=True) as repo:
            alertas_regiao.remover_alerta(repo, usuario["cpf"], id_alerta)
        return "", 204


def criar_blueprint() -> Blueprint:
    """Cria um Blueprint novo da parte 3, pronto para ser registrado em um app."""
    blueprint = Blueprint(NOME_BLUEPRINT, __name__, url_prefix=PREFIXO_URL)
    registrar_tratamentos_de_erro(blueprint)
    _registrar_rotas_de_notificacoes(blueprint)
    _registrar_rotas_de_acompanhamento(blueprint)
    _registrar_rotas_de_status(blueprint)
    _registrar_rotas_de_alertas(blueprint)
    return blueprint
