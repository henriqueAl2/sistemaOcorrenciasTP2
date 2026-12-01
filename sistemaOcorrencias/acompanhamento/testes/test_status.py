"""Testes de unidade de status.py (sem banco e sem Flask)."""

from __future__ import annotations

from datetime import datetime

import pytest

from .. import notificacoes, status
from ..erros import Conflito, DadosInvalidos, NaoEncontrado
from .fakes import AcompanhamentosFalsos, NotificacoesFalsas, StatusFalsos

CPF = "111.222.333-44"
OUTRO_CPF = "555.666.777-88"
TERCEIRO_CPF = "999.888.777-66"
AGORA = datetime(2026, 11, 27, 18, 0, 0)

# ---------------------------------------------------------------------------
# Regras de transição (funções puras)
# ---------------------------------------------------------------------------

#: Tabela de transições, escrita à mão (não importada de status.py).
TABELA_DE_TRANSICOES = {
    "Aberta": ["Em análise", "Cancelada"],
    "Em análise": ["Em andamento", "Cancelada"],
    "Em andamento": ["Resolvida", "Cancelada"],
    "Resolvida": [],
    "Cancelada": [],
}


@pytest.mark.parametrize("atual, esperados", sorted(TABELA_DE_TRANSICOES.items()))
def test_proximos_status_segue_a_tabela_de_transicoes(atual, esperados):
    assert status.proximos_status(atual) == esperados


@pytest.mark.parametrize("atual", [None, "", "   "], ids=["null", "vazio", "so_espacos"])
def test_status_null_ou_vazio_e_tratado_como_aberta(atual):
    assert status.proximos_status(atual) == ["Em análise", "Cancelada"]


@pytest.mark.parametrize("atual", ["Fechada", "1", "Abertas"])
def test_status_desconhecido_no_banco_gera_conflito(atual):
    """Um valor que não corresponde a nenhum dos 5 status é desconhecido."""
    with pytest.raises(Conflito, match="desconhecido"):
        status.proximos_status(atual)


@pytest.mark.parametrize(
    "atual, esperados",
    [("aberta", ["Em análise", "Cancelada"]), (" Aberta", ["Em análise", "Cancelada"]),
     ("Em analise", ["Em andamento", "Cancelada"]), ("RESOLVIDA", [])],
    ids=["minusculas", "espaco_na_borda", "sem_acento", "maiusculas"],
)
def test_variacoes_do_status_no_banco_sao_reconhecidas(atual, esperados):
    """O status gravado por outra parte (ex.: ``'aberta'``) segue a tabela de transições."""
    assert status.proximos_status(atual) == esperados


def test_mudar_para_o_mesmo_status_gravado_em_minusculas_gera_conflito():
    with pytest.raises(Conflito, match="já está com o status Aberta"):
        status.validar_transicao("aberta", "Aberta")


TODOS_OS_STATUS = list(TABELA_DE_TRANSICOES)


def _resultado_esperado(atual: str, novo: str) -> str:
    if atual == novo:
        return "mesmo"
    return "permitida" if novo in TABELA_DE_TRANSICOES[atual] else "proibida"


@pytest.mark.parametrize("atual", TODOS_OS_STATUS)
@pytest.mark.parametrize("novo", TODOS_OS_STATUS)
def test_validar_transicao_em_todos_os_25_pares(atual, novo):
    """Pares permitidos passam; o mesmo status e as transições fora da tabela
    geram ``Conflito`` (409)."""
    esperado = _resultado_esperado(atual, novo)
    if esperado == "permitida":
        assert status.validar_transicao(atual, novo) is None
    elif esperado == "mesmo":
        with pytest.raises(Conflito, match="já está"):
            status.validar_transicao(atual, novo)
    else:
        with pytest.raises(Conflito, match="não permitida"):
            status.validar_transicao(atual, novo)


