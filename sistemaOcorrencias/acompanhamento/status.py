"""Serviço de status de ocorrência (HU3)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import seguidores
from .conversores import STATUS_OFICIAIS, status_do_banco
from .erros import MENSAGEM_OCORRENCIA_NAO_ENCONTRADA, Conflito, DadosInvalidos, NaoEncontrado
from .notificacoes import Notificar, mensagem_mudanca_status, notificador_com_cursor
from .repositorios import Cursor, RepositorioStatus

#: Status válidos, exatamente assim (com acento e maiúsculas).
STATUS_VALIDOS: Tuple[str, ...] = STATUS_OFICIAIS

#: Transições permitidas. ``Resolvida`` e ``Cancelada`` são finais.
TRANSICOES: Dict[str, Tuple[str, ...]] = {
    "Aberta": ("Em análise", "Cancelada"),
    "Em análise": ("Em andamento", "Cancelada"),
    "Em andamento": ("Resolvida", "Cancelada"),
    "Resolvida": (),
    "Cancelada": (),
}

MENSAGEM_STATUS_INVALIDO = (
    "Status inválido: use Aberta, Em análise, Em andamento, Resolvida ou Cancelada."
)


def proximos_status(atual: Optional[str]) -> List[str]:
    """Status para os quais a ocorrência pode mudar.

    ``NULL``, vazio ou só espaços valem ``"Aberta"``, e variações de um status
    oficial (maiúsculas, espaços, falta de acento) valem o status oficial. Um
    status desconhecido gera ``Conflito`` (409).
    """
    atual = status_do_banco(atual)
    if atual not in TRANSICOES:
        raise Conflito(f"Status atual da ocorrência é desconhecido: {atual}.")
    return list(TRANSICOES[atual])


def validar_novo_status(novo: object) -> str:
    """Devolve ``novo`` se for exatamente um dos 5 status válidos.

    Qualquer outro valor (outro texto, minúsculas, espaços, ``None``, número)
    gera ``DadosInvalidos`` (400).
    """
    if not isinstance(novo, str) or novo not in STATUS_VALIDOS:
        raise DadosInvalidos(MENSAGEM_STATUS_INVALIDO)
    return novo


def validar_transicao(atual: Optional[str], novo: object) -> None:
    """Confere se a ocorrência pode mudar de ``atual`` para ``novo``.

    ``atual`` é o status do banco (``NULL`` ou vazio vale ``"Aberta"``). Ordem
    das verificações: ``novo`` fora da lista gera ``DadosInvalidos``
    (400); depois, ``Conflito`` (409) se ``atual`` for desconhecido, se ``novo``
    for igual a ``atual`` ou se a transição não estiver na tabela de transições.
    """
    novo = validar_novo_status(novo)
    permitidos = proximos_status(atual)
    atual = status_do_banco(atual)
    if novo == atual:
        raise Conflito(f"A ocorrência já está com o status {atual}.")
    if novo not in permitidos:
        raise Conflito(f"Transição não permitida: de {atual} para {novo}.")


def alterar_status(
    repo: Any,
    id_ocorrencia: int,
    novo_status: object,
    listar_seguidores: Callable[[int], List[str]],
    notificar: Notificar,
) -> Dict[str, Any]:
    """Muda o status da ocorrência e notifica cada seguidor; devolve
    ``{"id", "status_anterior", "status"}``.

    ``listar_seguidores(id)`` devolve os CPFs de quem segue a ocorrência, e
    ``notificar(cpf, mensagem, id_ocorrencia)`` grava uma notificação; em
    produção, ambos usam o cursor da mesma transação do ``repo``
    (``alterar_status_com_cursor``). ``status_anterior`` é o status como a parte
    3 o mostra (``NULL`` ou vazio vira ``"Aberta"``).

    Ordem das verificações: novo status inválido (``DadosInvalidos``),
    ocorrência inexistente (``NaoEncontrado``), transição recusada
    (``Conflito``). Em qualquer erro, nada é gravado e ninguém é notificado.
    """
    novo_status = validar_novo_status(novo_status)
    linha = repo.buscar_status_para_atualizar(id_ocorrencia)
    if linha is None:
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    validar_transicao(linha["status"], novo_status)
    anterior = status_do_banco(linha["status"])
    repo.atualizar_status(id_ocorrencia, novo_status)
    mensagem = mensagem_mudanca_status(id_ocorrencia, novo_status)
    for cpf in listar_seguidores(id_ocorrencia):
        notificar(cpf, mensagem, id_ocorrencia)
    return {"id": id_ocorrencia, "status_anterior": anterior, "status": novo_status}


def consultar_status(repo: Any, id_ocorrencia: int) -> Dict[str, Any]:
    """Devolve ``{"id", "status", "proximos_status"}`` da ocorrência.

    ``NULL`` ou vazio aparece como ``"Aberta"``. Ocorrência inexistente:
    ``NaoEncontrado``; status desconhecido no banco: ``Conflito``.
    """
    linha = repo.buscar_status(id_ocorrencia)
    if linha is None:
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    return {
        "id": id_ocorrencia,
        "status": status_do_banco(linha["status"]),
        "proximos_status": proximos_status(linha["status"]),
    }


def alterar_status_com_cursor(
    cursor: Cursor, id_ocorrencia: int, novo_status: object, agora: Optional[datetime] = None
) -> Dict[str, Any]:
    """``alterar_status`` dentro da transação já aberta do ``cursor``, sem
    confirmar nada.

    A mudança de status, a busca dos seguidores
    (``seguidores.listar_seguidores``) e as notificações
    (``notificacoes.notificador_com_cursor``) usam o mesmo cursor: quem
    abriu a transação com ``get_db_cursor(commit=True)`` confirma tudo junto, ou
    o rollback desfaz tudo se algo falhar. ``agora`` é a data e hora das
    notificações (injetável; sem ele, vale a hora atual).
    """
    return alterar_status(
        RepositorioStatus(cursor),
        id_ocorrencia,
        novo_status,
        listar_seguidores=lambda id_: seguidores.listar_seguidores(cursor, id_),
        notificar=notificador_com_cursor(cursor, agora),
    )
