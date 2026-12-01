"""Testes de repositorios.py (unidade e integração com o MySQL de teste)."""

from __future__ import annotations

import pytest

from .. import _dependencias, repositorios
from .conftest import CPF_INEXISTENTE, CPF_USUARIO


@pytest.mark.parametrize("tabela", ["Usuario", "alerta", "Notificação; DROP TABLE x", "notificação"])
def test_proximo_id_rejeita_tabela_fora_da_lista_permitida(tabela):
    with pytest.raises(ValueError, match="não permitida"):
        repositorios.proximo_id(object(), tabela)


INSERCOES_DE_TESTE = {
    "Notificação": (
        "INSERT INTO `Notificação` (`idNotificação`, mensagem, dataHora, lida, Usuario_CPF) "
        "VALUES (%s, 'Teste', NOW(), 'nao', %s)"
    ),
    "Acompanhamento": (
        "INSERT INTO Acompanhamento (idAcompanhamento, dataInicio, Usuario_CPF) "
        "VALUES (%s, CURDATE(), %s)"
    ),
    "AlertaRegiao": (
        "INSERT INTO AlertaRegiao (idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, "
        "Usuario_CPF) VALUES (%s, '-15.78', '-47.93', 5, %s)"
    ),
}


@pytest.mark.integracao
@pytest.mark.parametrize("tabela", sorted(repositorios.COLUNAS_DE_ID))
def test_proximo_id_em_tabela_vazia_e_1(tabela):
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.proximo_id(cursor, tabela) == 1


@pytest.mark.integracao
@pytest.mark.parametrize("tabela", sorted(repositorios.COLUNAS_DE_ID))
def test_proximo_id_e_o_maximo_mais_1(tabela):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        for id_existente in (3, 7, 5):
            cursor.execute(INSERCOES_DE_TESTE[tabela], (id_existente, CPF_USUARIO))
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.proximo_id(cursor, tabela) == 8


@pytest.mark.integracao
def test_buscar_usuario_por_cpf_encontra_o_usuario_sem_a_senha():
    with _dependencias.get_db_cursor() as cursor:
        usuario = repositorios.buscar_usuario_por_cpf(cursor, CPF_USUARIO)
    assert usuario == {"cpf": CPF_USUARIO, "nome": "Maria Souza", "tipo": "user"}


@pytest.mark.integracao
def test_buscar_usuario_por_cpf_inexistente_devolve_none():
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.buscar_usuario_por_cpf(cursor, CPF_INEXISTENTE) is None


@pytest.mark.integracao
@pytest.mark.parametrize("id_ocorrencia, existe", [(1, True), (2, True), (99, False)])
def test_ocorrencia_existe(id_ocorrencia, existe):
    with _dependencias.get_db_cursor() as cursor:
        assert repositorios.ocorrencia_existe(cursor, id_ocorrencia) is existe


def test_repositorio_nunca_apaga_notificacoes():
    """`pesquisa` referencia `Notificação` com FK NOT NULL: nenhum SQL
    da parte 3 pode apagar notificações."""
    import inspect
    import re

    fonte = inspect.getsource(repositorios)
    assert not re.search(r"(DELETE|TRUNCATE|DROP)\b[^\"']*Notifica", fonte, re.IGNORECASE)


def _interface_publica(classe) -> dict:
    """Métodos públicos da classe e os nomes dos seus parâmetros."""
    import inspect

    return {
        nome: list(inspect.signature(metodo).parameters)
        for nome, metodo in inspect.getmembers(classe, inspect.isfunction)
        if not nome.startswith("_")
    }


@pytest.mark.parametrize(
    "real, falso",
    [("RepositorioNotificacoes", "NotificacoesFalsas"),
     ("RepositorioAcompanhamentos", "AcompanhamentosFalsos"),
     ("RepositorioStatus", "StatusFalsos"),
     ("RepositorioAlertas", "AlertasFalsos")],
    ids=["notificacoes", "acompanhamentos", "status", "alertas"],
)
def test_fakes_tem_a_mesma_interface_do_repositorio_real(real, falso):
    from . import fakes

    assert _interface_publica(getattr(fakes, falso)) == _interface_publica(
        getattr(repositorios, real)
    )
