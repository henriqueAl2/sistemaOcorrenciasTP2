"""Verificações da base de testes e do esqueleto do pacote."""

from __future__ import annotations

import sys

import mysql.connector
import pytest
from flask import session

from .. import _dependencias, register_acompanhamento
from .conftest import (
    CPF_USUARIO,
    NOME_BANCO_PRINCIPAL,
    NOME_BANCO_TESTE,
    ConexaoForaDoBancoDeTeste,
    cabecalho_usuario,
    criar_app_teste,
    _limpar_e_popular,
    dividir_script_sql,
    montar_app_com_rotas_temporarias,
    verificar_nome_banco_teste,
)


# --- trava de segurança do banco de teste ----------------------------------

def test_trava_recusa_banco_de_teste_igual_ao_alertadf_db_name():
    with pytest.raises(ValueError, match="banco principal"):
        verificar_nome_banco_teste("meu_banco", "MEU_BANCO")


@pytest.mark.parametrize("nome", ["sistemaOcorrencias", "SISTEMAOCORRENCIAS", "sistemaocorrencias"])
def test_trava_recusa_nome_sistemaocorrencias_sem_diferenciar_maiusculas(nome):
    with pytest.raises(ValueError, match="banco principal"):
        verificar_nome_banco_teste(nome, "outro_principal")


@pytest.mark.parametrize("nome", ["", "teste;DROP", "banco teste", "bancó"])
def test_trava_recusa_nome_que_nao_e_identificador_simples(nome):
    with pytest.raises(ValueError):
        verificar_nome_banco_teste(nome, "sistemaOcorrencias")


def test_trava_aceita_nome_de_teste_padrao():
    verificar_nome_banco_teste("sistemaOcorrencias_teste", "sistemaOcorrencias")


def test_testes_sem_integracao_tambem_apontam_para_o_banco_de_teste():
    assert _dependencias.DB_CONFIG["database"] == NOME_BANCO_TESTE


# --- execução do scriptSistema.sql ------------------------------------------

def test_divisor_de_script_separa_instrucoes_e_ignora_comentarios():
    texto = "-- comentário; com ponto e vírgula\nSET @A=1;\n\n  SELECT 2 ;\n-- fim\n"
    assert dividir_script_sql(texto, "banco_x") == ["SET @A=1", "SELECT 2"]


def test_divisor_de_script_troca_nome_do_schema_entre_crases():
    texto = "USE `sistemaOcorrencias`;\nCREATE TABLE `sistemaOcorrencias`.`Usuario` (x INT);"
    assert dividir_script_sql(texto, "banco_x") == [
        "USE `banco_x`",
        "CREATE TABLE `banco_x`.`Usuario` (x INT)",
    ]


def test_divisor_de_script_respeita_o_delimiter_dos_triggers():
    texto = (
        "SET @A=1;\n"
        "DELIMITER $$\n"
        "DROP TRIGGER IF EXISTS `t1`$$\n"
        "CREATE TRIGGER `t1` AFTER INSERT ON `x` FOR EACH ROW\n"
        "BEGIN\n"
        "    -- comentário dentro do trigger; com ponto e vírgula\n"
        "    INSERT INTO `y` VALUES (1);\n"
        "    INSERT INTO `z` VALUES (2);\n"
        "END$$\n"
        "DELIMITER ;\n"
        "SELECT 2;\n"
    )
    assert dividir_script_sql(texto, "banco_x") == [
        "SET @A=1",
        "DROP TRIGGER IF EXISTS `t1`",
        "CREATE TRIGGER `t1` AFTER INSERT ON `x` FOR EACH ROW\n"
        "BEGIN\n"
        "    INSERT INTO `y` VALUES (1);\n"
        "    INSERT INTO `z` VALUES (2);\n"
        "END",
        "SELECT 2",
    ]


def test_divisor_de_script_aceita_delimiter_em_minusculas_e_sem_quebra_final():
    texto = "delimiter //\nCREATE TRIGGER t BEGIN SELECT 1; END//\ndelimiter ;\nSELECT 3"
    assert dividir_script_sql(texto, "banco_x") == [
        "CREATE TRIGGER t BEGIN SELECT 1; END",
        "SELECT 3",
    ]


