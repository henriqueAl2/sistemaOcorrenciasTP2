"""Módulo de persistência (CRUD) das entidades no banco de dados MySQL."""
from __future__ import annotations

from typing import Any
import mysql.connector
from mysql.connector.abstracts import MySQLConnectionAbstract
from datetime import datetime

from dominios import CPF, Email, Senha, TextoCurto, TipoUsuario, TextoLongo, Data, TipoNotificacao
from entidades import Local, Usuario, Ocorrencia, TipoOcorrencia, Alerta, Notificacao, Pesquisa, AlertaRegiao, Acompanhamento


class ConexaoMySQL:
    """Gerencia a criação de conexões e inicialização do banco MySQL."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config

    def conectar(self) -> MySQLConnectionAbstract:
        """Abre e retorna uma nova conexão com o MySQL."""
        return mysql.connector.connect(**self._config)  # type: ignore[return-value]

    def executar_script_sql(self, caminho_script: str) -> None:
        """Lê e executa comandos SQL de um arquivo .sql."""
        with open(caminho_script, "r", encoding="utf-8") as arquivo:
            conteudo_sql = arquivo.read()

        with self.conectar() as conexao:
            with conexao.cursor() as cursor:
                for comando in conteudo_sql.split(";"):
                    instrucao = comando.strip()
                    if instrucao:
                        cursor.execute(instrucao)
            conexao.commit()


class UsuarioRepositorio:
    """Operações CRUD para a tabela `Usuario` (PK: `CPF`)."""

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    def criar(self, usuario: Usuario) -> None:
        """Insere um novo usuário no banco de dados."""
        if not isinstance(usuario, Usuario):
            raise TypeError("usuario deve ser uma instância de Usuario.")

        sql = """
            INSERT INTO Usuario (CPF, nome, email, senha, tipo)
            VALUES (%s, %s, %s, %s, %s)
        """
        valores = (
            str(usuario.cpf),
            str(usuario.nome),
            str(usuario.email),
            str(usuario.senha),
            str(usuario.tipo),
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_cpf(self, cpf: CPF) -> Usuario | None:
        """Busca um usuário pelo CPF e retorna a entidade reconstruída."""
        if not isinstance(cpf, CPF):
            raise TypeError("cpf deve ser uma instância de CPF.")

        sql = "SELECT CPF, nome, email, senha, tipo FROM Usuario WHERE CPF = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (str(cpf),))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return Usuario(
            cpf=CPF(registro["CPF"]),
            nome=TextoCurto(registro["nome"]),
            email=Email(registro["email"]),
            senha=Senha(registro["senha"]),
            tipo=TipoUsuario(registro["tipo"]),
        )

    def listar_todos(self) -> list[Usuario]:
        """Retorna todas as entidades Usuario cadastradas."""
        sql = "SELECT CPF, nome, email, senha, tipo FROM Usuario"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        return [
            Usuario(
                cpf=CPF(reg["CPF"]),
                nome=TextoCurto(reg["nome"]),
                email=Email(reg["email"]),
                senha=Senha(reg["senha"]),
                tipo=TipoUsuario(reg["tipo"]),
            )
            for reg in registros
        ]

    def atualizar(self, usuario: Usuario) -> bool:
        """Atualiza nome, email, senha e tipo de um usuário existente."""
        if not isinstance(usuario, Usuario):
            raise TypeError("usuario deve ser uma instância de Usuario.")

        sql = """
            UPDATE Usuario
            SET nome = %s, email = %s, senha = %s, tipo = %s
            WHERE CPF = %s
        """
        valores = (
            str(usuario.nome),
            str(usuario.email),
            str(usuario.senha),
            str(usuario.tipo),
            str(usuario.cpf),
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, cpf: CPF) -> bool:
        """Remove um usuário do banco de dados pelo CPF."""
        if not isinstance(cpf, CPF):
            raise TypeError("cpf deve ser uma instância de CPF.")

        sql = "DELETE FROM Usuario WHERE CPF = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (str(cpf),))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0


class LocalRepositorio:
    """Operações CRUD para a tabela `Local` (PK: `codigo`)."""

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _separar_lat_lng(coordenadas: TextoCurto) -> tuple[str, str]:
        """Extrai (latitude, longitude) de 'lat lng' ou 'lat, lng'."""
        partes = [p.strip() for p in str(coordenadas).replace(",", " ").split()]
        if len(partes) >= 2:
            return partes[0], partes[1]
        return partes[0], "0.0"

    @staticmethod
    def _formatar_coordenadas(latitude: Any, longitude: Any) -> TextoCurto:
        """Reconstrói o domínio TextoCurto a partir de latitude e longitude."""
        texto = f"{latitude} {longitude}".replace("-", "").strip()
        return TextoCurto(texto)

    def criar(
        self,
        codigo: int | None,
        local: Local,
        imagem: bytes | None = None,
    ) -> int:
        """Insere um novo local no banco e retorna o codigo gerado ou informado."""
        if not isinstance(local, Local):
            raise TypeError("local deve ser uma instância de Local.")

        latitude, longitude = self._separar_lat_lng(local.coordenadas)

        if codigo is None:
            sql = """
                INSERT INTO Local (endereco, latitude, longitude, imagem)
                VALUES (%s, %s, %s, %s)
            """
            valores: tuple[Any, ...] = (
                str(local.nome),
                latitude,
                longitude,
                imagem,
            )
        else:
            sql = """
                INSERT INTO Local (codigo, endereco, latitude, longitude, imagem)
                VALUES (%s, %s, %s, %s, %s)
            """
            valores = (
                codigo,
                str(local.nome),
                latitude,
                longitude,
                imagem,
            )

        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                codigo_gerado = (
                    codigo if codigo is not None else int(cursor.lastrowid or 0)
                )
            conexao.commit()

        return codigo_gerado
    
    def buscar_por_codigo(self, codigo: int) -> Local | None:
        """Busca um local pelo código e retorna a entidade reconstruída."""
        sql = """
            SELECT codigo, endereco, latitude, longitude, imagem
            FROM Local
            WHERE codigo = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (codigo,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return Local(
            nome=TextoCurto(registro["endereco"]),
            coordenadas=self._formatar_coordenadas(
                registro["latitude"], registro["longitude"]
            ),
        )

    def listar_todos(self) -> list[tuple[int, Local]]:
        """Retorna lista de tuplas (codigo, Local) cadastradas."""
        sql = "SELECT codigo, endereco, latitude, longitude, imagem FROM Local"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        return [
            (
                int(reg["codigo"]),
                Local(
                    nome=TextoCurto(reg["endereco"]),
                    coordenadas=self._formatar_coordenadas(
                        reg["latitude"], reg["longitude"]
                    ),
                ),
            )
            for reg in registros
        ]

    def atualizar(
        self,
        codigo: int,
        local: Local,
        imagem: bytes | None = None,
    ) -> bool:
        """Atualiza os dados de um local existente pelo código."""
        if not isinstance(local, Local):
            raise TypeError("local deve ser uma instância de Local.")

        latitude, longitude = self._separar_lat_lng(local.coordenadas)
        sql = """
            UPDATE Local
            SET endereco = %s, latitude = %s, longitude = %s, imagem = %s
            WHERE codigo = %s
        """
        valores = (
            str(local.nome),
            latitude,
            longitude,
            imagem,
            codigo,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, codigo: int) -> bool:
        """Remove um local do banco de dados pelo código."""
        sql = "DELETE FROM Local WHERE codigo = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (codigo,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0
class TipoOcorrenciaRepositorio:
    """
    Operações CRUD para a tabela `tipoOcorrencia`
    (PK: `idtipoOcorrencia`, FK: `Local_codigo`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    def criar(
        self,
        id_tipo_ocorrencia: int,
        tipo_ocorrencia: TipoOcorrencia,
        local_codigo: int,
    ) -> None:
        """Insere um novo tipo de ocorrência no banco de dados."""
        if not isinstance(tipo_ocorrencia, TipoOcorrencia):
            raise TypeError(
                "tipo_ocorrencia deve ser uma instância de TipoOcorrencia."
            )

        sql = """
            INSERT INTO tipoOcorrencia
                (idtipoOcorrencia, nome, descricao, Local_codigo)
            VALUES (%s, %s, %s, %s)
        """
        valores = (
            id_tipo_ocorrencia,
            str(tipo_ocorrencia.nome),
            str(tipo_ocorrencia.descricao),
            local_codigo,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_id(
        self, id_tipo_ocorrencia: int
    ) -> TipoOcorrencia | None:
        """Busca um tipo de ocorrência pelo ID e retorna a entidade reconstruída."""
        sql = """
            SELECT idtipoOcorrencia, nome, descricao, Local_codigo
            FROM tipoOcorrencia
            WHERE idtipoOcorrencia = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_tipo_ocorrencia,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return TipoOcorrencia(
            nome=TextoCurto(registro["nome"]),
            descricao=TextoLongo(registro["descricao"]),
        )

    def listar_todos(self) -> list[tuple[int, TipoOcorrencia, int]]:
        """Retorna lista de tuplas (id, TipoOcorrencia, Local_codigo)."""
        sql = """
            SELECT idtipoOcorrencia, nome, descricao, Local_codigo
            FROM tipoOcorrencia
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        return [
            (
                int(reg["idtipoOcorrencia"]),
                TipoOcorrencia(
                    nome=TextoCurto(reg["nome"]),
                    descricao=TextoLongo(reg["descricao"]),
                ),
                int(reg["Local_codigo"]),
            )
            for reg in registros
        ]

    def atualizar(
        self,
        id_tipo_ocorrencia: int,
        tipo_ocorrencia: TipoOcorrencia,
        local_codigo: int,
    ) -> bool:
        """Atualiza os dados de um tipo de ocorrência pelo ID."""
        if not isinstance(tipo_ocorrencia, TipoOcorrencia):
            raise TypeError(
                "tipo_ocorrencia deve ser uma instância de TipoOcorrencia."
            )

        sql = """
            UPDATE tipoOcorrencia
            SET nome = %s, descricao = %s, Local_codigo = %s
            WHERE idtipoOcorrencia = %s
        """
        valores = (
            str(tipo_ocorrencia.nome),
            str(tipo_ocorrencia.descricao),
            local_codigo,
            id_tipo_ocorrencia,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_tipo_ocorrencia: int) -> bool:
        """Remove um tipo de ocorrência pelo ID."""
        sql = "DELETE FROM tipoOcorrencia WHERE idtipoOcorrencia = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_tipo_ocorrencia,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0


class OcorrenciaRepositorio:
    """
    Operações CRUD para a tabela `Ocorrencia`
    (PK composta: `idOcorrencia` AUTO_INCREMENT, `tipoOcorrencia_idtipoOcorrencia`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _para_data_mysql(data_dominio: Data) -> str:
        """Converte 'DD/MM/AAAA' do domínio Data para 'AAAA-MM-DD' do MySQL."""
        texto = str(data_dominio)
        if "/" in texto:
            return datetime.strptime(texto, "%d/%m/%Y").strftime("%Y-%m-%d")
        return texto

    @staticmethod
    def _para_data_dominio(data_mysql: Any) -> Data:
        """Converte date/str 'AAAA-MM-DD' do MySQL para 'DD/MM/AAAA'."""
        if hasattr(data_mysql, "strftime"):
            return Data(data_mysql.strftime("%d/%m/%Y"))
        texto = str(data_mysql)
        if "-" in texto:
            return Data(
                datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
            )
        return Data(texto)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def criar(
        self,
        id_ocorrencia: int | None,
        ocorrencia: Ocorrencia,
        usuario_cpf: CPF,
        local_codigo: int,
        id_tipo_ocorrencia: int,
        hora: str | None = None,
        status: TextoCurto | None = None,
    ) -> int:
        """Insere uma nova ocorrência e retorna o ID gerado."""
        if not isinstance(ocorrencia, Ocorrencia):
            raise TypeError("ocorrencia deve ser uma instância de Ocorrencia.")
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")
        if status is not None and not isinstance(status, TextoCurto):
            raise TypeError("status deve ser uma instância de TextoCurto.")

        status_str = str(status) if status is not None else "aberta"
        data_sql = self._para_data_mysql(ocorrencia.data)

        if id_ocorrencia is None:
            sql = """
                INSERT INTO Ocorrencia (
                    tipo,
                    descricao,
                    data,
                    hora,
                    status,
                    Usuario_CPF,
                    Local_codigo,
                    tipoOcorrencia_idtipoOcorrencia
                )
                VALUES (%s, %s, %s, COALESCE(%s, NOW()), %s, %s, %s, %s)
            """
            valores: tuple[Any, ...] = (
                str(ocorrencia.tipo),
                str(ocorrencia.descricao),
                data_sql,
                hora,
                status_str,
                str(usuario_cpf),
                local_codigo,
                id_tipo_ocorrencia,
            )
        else:
            sql = """
                INSERT INTO Ocorrencia (
                    idOcorrencia,
                    tipo,
                    descricao,
                    data,
                    hora,
                    status,
                    Usuario_CPF,
                    Local_codigo,
                    tipoOcorrencia_idtipoOcorrencia
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            valores = (
                id_ocorrencia,
                str(ocorrencia.tipo),
                str(ocorrencia.descricao),
                data_sql,
                hora,
                status_str,
                str(usuario_cpf),
                local_codigo,
                id_tipo_ocorrencia,
            )

        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                novo_id = (
                    id_ocorrencia
                    if id_ocorrencia is not None
                    else int(cursor.lastrowid or 0)
                )
            conexao.commit()
        return novo_id

    def buscar_por_id(
        self, id_ocorrencia: int, id_tipo_ocorrencia: int
    ) -> Ocorrencia | None:
        """Busca uma ocorrência pela PK composta e retorna a entidade."""
        sql = """
            SELECT
                o.idOcorrencia,
                o.tipo,
                o.descricao,
                o.data,
                l.endereco
            FROM Ocorrencia o
            LEFT JOIN Local l ON o.Local_codigo = l.codigo
            WHERE o.idOcorrencia = %s
              AND o.tipoOcorrencia_idtipoOcorrencia = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_ocorrencia, id_tipo_ocorrencia))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        localizacao_texto = registro.get("endereco") or "Local nao informado"
        return Ocorrencia(
            tipo=TextoCurto(registro["tipo"]),
            descricao=TextoLongo(registro["descricao"]),
            data=self._para_data_dominio(registro["data"]),
            localizacao=TextoCurto(localizacao_texto),
        )

    def listar_todas(self) -> list[tuple[int, Ocorrencia]]:
        """Lista todas as ocorrências cadastradas com seus respectivos IDs."""
        sql = """
            SELECT
                o.idOcorrencia,
                o.tipo,
                o.descricao,
                o.data,
                l.endereco
            FROM Ocorrencia o
            LEFT JOIN Local l ON o.Local_codigo = l.codigo
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        resultado: list[tuple[int, Ocorrencia]] = []
        for reg in registros:
            localizacao_texto = reg.get("endereco") or "Local nao informado"
            resultado.append(
                (
                    int(reg["idOcorrencia"]),
                    Ocorrencia(
                        tipo=TextoCurto(reg["tipo"]),
                        descricao=TextoLongo(reg["descricao"]),
                        data=self._para_data_dominio(reg["data"]),
                        localizacao=TextoCurto(localizacao_texto),
                    ),
                )
            )
        return resultado

    def atualizar(
        self,
        id_ocorrencia: int,
        id_tipo_ocorrencia: int,
        ocorrencia: Ocorrencia,
        status: TextoCurto | None = None,
    ) -> bool:
        """Atualiza os dados de uma ocorrência existente pela PK composta."""
        if not isinstance(ocorrencia, Ocorrencia):
            raise TypeError("ocorrencia deve ser uma instância de Ocorrencia.")
        if status is not None and not isinstance(status, TextoCurto):
            raise TypeError("status deve ser uma instância de TextoCurto.")

        sql = """
            UPDATE Ocorrencia
            SET tipo = %s, descricao = %s, data = %s, status = %s
            WHERE idOcorrencia = %s
              AND tipoOcorrencia_idtipoOcorrencia = %s
        """
        valores = (
            str(ocorrencia.tipo),
            str(ocorrencia.descricao),
            self._para_data_mysql(ocorrencia.data),
            str(status) if status is not None else "aberta",
            id_ocorrencia,
            id_tipo_ocorrencia,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(
        self, id_ocorrencia: int, id_tipo_ocorrencia: int
    ) -> bool:
        """Remove uma ocorrência pela PK composta."""
        sql = """
            DELETE FROM Ocorrencia
            WHERE idOcorrencia = %s
              AND tipoOcorrencia_idtipoOcorrencia = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_ocorrencia, id_tipo_ocorrencia))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

