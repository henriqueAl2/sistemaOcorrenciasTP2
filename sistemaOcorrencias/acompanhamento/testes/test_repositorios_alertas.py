"""Testes de integração do SQL dos alertas por região (repositorios.py)."""

from __future__ import annotations

from decimal import Decimal as D

import mysql.connector
import pytest

from .. import _dependencias, alertas_regiao, repositorios
from ..erros import Conflito, DadosInvalidos, NaoEncontrado
from .conftest import CPF_INEXISTENTE, CPF_OUTRO_USUARIO, CPF_USUARIO

pytestmark = pytest.mark.integracao

INSERIR_BRUTO = (
    "INSERT INTO AlertaRegiao (idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, "
    "Usuario_CPF, tipoOcorrencia_idtipoOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)"
)


def _inserir_bruto(*linhas):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR_BRUTO, linhas)


def _alertas_no_banco():
    """``(id, latitude, longitude, raio, CPF, tipo)`` de cada linha, por id.

    As coordenadas são DECIMAL e vêm como ``Decimal`` (``D("0.5")`` é igual a
    ``Decimal("0.50000000")``)."""
    with _dependencias.get_db_cursor() as cursor:
        cursor.execute(
            "SELECT idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, Usuario_CPF, "
            "tipoOcorrencia_idtipoOcorrencia FROM AlertaRegiao ORDER BY idAlertaRegiao"
        )
        return [tuple(linha.values()) for linha in cursor.fetchall()]


