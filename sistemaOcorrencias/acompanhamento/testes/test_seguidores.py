"""Testes de unidade de seguidores.py (sem banco e sem Flask)."""

from __future__ import annotations

from datetime import date

import pytest

from .. import seguidores
from ..erros import Conflito, NaoEncontrado
from .fakes import AcompanhamentosFalsos

CPF = "111.222.333-44"
OUTRO_CPF = "555.666.777-88"
HOJE = date(2026, 11, 27)

#: Ocorrências como o JOIN do repositório as devolve. ``autor`` só documenta
#: o cenário: o serviço não olha o autor.
OCORRENCIAS = {
    1: {"tipo": "Buraco", "descricao": "Buraco grande na via", "status": "Aberta",
        "endereco": "Quadra 1, Brasília", "autor": CPF},
    2: {"tipo": "Poste apagado", "descricao": "Poste sem luz", "status": None,
        "endereco": "Quadra 1, Brasília"},
    3: {"tipo": "Buraco", "descricao": "Já consertado", "status": "Resolvida",
        "endereco": "Quadra 2, Brasília"},
    4: {"tipo": "Poste apagado", "descricao": "Registro duplicado", "status": "Cancelada",
        "endereco": "Quadra 2, Brasília"},
}


def _repo(acompanhamentos=()) -> AcompanhamentosFalsos:
    return AcompanhamentosFalsos(ocorrencias=OCORRENCIAS, acompanhamentos=acompanhamentos)


def _acompanhamento(id_, cpf, id_ocorrencia, data_inicio=HOJE):
    """Linha de acompanhamento como o banco a guarda."""
    return {"id": id_, "cpf": cpf, "id_ocorrencia": id_ocorrencia, "data_inicio": data_inicio}


# ---------------------------------------------------------------------------
# Seguir
# ---------------------------------------------------------------------------


def test_seguir_ocorrencia_inexistente_gera_nao_encontrado():
    repo = _repo()
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        seguidores.seguir(repo, CPF, 99, hoje=HOJE)
    assert repo.linhas == []


def test_seguir_ocorrencia_que_ja_segue_gera_conflito():
    repo = _repo([_acompanhamento(1, CPF, 1, date(2026, 11, 1))])
    with pytest.raises(Conflito, match="Você já acompanha esta ocorrência"):
        seguidores.seguir(repo, CPF, 1, hoje=HOJE)
    assert repo.linhas == [_acompanhamento(1, CPF, 1, date(2026, 11, 1))]


def test_seguir_grava_data_de_hoje_e_id_gerado_e_devolve_ocorrencia_e_data():
    # Já há um acompanhamento (id 4) de outro usuário: o novo recebe o id 5.
    repo = _repo([_acompanhamento(4, OUTRO_CPF, 1, date(2026, 11, 1))])
    resultado = seguidores.seguir(repo, CPF, 1, hoje=HOJE)
    assert resultado == {"id_ocorrencia": 1, "data_inicio": HOJE}
    assert repo.linhas[-1] == _acompanhamento(5, CPF, 1, HOJE)


@pytest.mark.parametrize(
    "id_ocorrencia", [1, 3, 4], ids=["propria_ocorrencia", "status_resolvida", "status_cancelada"]
)
def test_seguir_a_propria_ocorrencia_ou_com_status_final_e_permitido(id_ocorrencia):
    repo = _repo()
    assert seguidores.seguir(repo, CPF, id_ocorrencia, hoje=HOJE) == {
        "id_ocorrencia": id_ocorrencia, "data_inicio": HOJE,
    }
    assert repo.linhas == [_acompanhamento(1, CPF, id_ocorrencia, HOJE)]


# ---------------------------------------------------------------------------
# Deixar de seguir
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "id_ocorrencia", [2, 99], ids=["outro_usuario_segue", "ocorrencia_inexistente"]
)
def test_deixar_de_seguir_ocorrencia_que_nao_segue_gera_nao_encontrado(id_ocorrencia):
    linhas = [_acompanhamento(1, OUTRO_CPF, 2), _acompanhamento(2, CPF, 1)]
    repo = _repo(linhas)
    with pytest.raises(NaoEncontrado, match="Você não acompanha esta ocorrência"):
        seguidores.deixar_de_seguir(repo, CPF, id_ocorrencia)
    assert repo.linhas == linhas


