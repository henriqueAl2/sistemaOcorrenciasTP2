"""Repositórios falsos, em memória, para os testes de unidade da parte 3.

Começam mínimos e crescem nas próximas etapas.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional

from ..erros import Conflito


class UsuariosFalsos:
    """Busca de usuários em memória, com a mesma resposta de
    ``repositorios.buscar_usuario_por_cpf`` (mas sem cursor)."""

    def __init__(self, usuarios: Iterable[Dict[str, Any]] = ()) -> None:
        self._usuarios = {usuario["cpf"]: dict(usuario) for usuario in usuarios}
        self.cpfs_buscados = []

    def buscar_usuario_por_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        self.cpfs_buscados.append(cpf)
        usuario = self._usuarios.get(cpf)
        return dict(usuario) if usuario is not None else None


class NotificacoesFalsas:
    """Repositório de notificações em memória, com a mesma interface de
    ``repositorios.RepositorioNotificacoes`` (sem cursor).

    As linhas ficam como o banco as devolve: ``lida`` vale ``'sim'``, ``'nao'``
    ou ``None``, e ``data_hora`` pode ser ``None``.
    """

    def __init__(
        self,
        usuarios: Iterable[str] = (),
        ocorrencias: Iterable[int] = (),
        notificacoes: Iterable[Dict[str, Any]] = (),
    ) -> None:
        self.usuarios = set(usuarios)
        self.ocorrencias = set(ocorrencias)
        self.linhas: List[Dict[str, Any]] = [dict(linha) for linha in notificacoes]

    def usuario_existe(self, cpf: str) -> bool:
        return cpf in self.usuarios

    def ocorrencia_existe(self, id_ocorrencia: int) -> bool:
        return id_ocorrencia in self.ocorrencias

    def inserir_notificacao(
        self,
        cpf: str,
        mensagem: str,
        data_hora: Any,
        lida: str,
        id_ocorrencia: Optional[int],
    ) -> int:
        novo_id = max((linha["id"] for linha in self.linhas), default=0) + 1
        self.linhas.append(
            {
                "id": novo_id,
                "mensagem": mensagem,
                "data_hora": data_hora,
                "lida": lida,
                "cpf": cpf,
                "id_ocorrencia": id_ocorrencia,
            }
        )
        return novo_id

    def listar_notificacoes(self, cpf: str) -> List[Dict[str, Any]]:
        # Ordem propositalmente "de banco" (por id crescente): ordenar é do serviço.
        ordenadas = sorted(self.linhas, key=lambda linha: linha["id"])
        return [dict(linha) for linha in ordenadas if linha["cpf"] == cpf]

    def buscar_notificacao(self, id_notificacao: int, cpf: str) -> Optional[Dict[str, Any]]:
        for linha in self.linhas:
            if linha["id"] == id_notificacao and linha["cpf"] == cpf:
                return dict(linha)
        return None

    def contar_nao_lidas(self, cpf: str) -> int:
        return sum(1 for linha in self.linhas if linha["cpf"] == cpf and linha["lida"] != "sim")

    def marcar_notificacao_lida(self, id_notificacao: int, cpf: str) -> int:
        alteradas = 0
        for linha in self.linhas:
            if linha["id"] == id_notificacao and linha["cpf"] == cpf:
                linha["lida"] = "sim"
                alteradas += 1
        return alteradas

    def marcar_todas_lidas(self, cpf: str) -> int:
        alteradas = 0
        for linha in self.linhas:
            if linha["cpf"] == cpf and linha["lida"] != "sim":
                linha["lida"] = "sim"
                alteradas += 1
        return alteradas


class AcompanhamentosFalsos:
    """Repositório de acompanhamentos em memória, com a mesma interface de
    ``repositorios.RepositorioAcompanhamentos`` (sem cursor).

    ``ocorrencias`` mapeia ``idOcorrencia`` para os dados que o JOIN devolve
    (``tipo``, ``descricao``, ``status`` e ``endereco``). ``acompanhamentos``
    são linhas como no banco: ``id``, ``cpf``, ``id_ocorrencia`` (``None`` nas
    linhas antigas) e ``data_inicio``. Como o índice UNIQUE do banco, o mesmo
    par (CPF, ocorrência) é recusado com ``Conflito``.
    """

    def __init__(
        self,
        ocorrencias: Optional[Mapping[int, Dict[str, Any]]] = None,
        acompanhamentos: Iterable[Dict[str, Any]] = (),
    ) -> None:
        self.ocorrencias = {id_: dict(dados) for id_, dados in (ocorrencias or {}).items()}
        self.linhas: List[Dict[str, Any]] = [dict(linha) for linha in acompanhamentos]

    def ocorrencia_existe(self, id_ocorrencia: int) -> bool:
        return id_ocorrencia in self.ocorrencias

    def acompanhamento_existe(self, cpf: str, id_ocorrencia: int) -> bool:
        return any(
            linha["cpf"] == cpf and linha["id_ocorrencia"] == id_ocorrencia
            for linha in self.linhas
        )

    def inserir_acompanhamento(self, cpf: str, id_ocorrencia: int, data_inicio: Any) -> int:
        if self.acompanhamento_existe(cpf, id_ocorrencia):
            raise Conflito("Você já acompanha esta ocorrência.")
        novo_id = max((linha["id"] for linha in self.linhas), default=0) + 1
        self.linhas.append(
            {"id": novo_id, "cpf": cpf, "id_ocorrencia": id_ocorrencia, "data_inicio": data_inicio}
        )
        return novo_id

    def remover_acompanhamento(self, cpf: str, id_ocorrencia: int) -> int:
        antes = len(self.linhas)
        self.linhas = [
            linha for linha in self.linhas
            if not (linha["cpf"] == cpf and linha["id_ocorrencia"] == id_ocorrencia)
        ]
        return antes - len(self.linhas)

    def listar_acompanhamentos(self, cpf: str) -> List[Dict[str, Any]]:
        # Ordem propositalmente "de banco" (por id crescente): ordenar é do serviço.
        resultado = []
        for linha in sorted(self.linhas, key=lambda linha: linha["id"]):
            dados = self.ocorrencias.get(linha["id_ocorrencia"])
            if linha["cpf"] != cpf or linha["id_ocorrencia"] is None or dados is None:
                continue
            resultado.append(
                {
                    "id_acompanhamento": linha["id"],
                    "id_ocorrencia": linha["id_ocorrencia"],
                    "tipo": dados.get("tipo"),
                    "descricao": dados.get("descricao"),
                    "status": dados.get("status"),
                    "endereco": dados.get("endereco"),
                    "data_inicio": linha["data_inicio"],
                }
            )
        return resultado

    def listar_seguidores(self, id_ocorrencia: int) -> List[str]:
        return sorted(
            {linha["cpf"] for linha in self.linhas if linha["id_ocorrencia"] == id_ocorrencia}
        )


class StatusFalsos:
    """Status das ocorrências em memória, com a mesma interface de
    ``repositorios.RepositorioStatus`` (sem cursor).

    ``ocorrencias`` mapeia ``idOcorrencia`` para o status como no banco (pode
    ser ``None``, vazio ou um valor desconhecido). ``atualizacoes`` registra
    cada ``(id, status)`` gravado, para os testes conferirem que nada mudou.
    """

    def __init__(self, ocorrencias: Optional[Mapping[int, Optional[str]]] = None) -> None:
        self.status: Dict[int, Optional[str]] = dict(ocorrencias or {})
        self.atualizacoes: List[tuple] = []

    def buscar_status(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        if id_ocorrencia not in self.status:
            return None
        return {"id": id_ocorrencia, "status": self.status[id_ocorrencia]}

    def buscar_status_para_atualizar(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        # No banco, a linha fica travada (FOR UPDATE) até o fim da transação.
        return self.buscar_status(id_ocorrencia)

    def atualizar_status(self, id_ocorrencia: int, status: str) -> int:
        if id_ocorrencia not in self.status:
            return 0
        self.status[id_ocorrencia] = status
        self.atualizacoes.append((id_ocorrencia, status))
        return 1


class AlertasFalsos:
    """Alertas por região em memória, com a mesma interface de
    ``repositorios.RepositorioAlertas`` (sem cursor).

    ``tipos`` são os ``idtipoOcorrencia`` existentes. ``alertas`` são linhas
    como o banco as devolve: ``id``, ``cpf``, ``latitude`` e ``longitude`` (texto ou
    ``Decimal``, podem ser inválidas ou ``None``), ``raio_km`` e ``id_tipo`` (``None`` =
    todos os tipos). ``ocorrencias`` mapeia ``idOcorrencia`` para o que o JOIN
    com `Local` devolve: ``cpf_autor``, ``id_tipo``, ``latitude`` e
    ``longitude`` (texto ou ``Decimal``). ``tipos_consultados`` registra cada consulta de
    tipo, para os testes conferirem a ordem das verificações.
    """

    def __init__(
        self,
        tipos: Iterable[int] = (),
        alertas: Iterable[Dict[str, Any]] = (),
        ocorrencias: Optional[Mapping[int, Dict[str, Any]]] = None,
    ) -> None:
        self.tipos = set(tipos)
        self.linhas: List[Dict[str, Any]] = [dict(linha) for linha in alertas]
        self.ocorrencias = {id_: dict(dados) for id_, dados in (ocorrencias or {}).items()}
        self.tipos_consultados: List[Any] = []

    def tipo_existe(self, id_tipo: int) -> bool:
        self.tipos_consultados.append(id_tipo)
        return id_tipo in self.tipos

    def inserir_alerta(
        self, cpf: str, latitude: str, longitude: str, raio_km: int, id_tipo: Optional[int]
    ) -> int:
        novo_id = max((linha["id"] for linha in self.linhas), default=0) + 1
        self.linhas.append(
            {"id": novo_id, "cpf": cpf, "latitude": latitude, "longitude": longitude,
             "raio_km": raio_km, "id_tipo": id_tipo}
        )
        return novo_id

    def listar_alertas(self, cpf: str) -> List[Dict[str, Any]]:
        # Ordem propositalmente "de banco" (por id decrescente): ordenar é do serviço.
        ordenadas = sorted(self.linhas, key=lambda linha: linha["id"], reverse=True)
        return [dict(linha) for linha in ordenadas if linha["cpf"] == cpf]

    def remover_alerta(self, id_alerta: int, cpf: str) -> int:
        antes = len(self.linhas)
        self.linhas = [
            linha for linha in self.linhas if not (linha["id"] == id_alerta and linha["cpf"] == cpf)
        ]
        return antes - len(self.linhas)

    def buscar_ocorrencia_com_local(self, id_ocorrencia: int) -> Optional[Dict[str, Any]]:
        dados = self.ocorrencias.get(id_ocorrencia)
        return None if dados is None else {"id": id_ocorrencia, **dados}

    def listar_todos_os_alertas(self) -> List[Dict[str, Any]]:
        return [dict(linha) for linha in sorted(self.linhas, key=lambda linha: linha["id"])]
