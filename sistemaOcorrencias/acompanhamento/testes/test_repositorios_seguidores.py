"""Testes de integração do SQL de acompanhamento (tabela `Acompanhamento`)."""

from __future__ import annotations

from datetime import date

import mysql.connector
import pytest

from .. import _dependencias, repositorios, seguidores
from ..erros import Conflito, NaoEncontrado
from .conftest import CPF_INEXISTENTE, CPF_OUTRO_USUARIO, CPF_USUARIO, CPF_USUARIO_TIPO_ADMIN

pytestmark = pytest.mark.integracao

HOJE = date(2026, 11, 27)

SELECT_ACOMPANHAMENTOS = (
    "SELECT idAcompanhamento AS id, dataInicio, Usuario_CPF, Ocorrencia_idOcorrencia "
    "FROM Acompanhamento ORDER BY idAcompanhamento"
)
INSERIR_BRUTO = (
    "INSERT INTO Acompanhamento (idAcompanhamento, dataInicio, Usuario_CPF, "
    "Ocorrencia_idOcorrencia) VALUES (%s, %s, %s, %s)"
)


def _linhas_no_banco():
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(SELECT_ACOMPANHAMENTOS)
        return cursor.fetchall()


def _inserir_bruto(*linhas):
    """Insere linhas direto no banco, inclusive as antigas, sem ocorrência."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR_BRUTO, linhas)


def _linha(id_, data_inicio, cpf, id_ocorrencia):
    return {"id": id_, "dataInicio": data_inicio, "Usuario_CPF": cpf,
            "Ocorrencia_idOcorrencia": id_ocorrencia}


def test_inserir_acompanhamento_grava_com_id_maximo_mais_1_e_a_data():
    _inserir_bruto((4, date(2026, 11, 1), CPF_OUTRO_USUARIO, 1))
    with _dependencias.get_db_cursor(commit=True) as cursor:
        novo_id = repositorios.inserir_acompanhamento(cursor, CPF_USUARIO, 1, HOJE)
    assert novo_id == 5
    assert _linhas_no_banco() == [
        _linha(4, date(2026, 11, 1), CPF_OUTRO_USUARIO, 1),
        _linha(5, HOJE, CPF_USUARIO, 1),
    ]


def test_insercao_duplicada_que_escapa_do_servico_e_barrada_pelo_unique_e_vira_conflito():
    """Condição de corrida: duas gravações do mesmo par passam pela conferência do
    serviço; o índice ``uq_Acompanhamento_usuario_ocorrencia`` barra a segunda."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repositorios.inserir_acompanhamento(cursor, CPF_USUARIO, 1, HOJE)
    with pytest.raises(Conflito, match="Você já acompanha esta ocorrência") as erro:
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_acompanhamento(cursor, CPF_USUARIO, 1, HOJE)
    assert not isinstance(erro.value, mysql.connector.Error)
    assert isinstance(erro.value.__cause__, mysql.connector.IntegrityError)
    assert _linhas_no_banco() == [_linha(1, HOJE, CPF_USUARIO, 1)]


@pytest.mark.parametrize(
    "cpf, id_ocorrencia, mensagem_erro",
    [(CPF_INEXISTENTE, 1, "Usuário não encontrado"), (CPF_USUARIO, 99, "Ocorrência não encontrada")],
    ids=["usuario_inexistente", "ocorrencia_inexistente"],
)
def test_inserir_acompanhamento_com_fk_inexistente_gera_nao_encontrado(cpf, id_ocorrencia, mensagem_erro):
    with pytest.raises(NaoEncontrado, match=mensagem_erro):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_acompanhamento(cursor, cpf, id_ocorrencia, HOJE)
    assert _linhas_no_banco() == []


@pytest.mark.parametrize(
    "cpf, id_ocorrencia, esperado",
    [(CPF_USUARIO, 1, True), (CPF_USUARIO, 2, False), (CPF_OUTRO_USUARIO, 1, False)],
    ids=["segue", "nao_segue", "outro_usuario"],
)
def test_acompanhamento_existe(cpf, id_ocorrencia, esperado):
    _inserir_bruto((1, HOJE, CPF_USUARIO, 1), (2, None, CPF_OUTRO_USUARIO, None))
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.acompanhamento_existe(cursor, cpf, id_ocorrencia) is esperado


def test_remover_acompanhamento_remove_so_o_vinculo_e_devolve_as_linhas_removidas():
    _inserir_bruto(
        (1, HOJE, CPF_USUARIO, 1),
        (2, HOJE, CPF_OUTRO_USUARIO, 1),   # outro usuário, mesma ocorrência
        (3, HOJE, CPF_USUARIO, 2),         # mesmo usuário, outra ocorrência
        (4, None, CPF_USUARIO, None),      # linha antiga, sem ocorrência
    )
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.remover_acompanhamento(cursor, CPF_USUARIO, 1) == 1
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.remover_acompanhamento(cursor, CPF_USUARIO, 1) == 0
    assert [linha["id"] for linha in _linhas_no_banco()] == [2, 3, 4]


