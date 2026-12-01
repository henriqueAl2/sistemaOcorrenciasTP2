"""Configuração dos testes da parte 3.

- Testes sem o marcador ``integracao`` não usam banco.
- Testes com ``@pytest.mark.integracao`` usam só o banco de teste
  (``PARTE3_DB_TESTE``, padrão ``sistemaOcorrencias_teste``), criado uma vez por
  sessão a partir do ``BancoDados/scriptSistema.sql``.
- Se o MySQL estiver inacessível, os testes de integração são pulados.
"""

from __future__ import annotations

import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Callable, List, Optional

import mysql.connector
import pytest
from flask import Blueprint, Flask

from .. import register_acompanhamento
from .. import _dependencias
from ..rotas import criar_blueprint

# ---------------------------------------------------------------------------
# Banco de teste
# ---------------------------------------------------------------------------

#: Nome do banco principal (``DB_NAME`` do .env, lido pelo database.py antes de
#: qualquer patch).
NOME_BANCO_PRINCIPAL: str = _dependencias.DB_CONFIG["database"]
NOME_BANCO_TESTE: str = os.getenv("PARTE3_DB_TESTE", "sistemaOcorrencias_teste")
NOME_SCHEMA_NO_SCRIPT = "sistemaOcorrencias"
CAMINHO_SCRIPT_SQL = (
    Path(__file__).resolve().parents[2] / "BancoDados" / "scriptSistema.sql"
)

#: Tabelas limpas antes de cada teste de integração, na ordem segura para as FKs.
#: ``alerta`` recebe uma linha por ocorrência inserida (trigger do script), e
#: ``pesquisa`` aponta para ``alerta`` e ``Notificação``.
TABELAS_LIMPAS = (
    "`pesquisa`",
    "`alerta`",
    "`Notificação`",
    "`Acompanhamento`",
    "`AlertaRegiao`",
    "`Ocorrencia`",
    "`tipoOcorrencia`",
    "`Local`",
    "`Usuario`",
)


class ConexaoForaDoBancoDeTeste(RuntimeError):
    """A trava dos testes recusou uma conexão que não seria ao banco de teste."""


