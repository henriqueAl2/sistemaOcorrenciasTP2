"""Serviço de alertas por região.

Distância (haversine), validação, criar/listar/remover alertas e a notificação
de uma nova ocorrência. O serviço não conhece o Flask: recebe o repositório por
injeção (``repositorios.RepositorioAlertas`` em produção, ``fakes`` nos testes).
Os CPFs chegam já normalizados (``000.000.000-00``), como ``obter_usuario_atual`` os
devolve. ``notificar_nova_ocorrencia`` é a função pública que o registro de ocorrências deve chamar.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Dict, List, Optional, cast

from ._dependencias import get_db_cursor
from .conversores import (
    LIMITE_LATITUDE,
    LIMITE_LONGITUDE,
    eh_inteiro,
    latitude_do_banco,
    longitude_do_banco,
)
from .erros import (
    MENSAGEM_ID_OCORRENCIA_INVALIDO,
    MENSAGEM_OCORRENCIA_NAO_ENCONTRADA,
    MENSAGEM_TIPO_NAO_ENCONTRADO,
    DadosInvalidos,
    NaoEncontrado,
)
from .notificacoes import Notificar, mensagem_nova_ocorrencia, notificador_com_cursor
from .repositorios import Cursor, RepositorioAlertas

#: Raio da Terra usado na fórmula de haversine.
RAIO_DA_TERRA_KM = 6371.0
#: Faixa do ``raio_km`` de um alerta.
RAIO_MINIMO_KM = 1
RAIO_MAXIMO_KM = 50

MENSAGEM_LATITUDE_INVALIDA = "Latitude inválida: informe um número de -90 a 90."
MENSAGEM_LONGITUDE_INVALIDA = "Longitude inválida: informe um número de -180 a 180."
MENSAGEM_RAIO_INVALIDO = "Raio inválido: informe um número inteiro de 1 a 50 (km)."
MENSAGEM_TIPO_INVALIDO = "id_tipo inválido: informe o número inteiro de um tipo de ocorrência."
MENSAGEM_ALERTA_NAO_ENCONTRADO = "Alerta não encontrado."


def distancia_km(
    latitude_1: float, longitude_1: float, latitude_2: float, longitude_2: float
) -> float:
    """Distância entre dois pontos, em km, pela fórmula de haversine (graus decimais)."""
    fi_1, fi_2 = math.radians(latitude_1), math.radians(latitude_2)
    delta_fi = fi_2 - fi_1
    delta_lambda = math.radians(longitude_2 - longitude_1)
    a = (
        math.sin(delta_fi / 2) ** 2
        + math.cos(fi_1) * math.cos(fi_2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * RAIO_DA_TERRA_KM * math.asin(math.sqrt(a))


def _validar_coordenada(valor: object, limite: float, mensagem: str) -> float:
    """Coordenada como ``float``: só números JSON (não ``bool`` nem texto),
    finitos e em ``[-limite, limite]``. Senão, ``DadosInvalidos(mensagem)``."""
    if not isinstance(valor, (int, float)) or isinstance(valor, bool):
        raise DadosInvalidos(mensagem)
    try:
        coordenada = float(valor)
    except OverflowError as erro:  # inteiro grande demais para float
        raise DadosInvalidos(mensagem) from erro
    if not math.isfinite(coordenada) or not -limite <= coordenada <= limite:
        raise DadosInvalidos(mensagem)
    return coordenada


def validar_latitude(valor: object) -> float:
    """Latitude do alerta como ``float``: número JSON finito de -90 a 90."""
    return _validar_coordenada(valor, LIMITE_LATITUDE, MENSAGEM_LATITUDE_INVALIDA)


def validar_longitude(valor: object) -> float:
    """Longitude do alerta como ``float``: número JSON finito de -180 a 180."""
    return _validar_coordenada(valor, LIMITE_LONGITUDE, MENSAGEM_LONGITUDE_INVALIDA)


def validar_raio_km(valor: object) -> int:
    """Raio do alerta, em km: inteiro JSON de 1 a 50 (``bool`` e ``float``,
    mesmo ``5.0``, são rejeitados)."""
    if not eh_inteiro(valor):
        raise DadosInvalidos(MENSAGEM_RAIO_INVALIDO)
    raio = cast(int, valor)
    if not RAIO_MINIMO_KM <= raio <= RAIO_MAXIMO_KM:
        raise DadosInvalidos(MENSAGEM_RAIO_INVALIDO)
    return raio


def validar_id_tipo(repo: Any, valor: object) -> Optional[int]:
    """Tipo de ocorrência do alerta: ``None`` vale "todos os tipos".

    Se informado, precisa ser um inteiro JSON (não ``bool`` nem ``float``) de
    um tipo existente; senão, ``DadosInvalidos`` (400). O banco só é
    consultado para um inteiro.
    """
    if valor is None:
        return None
    if not eh_inteiro(valor):
        raise DadosInvalidos(MENSAGEM_TIPO_INVALIDO)
    if not repo.tipo_existe(valor):
        raise DadosInvalidos(MENSAGEM_TIPO_NAO_ENCONTRADO)
    return cast(int, valor)


def criar_alerta(
    repo: Any,
    cpf: str,
    latitude: object,
    longitude: object,
    raio_km: object,
    id_tipo: object = None,
) -> Dict[str, Any]:
    """Cria o alerta do usuário (CPF no formato ``000.000.000-00``) e o devolve:
    ``{"id", "latitude", "longitude", "raio_km", "id_tipo"}``.

    As coordenadas são enviadas ao banco com ``str(valor)`` (colunas DECIMAL) e
    devolvidas como ``float``. ``id_tipo`` ``None`` vale "todos os tipos". Ordem
    das verificações (todas ``DadosInvalidos``): latitude,
    longitude, raio e tipo (o único que consulta o banco). Se der erro, nada é
    gravado.
    """
    latitude_valida = validar_latitude(latitude)
    longitude_valida = validar_longitude(longitude)
    raio_valido = validar_raio_km(raio_km)
    tipo_valido = validar_id_tipo(repo, id_tipo)
    id_alerta = repo.inserir_alerta(cpf, str(latitude), str(longitude), raio_valido, tipo_valido)
    return {
        "id": id_alerta,
        "latitude": latitude_valida,
        "longitude": longitude_valida,
        "raio_km": raio_valido,
        "id_tipo": tipo_valido,
    }


def listar_alertas(repo: Any, cpf: str) -> List[Dict[str, Any]]:
    """Alertas do usuário (CPF no formato ``000.000.000-00``), em ordem crescente de ``id``.

    Cada um tem ``id``, ``latitude`` e ``longitude`` (``float``, ou ``None`` se o
    texto do banco for inválido), ``raio_km`` e ``id_tipo`` (``None`` = todos).
    """
    linhas = sorted(repo.listar_alertas(cpf), key=lambda linha: linha["id"])
    return [
        {
            "id": linha["id"],
            "latitude": latitude_do_banco(linha["latitude"]),
            "longitude": longitude_do_banco(linha["longitude"]),
            "raio_km": linha["raio_km"],
            "id_tipo": linha["id_tipo"],
        }
        for linha in linhas
    ]


def remover_alerta(repo: Any, cpf: str, id_alerta: int) -> None:
    """Remove o alerta ``id_alerta`` do usuário (CPF no formato ``000.000.000-00``).

    O alerta de outro usuário gera o mesmo ``NaoEncontrado`` do inexistente,
    e nada é removido.
    """
    if repo.remover_alerta(id_alerta, cpf) == 0:
        raise NaoEncontrado(MENSAGEM_ALERTA_NAO_ENCONTRADO)


def _alerta_se_aplica(
    alerta: Dict[str, Any], ocorrencia: Dict[str, Any], latitude: float, longitude: float
) -> bool:
    """``True`` se o alerta vale para a ocorrência no ponto (``latitude``, ``longitude``).

    Regras: o dono do alerta não é o autor da ocorrência; o tipo do
    alerta é NULL ou igual ao da ocorrência; e a distância entre o centro do
    alerta e o ponto é ``<=`` ao raio. Um alerta com coordenadas inválidas no
    banco ou sem raio não se aplica (é ignorado, sem erro).
    """
    if alerta["cpf"] == ocorrencia["cpf_autor"]:
        return False
    if alerta["id_tipo"] is not None and alerta["id_tipo"] != ocorrencia["id_tipo"]:
        return False
    latitude_centro = latitude_do_banco(alerta["latitude"])
    longitude_centro = longitude_do_banco(alerta["longitude"])
    raio_km = alerta["raio_km"]
    if latitude_centro is None or longitude_centro is None or raio_km is None:
        return False
    return distancia_km(latitude_centro, longitude_centro, latitude, longitude) <= raio_km


def notificar_alertas_da_regiao(repo: Any, id_ocorrencia: int, notificar: Notificar) -> int:
    """Notifica quem tem um alerta que se aplica à nova ocorrência e devolve
    quantas notificações foram criadas.

    ``notificar(cpf, mensagem, id_ocorrencia)`` grava uma notificação; em
    produção, com o cursor da mesma transação do ``repo``
    (``notificar_nova_ocorrencia_com_cursor``). Cada usuário recebe **uma**
    notificação, ``mensagem_nova_ocorrencia(id)``, mesmo que vários alertas dele
    se apliquem; os CPFs são notificados em ordem crescente. Ocorrência
    inexistente: ``NaoEncontrado``. Se as coordenadas do `Local` forem
    inválidas, ninguém é notificado e a função devolve 0, sem erro.
    ``id_ocorrencia`` que não é ``int`` (inclusive ``bool``): ``DadosInvalidos``,
    antes de consultar o repositório.
    """
    if not eh_inteiro(id_ocorrencia):
        raise DadosInvalidos(MENSAGEM_ID_OCORRENCIA_INVALIDO)
    ocorrencia = repo.buscar_ocorrencia_com_local(id_ocorrencia)
    if ocorrencia is None:
        raise NaoEncontrado(MENSAGEM_OCORRENCIA_NAO_ENCONTRADA)
    latitude = latitude_do_banco(ocorrencia["latitude"])
    longitude = longitude_do_banco(ocorrencia["longitude"])
    if latitude is None or longitude is None:
        return 0
    destinatarios = {
        alerta["cpf"]
        for alerta in repo.listar_todos_os_alertas()
        if _alerta_se_aplica(alerta, ocorrencia, latitude, longitude)
    }
    mensagem = mensagem_nova_ocorrencia(id_ocorrencia)
    for cpf in sorted(destinatarios):
        notificar(cpf, mensagem, id_ocorrencia)
    return len(destinatarios)


def notificar_nova_ocorrencia_com_cursor(
    cursor: Cursor, id_ocorrencia: int, agora: Optional[datetime] = None
) -> int:
    """Versão interna de ``notificar_nova_ocorrencia``: usa o ``cursor`` de uma
    transação já aberta, sem confirmar nada, e devolve quantas notificações
    foram criadas.

    A busca da ocorrência e dos alertas (``RepositorioAlertas``) e as
    notificações (``notificacoes.notificador_com_cursor``) usam o mesmo
    cursor: quem abriu a transação confirma tudo junto, ou o rollback desfaz
    tudo. ``agora`` é a data e hora das notificações (injetável; sem ele, vale a
    hora atual).
    """
    return notificar_alertas_da_regiao(
        RepositorioAlertas(cursor), id_ocorrencia, notificador_com_cursor(cursor, agora)
    )


def notificar_nova_ocorrencia(id_ocorrencia: int) -> int:
    """Notifica quem tem alerta na região da nova ocorrência, numa transação
    própria, e devolve quantas notificações foram criadas.

    Para o registro de ocorrências chamar **depois** de gravar e confirmar a ocorrência
    Regras: tipo do alerta NULL ou
    igual, distância haversine ``<=`` raio, o autor não é notificado, uma
    notificação por usuário e coordenadas inválidas ignoradas. Erros (nada é
    gravado): ``DadosInvalidos`` (``id_ocorrencia`` não é ``int``) e
    ``NaoEncontrado`` (ocorrência inexistente). Falha de banco sobe como
    ``mysql.connector.Error``/``ConnectionError``.
    """
    with get_db_cursor(commit=True) as cursor:
        return notificar_nova_ocorrencia_com_cursor(cursor, id_ocorrencia)