def test_listar_acompanhamentos_junta_ocorrencia_tipo_e_local_e_ignora_linhas_sem_ocorrencia():
    # O texto livre Ocorrencia.tipo difere do nome do tipoOcorrencia: vale o nome.
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute("UPDATE Ocorrencia SET tipo = %s WHERE idOcorrencia = 1", ("texto livre",))
    _inserir_bruto(
        (1, date(2026, 11, 20), CPF_USUARIO, 2),
        (2, None, CPF_USUARIO, None),               # linha antiga, sem ocorrência
        (3, HOJE, CPF_OUTRO_USUARIO, 1),            # de outro usuário
        (4, HOJE, CPF_USUARIO, 1),
        (5, None, CPF_USUARIO_TIPO_ADMIN, None),    # linha antiga de outro usuário
    )
    with _dependencias.get_db_cursor() as cursor:
        linhas = repositorios.listar_acompanhamentos(cursor, CPF_USUARIO)
    assert linhas == [
        {"id_acompanhamento": 1, "id_ocorrencia": 2, "tipo": "Poste apagado",
         "descricao": "Poste sem luz", "status": None, "endereco": "Quadra 1, Brasília",
         "data_inicio": date(2026, 11, 20)},
        {"id_acompanhamento": 4, "id_ocorrencia": 1, "tipo": "Buraco",
         "descricao": "Buraco grande na via", "status": "Aberta",
         "endereco": "Quadra 1, Brasília", "data_inicio": HOJE},
    ]


def test_listar_acompanhamentos_so_com_linhas_antigas_devolve_lista_vazia():
    _inserir_bruto((1, None, CPF_USUARIO, None), (2, date(2020, 1, 1), CPF_USUARIO, None))
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.listar_acompanhamentos(cursor, CPF_USUARIO) == []


def test_inserir_acompanhamento_outro_erro_de_integridade_nao_e_convertido():
    """Ex.: CPF NULL (erro 1048) continua ``IntegrityError`` e vira 503 na API."""
    with pytest.raises(mysql.connector.IntegrityError) as erro:
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_acompanhamento(cursor, None, 1, HOJE)
    assert erro.value.errno == 1048
    assert erro.value.__cause__ is not erro.value
    assert _linhas_no_banco() == []

@pytest.mark.parametrize(
    "id_ocorrencia, esperado",
    [(1, [CPF_USUARIO, CPF_OUTRO_USUARIO, CPF_USUARIO_TIPO_ADMIN]), (2, [CPF_OUTRO_USUARIO]),
     (99, [])],
    ids=["varios_seguidores", "um_seguidor", "sem_seguidores"],
)
def test_listar_seguidores_no_banco_devolve_cpfs_sem_repeticao(id_ocorrencia, esperado):
    _inserir_bruto(
        (1, HOJE, CPF_USUARIO_TIPO_ADMIN, 1),
        (2, HOJE, CPF_USUARIO, 1),
        (3, HOJE, CPF_OUTRO_USUARIO, 1),
        (4, HOJE, CPF_OUTRO_USUARIO, 2),
        (5, None, CPF_USUARIO, None),  # linha antiga, sem ocorrência
    )
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.listar_seguidores(cursor, id_ocorrencia) == esperado


def test_repositorio_de_acompanhamentos_liga_o_servico_ao_banco():
    """O adaptador com cursor cumpre a mesma interface do fake (testes/fakes.py)."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repo = repositorios.RepositorioAcompanhamentos(cursor)
        assert repo.ocorrencia_existe(1) is True
        assert repo.ocorrencia_existe(99) is False
        assert seguidores.seguir(repo, CPF_USUARIO, 2, hoje=date(2026, 11, 20)) == {
            "id_ocorrencia": 2, "data_inicio": date(2026, 11, 20),
        }
        seguidores.seguir(repo, CPF_USUARIO, 1, hoje=HOJE)
        seguidores.seguir(repo, CPF_OUTRO_USUARIO, 1, hoje=HOJE)
        assert seguidores.esta_acompanhando(repo, CPF_USUARIO, 1) is True
        lista = seguidores.listar_acompanhamentos(repo, CPF_USUARIO)
        assert [item["id_ocorrencia"] for item in lista] == [1, 2]
        assert seguidores.seguidores_de(repo, 1) == [CPF_USUARIO, CPF_OUTRO_USUARIO]
        seguidores.deixar_de_seguir(repo, CPF_USUARIO, 1)
        assert seguidores.esta_acompanhando(repo, CPF_USUARIO, 1) is False
    assert _linhas_no_banco() == [
        _linha(1, date(2026, 11, 20), CPF_USUARIO, 2),
        _linha(3, HOJE, CPF_OUTRO_USUARIO, 1),
    ]


def test_listar_seguidores_com_cursor_usa_a_transacao_recebida():
    """Versão interna para a mudança de status: usa o cursor recebido e
    enxerga o que a mesma transação acabou de gravar."""
    _inserir_bruto((1, HOJE, CPF_OUTRO_USUARIO, 1), (2, None, CPF_USUARIO, None))
    with _dependencias.get_db_cursor() as cursor:
        repositorios.inserir_acompanhamento(cursor, CPF_USUARIO, 1, HOJE)  # sem commit
        assert seguidores.listar_seguidores(cursor, 1) == [CPF_USUARIO, CPF_OUTRO_USUARIO]
        assert seguidores.listar_seguidores(cursor, 2) == []
    # Sem commit, nada ficou gravado.
    assert [linha["id"] for linha in _linhas_no_banco()] == [1, 2]