def test_inserir_alerta_gera_o_proximo_id_grava_as_coordenadas_e_aceita_tipo_nulo():
    _inserir_bruto((4, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    with _dependencias.get_db_cursor(commit=True) as cursor:
        primeiro = repositorios.inserir_alerta(cursor, CPF_USUARIO, "-15.7801", "-47.9292", 5, None)
        segundo = repositorios.inserir_alerta(cursor, CPF_USUARIO, "10", "-180", 50, 2)
    assert (primeiro, segundo) == (5, 6)
    assert _alertas_no_banco() == [
        (4, D("0"), D("0"), 3, CPF_OUTRO_USUARIO, None),
        (5, D("-15.7801"), D("-47.9292"), 5, CPF_USUARIO, None),
        (6, D("10"), D("-180"), 50, CPF_USUARIO, 2),
    ]


def test_inserir_alerta_de_usuario_inexistente_gera_nao_encontrado():
    with pytest.raises(NaoEncontrado, match="Usuário não encontrado"):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_alerta(cursor, CPF_INEXISTENTE, "0", "0", 5, None)
    assert _alertas_no_banco() == []


def test_inserir_alerta_com_tipo_inexistente_gera_dados_invalidos():
    """O serviço confere o tipo antes; isto cobre o tipo apagado entre a
    conferência e o ``INSERT``: continua 400, e não 404 nem 503."""
    with pytest.raises(DadosInvalidos, match="Tipo de ocorrência não encontrado"):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_alerta(cursor, CPF_USUARIO, "0", "0", 5, 99)
    assert _alertas_no_banco() == []


def test_inserir_alerta_com_id_duplicado_gera_conflito(monkeypatch):
    _inserir_bruto((1, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    monkeypatch.setattr(repositorios, "proximo_id", lambda cursor, tabela: 1)
    with pytest.raises(Conflito):
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_alerta(cursor, CPF_USUARIO, "10", "10", 5, None)
    assert _alertas_no_banco() == [(1, D("0"), D("0"), 3, CPF_OUTRO_USUARIO, None)]


def test_inserir_alerta_outro_erro_de_integridade_nao_e_convertido():
    """Ex.: CPF NULL (erro 1048) continua ``IntegrityError`` e vira 503 na API."""
    with pytest.raises(mysql.connector.IntegrityError) as erro:
        with _dependencias.get_db_cursor(commit=True) as cursor:
            repositorios.inserir_alerta(cursor, None, "0", "0", 5, None)
    assert erro.value.errno == 1048
    assert erro.value.__cause__ is not erro.value


@pytest.mark.parametrize("id_tipo, existe", [(1, True), (2, True), (3, False), (99, False)])
def test_tipo_existe(id_tipo, existe):
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.tipo_existe(cursor, id_tipo) is existe


def test_listar_alertas_devolve_so_os_do_usuario_como_estao_no_banco():
    _inserir_bruto(
        (3, None, None, None, CPF_USUARIO, 2),
        (1, "-15.7801", "-47.9292", 5, CPF_USUARIO, None),
        (2, "0", "0", 3, CPF_OUTRO_USUARIO, None),
    )
    with _dependencias.get_db_cursor() as cursor:
        linhas = repositorios.listar_alertas(cursor, CPF_USUARIO)
    assert sorted(linhas, key=lambda linha: linha["id"]) == [
        {"id": 1, "cpf": CPF_USUARIO, "latitude": D("-15.7801"), "longitude": D("-47.9292"), "raio_km": 5, "id_tipo": None},
        {"id": 3, "cpf": CPF_USUARIO, "latitude": None, "longitude": None, "raio_km": None, "id_tipo": 2},
    ]


@pytest.mark.parametrize(
    "id_alerta, cpf, removidas, restantes",
    [(1, CPF_USUARIO, 1, [2]), (2, CPF_USUARIO, 0, [1, 2]), (99, CPF_USUARIO, 0, [1, 2])],
    ids=["do_dono", "de_outro_usuario", "inexistente"],
)
def test_remover_alerta_apaga_so_o_alerta_do_dono(id_alerta, cpf, removidas, restantes):
    _inserir_bruto((1, "0", "0", 3, CPF_USUARIO, None), (2, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    with _dependencias.get_db_cursor(commit=True) as cursor:
        assert repositorios.remover_alerta(cursor, id_alerta, cpf) == removidas
    assert [linha[0] for linha in _alertas_no_banco()] == restantes


def _inserir_ocorrencia_no_local_2():
    """Ocorrência 3, do tipo 1, no Local 2 (sem coordenadas: NULL)."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.execute(
            "INSERT INTO Ocorrencia (idOcorrencia, tipo, descricao, data, hora, status, Usuario_CPF, "
            "Local_codigo, tipoOcorrencia_idtipoOcorrencia) "
            "VALUES (3, 'Buraco', 'Outro buraco', NULL, NULL, NULL, %s, 2, 1)",
            (CPF_OUTRO_USUARIO,),
        )


@pytest.mark.parametrize(
    "id_ocorrencia, esperado",
    [(1, {"id": 1, "cpf_autor": CPF_USUARIO, "id_tipo": 1, "latitude": D("-15.7801"), "longitude": D("-47.9292")}),
     (2, {"id": 2, "cpf_autor": CPF_OUTRO_USUARIO, "id_tipo": 2, "latitude": D("-15.7801"), "longitude": D("-47.9292")}),
     (3, {"id": 3, "cpf_autor": CPF_OUTRO_USUARIO, "id_tipo": 1, "latitude": None, "longitude": None})],
    ids=["ocorrencia_1", "ocorrencia_2", "local_sem_coordenadas"],
)
def test_buscar_ocorrencia_com_local_traz_autor_tipo_e_coordenadas_do_local(id_ocorrencia, esperado):
    _inserir_ocorrencia_no_local_2()
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_ocorrencia_com_local(cursor, id_ocorrencia) == esperado


def test_buscar_ocorrencia_com_local_inexistente_devolve_none():
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_ocorrencia_com_local(cursor, 99) is None


def test_listar_todos_os_alertas_traz_os_de_todos_os_usuarios_com_tipo_nulo_e_preenchido():
    """As regras (tipo, distância, autor) são do serviço: aqui vêm todos."""
    _inserir_bruto(
        (2, "1", "2", 10, CPF_OUTRO_USUARIO, 2),
        (1, "-15.7801", "-47.9292", 5, CPF_USUARIO, None),
        (3, None, None, None, CPF_USUARIO, 1),
    )
    with _dependencias.get_db_cursor() as cursor:
        linhas = repositorios.listar_todos_os_alertas(cursor)
    assert sorted(linhas, key=lambda linha: linha["id"]) == [
        {"id": 1, "cpf": CPF_USUARIO, "latitude": D("-15.7801"), "longitude": D("-47.9292"), "raio_km": 5, "id_tipo": None},
        {"id": 2, "cpf": CPF_OUTRO_USUARIO, "latitude": D("1"), "longitude": D("2"), "raio_km": 10, "id_tipo": 2},
        {"id": 3, "cpf": CPF_USUARIO, "latitude": None, "longitude": None, "raio_km": None, "id_tipo": 1},
    ]


def test_repositorio_de_alertas_liga_o_servico_ao_banco():
    """Criar (com tipo e todos os tipos), listar, remover e notificar pelo serviço."""
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repo = repositorios.RepositorioAlertas(cursor)
        primeiro = alertas_regiao.criar_alerta(repo, CPF_USUARIO, -15.7801, -47.9292, 5, 1)
        segundo = alertas_regiao.criar_alerta(repo, CPF_USUARIO, 10, 20, 50)
        alertas_regiao.criar_alerta(repo, CPF_OUTRO_USUARIO, -15.78, -47.93, 1)
        with pytest.raises(DadosInvalidos, match="Tipo de ocorrência não encontrado"):
            alertas_regiao.criar_alerta(repo, CPF_USUARIO, 0, 0, 5, 99)
    assert primeiro == {"id": 1, "latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": 1}
    assert segundo == {"id": 2, "latitude": 10.0, "longitude": 20.0, "raio_km": 50, "id_tipo": None}
    with _dependencias.get_db_cursor(commit=True) as cursor:
        repo = repositorios.RepositorioAlertas(cursor)
        assert alertas_regiao.listar_alertas(repo, CPF_USUARIO) == [primeiro, segundo]
        alertas_regiao.remover_alerta(repo, CPF_USUARIO, 2)
        with pytest.raises(NaoEncontrado):
            alertas_regiao.remover_alerta(repo, CPF_USUARIO, 3)
        chamadas = []
        criadas = alertas_regiao.notificar_alertas_da_regiao(
            repo, 1, lambda cpf, mensagem, id_: chamadas.append((cpf, mensagem, id_))
        )
    assert [linha[0] for linha in _alertas_no_banco()] == [1, 3]
    # Ocorrência 1 (tipo 1, autora CPF_USUARIO, no Local 1): só o outro usuário é avisado.
    assert criadas == 1
    assert chamadas == [(CPF_OUTRO_USUARIO, "Nova ocorrência 1 na sua região", 1)]
