"""Serviço de acompanhamento de ocorrências (HU3).

Não conhece o Flask nem o banco: recebe o repositório por injeção
(``repositorios.RepositorioAcompanhamentos`` em produção, ``fakes`` nos testes).
Os CPFs chegam já normalizados (``000.000.000-00``), como ``obter_usuario_atual`` os
devolve.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .conversores import status_do_banco
from .erros import (
    MENSAGEM_JA_ACOMPANHA,
    MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
    Conflito,
    NaoEncontrado,
)
from .repositorios import Cursor, RepositorioAcompanhamentos

MENSAGEM_NAO_ACOMPANHA = "Você não acompanha esta ocorrência."


def seguir(
    repo: Any, cpf: str, id_ocorrencia: int, hoje: Optional[date] = None
) -> Dict[str, Any]:
    """Passa a seguir a ocorrência e devolve ``{"id_ocorrencia", "data_inicio"}``.

    ``hoje`` é injetável; sem ele, vale ``date.today()``. Ordem das verificações:
    ocorrência inexistente (``NaoEncontrado``), já segue (``Conflito``).
    Seguir a própria ocorrência ou uma com status final é permitido.
    """
    if not repo.ocorrencia_existe(id_ocorrencia):
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    if repo.acompanhamento_existe(cpf, id_ocorrencia):
        raise Conflito(MENSAGEM_JA_ACOMPANHA)
    if hoje is None:
        hoje = date.today()
    repo.inserir_acompanhamento(cpf, id_ocorrencia, hoje)
    return {"id_ocorrencia": id_ocorrencia, "data_inicio": hoje}


def deixar_de_seguir(repo: Any, cpf: str, id_ocorrencia: int) -> None:
    """Deixa de seguir a ocorrência: remove só o vínculo deste usuário com ela.

    Se o usuário não a segue (inclusive se ela não existe): ``NaoEncontrado``.
    """
    if repo.remover_acompanhamento(cpf, id_ocorrencia) == 0:
        raise NaoEncontrado(MENSAGEM_NAO_ACOMPANHA)


def esta_acompanhando(repo: Any, cpf: str, id_ocorrencia: int) -> bool:
    """``True`` se o usuário segue a ocorrência; ``NaoEncontrado`` se ela não existe."""
    if not repo.ocorrencia_existe(id_ocorrencia):
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    return bool(repo.acompanhamento_existe(cpf, id_ocorrencia))


def _item_da_linha(linha: Dict[str, Any]) -> Dict[str, Any]:
    """Converte a linha do repositório no item da listagem."""
    return {
        "id_ocorrencia": linha["id_ocorrencia"],
        "tipo": linha["tipo"],
        "descricao": linha["descricao"],
        "status": status_do_banco(linha["status"]),
        "endereco": linha["endereco"],
        "data_inicio": linha["data_inicio"],
    }


def _chave_de_ordem(linha: Dict[str, Any]) -> Tuple[bool, date, int]:
    """Chave para ordenar em ordem decrescente: com data antes de sem data, data
    mais recente antes e, na mesma data, o acompanhamento mais novo (id maior)."""
    data_inicio = linha["data_inicio"]
    return (data_inicio is not None, data_inicio or date.min, linha["id_acompanhamento"])


def listar_acompanhamentos(repo: Any, cpf: str) -> List[Dict[str, Any]]:
    """Ocorrências que o usuário (CPF no formato ``000.000.000-00``) segue, da ``data_inicio``
    mais recente para a mais antiga.

    Cada item tem ``id_ocorrencia``, ``tipo`` (nome do ``tipoOcorrencia``),
    ``descricao``, ``status`` (``NULL`` ou vazio vira ``"Aberta"``), ``endereco``
    e ``data_inicio`` (``date``). As linhas antigas sem ocorrência não vêm do
    repositório.
    """
    linhas = sorted(repo.listar_acompanhamentos(cpf), key=_chave_de_ordem, reverse=True)
    return [_item_da_linha(linha) for linha in linhas]


def seguidores_de(repo: Any, id_ocorrencia: int) -> List[str]:
    """CPFs (``000.000.000-00``) de quem segue a ocorrência, sem repetição e em ordem
    crescente; lista vazia se ninguém a segue."""
    return list(repo.listar_seguidores(id_ocorrencia))


# ---------------------------------------------------------------------------
# Função interna para outras operações da parte 3 (mudança de status)
# ---------------------------------------------------------------------------


def listar_seguidores(cursor: Cursor, id_ocorrencia: int) -> List[str]:
    """CPFs de quem segue a ocorrência, sem repetição (lista vazia se ninguém).

    Usa o ``cursor`` de uma transação já aberta, sem confirmar nada, para a
    mudança de status e as notificações ficarem na mesma transação.
    """
    return seguidores_de(RepositorioAcompanhamentos(cursor), id_ocorrencia)