def test_os_25_pares_tem_6_permitidos_5_iguais_e_14_proibidos():
    """Confere o próprio cenário do teste acima (ele cobre os 25 pares)."""
    resultados = [_resultado_esperado(a, n) for a in TODOS_OS_STATUS for n in TODOS_OS_STATUS]
    assert (len(resultados), resultados.count("permitida"), resultados.count("mesmo"),
            resultados.count("proibida")) == (25, 6, 5, 14)


NOVOS_STATUS_INVALIDOS = ["Concluída", "aberta", "", "   ", " Aberta", "Em analise", None, 3,
                          True, ["Aberta"], {"status": "Aberta"}]


@pytest.mark.parametrize("novo", NOVOS_STATUS_INVALIDOS, ids=repr)
@pytest.mark.parametrize("atual", ["Aberta", "Resolvida", "Fechada"])
def test_novo_status_fora_da_lista_gera_dados_invalidos(atual, novo):
    """O novo status precisa ser exatamente um dos 5. Ele é conferido
    antes do atual: com o atual desconhecido (``"Fechada"``) também é 400."""
    with pytest.raises(DadosInvalidos, match="Status inválido"):
        status.validar_transicao(atual, novo)



# ---------------------------------------------------------------------------
# Serviço: alterar o status (unidade, com fakes)
# ---------------------------------------------------------------------------


class Cenario:
    """Fakes de status, acompanhamentos e notificações ligados ao serviço.

    As notificações passam pelo serviço real (``registrar_notificacao``), como
    ``criar_notificacao_com_cursor`` faz em produção.
    """

    def __init__(self, status_por_ocorrencia, seguidores=()):
        self.status = StatusFalsos(status_por_ocorrencia)
        self.acompanhamentos = AcompanhamentosFalsos(
            acompanhamentos=[
                {"id": i, "cpf": cpf, "id_ocorrencia": id_ocorrencia, "data_inicio": None}
                for i, (cpf, id_ocorrencia) in enumerate(seguidores, start=1)
            ]
        )
        self.notificacoes = NotificacoesFalsas(
            usuarios=[CPF, OUTRO_CPF, TERCEIRO_CPF], ocorrencias=status_por_ocorrencia
        )

    def notificar(self, cpf, mensagem, id_ocorrencia):
        return notificacoes.registrar_notificacao(
            self.notificacoes, cpf, mensagem, id_ocorrencia, agora=AGORA
        )

    def alterar(self, id_ocorrencia, novo_status):
        return status.alterar_status(
            self.status, id_ocorrencia, novo_status,
            listar_seguidores=self.acompanhamentos.listar_seguidores,
            notificar=self.notificar,
        )


def test_alterar_status_de_ocorrencia_inexistente_gera_nao_encontrado():
    cenario = Cenario({1: "Aberta"}, seguidores=[(CPF, 1)])
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        cenario.alterar(99, "Em análise")
    assert cenario.status.atualizacoes == []
    assert cenario.notificacoes.linhas == []


@pytest.mark.parametrize(
    "atual, novo, anterior_esperado",
    [("Aberta", "Em análise", "Aberta"), (None, "Cancelada", "Aberta"), ("", "Em análise", "Aberta"),
     ("Em análise", "Em andamento", "Em análise"), ("Em andamento", "Resolvida", "Em andamento")],
    ids=["aberta", "null", "vazio", "em_analise", "em_andamento"],
)
def test_alterar_status_atualiza_e_devolve_id_status_anterior_e_status(atual, novo, anterior_esperado):
    """O ``status_anterior`` é o status como a parte 3 o mostra: NULL ou vazio
    viram ``"Aberta"``."""
    cenario = Cenario({1: "Aberta", 7: atual})
    resultado = cenario.alterar(7, novo)
    assert resultado == {"id": 7, "status_anterior": anterior_esperado, "status": novo}
    assert cenario.status.atualizacoes == [(7, novo)]
    assert cenario.status.status == {1: "Aberta", 7: novo}