def verificar_nome_banco_teste(nome_teste: str, nome_principal: str) -> None:
    """Lança ``ValueError`` se o nome do banco de teste não for seguro."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", nome_teste or ""):
        raise ValueError(
            "PARTE3_DB_TESTE deve ter só letras sem acento, dígitos e '_'."
        )
    proibidos = {(nome_principal or "").lower(), NOME_SCHEMA_NO_SCRIPT.lower()}
    if nome_teste.lower() in proibidos:
        raise ValueError(
            f"Recusado: o banco de teste '{nome_teste}' é igual ao banco principal. "
            "Defina PARTE3_DB_TESTE com outro nome."
        )


#: Linha ``DELIMITER x`` do cliente ``mysql``, usada no script antes dos triggers.
_LINHA_DELIMITER = re.compile(r"\s*DELIMITER\s+(\S+)\s*", re.IGNORECASE)


def dividir_script_sql(texto: str, nome_schema: str) -> List[str]:
    """Troca o schema do script pelo de teste e separa as instruções.

    Faz o que o cliente ``mysql`` faz com o ``scriptSistema.sql``: separa por
    ';' e, depois de uma linha ``DELIMITER $$``, pelo novo delimitador (assim o
    corpo de um trigger, com vários ';', fica numa instrução só). Remove as
    linhas de comentário ``--``. O script não tem delimitador dentro de strings.
    """
    texto = texto.replace(f"`{NOME_SCHEMA_NO_SCRIPT}`", f"`{nome_schema}`")
    delimitador = ";"
    instrucoes: List[str] = []
    pendente: List[str] = []
    for linha in texto.splitlines():
        if linha.lstrip().startswith("--"):
            continue
        troca = _LINHA_DELIMITER.fullmatch(linha)
        if troca:
            delimitador = troca.group(1)
            continue
        pendente.append(linha)
        partes = "\n".join(pendente).split(delimitador)
        if len(partes) > 1:
            instrucoes.extend(partes[:-1])
            pendente = [partes[-1]] if partes[-1].strip() else []
    instrucoes.append("\n".join(pendente))
    return [instrucao.strip() for instrucao in instrucoes if instrucao.strip()]


def _conectar_sem_banco():
    """Conecta ao servidor MySQL sem selecionar banco (nunca o principal)."""
    config = dict(_dependencias.DB_CONFIG)
    config.pop("database", None)
    config["connection_timeout"] = 5
    return mysql.connector.connect(**config)


def pytest_configure(config: pytest.Config) -> None:
    """Registra o marcador e recusa rodar com um banco de teste inseguro."""
    config.addinivalue_line(
        "markers", "integracao: teste que usa o MySQL de teste (PARTE3_DB_TESTE)"
    )
    try:
        verificar_nome_banco_teste(NOME_BANCO_TESTE, NOME_BANCO_PRINCIPAL)
    except ValueError as erro:
        raise pytest.UsageError(str(erro)) from erro


#: Módulo ``database.py`` que a parte 3 usa (``sistemaOcorrencias.database`` como pacote).
MODULO_DATABASE = sys.modules[_dependencias.get_db_cursor.__module__]


def _conexao_permitida(nome_banco: object) -> bool:
    """``True`` só para o banco de teste (sem diferenciar maiúsculas)."""
    return isinstance(nome_banco, str) and nome_banco.lower() == NOME_BANCO_TESTE.lower()


@pytest.fixture(scope="session", autouse=True)
def _trava_de_conexao():
    """Durante toda a sessão, troca a ``get_db_connection`` do ``database.py``
    (sem editar o arquivo) por uma versão que só conecta ao banco de teste.

    Usa um ``MonkeyPatch`` próprio, de sessão: um ``monkeypatch.undo()`` dentro
    de um teste desfaz o ``DB_CONFIG["database"]`` mas não esta trava. A conexão
    sem banco do ``_conectar_sem_banco`` (criação do schema) não passa por aqui.
    """
    original = MODULO_DATABASE.get_db_connection

    def conectar_so_ao_banco_de_teste():
        banco = MODULO_DATABASE.DB_CONFIG.get("database")
        if not _conexao_permitida(banco):
            raise ConexaoForaDoBancoDeTeste(
                f"Conexão recusada pela trava dos testes da parte 3: DB_CONFIG aponta "
                f"para o banco {banco!r}, e não para o banco de teste '{NOME_BANCO_TESTE}'."
            )
        return original()

    trava = pytest.MonkeyPatch()
    trava.setattr(MODULO_DATABASE, "get_db_connection", conectar_so_ao_banco_de_teste)
    yield
    trava.undo()


@pytest.fixture(scope="session")
def banco_teste() -> str:
    """Apaga, recria e monta o banco de teste uma vez por sessão."""
    try:
        conexao = _conectar_sem_banco()
    except mysql.connector.Error as erro:
        host = _dependencias.DB_CONFIG.get("host")
        porta = _dependencias.DB_CONFIG.get("port")
        pytest.skip(
            f"MySQL inacessível em {host}:{porta} (errno {erro.errno}): "
            "testes de integração da parte 3 pulados."
        )
    instrucoes = dividir_script_sql(
        CAMINHO_SCRIPT_SQL.read_text(encoding="utf-8"), NOME_BANCO_TESTE
    )
    cursor = conexao.cursor()
    try:
        cursor.execute(f"DROP DATABASE IF EXISTS `{NOME_BANCO_TESTE}`")
        for instrucao in instrucoes:
            cursor.execute(instrucao)
        conexao.commit()
    finally:
        cursor.close()
        conexao.close()
    return NOME_BANCO_TESTE


def _conferir_banco_ativo() -> None:
    """Garante que o database.py usado pela parte 3 aponta para o banco de teste."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT DATABASE() AS banco")
        ativo = (cursor.fetchone() or {}).get("banco") or ""
    if ativo.lower() != NOME_BANCO_TESTE.lower():
        pytest.exit(
            f"Abortado: a parte 3 estaria usando o banco '{ativo}', "
            f"e não o banco de teste '{NOME_BANCO_TESTE}'.",
            returncode=3,
        )


# Dados mínimos inseridos antes de cada teste de integração.
CPF_USUARIO = "111.222.333-44"
CPF_OUTRO_USUARIO = "555.666.777-88"
CPF_USUARIO_TIPO_ADMIN = "999.888.777-66"
CPF_INEXISTENTE = "000.111.222-33"

USUARIOS = (
    (CPF_USUARIO, "Maria Souza", "maria@exemplo.com", "Ab1cD2", "user"),
    (CPF_OUTRO_USUARIO, "João Lima", "joao@exemplo.com", "Ef3gH4", "user"),
    (CPF_USUARIO_TIPO_ADMIN, "Ana Admin", "ana@exemplo.com", "Ij5kL6", "admin"),
)
LOCAIS = (
    (1, "Quadra 1, Brasília", "-15.7801", "-47.9292"),
    # Latitude e longitude são DECIMAL: um local sem coordenadas fica com NULL.
    (2, "Local sem coordenadas", None, None),
)
TIPOS = (
    (1, "Buraco", "Buraco na via", 1),
    (2, "Poste apagado", "Iluminação pública", 1),
)
OCORRENCIAS = (
    (1, "Buraco", "Buraco grande na via", date(2026, 11, 13),
     datetime(2026, 11, 13, 9, 30), "Aberta", CPF_USUARIO, 1, 1),
    (2, "Poste apagado", "Poste sem luz", date(2026, 11, 14),
     datetime(2026, 11, 14, 20, 0), None, CPF_OUTRO_USUARIO, 1, 2),
)


