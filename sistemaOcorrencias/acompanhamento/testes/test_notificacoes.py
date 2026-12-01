"""Testes de unidade de notificacoes.py (sem banco e sem Flask)."""

from __future__ import annotations

from datetime import datetime

import pytest

from .. import notificacoes
from .._dependencias import TextoCurto
from ..erros import DadosInvalidos, NaoEncontrado
from .fakes import NotificacoesFalsas

#: Status válidos de uma ocorrência.
STATUS_VALIDOS = ("Aberta", "Em análise", "Em andamento", "Resolvida", "Cancelada")
#: Maior id de ocorrência usado para testar o tamanho das mensagens.
MAIOR_ID_PREVISTO = 999999


def test_mensagem_mudanca_status_segue_o_modelo():
    assert (
        notificacoes.mensagem_mudanca_status(12, "Em análise")
        == "Ocorrência 12 mudou para Em análise"
    )


def test_mensagem_nova_ocorrencia_segue_o_modelo():
    assert notificacoes.mensagem_nova_ocorrencia(7) == "Nova ocorrência 7 na sua região"


@pytest.mark.parametrize(
    "mensagem",
    [notificacoes.mensagem_mudanca_status(MAIOR_ID_PREVISTO, status) for status in STATUS_VALIDOS]
    + [notificacoes.mensagem_nova_ocorrencia(MAIOR_ID_PREVISTO)],
    ids=[f"status={status}" for status in STATUS_VALIDOS] + ["nova_ocorrencia"],
)
def test_mensagens_no_pior_caso_passam_no_texto_curto(mensagem):
    assert len(mensagem) <= 45
    assert str(TextoCurto(mensagem)) == mensagem


# ---------------------------------------------------------------------------
# Criar notificação (serviço com repositório falso)
# ---------------------------------------------------------------------------

CPF = "111.222.333-44"
CPF_ONZE_DIGITOS = "11122233344"
OUTRO_CPF = "555.666.777-88"
AGORA = datetime(2026, 11, 27, 15, 30, 0)


def _repo(**kwargs) -> NotificacoesFalsas:
    kwargs.setdefault("usuarios", [CPF, OUTRO_CPF])
    kwargs.setdefault("ocorrencias", [1, 2])
    return NotificacoesFalsas(**kwargs)


@pytest.mark.parametrize(
    "mensagem",
    ["", "x" * 46, "Ocorrência #1 mudou", "Ocorrência 1: Aberta", "Atenção!", " Começa com espaço", None, 123],
    ids=["vazia", "46_caracteres", "cerquilha", "dois_pontos", "exclamacao", "espaco_no_inicio", "none", "int"],
)
def test_criar_notificacao_com_mensagem_invalida_gera_dados_invalidos(mensagem):
    repo = _repo()
    with pytest.raises(DadosInvalidos, match="Mensagem inválida"):
        notificacoes.registrar_notificacao(repo, CPF, mensagem, agora=AGORA)
    assert repo.linhas == []


def test_criar_notificacao_para_usuario_inexistente_gera_nao_encontrado():
    repo = _repo(usuarios=[OUTRO_CPF])
    with pytest.raises(NaoEncontrado, match="Usuário não encontrado"):
        notificacoes.registrar_notificacao(repo, CPF, "Teste", agora=AGORA)
    assert repo.linhas == []


@pytest.mark.parametrize("cpf", [CPF_ONZE_DIGITOS, CPF], ids=["onze_digitos", "formatado"])
def test_criar_notificacao_grava_nao_lida_com_agora_e_cpf_normalizado(cpf):
    repo = _repo()
    notificacao = notificacoes.registrar_notificacao(
        repo, cpf, "Ocorrência 1 mudou para Em análise", id_ocorrencia=1, agora=AGORA
    )
    assert repo.linhas == [
        {
            "id": 1,
            "mensagem": "Ocorrência 1 mudou para Em análise",
            "data_hora": AGORA,
            "lida": "nao",
            "cpf": CPF,
            "id_ocorrencia": 1,
        }
    ]
    assert notificacao == {
        "id": 1,
        "mensagem": "Ocorrência 1 mudou para Em análise",
        "data_hora": AGORA,
        "lida": False,
        "id_ocorrencia": 1,
    }