def test_cada_seguidor_recebe_uma_notificacao_com_a_mensagem_e_a_ocorrencia():
    """Só quem segue a ocorrência alterada é notificado, uma vez por usuário,
    com ``mensagem_mudanca_status`` e ``id_ocorrencia`` preenchido."""
    cenario = Cenario(
        {1: "Aberta", 2: "Aberta"},
        seguidores=[(OUTRO_CPF, 1), (CPF, 1), (TERCEIRO_CPF, 2)],
    )
    cenario.alterar(1, "Em análise")
    mensagem = notificacoes.mensagem_mudanca_status(1, "Em análise")
    assert mensagem == "Ocorrência 1 mudou para Em análise"
    assert [(n["cpf"], n["mensagem"], n["id_ocorrencia"], n["lida"], n["data_hora"])
            for n in cenario.notificacoes.linhas] == [
        (CPF, mensagem, 1, "nao", AGORA),
        (OUTRO_CPF, mensagem, 1, "nao", AGORA),
    ]


def test_sem_seguidores_o_status_muda_e_nenhuma_notificacao_e_criada():
    cenario = Cenario({1: "Aberta", 2: "Aberta"}, seguidores=[(CPF, 2)])
    assert cenario.alterar(1, "Cancelada")["status"] == "Cancelada"
    assert cenario.status.status[1] == "Cancelada"
    assert cenario.notificacoes.linhas == []


@pytest.mark.parametrize(
    "atual, novo, mensagem_erro",
    [("Aberta", "Aberta", "já está"), (None, "Aberta", "já está"),
     ("Aberta", "Resolvida", "não permitida"), ("Resolvida", "Cancelada", "não permitida"),
     ("Cancelada", "Aberta", "não permitida"), ("Fechada", "Em análise", "desconhecido")],
    ids=["mesmo", "mesmo_null", "pula_etapas", "final_resolvida", "final_cancelada", "atual_desconhecido"],
)
def test_transicao_invalida_nao_altera_nada_e_nao_notifica_ninguem(atual, novo, mensagem_erro):
    cenario = Cenario({1: atual}, seguidores=[(CPF, 1), (OUTRO_CPF, 1)])
    with pytest.raises(Conflito, match=mensagem_erro):
        cenario.alterar(1, novo)
    assert cenario.status.atualizacoes == []
    assert cenario.status.status == {1: atual}
    assert cenario.notificacoes.linhas == []


@pytest.mark.parametrize("id_ocorrencia", [1, 99], ids=["existente", "inexistente"])
@pytest.mark.parametrize("novo", ["Concluída", None, 5], ids=repr)
def test_novo_status_invalido_gera_dados_invalidos_antes_de_procurar_a_ocorrencia(id_ocorrencia, novo):
    """Ordem das verificações: 400 antes de 404 e de 409."""
    cenario = Cenario({1: "Aberta"}, seguidores=[(CPF, 1)])
    with pytest.raises(DadosInvalidos, match="Status inválido"):
        cenario.alterar(id_ocorrencia, novo)
    assert cenario.status.atualizacoes == []
    assert cenario.notificacoes.linhas == []


# ---------------------------------------------------------------------------
# Serviço: consultar o status (rota pública)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "atual, status_mostrado, proximos",
    [("Aberta", "Aberta", ["Em análise", "Cancelada"]), (None, "Aberta", ["Em análise", "Cancelada"]),
     ("  ", "Aberta", ["Em análise", "Cancelada"]),
     ("Em andamento", "Em andamento", ["Resolvida", "Cancelada"]), ("Resolvida", "Resolvida", [])],
    ids=["aberta", "null", "espacos", "em_andamento", "final"],
)
def test_consultar_status_devolve_id_status_e_proximos(atual, status_mostrado, proximos):
    repo = StatusFalsos({3: atual})
    assert status.consultar_status(repo, 3) == {
        "id": 3, "status": status_mostrado, "proximos_status": proximos,
    }
    assert repo.atualizacoes == []


def test_consultar_status_de_ocorrencia_inexistente_gera_nao_encontrado():
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        status.consultar_status(StatusFalsos({1: "Aberta"}), 99)


def test_consultar_status_desconhecido_no_banco_gera_conflito():
    with pytest.raises(Conflito, match="desconhecido"):
        status.consultar_status(StatusFalsos({1: "Fechada"}), 1)
