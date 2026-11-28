"""Testes de integração do SQL de status em repositorios.py (MySQL de teste)."""

from __future__ import annotations

import mysql.connector
import pytest
from mysql.connector import errorcode

from .. import _dependencias, repositorios
from .conftest import MODULO_DATABASE

pytestmark = pytest.mark.integracao


def _definir_status(id_ocorrencia, valor):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute(
            "UPDATE Ocorrencia SET status = %s WHERE idOcorrencia = %s", (valor, id_ocorrencia)
        )


def _ocorrencias_no_banco():
    """Todas as colunas de cada ocorrência, por id (para conferir o que mudou)."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute("SELECT * FROM Ocorrencia ORDER BY idOcorrencia")
        return cursor.fetchall()


@pytest.mark.parametrize(
    "id_ocorrencia, valor_no_banco",
    [(1, "Aberta"), (2, None), (1, ""), (1, "Fechada"), (1, "Em análise")],
    ids=["aberta", "null", "vazio", "desconhecido", "com_acento"],
)
def test_buscar_status_da_ocorrencia_devolve_id_e_status_como_no_banco(id_ocorrencia, valor_no_banco):
    """O repositório não interpreta o status: NULL, vazio e desconhecido saem
    como estão (quem os trata é o serviço)."""
    _definir_status(id_ocorrencia, valor_no_banco)
    with _dependencias.get_db_cursor() as cursor:
        linha = repositorios.buscar_status_da_ocorrencia(cursor, id_ocorrencia)
    assert linha == {"id": id_ocorrencia, "status": valor_no_banco}


def test_buscar_status_de_ocorrencia_inexistente_devolve_none():
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_status_da_ocorrencia(cursor, 99) is None


def _tentar_atualizar_em_outra_conexao(id_ocorrencia):
    """Tenta mudar o status em outra conexão, esperando no máximo 1 s pela trava.

    Devolve ``None`` se conseguiu, ou o ``errno`` do erro.
    """
    # Pela get_db_connection do database.py, que a trava do conftest só deixa
    # conectar ao banco de teste.
    conexao = MODULO_DATABASE.get_db_connection()
    cursor = conexao.cursor()
    try:
        cursor.execute("SET SESSION innodb_lock_wait_timeout = 1")
        cursor.execute(
            "UPDATE Ocorrencia SET status = 'Cancelada' WHERE idOcorrencia = %s", (id_ocorrencia,)
        )
        return None
    except mysql.connector.Error as erro:
        return erro.errno
    finally:
        conexao.rollback()
        cursor.close()
        conexao.close()


def test_buscar_status_para_atualizar_devolve_a_linha_e_trava_so_ela_ate_o_fim_da_transacao():
    """Duas mudanças de status simultâneas na mesma ocorrência não leem o mesmo
    status antigo: a segunda espera a primeira terminar."""
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_status_para_atualizar(cursor, 1) == {"id": 1, "status": "Aberta"}
        assert repositorios.buscar_status_para_atualizar(cursor, 99) is None
        assert _tentar_atualizar_em_outra_conexao(1) == errorcode.ER_LOCK_WAIT_TIMEOUT
        assert _tentar_atualizar_em_outra_conexao(2) is None  # as outras linhas ficam livres
    assert _tentar_atualizar_em_outra_conexao(1) is None  # fim da transação: trava liberada


def test_atualizar_status_altera_so_o_status_daquela_ocorrencia():
    antes = _ocorrencias_no_banco()
    with _dependencias.get_db_cursor(commit=True) as cursor:
        alteradas = repositorios.atualizar_status_da_ocorrencia(cursor, 2, "Em análise")
    assert alteradas == 1
    depois = _ocorrencias_no_banco()
    esperado = [dict(linha) for linha in antes]
    esperado[1]["status"] = "Em análise"
    assert depois == esperado  # as outras colunas e a ocorrência 1 não mudam


def test_atualizar_status_de_ocorrencia_inexistente_nao_altera_nada():
    antes = _ocorrencias_no_banco()
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.atualizar_status_da_ocorrencia(cursor, 99, "Cancelada") == 0
    assert _ocorrencias_no_banco() == antes


def test_repositorio_de_status_liga_o_servico_ao_banco():
    from .. import status

    with _dependencias.get_db_cursor(commit=True) as cursor:
        repo = repositorios.RepositorioStatus(cursor)
        assert status.consultar_status(repo, 2) == {
            "id": 2, "status": "Aberta", "proximos_status": ["Em análise", "Cancelada"],
        }
        resultado = status.alterar_status(
            repo, 2, "Em análise", listar_seguidores=lambda id_: [], notificar=None
        )
    assert resultado == {"id": 2, "status_anterior": "Aberta", "status": "Em análise"}
    assert [linha["status"] for linha in _ocorrencias_no_banco()] == ["Aberta", "Em análise"]
