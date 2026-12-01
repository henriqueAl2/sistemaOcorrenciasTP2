"""Serviço de notificações da parte 3.

Não conhece o Flask nem o banco: recebe o repositório por injeção
(``repositorios.RepositorioNotificacoes`` em produção, ``fakes`` nos testes).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from ._dependencias import TextoCurto, get_db_cursor
from .conversores import bool_para_lida, eh_inteiro, lida_para_bool, normalizar_cpf
from .erros import (
    MENSAGEM_ID_OCORRENCIA_INVALIDO,
    MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
    MENSAGEM_USUARIO_NAO_ENCONTRADO,
    DadosInvalidos,
    NaoEncontrado,
)
from .repositorios import Cursor, RepositorioNotificacoes

#: Notificação como o serviço devolve: ``id``, ``mensagem``, ``data_hora``
#: (``datetime`` ou ``None``), ``lida`` (``bool``) e ``id_ocorrencia``.
Notificacao = Dict[str, Any]

#: ``notificar(cpf, mensagem, id_ocorrencia)``: grava uma notificação. É injetada
#: nos serviços de status e de alertas (``notificador_com_cursor`` em produção).
Notificar = Callable[[str, str, int], Any]


MENSAGEM_NOTIFICACAO_NAO_ENCONTRADA = "Notificação não encontrada."
MODELO_MUDANCA_STATUS = "Ocorrência {id} mudou para {status}"
MODELO_NOVA_OCORRENCIA = "Nova ocorrência {id} na sua região"


def mensagem_mudanca_status(id_ocorrencia: int, status: str) -> str:
    """Mensagem da mudança de status (HU3)."""
    return MODELO_MUDANCA_STATUS.format(id=id_ocorrencia, status=status)


def mensagem_nova_ocorrencia(id_ocorrencia: int) -> str:
    """Mensagem do alerta por região (HU4)."""
    return MODELO_NOVA_OCORRENCIA.format(id=id_ocorrencia)


def validar_mensagem(mensagem: object) -> str:
    """Devolve a mensagem se ela passar no domínio ``TextoCurto``.

    Lança ``DadosInvalidos`` se não for texto ou não passar no domínio.
    """
    try:
        return str(TextoCurto(mensagem))  # type: ignore[arg-type]
    except ValueError as erro:
        raise DadosInvalidos(
            "Mensagem inválida: use de 1 a 45 letras, dígitos, vírgulas, pontos e espaços."
        ) from erro


def _validar_id_ocorrencia(id_ocorrencia: object) -> None:
    """Lança ``DadosInvalidos`` se ``id_ocorrencia`` não for ``None`` nem ``int``."""
    if id_ocorrencia is not None and not eh_inteiro(id_ocorrencia):
        raise DadosInvalidos(MENSAGEM_ID_OCORRENCIA_INVALIDO)


def registrar_notificacao(
    repo: Any,
    cpf: object,
    mensagem: object,
    id_ocorrencia: Optional[int] = None,
    agora: Optional[datetime] = None,
) -> Notificacao:
    """Grava uma notificação não lida e a devolve.

    ``cpf`` aceita 11 dígitos ou ``000.000.000-00``. ``agora`` é injetável; sem
    ele, vale a hora atual sem microssegundos. Ordem das verificações:
    mensagem, CPF e ``id_ocorrencia`` (``DadosInvalidos``); depois usuário e
    ocorrência (``NaoEncontrado``).
    """
    mensagem = validar_mensagem(mensagem)
    cpf = normalizar_cpf(cpf)
    _validar_id_ocorrencia(id_ocorrencia)
    if not repo.usuario_existe(cpf):
        raise NaoEncontrado(MENSAGEM_USUARIO_NAO_ENCONTRADO)
    if id_ocorrencia is not None and not repo.ocorrencia_existe(id_ocorrencia):
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    if agora is None:
        # DATETIME sem fração: o MySQL arredondaria os microssegundos.
        agora = datetime.now().replace(microsecond=0)
    id_notificacao = repo.inserir_notificacao(
        cpf, mensagem, agora, bool_para_lida(False), id_ocorrencia
    )
    return {
        "id": id_notificacao,
        "mensagem": mensagem,
        "data_hora": agora,
        "lida": False,
        "id_ocorrencia": id_ocorrencia,
    }


def _da_linha(linha: Dict[str, Any]) -> Notificacao:
    """Converte a linha do repositório na notificação do serviço."""
    return {
        "id": linha["id"],
        "mensagem": linha["mensagem"],
        "data_hora": linha["data_hora"],
        "lida": lida_para_bool(linha["lida"]),
        "id_ocorrencia": linha["id_ocorrencia"],
    }


def _chave_de_ordem(linha: Dict[str, Any]) -> Tuple[bool, datetime, int]:
    """Chave para ordenar em ordem decrescente: com data antes de sem data,
    data mais recente antes, id maior antes."""
    data_hora = linha["data_hora"]
    return (data_hora is not None, data_hora or datetime.min, linha["id"])


def listar_notificacoes(repo: Any, cpf: str, lida: Optional[bool] = None) -> List[Notificacao]:
    """Notificações do usuário (CPF no formato ``000.000.000-00``), das mais recentes para as
    mais antigas. No empate, o id maior vem antes; ``data_hora`` NULL vai para
    o fim. ``lida=True``/``False`` filtra; ``lida`` NULL conta como não
    lida."""
    linhas = sorted(repo.listar_notificacoes(cpf), key=_chave_de_ordem, reverse=True)
    lista = [_da_linha(linha) for linha in linhas]
    if lida is None:
        return lista
    return [notificacao for notificacao in lista if notificacao["lida"] is lida]


def contar_nao_lidas(repo: Any, cpf: str) -> int:
    """Quantas notificações do usuário não foram lidas (``lida`` NULL conta)."""
    return int(repo.contar_nao_lidas(cpf))


def marcar_como_lida(repo: Any, cpf: str, id_notificacao: int) -> Notificacao:
    """Marca como lida uma notificação do usuário e a devolve.

    Marcar de novo uma já lida não é erro. A notificação de outro usuário
    gera o mesmo ``NaoEncontrado`` da inexistente.
    """
    if repo.buscar_notificacao(id_notificacao, cpf) is None:
        raise NaoEncontrado(MENSAGEM_NOTIFICACAO_NAO_ENCONTRADA)
    repo.marcar_notificacao_lida(id_notificacao, cpf)
    return _da_linha(repo.buscar_notificacao(id_notificacao, cpf))


def marcar_todas_como_lidas(repo: Any, cpf: str) -> int:
    """Marca como lidas as notificações pendentes do usuário e devolve quantas
    foram atualizadas."""
    return int(repo.marcar_todas_lidas(cpf))


# ---------------------------------------------------------------------------
# Funções públicas para as outras partes
# ---------------------------------------------------------------------------


def criar_notificacao_com_cursor(
    cursor: Cursor,
    cpf: object,
    mensagem: object,
    id_ocorrencia: Optional[int] = None,
    agora: Optional[datetime] = None,
) -> Notificacao:
    """Versão interna de ``criar_notificacao``: grava usando o ``cursor`` de uma
    transação já aberta, sem confirmar nada. Use dentro de outras operações
    (ex.: mudança de status) para tudo ficar em uma única transação."""
    return registrar_notificacao(
        RepositorioNotificacoes(cursor), cpf, mensagem, id_ocorrencia, agora=agora
    )


def notificador_com_cursor(cursor: Cursor, agora: Optional[datetime] = None) -> Notificar:
    """``notificar(cpf, mensagem, id_ocorrencia)`` que grava com
    ``criar_notificacao_com_cursor`` no ``cursor`` recebido, com a data e hora
    ``agora`` (sem ele, a hora atual). Usada pela mudança de status e pelo
    alerta por região, para as notificações ficarem na mesma transação."""

    def notificar(cpf: str, mensagem: str, id_ocorrencia: int) -> Notificacao:
        return criar_notificacao_com_cursor(cursor, cpf, mensagem, id_ocorrencia, agora=agora)

    return notificar


def criar_notificacao(
    cpf: object, mensagem: object, id_ocorrencia: Optional[int] = None
) -> Notificacao:
    """Cria uma notificação para o usuário ``cpf`` em uma transação própria.

    Para as outras partes do sistema. ``cpf`` aceita 11 dígitos ou
    ``000.000.000-00``; ``mensagem`` precisa passar no ``TextoCurto``.
    Erros: ``DadosInvalidos`` (mensagem, CPF ou ``id_ocorrencia`` inválidos) e
    ``NaoEncontrado`` (usuário ou ocorrência inexistente). Se der erro, nada é
    gravado.
    """
    with get_db_cursor(commit=True) as cursor:
        return criar_notificacao_com_cursor(cursor, cpf, mensagem, id_ocorrencia)