class AlertaRepositorio:
    """
    Operações CRUD para a tabela `alerta`
    (PK: `idalerta`, FKs: `tipoOcorrencia_idtipoOcorrencia`, `Ocorrencia_idOcorrencia`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def criar(
        self,
        id_alerta: int,
        alerta: Alerta,
        id_tipo_ocorrencia: int,
        id_ocorrencia: int,
        data_hora: str | None = None,
    ) -> None:
        """Insere um novo alerta no banco de dados."""
        if not isinstance(alerta, Alerta):
            raise TypeError("alerta deve ser uma instância de Alerta.")

        sql = """
            INSERT INTO alerta (
                idalerta,
                mensagem,
                dataHora,
                lida,
                tipoOcorrencia_idtipoOcorrencia,
                Ocorrencia_idOcorrencia
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        valores = (
            id_alerta,
            str(alerta.tipo_ocorrencia),
            data_hora,
            str(alerta.tipo_notificacao),
            id_tipo_ocorrencia,
            id_ocorrencia,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_id(self, id_alerta: int) -> Alerta | None:
        """Busca um alerta pelo ID e retorna a entidade reconstruída."""
        sql = """
            SELECT
                a.idalerta,
                a.mensagem,
                a.dataHora,
                a.lida,
                a.tipoOcorrencia_idtipoOcorrencia,
                a.Ocorrencia_idOcorrencia,
                l.endereco
            FROM alerta a
            LEFT JOIN Ocorrencia o ON a.Ocorrencia_idOcorrencia = o.idOcorrencia
            LEFT JOIN Local l ON o.Local_codigo = l.codigo
            WHERE a.idalerta = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_alerta,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        regiao_texto = registro.get("endereco") or "Regiao nao informada"
        lida_texto = registro.get("lida") or "nao"
        return Alerta(
            regiao=TextoCurto(regiao_texto),
            tipo_ocorrencia=TextoCurto(registro["mensagem"]),
            tipo_notificacao=TipoNotificacao(lida_texto),
        )

    def listar_todos(self) -> list[tuple[int, Alerta]]:
        """Lista todos os alertas cadastrados com seus respectivos IDs."""
        sql = """
            SELECT
                a.idalerta,
                a.mensagem,
                a.lida,
                l.endereco
            FROM alerta a
            LEFT JOIN Ocorrencia o ON a.Ocorrencia_idOcorrencia = o.idOcorrencia
            LEFT JOIN Local l ON o.Local_codigo = l.codigo
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        resultado: list[tuple[int, Alerta]] = []
        for reg in registros:
            regiao_texto = reg.get("endereco") or "Regiao nao informada"
            lida_texto = reg.get("lida") or "nao"
            resultado.append(
                (
                    int(reg["idalerta"]),
                    Alerta(
                        regiao=TextoCurto(regiao_texto),
                        tipo_ocorrencia=TextoCurto(reg["mensagem"]),
                        tipo_notificacao=TipoNotificacao(lida_texto),
                    ),
                )
            )
        return resultado

    def atualizar_status_leitura(
        self, id_alerta: int, lida: TipoNotificacao
    ) -> bool:
        """Atualiza o status de leitura (`lida`: 'sim' ou 'nao') do alerta."""
        if not isinstance(lida, TipoNotificacao):
            raise TypeError("lida deve ser uma instância de TipoNotificacao.")

        sql = "UPDATE alerta SET lida = %s WHERE idalerta = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (str(lida), id_alerta))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_alerta: int) -> bool:
        """Remove um alerta do banco de dados pelo ID."""
        sql = "DELETE FROM alerta WHERE idalerta = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_alerta,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0


class NotificacaoRepositorio:
    """
    Operações CRUD para a tabela `Notificação`
    (PK: `idNotificação`, FK: `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _para_data_dominio(data_hora_mysql: Any) -> Data:
        """Extrai a data no formato 'DD/MM/AAAA' a partir de DATETIME ou str."""
        if hasattr(data_hora_mysql, "strftime"):
            return Data(data_hora_mysql.strftime("%d/%m/%Y"))
        texto = str(data_hora_mysql).split(" ", maxsplit=1)[0]
        if "-" in texto:
            return Data(
                datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
            )
        return Data(texto)

    def criar(
        self,
        id_notificacao: int,
        notificacao: Notificacao,
        data_hora: str | None = None,
    ) -> None:
        """Insere uma nova notificação no banco de dados."""
        if not isinstance(notificacao, Notificacao):
            raise TypeError(
                "notificacao deve ser uma instância de Notificacao."
            )

        if data_hora is None:
            data_sql = datetime.strptime(
                str(notificacao.data_envio), "%d/%m/%Y"
            ).strftime("%Y-%m-%d 00:00:00")
        else:
            data_sql = data_hora

        sql = """
            INSERT INTO `Notificação` (
                `idNotificação`,
                mensagem,
                dataHora,
                lida,
                Usuario_CPF
            )
            VALUES (%s, %s, %s, %s, %s)
        """
        valores = (
            id_notificacao,
            str(notificacao.mensagem),
            data_sql,
            str(notificacao.tipo_notificacao),
            str(notificacao.destinatario),
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_id(self, id_notificacao: int) -> Notificacao | None:
        """Busca uma notificação pelo ID e retorna a entidade reconstruída."""
        sql = """
            SELECT
                `idNotificação`,
                mensagem,
                dataHora,
                lida,
                Usuario_CPF
            FROM `Notificação`
            WHERE `idNotificação` = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_notificacao,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        lida_texto = registro.get("lida") or "nao"
        return Notificacao(
            destinatario=CPF(registro["Usuario_CPF"]),
            mensagem=TextoLongo(registro["mensagem"]),
            data_envio=self._para_data_dominio(registro["dataHora"]),
            tipo_notificacao=TipoNotificacao(lida_texto),
        )

    def listar_por_usuario(
        self, usuario_cpf: CPF
    ) -> list[tuple[int, Notificacao]]:
        """Lista todas as notificações destinadas a um CPF específico."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")

        sql = """
            SELECT
                `idNotificação`,
                mensagem,
                dataHora,
                lida,
                Usuario_CPF
            FROM `Notificação`
            WHERE Usuario_CPF = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (str(usuario_cpf),))
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        resultado: list[tuple[int, Notificacao]] = []
        for reg in registros:
            lida_texto = reg.get("lida") or "nao"
            resultado.append(
                (
                    int(reg["idNotificação"]),
                    Notificacao(
                        destinatario=CPF(reg["Usuario_CPF"]),
                        mensagem=TextoLongo(reg["mensagem"]),
                        data_envio=self._para_data_dominio(reg["dataHora"]),
                        tipo_notificacao=TipoNotificacao(lida_texto),
                    ),
                )
            )
        return resultado

    def atualizar_status_leitura(
        self, id_notificacao: int, lida: TipoNotificacao
    ) -> bool:
        """Atualiza o status de leitura (`lida`: 'sim' ou 'nao') da notificação."""
        if not isinstance(lida, TipoNotificacao):
            raise TypeError("lida deve ser uma instância de TipoNotificacao.")

        sql = """
            UPDATE `Notificação`
            SET lida = %s
            WHERE `idNotificação` = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (str(lida), id_notificacao))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_notificacao: int) -> bool:
        """Remove uma notificação do banco de dados pelo ID."""
        sql = "DELETE FROM `Notificação` WHERE `idNotificação` = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_notificacao,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

class PesquisaRepositorio:
    """
    Operações CRUD para a tabela `pesquisa`
    (PK: `idpesquisa`, FKs: `alerta_idalerta`, `Notificação_idNotificação`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _para_data_dominio(data_hora_mysql: Any) -> Data:
        """Extrai 'DD/MM/AAAA' a partir de DATETIME ou str do MySQL."""
        if hasattr(data_hora_mysql, "strftime"):
            return Data(data_hora_mysql.strftime("%d/%m/%Y"))
        texto = str(data_hora_mysql).split(" ", maxsplit=1)[0]
        if "-" in texto:
            return Data(
                datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
            )
        return Data(texto)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def criar(
        self,
        id_pesquisa: int,
        pesquisa: Pesquisa,
        alerta_id: int,
        notificacao_id: int,
        data_hora: str | None = None,
    ) -> None:
        """Insere um novo registro de pesquisa no banco de dados."""
        if not isinstance(pesquisa, Pesquisa):
            raise TypeError("pesquisa deve ser uma instância de Pesquisa.")

        if data_hora is None:
            data_sql = datetime.strptime(
                str(pesquisa.data), "%d/%m/%Y"
            ).strftime("%Y-%m-%d 00:00:00")
        else:
            data_sql = data_hora

        sql = """
            INSERT INTO pesquisa (
                idpesquisa,
                termoPesquisado,
                regiaoConsultada,
                dataHora,
                alerta_idalerta,
                `Notificação_idNotificação`
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        valores = (
            id_pesquisa,
            str(pesquisa.termo),
            str(pesquisa.regiao),
            data_sql,
            alerta_id,
            notificacao_id,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_id(self, id_pesquisa: int) -> Pesquisa | None:
        """Busca uma pesquisa pelo ID e retorna a entidade reconstruída."""
        sql = """
            SELECT
                idpesquisa,
                termoPesquisado,
                regiaoConsultada,
                dataHora
            FROM pesquisa
            WHERE idpesquisa = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_pesquisa,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return Pesquisa(
            termo=TextoCurto(registro["termoPesquisado"]),
            regiao=TextoCurto(registro["regiaoConsultada"]),
            data=self._para_data_dominio(registro["dataHora"]),
        )

    def listar_todas(self) -> list[tuple[int, Pesquisa]]:
        """Lista todas as pesquisas registradas com seus respectivos IDs."""
        sql = """
            SELECT
                idpesquisa,
                termoPesquisado,
                regiaoConsultada,
                dataHora
            FROM pesquisa
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql)
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        return [
            (
                int(reg["idpesquisa"]),
                Pesquisa(
                    termo=TextoCurto(reg["termoPesquisado"]),
                    regiao=TextoCurto(reg["regiaoConsultada"]),
                    data=self._para_data_dominio(reg["dataHora"]),
                ),
            )
            for reg in registros
        ]

    def atualizar(self, id_pesquisa: int, pesquisa: Pesquisa) -> bool:
        """Atualiza os dados de uma pesquisa existente pelo ID."""
        if not isinstance(pesquisa, Pesquisa):
            raise TypeError("pesquisa deve ser uma instância de Pesquisa.")

        data_sql = datetime.strptime(
            str(pesquisa.data), "%d/%m/%Y"
        ).strftime("%Y-%m-%d 00:00:00")
        sql = """
            UPDATE pesquisa
            SET termoPesquisado = %s, regiaoConsultada = %s, dataHora = %s
            WHERE idpesquisa = %s
        """
        valores = (
            str(pesquisa.termo),
            str(pesquisa.regiao),
            data_sql,
            id_pesquisa,
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_pesquisa: int) -> bool:
        """Remove uma pesquisa do banco de dados pelo ID."""
        sql = "DELETE FROM pesquisa WHERE idpesquisa = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_pesquisa,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0


class AcompanhamentoRepositorio:
    """
    Operações CRUD para a tabela `Acompanhamento`
    (PK composta: `idAcompanhamento`, `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _para_data_mysql(data_dominio: Data) -> str:
        """Converte 'DD/MM/AAAA' do domínio Data para 'AAAA-MM-DD'."""
        texto = str(data_dominio)
        if "/" in texto:
            return datetime.strptime(texto, "%d/%m/%Y").strftime("%Y-%m-%d")
        return texto

    @staticmethod
    def _para_data_str(data_mysql: Any) -> str:
        """Converte DATE/str 'AAAA-MM-DD' do MySQL para 'DD/MM/AAAA'."""
        if hasattr(data_mysql, "strftime"):
            return data_mysql.strftime("%d/%m/%Y")
        texto = str(data_mysql)
        if "-" in texto:
            return datetime.strptime(texto, "%Y-%m-%d").strftime("%d/%m/%Y")
        return texto

    def criar(
        self,
        id_acompanhamento: int,
        acompanhamento: Acompanhamento,
        data_inicio: Data,
    ) -> None:
        """Insere um novo acompanhamento no banco de dados."""
        if not isinstance(acompanhamento, Acompanhamento):
            raise TypeError(
                "acompanhamento deve ser uma instância de Acompanhamento."
            )
        if not isinstance(data_inicio, Data):
            raise TypeError("data_inicio deve ser uma instância de Data.")

        sql = """
            INSERT INTO Acompanhamento (
                idAcompanhamento,
                dataInicio,
                Usuario_CPF
            )
            VALUES (%s, %s, %s)
        """
        valores = (
            id_acompanhamento,
            self._para_data_mysql(data_inicio),
            str(acompanhamento.usuario.cpf),
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
            conexao.commit()

    def buscar_por_id(
        self, id_acompanhamento: int, usuario_cpf: CPF
    ) -> dict[str, Any] | None:
        """Busca um acompanhamento pela PK composta."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")

        sql = """
            SELECT idAcompanhamento, dataInicio, Usuario_CPF
            FROM Acompanhamento
            WHERE idAcompanhamento = %s AND Usuario_CPF = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_acompanhamento, str(usuario_cpf)))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return {
            "idAcompanhamento": int(registro["idAcompanhamento"]),
            "dataInicio": self._para_data_str(registro["dataInicio"]),
            "Usuario_CPF": str(registro["Usuario_CPF"]),
        }

    def listar_por_usuario(self, usuario_cpf: CPF) -> list[dict[str, Any]]:
        """Lista todos os acompanhamentos vinculados a um CPF."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")

        sql = """
            SELECT idAcompanhamento, dataInicio, Usuario_CPF
            FROM Acompanhamento
            WHERE Usuario_CPF = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (str(usuario_cpf),))
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        return [
            {
                "idAcompanhamento": int(reg["idAcompanhamento"]),
                "dataInicio": self._para_data_str(reg["dataInicio"]),
                "Usuario_CPF": str(reg["Usuario_CPF"]),
            }
            for reg in registros
        ]

    def atualizar_data_inicio(
        self,
        id_acompanhamento: int,
        usuario_cpf: CPF,
        nova_data: Data,
    ) -> bool:
        """Atualiza a data de início de um acompanhamento pela PK composta."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")
        if not isinstance(nova_data, Data):
            raise TypeError("nova_data deve ser uma instância de Data.")

        sql = """
            UPDATE Acompanhamento
            SET dataInicio = %s
            WHERE idAcompanhamento = %s AND Usuario_CPF = %s
        """
        valores = (
            self._para_data_mysql(nova_data),
            id_acompanhamento,
            str(usuario_cpf),
        )
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_acompanhamento: int, usuario_cpf: CPF) -> bool:
        """Remove um acompanhamento pela PK composta."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")

        sql = """
            DELETE FROM Acompanhamento
            WHERE idAcompanhamento = %s AND Usuario_CPF = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_acompanhamento, str(usuario_cpf)))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0


class AlertaRegiaoRepositorio:
    """
    Operações CRUD para a tabela `AlertaRegiao`
    (PK: `idAlertaRegiao` AUTO_INCREMENT, FK: `Usuario_CPF`).
    """

    def __init__(self, gerenciador_conexao: ConexaoMySQL) -> None:
        self._conexao_db = gerenciador_conexao

    @staticmethod
    def _separar_coordenadas(regiao: TextoCurto) -> tuple[float, float]:
        """Extrai latitude e longitude numéricas a partir do texto da região."""
        partes = [p.strip() for p in str(regiao).replace(",", " ").split()]
        if len(partes) >= 2:
            return float(partes[0]), float(partes[1])
        return float(partes[0]), 0.0

    @staticmethod
    def _formatar_coordenadas(latitude: Any, longitude: Any) -> TextoCurto:
        """Reconstrói TextoCurto válido a partir de Decimal/float do MySQL."""
        texto = f"{latitude} {longitude}".replace("-", "").strip()
        return TextoCurto(texto)

    def criar(
        self,
        id_alerta_regiao: int | None,
        alerta_regiao: AlertaRegiao,
        raio_km: int,
    ) -> int:
        """Insere um novo alerta por região e retorna o ID gerado."""
        if not isinstance(alerta_regiao, AlertaRegiao):
            raise TypeError(
                "alerta_regiao deve ser uma instância de AlertaRegiao."
            )

        latitude, longitude = self._separar_coordenadas(alerta_regiao.regiao)
        if id_alerta_regiao is None:
            sql = """
                INSERT INTO AlertaRegiao (
                    latitudeCentro,
                    longitudeCentro,
                    raioKM,
                    Usuario_CPF
                )
                VALUES (%s, %s, %s, %s)
            """
            valores: tuple[Any, ...] = (
                latitude,
                longitude,
                raio_km,
                str(alerta_regiao.usuario),
            )
        else:
            sql = """
                INSERT INTO AlertaRegiao (
                    idAlertaRegiao,
                    latitudeCentro,
                    longitudeCentro,
                    raioKM,
                    Usuario_CPF
                )
                VALUES (%s, %s, %s, %s, %s)
            """
            valores = (
                id_alerta_regiao,
                latitude,
                longitude,
                raio_km,
                str(alerta_regiao.usuario),
            )

        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, valores)
                novo_id = (
                    id_alerta_regiao
                    if id_alerta_regiao is not None
                    else int(cursor.lastrowid or 0)
                )
            conexao.commit()
        return novo_id

    def buscar_por_id(
        self, id_alerta_regiao: int
    ) -> AlertaRegiao | None:
        """Busca um alerta por região pelo ID e retorna a entidade."""
        sql = """
            SELECT
                idAlertaRegiao,
                latitudeCentro,
                longitudeCentro,
                raioKM,
                Usuario_CPF
            FROM AlertaRegiao
            WHERE idAlertaRegiao = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (id_alerta_regiao,))
                registro: dict[str, Any] | None = cursor.fetchone()  # type: ignore[assignment]

        if registro is None:
            return None

        return AlertaRegiao(
            usuario=CPF(registro["Usuario_CPF"]),
            regiao=self._formatar_coordenadas(
                registro["latitudeCentro"], registro["longitudeCentro"]
            ),
            tipo_ocorrencia=TextoCurto("Ocorrencia na regiao"),
            tipo_notificacao=TipoNotificacao("sim"),
        )

    def listar_por_usuario(
        self, usuario_cpf: CPF
    ) -> list[tuple[int, AlertaRegiao, int]]:
        """Lista tuplas (idAlertaRegiao, AlertaRegiao, raioKM) de um CPF."""
        if not isinstance(usuario_cpf, CPF):
            raise TypeError("usuario_cpf deve ser uma instância de CPF.")

        sql = """
            SELECT
                idAlertaRegiao,
                latitudeCentro,
                longitudeCentro,
                raioKM,
                Usuario_CPF
            FROM AlertaRegiao
            WHERE Usuario_CPF = %s
        """
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor(dictionary=True) as cursor:
                cursor.execute(sql, (str(usuario_cpf),))
                registros: list[dict[str, Any]] = cursor.fetchall()  # type: ignore[assignment]

        resultado: list[tuple[int, AlertaRegiao, int]] = []
        for reg in registros:
            resultado.append(
                (
                    int(reg["idAlertaRegiao"]),
                    AlertaRegiao(
                        usuario=CPF(reg["Usuario_CPF"]),
                        regiao=self._formatar_coordenadas(
                            reg["latitudeCentro"], reg["longitudeCentro"]
                        ),
                        tipo_ocorrencia=TextoCurto("Ocorrencia na regiao"),
                        tipo_notificacao=TipoNotificacao("sim"),
                    ),
                    int(reg["raioKM"]),
                )
            )
        return resultado

    def atualizar_raio(
        self, id_alerta_regiao: int, novo_raio_km: int
    ) -> bool:
        """Atualiza o raio de cobertura em KM de um alerta regional."""
        sql = "UPDATE AlertaRegiao SET raioKM = %s WHERE idAlertaRegiao = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (novo_raio_km, id_alerta_regiao))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0

    def deletar(self, id_alerta_regiao: int) -> bool:
        """Remove um alerta por região pelo ID."""
        sql = "DELETE FROM AlertaRegiao WHERE idAlertaRegiao = %s"
        with self._conexao_db.conectar() as conexao:
            with conexao.cursor() as cursor:
                cursor.execute(sql, (id_alerta_regiao,))
                afetadas = cursor.rowcount
            conexao.commit()
        return afetadas > 0
