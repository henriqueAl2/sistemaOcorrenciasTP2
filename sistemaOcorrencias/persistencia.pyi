"""Módulo de definição (contrato externo) da camada de persistência MySQL."""
from typing import Any
from mysql.connector.abstracts import MySQLConnectionAbstract

from dominios import (
    CPF,
    Data,
    Email,
    Senha,
    TextoCurto,
    TextoLongo,
    TipoNotificacao,
    TipoUsuario,
)
from entidades import (
    Acompanhamento,
    Alerta,
    AlertaRegiao,
    Local,
    Notificacao,
    Ocorrencia,
    Pesquisa,
    TipoOcorrencia,
    Usuario,
)


class ConexaoMySQL:
    """
    Gerenciador de conexão com o banco de dados MySQL (`sistemaOcorrencias`).

    Especificação Externa:
    - Encapsula as credenciais de conexão e disponibiliza conexões ativas.
    - Permite inicializar as tabelas a partir de `BancoDados/scriptSistema.sql`.
    """

    def __init__(self, config: dict[str, Any]) -> None: ...
    def conectar(self) -> MySQLConnectionAbstract: ...
    def executar_script_sql(self, caminho_script: str) -> None: ...


class UsuarioRepositorio:
    """
    Repositório CRUD para a tabela `Usuario` (PK: `CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(self, usuario: Usuario) -> None: ...
    def buscar_por_cpf(self, cpf: CPF) -> Usuario | None: ...
    def listar_todos(self) -> list[Usuario]: ...
    def atualizar(self, usuario: Usuario) -> bool: ...
    def deletar(self, cpf: CPF) -> bool: ...


class LocalRepositorio:
    """
    Repositório CRUD para a tabela `Local` (PK: `codigo`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        codigo: int,
        local: Local,
        imagem: bytes | None = None,
    ) -> None: ...
    def buscar_por_codigo(self, codigo: int) -> Local | None: ...
    def listar_todos(self) -> list[tuple[int, Local]]: ...
    def atualizar(
        self,
        codigo: int,
        local: Local,
        imagem: bytes | None = None,
    ) -> bool: ...
    def deletar(self, codigo: int) -> bool: ...


class TipoOcorrenciaRepositorio:
    """
    Repositório CRUD para a tabela `tipoOcorrencia`
    (PK: `idtipoOcorrencia`, FK: `Local_codigo`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_tipo_ocorrencia: int,
        tipo_ocorrencia: TipoOcorrencia,
        local_codigo: int,
    ) -> None: ...
    def buscar_por_id(
        self, id_tipo_ocorrencia: int
    ) -> TipoOcorrencia | None: ...
    def listar_todos(self) -> list[tuple[int, TipoOcorrencia, int]]: ...
    def atualizar(
        self,
        id_tipo_ocorrencia: int,
        tipo_ocorrencia: TipoOcorrencia,
        local_codigo: int,
    ) -> bool: ...
    def deletar(self, id_tipo_ocorrencia: int) -> bool: ...


class OcorrenciaRepositorio:
    """
    Repositório CRUD para a tabela `Ocorrencia`
    (PK composta: `idOcorrencia`, `tipoOcorrencia_idtipoOcorrencia`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_ocorrencia: int,
        ocorrencia: Ocorrencia,
        usuario_cpf: CPF,
        local_codigo: int,
        id_tipo_ocorrencia: int,
        hora: str | None = None,
        status: TextoCurto | None = None,
    ) -> None: ...
    def buscar_por_id(
        self, id_ocorrencia: int, id_tipo_ocorrencia: int
    ) -> Ocorrencia | None: ...
    def listar_todas(self) -> list[tuple[int, Ocorrencia]]: ...
    def atualizar(
        self,
        id_ocorrencia: int,
        id_tipo_ocorrencia: int,
        ocorrencia: Ocorrencia,
        status: TextoCurto | None = None,
    ) -> bool: ...
    def deletar(
        self, id_ocorrencia: int, id_tipo_ocorrencia: int
    ) -> bool: ...