def test_criar_notificacao_com_mensagem_de_45_caracteres_e_aceita():
    repo = _repo()
    mensagem = "a" * 45
    notificacao = notificacoes.registrar_notificacao(repo, CPF, mensagem, agora=AGORA)
    assert notificacao["mensagem"] == mensagem
    assert repo.linhas[0]["mensagem"] == mensagem


def test_criar_notificacao_sem_ocorrencia_grava_nulo():
    repo = _repo()
    notificacao = notificacoes.registrar_notificacao(repo, CPF, "Aviso geral", agora=AGORA)
    assert notificacao["id_ocorrencia"] is None
    assert repo.linhas[0]["id_ocorrencia"] is None


@pytest.mark.parametrize("cpf", ["", "1112223334", "111.222.333.44", "abc", None])
def test_criar_notificacao_com_cpf_invalido_gera_dados_invalidos(cpf):
    repo = _repo()
    with pytest.raises(DadosInvalidos, match="CPF inválido"):
        notificacoes.registrar_notificacao(repo, cpf, "Teste", agora=AGORA)
    assert repo.linhas == []


def test_criar_notificacao_com_ocorrencia_inexistente_gera_nao_encontrado():
    repo = _repo(ocorrencias=[1])
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        notificacoes.registrar_notificacao(repo, CPF, "Teste", id_ocorrencia=99, agora=AGORA)
    assert repo.linhas == []


@pytest.mark.parametrize("id_ocorrencia", ["1", True, 1.0], ids=["texto", "bool", "float"])
def test_criar_notificacao_com_id_ocorrencia_que_nao_e_inteiro_gera_dados_invalidos(id_ocorrencia):
    repo = _repo()
    with pytest.raises(DadosInvalidos, match="id_ocorrencia"):
        notificacoes.registrar_notificacao(
            repo, CPF, "Teste", id_ocorrencia=id_ocorrencia, agora=AGORA
        )
    assert repo.linhas == []


def test_criar_notificacao_sem_agora_injetado_usa_a_hora_atual_sem_microssegundos():
    repo = _repo()
    antes = datetime.now().replace(microsecond=0)
    notificacao = notificacoes.registrar_notificacao(repo, CPF, "Teste")
    depois = datetime.now()
    gravada = repo.linhas[0]["data_hora"]
    assert isinstance(gravada, datetime)
    assert antes <= gravada <= depois
    assert gravada.microsecond == 0
    assert notificacao["data_hora"] == gravada


# ---------------------------------------------------------------------------
# Listar e contar
# ---------------------------------------------------------------------------


def _linha(id_, cpf=CPF, lida="nao", data_hora=AGORA, mensagem=None, id_ocorrencia=None):
    """Linha de notificação como o banco devolve."""
    return {
        "id": id_,
        "mensagem": mensagem if mensagem is not None else f"Aviso {id_}",
        "data_hora": data_hora,
        "lida": lida,
        "cpf": cpf,
        "id_ocorrencia": id_ocorrencia,
    }


def test_listar_notificacoes_devolve_so_as_do_proprio_usuario():
    repo = _repo(
        notificacoes=[
            _linha(1, lida="sim", id_ocorrencia=1),
            _linha(2, cpf=OUTRO_CPF),
            _linha(3, lida=None),
        ]
    )
    lista = notificacoes.listar_notificacoes(repo, CPF)
    assert sorted(lista, key=lambda n: n["id"]) == [
        {"id": 1, "mensagem": "Aviso 1", "data_hora": AGORA, "lida": True, "id_ocorrencia": 1},
        {"id": 3, "mensagem": "Aviso 3", "data_hora": AGORA, "lida": False, "id_ocorrencia": None},
    ]


def test_listar_notificacoes_sem_notificacoes_devolve_lista_vazia():
    repo = _repo(notificacoes=[_linha(1, cpf=OUTRO_CPF)])
    assert notificacoes.listar_notificacoes(repo, CPF) == []


def test_listar_notificacoes_da_mais_recente_para_a_mais_antiga():
    """Empate na data: id maior primeiro. ``data_hora`` NULL vai para o fim."""
    repo = _repo(
        notificacoes=[
            _linha(1, data_hora=datetime(2026, 11, 20, 8, 0)),
            _linha(2, data_hora=None),
            _linha(3, data_hora=datetime(2026, 11, 25, 8, 0)),
            _linha(4, data_hora=datetime(2026, 11, 20, 8, 0)),
            _linha(5, data_hora=datetime(2026, 11, 21, 8, 0)),
            _linha(6, data_hora=None),
        ]
    )
    ids = [n["id"] for n in notificacoes.listar_notificacoes(repo, CPF)]
    assert ids == [3, 5, 4, 1, 6, 2]