def _limpar_e_popular() -> None:
    """Limpa as tabelas da parte 3 e insere os dados mínimos."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        for tabela in TABELAS_LIMPAS:
            cursor.execute(f"DELETE FROM {tabela}")
        try:
            cursor.executemany(
                "INSERT INTO Usuario (CPF, nome, email, senha, tipo) "
                "VALUES (%s, %s, %s, %s, %s)",
                USUARIOS,
            )
        except mysql.connector.DataError as erro:
            pytest.fail(
                "O scriptSistema.sql não está atualizado: as colunas de CPF devem ser "
                f"VARCHAR(14), para o CPF no formato 000.000.000-00 ({erro}).",
                pytrace=False,
            )
        cursor.executemany(
            "INSERT INTO `Local` (codigo, endereco, latitude, longitude) "
            "VALUES (%s, %s, %s, %s)",
            LOCAIS,
        )
        cursor.executemany(
            "INSERT INTO tipoOcorrencia (idtipoOcorrencia, nome, descricao, Local_codigo) "
            "VALUES (%s, %s, %s, %s)",
            TIPOS,
        )
        cursor.executemany(
            "INSERT INTO Ocorrencia (idOcorrencia, tipo, descricao, data, hora, status, "
            "Usuario_CPF, Local_codigo, tipoOcorrencia_idtipoOcorrencia) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            OCORRENCIAS,
        )


@pytest.fixture(autouse=True)
def _isolar_banco(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    """Aponta o database.py para o banco de teste em **todos** os testes.

    Nos testes de integração, também monta o banco, confere o banco ativo e
    recarrega os dados mínimos.
    """
    monkeypatch.setitem(_dependencias.DB_CONFIG, "database", NOME_BANCO_TESTE)
    if request.node.get_closest_marker("integracao"):
        request.getfixturevalue("banco_teste")
        _conferir_banco_ativo()
        _limpar_e_popular()
    yield


# ---------------------------------------------------------------------------
# App de teste
# ---------------------------------------------------------------------------

SECRET_KEY_TESTE = "chave-somente-para-testes-da-parte-3"


def criar_app_teste() -> Flask:
    """Cria um app Flask de teste, ainda sem nenhum Blueprint."""
    app = Flask(__name__)
    app.config.update(TESTING=True, SECRET_KEY=SECRET_KEY_TESTE)
    return app


def montar_app_com_rotas_temporarias(
    adicionar_rotas: Callable[[Blueprint], None],
    preparar_app: Optional[Callable[[Flask], None]] = None,
) -> Flask:
    """App de teste com o Blueprint da parte 3 mais rotas temporárias.

    As rotas temporárias existem só neste app; o app real nunca as recebe.
    """
    app = criar_app_teste()
    if preparar_app is not None:
        preparar_app(app)
    blueprint = criar_blueprint()
    adicionar_rotas(blueprint)
    app.register_blueprint(blueprint)
    return app


def cabecalho_usuario(cpf: str = CPF_USUARIO) -> dict:
    """Cabeçalho que identifica o usuário (identificação provisória)."""
    return {"X-Usuario-CPF": cpf}


def entrar_como_admin(cliente) -> None:
    """Grava ``session["is_admin"] = True``, como o login de administrador."""
    with cliente.session_transaction() as sessao:
        sessao["is_admin"] = True


@pytest.fixture
def app() -> Flask:
    """App de teste com só a parte 3, registrada por ``register_acompanhamento``."""
    aplicacao = criar_app_teste()
    register_acompanhamento(aplicacao)
    return aplicacao


@pytest.fixture
def cliente(app: Flask):
    """Test client do app de teste."""
    return app.test_client()


@pytest.fixture
def como_usuario(cliente):
    """Faz requisições como usuário: ``como_usuario("GET", url, cpf=...)``."""

    def requisitar(metodo: str, url: str, cpf: str = CPF_USUARIO, **kwargs):
        headers = {**kwargs.pop("headers", {}), **cabecalho_usuario(cpf)}
        return cliente.open(url, method=metodo, headers=headers, **kwargs)

    return requisitar


@pytest.fixture
def como_admin(cliente):
    """Faz requisições como administrador: ``como_admin("PATCH", url, json=...)``."""
    entrar_como_admin(cliente)

    def requisitar(metodo: str, url: str, **kwargs):
        return cliente.open(url, method=metodo, **kwargs)

    return requisitar
