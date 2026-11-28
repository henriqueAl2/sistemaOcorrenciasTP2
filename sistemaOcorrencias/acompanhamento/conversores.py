"""Conversões entre o banco, o domínio e o JSON."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any, Dict, Optional

from ._dependencias import CPF
from .erros import MENSAGEM_CORPO_NAO_E_OBJETO_JSON, DadosInvalidos

_ONZE_DIGITOS = re.compile(r"[0-9]{11}")
LIMITE_LATITUDE = 90.0
LIMITE_LONGITUDE = 180.0


def _formatar_cpf(digitos: str) -> str:
    """Formata 11 dígitos como ``000.000.000-00``."""
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def normalizar_cpf(valor: object) -> str:
    """Aceita ``"00000000000"`` ou ``"000.000.000-00"`` e devolve 11 dígitos.

    O resultado é validado com o domínio ``CPF``. Lança ``DadosInvalidos``.
    """
    if not isinstance(valor, str):
        raise DadosInvalidos("CPF inválido.")
    digitos = valor.replace(".", "").replace("-", "") if len(valor) == 14 else valor
    if not _ONZE_DIGITOS.fullmatch(digitos):
        raise DadosInvalidos("CPF inválido.")
    formatado = valor if len(valor) == 14 else _formatar_cpf(digitos)
    try:
        CPF(formatado)
    except ValueError as erro:
        raise DadosInvalidos("CPF inválido.") from erro
    return digitos


def eh_inteiro(valor: object) -> bool:
    """``True`` se ``valor`` é um inteiro JSON: ``int``, mas não ``bool``."""
    return isinstance(valor, int) and not isinstance(valor, bool)


def lida_para_bool(valor: object) -> bool:
    """Converte o ``lida`` do banco para ``bool``: só ``'sim'`` é ``True``.

    ``NULL`` conta como não lida.
    """
    return valor == "sim"


def bool_para_lida(valor: bool) -> str:
    """Converte ``bool`` para o ``lida`` do banco (``'sim'``/``'nao'``)."""
    return "sim" if valor else "nao"


def _coordenada_do_banco(texto: object, limite: float) -> Optional[float]:
    """Converte uma coordenada gravada como texto para ``float``.

    Devolve ``None`` se o texto for inválido, não finito ou estiver fora de
    ``[-limite, limite]``.
    """
    try:
        coordenada = float(texto)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not math.isfinite(coordenada) or not -limite <= coordenada <= limite:
        return None
    return coordenada


def latitude_do_banco(texto: object) -> Optional[float]:
    """Latitude do banco como ``float`` de -90 a 90, ou ``None`` se inválida."""
    return _coordenada_do_banco(texto, LIMITE_LATITUDE)


def longitude_do_banco(texto: object) -> Optional[float]:
    """Longitude do banco como ``float`` de -180 a 180, ou ``None`` se inválida."""
    return _coordenada_do_banco(texto, LIMITE_LONGITUDE)


def data_para_iso(valor: Optional[date]) -> Optional[str]:
    """``date`` → ``"2026-11-13"``; ``None`` continua ``None``."""
    return None if valor is None else valor.isoformat()


def data_hora_para_iso(valor: Optional[datetime]) -> Optional[str]:
    """``datetime`` → ``"2026-11-13T09:30:00"`` (segundos); ``None`` continua ``None``."""
    return None if valor is None else valor.isoformat(timespec="seconds")


def notificacao_para_json(notificacao: Dict[str, Any]) -> Dict[str, Any]:
    """Notificação do serviço → JSON: ``id``, ``mensagem``, ``data_hora`` (ISO
    8601), ``lida`` (booleano) e ``id_ocorrencia``."""
    return {
        "id": notificacao["id"],
        "mensagem": notificacao["mensagem"],
        "data_hora": data_hora_para_iso(notificacao["data_hora"]),
        "lida": bool(notificacao["lida"]),
        "id_ocorrencia": notificacao["id_ocorrencia"],
    }


_FILTRO_LIDA = {"true": True, "false": False}


def filtro_lida_da_query(valor: Optional[str]) -> Optional[bool]:
    """Lê o filtro ``?lida=``: ausente → ``None``; ``"true"``/``"false"``
    (exatamente assim) → ``bool``. Qualquer outro valor: ``DadosInvalidos``."""
    if valor is None:
        return None
    if valor not in _FILTRO_LIDA:
        raise DadosInvalidos("Filtro lida inválido: use true ou false.")
    return _FILTRO_LIDA[valor]


#: Status de uma ocorrência sem status gravado.
STATUS_INICIAL = "Aberta"


def status_do_banco(valor: Optional[str]) -> str:
    """Status como a parte 3 o mostra: ``NULL``, vazio ou só espaços → ``"Aberta"``.
    Os outros valores, inclusive os desconhecidos, ficam como
    estão: a validação das transições é do serviço de status."""
    if valor is None or not valor.strip():
        return STATUS_INICIAL
    return valor


def acompanhamento_para_json(item: Dict[str, Any]) -> Dict[str, Any]:
    """Item da listagem de acompanhamentos → JSON: ``id_ocorrencia``, ``tipo``,
    ``descricao``, ``status``, ``endereco`` e ``data_inicio`` (ISO 8601)."""
    return {
        "id_ocorrencia": item["id_ocorrencia"],
        "tipo": item["tipo"],
        "descricao": item["descricao"],
        "status": item["status"],
        "endereco": item["endereco"],
        "data_inicio": data_para_iso(item["data_inicio"]),
    }


def inicio_de_acompanhamento_para_json(resultado: Dict[str, Any]) -> Dict[str, Any]:
    """Resultado de ``seguidores.seguir`` → JSON: ``id_ocorrencia`` e
    ``data_inicio`` (ISO 8601)."""
    return {
        "id_ocorrencia": resultado["id_ocorrencia"],
        "data_inicio": data_para_iso(resultado["data_inicio"]),
    }


def consulta_de_status_para_json(resultado: Dict[str, Any]) -> Dict[str, Any]:
    """Resultado de ``status.consultar_status`` → JSON: ``id``, ``status`` e
    ``proximos_status`` (lista, vazia nos status finais)."""
    return {
        "id": resultado["id"],
        "status": resultado["status"],
        "proximos_status": list(resultado["proximos_status"]),
    }


def mudanca_de_status_para_json(resultado: Dict[str, Any]) -> Dict[str, Any]:
    """Resultado de ``status.alterar_status`` → JSON: ``id``,
    ``status_anterior`` e ``status``."""
    return {
        "id": resultado["id"],
        "status_anterior": resultado["status_anterior"],
        "status": resultado["status"],
    }


def _objeto_json(corpo: object) -> Dict[str, Any]:
    """Devolve ``corpo`` se for um objeto JSON (dicionário); senão,
    ``DadosInvalidos``. ``corpo`` é o resultado de ``request.get_json(silent=True)``."""
    if not isinstance(corpo, dict):
        raise DadosInvalidos(MENSAGEM_CORPO_NAO_E_OBJETO_JSON)
    return corpo


def novo_status_do_corpo(corpo: object) -> object:
    """Lê o ``status`` do corpo JSON do ``PATCH /api/ocorrencias/<id>/status``.

    ``corpo`` é o resultado de ``request.get_json(silent=True)``. Se não for um
    objeto JSON (dicionário) ou não tiver a chave ``status``: ``DadosInvalidos``.
    As outras chaves são ignoradas. O valor é validado pelo serviço de status.
    """
    objeto = _objeto_json(corpo)
    if "status" not in objeto:
        raise DadosInvalidos("Informe o campo status.")
    return objeto["status"]


#: Chaves do corpo do ``POST /api/alertas-regiao``.
CHAVES_DO_ALERTA = ("latitude", "longitude", "raio_km", "id_tipo")


def dados_de_alerta_do_corpo(corpo: object) -> Dict[str, object]:
    """Lê ``latitude``, ``longitude``, ``raio_km`` e ``id_tipo`` do corpo JSON do
    ``POST /api/alertas-regiao``.

    ``corpo`` é o resultado de ``request.get_json(silent=True)``. Se não for um
    objeto JSON (dicionário): ``DadosInvalidos``. Chave ausente vira ``None``
    (``id_tipo`` ausente = todos os tipos); as outras chaves são ignoradas. Os
    valores são validados pelo serviço de alertas.
    """
    objeto = _objeto_json(corpo)
    return {chave: objeto.get(chave) for chave in CHAVES_DO_ALERTA}


#: Chaves do alerta no JSON das respostas; o CPF do dono não aparece.
CHAVES_DO_ALERTA_NO_JSON = ("id", "latitude", "longitude", "raio_km", "id_tipo")


def alerta_para_json(alerta: Dict[str, Any]) -> Dict[str, Any]:
    """Alerta do serviço → JSON: ``id``, ``latitude`` e ``longitude`` (número ou
    ``null``), ``raio_km`` e ``id_tipo`` (``null`` = todos os tipos)."""
    return {chave: alerta[chave] for chave in CHAVES_DO_ALERTA_NO_JSON}