def test_deixar_de_seguir_remove_so_o_vinculo_do_usuario_com_a_ocorrencia():
    repo = _repo([
        _acompanhamento(1, CPF, 1),
        _acompanhamento(2, OUTRO_CPF, 1),  # outro usuário, mesma ocorrência
        _acompanhamento(3, CPF, 2),        # mesmo usuário, outra ocorrência
    ])
    assert seguidores.deixar_de_seguir(repo, CPF, 1) is None
    assert repo.linhas == [_acompanhamento(2, OUTRO_CPF, 1), _acompanhamento(3, CPF, 2)]
    # Depois de deixar de seguir, pode seguir de novo.
    seguidores.seguir(repo, CPF, 1, hoje=HOJE)
    assert repo.linhas[-1] == _acompanhamento(4, CPF, 1, HOJE)


# ---------------------------------------------------------------------------
# Consultar e listar
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cpf, id_ocorrencia, esperado",
    [(CPF, 1, True), (CPF, 2, False), (OUTRO_CPF, 1, False)],
    ids=["segue", "nao_segue", "outro_usuario"],
)
def test_esta_acompanhando_devolve_true_ou_false(cpf, id_ocorrencia, esperado):
    repo = _repo([_acompanhamento(1, CPF, 1)])
    assert seguidores.esta_acompanhando(repo, cpf, id_ocorrencia) is esperado


def test_esta_acompanhando_ocorrencia_inexistente_gera_nao_encontrado():
    repo = _repo([_acompanhamento(1, CPF, 1)])
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        seguidores.esta_acompanhando(repo, CPF, 99)


def test_listar_acompanhamentos_traz_so_os_do_usuario_com_os_campos_documentados():
    repo = _repo([
        _acompanhamento(1, CPF, 2),
        _acompanhamento(2, OUTRO_CPF, 1),        # de outro usuário
        _acompanhamento(3, CPF, None, None),     # linha antiga, sem ocorrência
    ])
    assert seguidores.listar_acompanhamentos(repo, CPF) == [
        {"id_ocorrencia": 2, "tipo": "Poste apagado", "descricao": "Poste sem luz",
         "status": "Aberta", "endereco": "Quadra 1, Brasília", "data_inicio": HOJE},
    ]


def test_listar_acompanhamentos_sem_nenhum_devolve_lista_vazia():
    repo = _repo([_acompanhamento(1, OUTRO_CPF, 1), _acompanhamento(2, CPF, None, None)])
    assert seguidores.listar_acompanhamentos(repo, CPF) == []


def test_listar_acompanhamentos_do_mais_recente_para_o_mais_antigo():
    # Mesma data_inicio (ids 2 e 4): o id maior, que foi seguido depois, vem antes.
    repo = _repo([
        _acompanhamento(1, CPF, 1, date(2026, 11, 20)),
        _acompanhamento(2, CPF, 2, date(2026, 11, 25)),
        _acompanhamento(3, CPF, 3, date(2026, 11, 27)),
        _acompanhamento(4, CPF, 4, date(2026, 11, 25)),
    ])
    lista = seguidores.listar_acompanhamentos(repo, CPF)
    assert [(item["id_ocorrencia"], item["data_inicio"]) for item in lista] == [
        (3, date(2026, 11, 27)), (4, date(2026, 11, 25)), (2, date(2026, 11, 25)),
        (1, date(2026, 11, 20)),
    ]


# ---------------------------------------------------------------------------
# Seguidores de uma ocorrência (usado na mudança de status)
# ---------------------------------------------------------------------------

TERCEIRO_CPF = "999.888.777-66"


@pytest.mark.parametrize(
    "id_ocorrencia, esperado",
    [(1, [CPF, OUTRO_CPF, TERCEIRO_CPF]), (2, [OUTRO_CPF]), (3, [])],
    ids=["varios_seguidores", "um_seguidor", "sem_seguidores"],
)
def test_seguidores_de_devolve_os_cpfs_sem_repeticao(id_ocorrencia, esperado):
    repo = _repo([
        _acompanhamento(1, TERCEIRO_CPF, 1),
        _acompanhamento(2, CPF, 1),
        _acompanhamento(3, OUTRO_CPF, 1),
        _acompanhamento(4, OUTRO_CPF, 2),
        _acompanhamento(5, CPF, None, None),  # linha antiga, sem ocorrência
    ])
    assert seguidores.seguidores_de(repo, id_ocorrencia) == esperado