class AlertaRepositorio:
    """
    Repositório CRUD para a tabela `alerta`
    (PK: `idalerta`, FKs: `tipoOcorrencia_idtipoOcorrencia`, `Ocorrencia_idOcorrencia`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_alerta: int,
        alerta: Alerta,
        id_tipo_ocorrencia: int,
        id_ocorrencia: int,
        data_hora: str | None = None,
    ) -> None: ...
    def buscar_por_id(self, id_alerta: int) -> Alerta | None: ...
    def listar_todos(self) -> list[tuple[int, Alerta]]: ...
    def atualizar_status_leitura(
        self, id_alerta: int, lida: TipoNotificacao
    ) -> bool: ...
    def deletar(self, id_alerta: int) -> bool: ...


class NotificacaoRepositorio:
    """
    Repositório CRUD para a tabela `Notificação`
    (PK: `idNotificação`, FK: `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_notificacao: int,
        notificacao: Notificacao,
        data_hora: str | None = None,
    ) -> None: ...
    def buscar_por_id(self, id_notificacao: int) -> Notificacao | None: ...
    def listar_por_usuario(
        self, usuario_cpf: CPF
    ) -> list[tuple[int, Notificacao]]: ...
    def atualizar_status_leitura(
        self, id_notificacao: int, lida: TipoNotificacao
    ) -> bool: ...
    def deletar(self, id_notificacao: int) -> bool: ...


class PesquisaRepositorio:
    """
    Repositório CRUD para a tabela `pesquisa`
    (PK: `idpesquisa`, FKs: `alerta_idalerta`, `Notificação_idNotificação`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_pesquisa: int,
        pesquisa: Pesquisa,
        alerta_id: int,
        notificacao_id: int,
        data_hora: str | None = None,
    ) -> None: ...
    def buscar_por_id(self, id_pesquisa: int) -> Pesquisa | None: ...
    def listar_todas(self) -> list[tuple[int, Pesquisa]]: ...
    def atualizar(
        self,
        id_pesquisa: int,
        pesquisa: Pesquisa,
    ) -> bool: ...
    def deletar(self, id_pesquisa: int) -> bool: ...


class AcompanhamentoRepositorio:
    """
    Repositório CRUD para a tabela `Acompanhamento`
    (PK composta: `idAcompanhamento`, `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_acompanhamento: int,
        acompanhamento: Acompanhamento,
        data_inicio: Data,
    ) -> None: ...
    def buscar_por_id(
        self, id_acompanhamento: int, usuario_cpf: CPF
    ) -> dict[str, Any] | None: ...
    def listar_por_usuario(
        self, usuario_cpf: CPF
    ) -> list[dict[str, Any]]: ...
    def atualizar_data_inicio(
        self,
        id_acompanhamento: int,
        usuario_cpf: CPF,
        nova_data: Data,
    ) -> bool: ...
    def deletar(
        self, id_acompanhamento: int, usuario_cpf: CPF
    ) -> bool: ...


class AlertaRegiaoRepositorio:
    """
    Repositório CRUD para a tabela `AlertaRegiao`
    (PK: `idAlertaRegiao`, FK: `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None: ...
    def criar(
        self,
        id_alerta_regiao: int,
        alerta_regiao: AlertaRegiao,
        raio_km: int,
    ) -> None: ...
    def buscar_por_id(
        self, id_alerta_regiao: int
    ) -> AlertaRegiao | None: ...
    def listar_por_usuario(
        self, usuario_cpf: CPF
    ) -> list[tuple[int, AlertaRegiao, int]]: ...
    def atualizar_raio(
        self, id_alerta_regiao: int, novo_raio_km: int
    ) -> bool: ...
    def deletar(self, id_alerta_regiao: int) -> bool: ...