def test_script_sql_usa_utf8mb4_antes_de_criar_a_tabela_com_acento():
    """Sem ``SET NAMES utf8mb4``, o cliente ``mysql`` de um terminal sem UTF-8
    (Docker, CI ou cmd do Windows) cria a tabela ``NotificaÃ§Ã£o`` no lugar de
    ``Notificação``, e a parte 3 não a encontra."""
    from .conftest import CAMINHO_SCRIPT_SQL

    texto = CAMINHO_SCRIPT_SQL.read_text(encoding="utf-8")
    posicao = texto.find("SET NAMES utf8mb4;")
    assert posicao != -1
    assert posicao < texto.index("CREATE SCHEMA")


# --- esqueleto do pacote e app de teste -------------------------------------

def test_register_acompanhamento_registra_blueprint_com_prefixo_api():
    app = criar_app_teste()
    register_acompanhamento(app)
    assert "acompanhamento" in app.blueprints
    assert app.blueprints["acompanhamento"].url_prefix == "/api"


def test_rotas_temporarias_ficam_so_no_app_de_teste():
    def adicionar(bp):
        bp.add_url_rule("/_teste/ping", "ping", lambda: {"ok": True})

    app_temporario = montar_app_com_rotas_temporarias(adicionar)
    assert app_temporario.test_client().get("/api/_teste/ping").status_code == 200

    app_normal = criar_app_teste()
    register_acompanhamento(app_normal)
    assert app_normal.test_client().get("/api/_teste/ping").status_code == 404


def test_helpers_de_usuario_e_de_administrador():
    def adicionar(bp):
        def eco():
            from flask import request

            return {
                "cpf": request.headers.get("X-Usuario-CPF"),
                "is_admin": session.get("is_admin"),
            }

        bp.add_url_rule("/_teste/eco", "eco", eco)

    app = montar_app_com_rotas_temporarias(adicionar)
    cliente = app.test_client()
    assert cliente.get("/api/_teste/eco", headers=cabecalho_usuario("123")).get_json() == {
        "cpf": "123",
        "is_admin": None,
    }
    with cliente.session_transaction() as sessao:
        sessao["is_admin"] = True
    assert cliente.get("/api/_teste/eco").get_json()["is_admin"] is True


def test_fixture_app_registra_so_a_parte3(app):
    assert list(app.blueprints) == ["acompanhamento"]
    assert app.testing is True


def test_fixture_como_usuario_envia_o_cabecalho_x_usuario_cpf(app, como_usuario):
    resposta = como_usuario("GET", "/api/rota-que-nao-existe", cpf="12345678901")
    assert resposta.status_code == 404
    assert resposta.request.headers["X-Usuario-CPF"] == "12345678901"


def test_fixture_como_admin_grava_is_admin_na_sessao(cliente, como_admin):
    assert como_admin("GET", "/api/rota-que-nao-existe").status_code == 404
    with cliente.session_transaction() as sessao:
        assert sessao["is_admin"] is True


# --- banco de teste (integração) --------------------------------------------

@pytest.mark.integracao
def test_database_aponta_para_o_banco_de_teste_durante_integracao():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT DATABASE() AS banco")
        assert cursor.fetchone()["banco"].lower() == NOME_BANCO_TESTE.lower()


@pytest.mark.integracao
def test_banco_de_teste_tem_todas_as_tabelas_do_script():
    esperadas = {
        "usuario", "local", "tipoocorrencia", "ocorrencia", "alerta",
        "notificação", "pesquisa", "acompanhamento", "alertaregiao",
    }
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT LOWER(TABLE_NAME) AS tabela FROM INFORMATION_SCHEMA.TABLES "
            "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s)",
            (NOME_BANCO_TESTE,),
        )
        encontradas = {linha["tabela"] for linha in cursor.fetchall()}
    assert esperadas <= encontradas


@pytest.mark.integracao
def test_banco_de_teste_tem_as_views_e_o_trigger_de_alerta_do_script():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT LOWER(TABLE_NAME) AS nome FROM INFORMATION_SCHEMA.VIEWS "
            "WHERE LOWER(TABLE_SCHEMA) = LOWER(%s)",
            (NOME_BANCO_TESTE,),
        )
        views = {linha["nome"] for linha in cursor.fetchall()}
        cursor.execute(
            "SELECT TRIGGER_NAME AS nome FROM INFORMATION_SCHEMA.TRIGGERS "
            "WHERE LOWER(TRIGGER_SCHEMA) = LOWER(%s)",
            (NOME_BANCO_TESTE,),
        )
        triggers = {linha["nome"] for linha in cursor.fetchall()}
    assert {"vw_ocorrencias_mapa", "vw_estatisticas_regiao", "vw_relatorio_administrativo"} <= views
    assert "trg_after_insert_ocorrencia_alerta" in triggers