@pytest.mark.parametrize(
    "lida, ids_esperados",
    [(True, [3, 1]), (False, [5, 4, 2]), (None, [5, 4, 3, 2, 1])],
    ids=["lidas", "nao_lidas_inclusive_null", "sem_filtro"],
)
def test_listar_notificacoes_filtra_por_lida(lida, ids_esperados):
    repo = _repo(
        notificacoes=[
            _linha(1, lida="sim"),
            _linha(2, lida="nao"),
            _linha(3, lida="sim"),
            _linha(4, lida=None),
            _linha(5, lida="nao"),
            _linha(6, cpf=OUTRO_CPF, lida="sim"),
        ]
    )
    lista = notificacoes.listar_notificacoes(repo, CPF, lida=lida)
    assert [n["id"] for n in lista] == ids_esperados


@pytest.mark.parametrize(
    "linhas, total",
    [
        ([_linha(1, lida="nao"), _linha(2, lida=None), _linha(3, lida="sim"),
          _linha(4, cpf=OUTRO_CPF, lida="nao")], 2),
        ([_linha(1, lida="sim"), _linha(2, cpf=OUTRO_CPF, lida="nao")], 0),
        ([], 0),
    ],
    ids=["com_pendentes", "todas_lidas", "sem_notificacoes"],
)
def test_contar_nao_lidas_conta_so_as_do_usuario(linhas, total):
    repo = _repo(notificacoes=linhas)
    assert notificacoes.contar_nao_lidas(repo, CPF) == total


# ---------------------------------------------------------------------------
# Marcar como lida
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lida_antes", ["nao", None, "sim"], ids=["nao_lida", "null", "ja_lida"])
def test_marcar_como_lida_a_propria_notificacao(lida_antes):
    repo = _repo(notificacoes=[_linha(1, lida=lida_antes, id_ocorrencia=2), _linha(2, lida="nao")])
    notificacao = notificacoes.marcar_como_lida(repo, CPF, 1)
    assert notificacao == {
        "id": 1, "mensagem": "Aviso 1", "data_hora": AGORA, "lida": True, "id_ocorrencia": 2,
    }
    assert [linha["lida"] for linha in repo.linhas] == ["sim", "nao"]


@pytest.mark.parametrize("id_notificacao", [2, 99], ids=["de_outro_usuario", "inexistente"])
def test_marcar_como_lida_de_outro_usuario_ou_inexistente_gera_nao_encontrado(id_notificacao):
    repo = _repo(notificacoes=[_linha(1), _linha(2, cpf=OUTRO_CPF)])
    with pytest.raises(NaoEncontrado, match="^Notificação não encontrada.$"):
        notificacoes.marcar_como_lida(repo, CPF, id_notificacao)
    assert [linha["lida"] for linha in repo.linhas] == ["nao", "nao"]


@pytest.mark.parametrize(
    "linhas, atualizadas",
    [
        ([_linha(1, lida="nao"), _linha(2, lida=None), _linha(3, lida="sim"),
          _linha(4, cpf=OUTRO_CPF, lida="nao")], 2),
        ([_linha(1, lida="sim"), _linha(2, cpf=OUTRO_CPF, lida="nao")], 0),
        ([], 0),
    ],
    ids=["com_pendentes", "sem_pendentes", "sem_notificacoes"],
)
def test_marcar_todas_como_lidas_devolve_quantas_e_afeta_so_as_do_usuario(linhas, atualizadas):
    repo = _repo(notificacoes=linhas)
    lidas_do_outro_antes = [l["lida"] for l in repo.linhas if l["cpf"] == OUTRO_CPF]
    assert notificacoes.marcar_todas_como_lidas(repo, CPF) == atualizadas
    assert all(l["lida"] == "sim" for l in repo.linhas if l["cpf"] == CPF)
    assert [l["lida"] for l in repo.linhas if l["cpf"] == OUTRO_CPF] == lidas_do_outro_antes
