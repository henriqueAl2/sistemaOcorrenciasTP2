"""Todo o SQL da parte 3. As funções recebem o cursor (de dicionário) da transação,
obtido com ``get_db_cursor()``.

Nenhuma regra de negócio fica aqui.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Mapping, Optional, Tuple

import mysql.connector
from mysql.connector import errorcode

from .erros import (
    MENSAGEM_JA_ACOMPANHA,
    MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
    MENSAGEM_TIPO_NAO_ENCONTRADO,
    MENSAGEM_USUARIO_NAO_ENCONTRADO,
    Conflito,
    DadosInvalidos,
    NaoEncontrado,
)

#: Cursor de dicionário do ``mysql.connector`` (de ``get_db_cursor()``); nos
#: testes de unidade, um cursor falso.
Cursor = Any

#: Tabelas com ID gerado pela parte 3 e a coluna de ID de cada uma.
#: Nomes de tabela e coluna não podem ser parâmetros ``%s``; por isso a lista fixa.
COLUNAS_DE_ID = {
    "Notificação": "idNotificação",
    "Acompanhamento": "idAcompanhamento",
    "AlertaRegiao": "idAlertaRegiao",
}


def proximo_id(cursor: Cursor, tabela: str) -> int:
    """Próximo ID da tabela: ``COALESCE(MAX(id), 0) + 1``.

    Nenhuma tabela tem ``AUTO_INCREMENT``. Chame esta função na **mesma
    transação** do ``INSERT``: o ``FOR UPDATE`` trava as linhas lidas até o fim
    da transação.

    Risco de concorrência: duas transações simultâneas podem esperar uma pela
    outra (ou cair em deadlock) por causa da trava; se o ``INSERT`` colidir
    mesmo assim, o ``IntegrityError`` de chave duplicada deve virar
    ``Conflito`` (409) no repositório que insere.
    """
    if tabela not in COLUNAS_DE_ID:
        raise ValueError(f"Tabela não permitida para gerar ID: {tabela!r}.")
    coluna = COLUNAS_DE_ID[tabela]
    cursor.execute(
        f"SELECT COALESCE(MAX(`{coluna}`), 0) + 1 AS proximo FROM `{tabela}` FOR UPDATE"
    )
    return int(cursor.fetchone()["proximo"])


def _mensagem_da_constraint(
    erro: mysql.connector.Error, mensagens: Mapping[str, str]
) -> Optional[str]:
    """Mensagem de ``mensagens`` cuja constraint aparece no texto do erro
    (sem diferenciar maiúsculas: ``lower_case_table_names``)."""
    texto = str(erro.msg).lower()
    for constraint, mensagem in mensagens.items():
        if constraint.lower() in texto:
            return mensagem
    return None


def _converter_erro_de_integridade(
    erro: mysql.connector.IntegrityError,
    fks: Mapping[str, str],
    unicos: Optional[Mapping[str, str]] = None,
    fks_de_dados_invalidos: Optional[Mapping[str, str]] = None,
) -> Optional[Exception]:
    """Converte o ``IntegrityError`` do ``INSERT`` em exceção da parte 3.

    - 1062 (chave duplicada) → ``Conflito``, com a mensagem de
      ``unicos`` cujo índice aparece no erro, ou uma mensagem genérica (ID);
    - 1452 (FK sem linha referenciada) → ``NaoEncontrado``, com a
      mensagem de ``fks`` cuja constraint aparece no erro; ou
      ``DadosInvalidos`` (400), se a constraint estiver em
      ``fks_de_dados_invalidos`` (ex.: tipo do alerta).

    Devolve ``None`` para os outros códigos (o erro original deve subir).
    """
    if erro.errno == errorcode.ER_DUP_ENTRY:
        mensagem = _mensagem_da_constraint(erro, unicos or {})
        return Conflito(mensagem or "Registro duplicado; tente novamente.")
    if erro.errno == errorcode.ER_NO_REFERENCED_ROW_2:
        mensagem = _mensagem_da_constraint(erro, fks_de_dados_invalidos or {})
        if mensagem is not None:
            return DadosInvalidos(mensagem)
        mensagem = _mensagem_da_constraint(erro, fks)
        if mensagem is not None:
            return NaoEncontrado(mensagem)
    return None


def _inserir(
    cursor: Cursor,
    sql: str,
    valores: Tuple[Any, ...],
    fks: Mapping[str, str],
    unicos: Optional[Mapping[str, str]] = None,
    fks_de_dados_invalidos: Optional[Mapping[str, str]] = None,
) -> None:
    """Executa o ``INSERT`` parametrizado e converte o ``IntegrityError``
    conhecido em exceção da parte 3 (``_converter_erro_de_integridade``); os
    outros erros sobem como estão."""
    try:
        cursor.execute(sql, valores)
    except mysql.connector.IntegrityError as erro:
        convertido = _converter_erro_de_integridade(erro, fks, unicos, fks_de_dados_invalidos)
        if convertido is None:
            raise
        raise convertido from erro


def buscar_usuario_por_cpf(cursor: Cursor, cpf: str) -> Optional[Dict[str, Any]]:
    """Devolve ``{"cpf", "nome", "tipo"}`` do usuário (CPF no formato ``000.000.000-00``), sem a
    senha, ou ``None`` se ele não existir."""
    cursor.execute(
        "SELECT CPF AS cpf, nome, tipo FROM Usuario WHERE CPF = %s",
        (cpf,),
    )
    return cursor.fetchone()


# ---------------------------------------------------------------------------
# Notificações (tabela `Notificação`; nunca são apagadas)
# ---------------------------------------------------------------------------


#: Constraints de FK da tabela `Notificação` e a mensagem do ``NaoEncontrado``.
FKS_DA_NOTIFICACAO = {
    "fk_Notificação_Usuario1": MENSAGEM_USUARIO_NAO_ENCONTRADO,
    "fk_Notificacao_Ocorrencia1": MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
}


def inserir_notificacao(
    cursor,
    cpf: str,
    mensagem: str,
    data_hora: datetime,
    lida: str,
    id_ocorrencia: Optional[int],
) -> int:
    """Insere uma notificação, com o ID gerado na mesma transação, e devolve o ID.

    ``cpf`` no formato ``000.000.000-00``; ``lida`` é ``'sim'``/``'nao'``; ``id_ocorrencia``
    pode ser ``None`` (coluna NULL). Usuário ou ocorrência inexistente:
    ``NaoEncontrado``; ID duplicado: ``Conflito``.
    """
    novo_id = proximo_id(cursor, "Notificação")
    _inserir(
        cursor,
        "INSERT INTO `Notificação` (`idNotificação`, mensagem, dataHora, lida, "
        "Usuario_CPF, Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)",
        (novo_id, mensagem, data_hora, lida, cpf, id_ocorrencia),
        FKS_DA_NOTIFICACAO,
    )
    return novo_id


#: Colunas da `Notificação` com os nomes usados pela parte 3.
_COLUNAS_NOTIFICACAO = (
    "`idNotificação` AS id, mensagem, dataHora AS data_hora, lida, "
    "Usuario_CPF AS cpf, Ocorrencia_idOcorrencia AS id_ocorrencia"
)


def buscar_notificacao(cursor: Cursor, id_notificacao: int, cpf: str) -> Optional[Dict[str, Any]]:
    """Notificação ``id_notificacao`` do usuário ``cpf``, ou ``None`` se ela não
    existir ou for de outro usuário."""
    cursor.execute(
        f"SELECT {_COLUNAS_NOTIFICACAO} FROM `Notificação` "
        "WHERE `idNotificação` = %s AND Usuario_CPF = %s",
        (id_notificacao, cpf),
    )
    return cursor.fetchone()


def listar_notificacoes(cursor: Cursor, cpf: str) -> List[Dict[str, Any]]:
    """Todas as notificações do usuário ``cpf``. A ordem e o filtro ``lida``
    ficam no serviço."""
    cursor.execute(
        f"SELECT {_COLUNAS_NOTIFICACAO} FROM `Notificação` WHERE Usuario_CPF = %s",
        (cpf,),
    )
    return cursor.fetchall()


#: Notificação não lida: tudo o que não é ``'sim'``, inclusive NULL.
_NAO_LIDA = "(lida IS NULL OR lida <> 'sim')"


def contar_nao_lidas(cursor: Cursor, cpf: str) -> int:
    """Quantas notificações do usuário ``cpf`` não foram lidas."""
    cursor.execute(
        f"SELECT COUNT(*) AS total FROM `Notificação` WHERE Usuario_CPF = %s AND {_NAO_LIDA}",
        (cpf,),
    )
    return int(cursor.fetchone()["total"])


def marcar_notificacao_lida(cursor: Cursor, id_notificacao: int, cpf: str) -> int:
    """Marca como lida a notificação ``id_notificacao`` do usuário ``cpf``.

    Devolve quantas linhas o ``UPDATE`` encontrou (0 se a notificação não
    existir ou for de outro usuário).
    """
    cursor.execute(
        "UPDATE `Notificação` SET lida = 'sim' "
        "WHERE `idNotificação` = %s AND Usuario_CPF = %s",
        (id_notificacao, cpf),
    )
    return cursor.rowcount


def marcar_todas_lidas(cursor: Cursor, cpf: str) -> int:
    """Marca como lidas as notificações pendentes do usuário ``cpf`` e devolve
    quantas foram atualizadas."""
    cursor.execute(
        f"UPDATE `Notificação` SET lida = 'sim' WHERE Usuario_CPF = %s AND {_NAO_LIDA}",
        (cpf,),
    )
    return cursor.rowcount


def ocorrencia_existe(cursor: Cursor, id_ocorrencia: int) -> bool:
    """``True`` se existe a ocorrência ``idOcorrencia`` (único)."""
    cursor.execute(
        "SELECT 1 AS existe FROM Ocorrencia WHERE idOcorrencia = %s LIMIT 1",
        (id_ocorrencia,),
    )
    return cursor.fetchone() is not None


class RepositorioNotificacoes:
    """Liga o serviço de notificações às funções acima, com o cursor de uma
    transação. Tem a mesma interface de ``testes/fakes.NotificacoesFalsas``."""

    def __init__(self, cursor: Cursor) -> None:
        self.cursor = cursor

    def usuario_existe(self, cpf: str) -> bool:
        return buscar_usuario_por_cpf(self.cursor, cpf) is not None

    def ocorrencia_existe(self, id_ocorrencia: int) -> bool:
        return ocorrencia_existe(self.cursor, id_ocorrencia)

    def inserir_notificacao(
        self,
        cpf: str,
        mensagem: str,
        data_hora: datetime,
        lida: str,
        id_ocorrencia: Optional[int],
    ) -> int:
        return inserir_notificacao(self.cursor, cpf, mensagem, data_hora, lida, id_ocorrencia)

    def listar_notificacoes(self, cpf: str) -> List[Dict[str, Any]]:
        return listar_notificacoes(self.cursor, cpf)

    def buscar_notificacao(self, id_notificacao: int, cpf: str) -> Optional[Dict[str, Any]]:
        return buscar_notificacao(self.cursor, id_notificacao, cpf)

    def contar_nao_lidas(self, cpf: str) -> int:
        return contar_nao_lidas(self.cursor, cpf)

    def marcar_notificacao_lida(self, id_notificacao: int, cpf: str) -> int:
        return marcar_notificacao_lida(self.cursor, id_notificacao, cpf)

    def marcar_todas_lidas(self, cpf: str) -> int:
        return marcar_todas_lidas(self.cursor, cpf)


# ---------------------------------------------------------------------------
# Acompanhamentos (tabela `Acompanhamento`)
# ---------------------------------------------------------------------------


#: Constraints de FK da tabela `Acompanhamento` e a mensagem do ``NaoEncontrado``.
FKS_DO_ACOMPANHAMENTO = {
    "fk_Acompanhamento_Usuario1": MENSAGEM_USUARIO_NAO_ENCONTRADO,
    "fk_Acompanhamento_Ocorrencia1": MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
}

#: Índices UNIQUE da tabela `Acompanhamento` e a mensagem do ``Conflito``.
UNICOS_DO_ACOMPANHAMENTO = {
    "uq_Acompanhamento_usuario_ocorrencia": MENSAGEM_JA_ACOMPANHA,
}


def inserir_acompanhamento(cursor: Cursor, cpf: str, id_ocorrencia: int, data_inicio: date) -> int:
    """Insere o acompanhamento, com o ID gerado na mesma transação, e devolve o ID.

    O mesmo par (usuário, ocorrência) é barrado pelo índice UNIQUE e vira
    ``Conflito`` (também numa condição de corrida que escape do serviço).
    Usuário ou ocorrência inexistente: ``NaoEncontrado``.
    """
    novo_id = proximo_id(cursor, "Acompanhamento")
    _inserir(
        cursor,
        "INSERT INTO Acompanhamento (idAcompanhamento, dataInicio, Usuario_CPF, "
        "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s)",
        (novo_id, data_inicio, cpf, id_ocorrencia),
        FKS_DO_ACOMPANHAMENTO,
        unicos=UNICOS_DO_ACOMPANHAMENTO,
    )
    return novo_id


def acompanhamento_existe(cursor: Cursor, cpf: str, id_ocorrencia: int) -> bool:
    """``True`` se o usuário ``cpf`` segue a ocorrência ``id_ocorrencia``."""
    cursor.execute(
        "SELECT 1 AS existe FROM Acompanhamento "
        "WHERE Usuario_CPF = %s AND Ocorrencia_idOcorrencia = %s LIMIT 1",
        (cpf, id_ocorrencia),
    )
    return cursor.fetchone() is not None


def remover_acompanhamento(cursor: Cursor, cpf: str, id_ocorrencia: int) -> int:
    """Remove o vínculo do usuário ``cpf`` com a ocorrência ``id_ocorrencia`` e
    devolve quantas linhas foram removidas (0 se ele não a seguia)."""
    cursor.execute(
        "DELETE FROM Acompanhamento WHERE Usuario_CPF = %s AND Ocorrencia_idOcorrencia = %s",
        (cpf, id_ocorrencia),
    )
    return cursor.rowcount


def listar_acompanhamentos(cursor: Cursor, cpf: str) -> List[Dict[str, Any]]:
    """Acompanhamentos do usuário ``cpf`` com os dados da ocorrência.

    Junta `Ocorrencia`, `tipoOcorrencia` (``tipo`` é o nome do tipo) e `Local`
    (``endereco``). As linhas antigas, com ``Ocorrencia_idOcorrencia`` NULL, ficam
    de fora. A ordem final é do serviço; aqui é só por ``id_acompanhamento``.
    """
    cursor.execute(
        "SELECT a.idAcompanhamento AS id_acompanhamento, "
        "o.idOcorrencia AS id_ocorrencia, t.nome AS tipo, o.descricao, o.status, "
        "l.endereco, a.dataInicio AS data_inicio "
        "FROM Acompanhamento a "
        "JOIN Ocorrencia o ON o.idOcorrencia = a.Ocorrencia_idOcorrencia "
        "JOIN tipoOcorrencia t ON t.idtipoOcorrencia = o.tipoOcorrencia_idtipoOcorrencia "
        "JOIN `Local` l ON l.codigo = o.Local_codigo "
        "WHERE a.Usuario_CPF = %s AND a.Ocorrencia_idOcorrencia IS NOT NULL "
        "ORDER BY a.idAcompanhamento",
        (cpf,),
    )
    return cursor.fetchall()


def listar_seguidores(cursor: Cursor, id_ocorrencia: int) -> List[str]:
    """CPFs de quem segue a ocorrência ``id_ocorrencia``, sem repetição e em
    ordem crescente (lista vazia se ninguém a segue)."""
    cursor.execute(
        "SELECT DISTINCT Usuario_CPF AS cpf FROM Acompanhamento "
        "WHERE Ocorrencia_idOcorrencia = %s ORDER BY Usuario_CPF",
        (id_ocorrencia,),
    )
    return [linha["cpf"] for linha in cursor.fetchall()]


class RepositorioAcompanhamentos:
    """Liga o serviço de acompanhamento (``seguidores.py``) às funções acima, com
    o cursor de uma transação. Tem a mesma interface de
    ``testes/fakes.AcompanhamentosFalsos``."""

    def __init__(self, cursor: Cursor) -> None:
        self.cursor = cursor

    def ocorrencia_existe(self, id_ocorrencia: int) -> bool:
        return ocorrencia_existe(self.cursor, id_ocorrencia)

    def acompanhamento_existe(self, cpf: str, id_ocorrencia: int) -> bool:
        return acompanhamento_existe(self.cursor, cpf, id_ocorrencia)

    def inserir_acompanhamento(self, cpf: str, id_ocorrencia: int, data_inicio: date) -> int:
        return inserir_acompanhamento(self.cursor, cpf, id_ocorrencia, data_inicio)

    def remover_acompanhamento(self, cpf: str, id_ocorrencia: int) -> int:
        return remover_acompanhamento(self.cursor, cpf, id_ocorrencia)

    def listar_acompanhamentos(self, cpf: str) -> List[Dict[str, Any]]:
        return listar_acompanhamentos(self.cursor, cpf)

    def listar_seguidores(self, id_ocorrencia: int) -> List[str]:
        return listar_seguidores(self.cursor, id_ocorrencia)


# ---------------------------------------------------------------------------
# Status das ocorrências (tabela `Ocorrencia`; a parte 3 só altera `status`)
# ---------------------------------------------------------------------------


_SELECT_STATUS = "SELECT idOcorrencia AS id, status FROM Ocorrencia WHERE idOcorrencia = %s"


def buscar_status_da_ocorrencia(cursor: Cursor, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
    """``{"id", "status"}`` da ocorrência (o status como está no banco, até
    NULL), ou ``None`` se ela não existir."""
    cursor.execute(_SELECT_STATUS, (id_ocorrencia,))
    return cursor.fetchone()


def buscar_status_para_atualizar(cursor: Cursor, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
    """Como ``buscar_status_da_ocorrencia``, mas trava a linha (``FOR UPDATE``)
    até o fim da transação.

    Use na mudança de status: uma segunda mudança simultânea na mesma
    ocorrência espera a primeira terminar e então lê o status já alterado, em
    vez de validar a transição a partir do status antigo.
    """
    cursor.execute(f"{_SELECT_STATUS} FOR UPDATE", (id_ocorrencia,))
    return cursor.fetchone()


def atualizar_status_da_ocorrencia(cursor: Cursor, id_ocorrencia: int, status: str) -> int:
    """Grava o novo status da ocorrência (só a coluna ``status``) e devolve
    quantas linhas mudaram (0 se ela não existir)."""
    cursor.execute(
        "UPDATE Ocorrencia SET status = %s WHERE idOcorrencia = %s",
        (status, id_ocorrencia),
    )
    return cursor.rowcount


class RepositorioStatus:
    """Liga o serviço de status (``status.py``) às funções acima, com o cursor
    de uma transação. Tem a mesma interface de ``testes/fakes.StatusFalsos``."""

    def __init__(self, cursor: Cursor) -> None:
        self.cursor = cursor

    def buscar_status(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        return buscar_status_da_ocorrencia(self.cursor, id_ocorrencia)

    def buscar_status_para_atualizar(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        return buscar_status_para_atualizar(self.cursor, id_ocorrencia)

    def atualizar_status(self, id_ocorrencia: int, status: str) -> int:
        return atualizar_status_da_ocorrencia(self.cursor, id_ocorrencia, status)


# ---------------------------------------------------------------------------
# Alertas por região (tabela `AlertaRegiao`, HU4)
# ---------------------------------------------------------------------------


#: FK do dono do alerta e a mensagem do ``NaoEncontrado``.
FKS_DO_ALERTA = {"fk_AlertaRegiao_Usuario1": MENSAGEM_USUARIO_NAO_ENCONTRADO}
#: FK do tipo do alerta: tipo inexistente é dado inválido (400).
FKS_DE_DADOS_INVALIDOS_DO_ALERTA = {
    "fk_AlertaRegiao_tipoOcorrencia1": MENSAGEM_TIPO_NAO_ENCONTRADO,
}


def inserir_alerta(
    cursor, cpf: str, latitude: str, longitude: str, raio_km: int, id_tipo: Optional[int]
) -> int:
    """Insere o alerta, com o ID gerado na mesma transação, e devolve o ID.

    ``latitude`` e ``longitude`` vêm como texto, e o MySQL as converte para as
    colunas DECIMAL; ``id_tipo`` ``None`` grava NULL (todos os tipos). Usuário
    inexistente: ``NaoEncontrado``; tipo inexistente: ``DadosInvalidos``; ID
    duplicado: ``Conflito``.
    """
    novo_id = proximo_id(cursor, "AlertaRegiao")
    _inserir(
        cursor,
        "INSERT INTO AlertaRegiao (idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, "
        "Usuario_CPF, tipoOcorrencia_idtipoOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)",
        (novo_id, latitude, longitude, raio_km, cpf, id_tipo),
        FKS_DO_ALERTA,
        fks_de_dados_invalidos=FKS_DE_DADOS_INVALIDOS_DO_ALERTA,
    )
    return novo_id


def tipo_existe(cursor: Cursor, id_tipo: int) -> bool:
    """``True`` se existe o tipo de ocorrência ``idtipoOcorrencia``."""
    cursor.execute(
        "SELECT 1 AS existe FROM tipoOcorrencia WHERE idtipoOcorrencia = %s LIMIT 1",
        (id_tipo,),
    )
    return cursor.fetchone() is not None


#: Colunas de `AlertaRegiao` com os nomes usados pela parte 3 (coordenadas em DECIMAL).
_COLUNAS_ALERTA = (
    "idAlertaRegiao AS id, Usuario_CPF AS cpf, latitudeCentro AS latitude, "
    "longitudeCentro AS longitude, raioKM AS raio_km, tipoOcorrencia_idtipoOcorrencia AS id_tipo"
)


def listar_alertas(cursor: Cursor, cpf: str) -> List[Dict[str, Any]]:
    """Alertas do usuário ``cpf``, como estão no banco. A ordem final é do serviço."""
    cursor.execute(
        f"SELECT {_COLUNAS_ALERTA} FROM AlertaRegiao WHERE Usuario_CPF = %s "
        "ORDER BY idAlertaRegiao",
        (cpf,),
    )
    return cursor.fetchall()


def remover_alerta(cursor: Cursor, id_alerta: int, cpf: str) -> int:
    """Remove o alerta ``id_alerta`` do usuário ``cpf`` e devolve quantas linhas
    foram removidas (0 se ele não existir ou for de outro usuário)."""
    cursor.execute(
        "DELETE FROM AlertaRegiao WHERE idAlertaRegiao = %s AND Usuario_CPF = %s",
        (id_alerta, cpf),
    )
    return cursor.rowcount


def buscar_ocorrencia_com_local(cursor: Cursor, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
    """``{"id", "cpf_autor", "id_tipo", "latitude", "longitude"}`` da ocorrência,
    com as coordenadas (``Decimal``) do seu `Local`, ou ``None`` se ela não existir.

    ``LEFT JOIN``: sem `Local`, as coordenadas vêm ``None`` (e são ignoradas).
    """
    cursor.execute(
        "SELECT o.idOcorrencia AS id, o.Usuario_CPF AS cpf_autor, "
        "o.tipoOcorrencia_idtipoOcorrencia AS id_tipo, l.latitude, l.longitude "
        "FROM Ocorrencia o LEFT JOIN `Local` l ON l.codigo = o.Local_codigo "
        "WHERE o.idOcorrencia = %s",
        (id_ocorrencia,),
    )
    return cursor.fetchone()


def listar_todos_os_alertas(cursor: Cursor) -> List[Dict[str, Any]]:
    """Todos os alertas, de todos os usuários, como estão no banco. Quais se
    aplicam a uma ocorrência (tipo, distância, autor) é regra do serviço."""
    cursor.execute(f"SELECT {_COLUNAS_ALERTA} FROM AlertaRegiao ORDER BY idAlertaRegiao")
    return cursor.fetchall()


class RepositorioAlertas:
    """Liga o serviço de alertas por região (``alertas_regiao.py``) às funções
    acima, com o cursor de uma transação. Tem a mesma interface de
    ``testes/fakes.AlertasFalsos``."""

    def __init__(self, cursor: Cursor) -> None:
        self.cursor = cursor

    def tipo_existe(self, id_tipo: int) -> bool:
        return tipo_existe(self.cursor, id_tipo)

    def inserir_alerta(
        self, cpf: str, latitude: str, longitude: str, raio_km: int, id_tipo: Optional[int]
    ) -> int:
        return inserir_alerta(self.cursor, cpf, latitude, longitude, raio_km, id_tipo)

    def listar_alertas(self, cpf: str) -> List[Dict[str, Any]]:
        return listar_alertas(self.cursor, cpf)

    def remover_alerta(self, id_alerta: int, cpf: str) -> int:
        return remover_alerta(self.cursor, id_alerta, cpf)

    def buscar_ocorrencia_com_local(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        return buscar_ocorrencia_com_local(self.cursor, id_ocorrencia)

    def listar_todos_os_alertas(self) -> List[Dict[str, Any]]:
        return listar_todos_os_alertas(self.cursor)