@pytest.mark.integracao
def test_limpeza_remove_os_alertas_criados_pelo_trigger_de_insercao():
    """Cada teste recomeça só com os alertas das 2 ocorrências mínimas."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute(
            "INSERT INTO Ocorrencia (idOcorrencia, tipo, descricao, data, hora, status, "
            "Usuario_CPF, Local_codigo, tipoOcorrencia_idtipoOcorrencia) "
            "VALUES (3, 'Buraco', 'Outro buraco', '2026-11-15', '2026-11-15 10:00:00', "
            "'Aberta', %s, 1, 1)",
            (CPF_USUARIO,),
        )
        cursor.execute("SELECT COUNT(*) AS n FROM alerta")
        assert cursor.fetchone()["n"] == 3
    _limpar_e_popular()
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS n FROM alerta")
        assert cursor.fetchone()["n"] == 2


@pytest.mark.integracao
def test_dados_minimos_sao_recarregados_antes_de_cada_teste():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS n FROM Usuario")
        assert cursor.fetchone()["n"] == 3
        cursor.execute("SELECT COUNT(*) AS n FROM Ocorrencia")
        assert cursor.fetchone()["n"] == 2


# --- trava no nível da conexão (get_db_connection do database.py) ----------


class _ConexaoFalsa:
    """Conexão mínima para o ``get_db_cursor`` sem MySQL."""

    def cursor(self, **kwargs):
        return self

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture
def conexoes_abertas(monkeypatch):
    """Troca ``mysql.connector.connect`` por um espião que nunca toca no MySQL
    e devolve a lista do ``DB_CONFIG["database"]`` de cada conexão pedida."""
    pedidas = []

    def conectar_espiao(**config):
        pedidas.append(config.get("database"))
        return _ConexaoFalsa()

    monkeypatch.setattr(mysql.connector, "connect", conectar_espiao)
    return pedidas


@pytest.mark.parametrize(
    "banco",
    [NOME_BANCO_PRINCIPAL, "sistemaOcorrencias", "SISTEMAOCORRENCIAS", "outro_banco", "", None],
    ids=["alertadf_db_name", "sistemaOcorrencias", "maiusculas", "outro", "vazio", "none"],
)
def test_trava_de_conexao_recusa_get_db_cursor_fora_do_banco_de_teste_sem_abrir_conexao(
    monkeypatch, conexoes_abertas, banco
):
    monkeypatch.setitem(_dependencias.DB_CONFIG, "database", banco)
    with pytest.raises(ConexaoForaDoBancoDeTeste, match="banco de teste"):
        with _dependencias.get_db_cursor():
            pass
    assert conexoes_abertas == []


def test_trava_de_conexao_vale_mesmo_se_o_teste_desfizer_o_monkeypatch(monkeypatch):
    """Caso que motivou a trava: um ``monkeypatch.undo()`` desfaz o
    ``DB_CONFIG["database"]`` do conftest e o devolve ao banco principal."""
    monkeypatch.undo()
    assert _dependencias.DB_CONFIG["database"] == NOME_BANCO_PRINCIPAL
    pedidas = []
    with pytest.MonkeyPatch.context() as espiao:
        espiao.setattr(mysql.connector, "connect", lambda **c: pedidas.append(c) or _ConexaoFalsa())
        with pytest.raises(ConexaoForaDoBancoDeTeste):
            with _dependencias.get_db_cursor(commit=True):
                pass
    assert pedidas == []


def test_trava_de_conexao_deixa_passar_o_banco_de_teste_sem_diferenciar_maiusculas(
    monkeypatch, conexoes_abertas
):
    monkeypatch.setitem(_dependencias.DB_CONFIG, "database", NOME_BANCO_TESTE.upper())
    with _dependencias.get_db_cursor():
        pass
    assert conexoes_abertas == [NOME_BANCO_TESTE.upper()]
