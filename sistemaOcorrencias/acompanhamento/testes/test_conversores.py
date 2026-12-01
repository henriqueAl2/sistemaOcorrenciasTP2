"""Testes de unidade de conversores.py."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

from ..conversores import (
    acompanhamento_para_json,
    alerta_para_json,
    inicio_de_acompanhamento_para_json,
    bool_para_lida,
    consulta_de_status_para_json,
    dados_de_alerta_do_corpo,
    eh_inteiro,
    data_hora_para_iso,
    data_para_iso,
    filtro_lida_da_query,
    latitude_do_banco,
    lida_para_bool,
    longitude_do_banco,
    mudanca_de_status_para_json,
    normalizar_cpf,
    notificacao_para_json,
    novo_status_do_corpo,
    status_do_banco,
)
from ..erros import DadosInvalidos


def test_normalizar_cpf_aceita_onze_digitos():
    assert normalizar_cpf("11122233344") == "111.222.333-44"


def test_normalizar_cpf_aceita_formato_com_pontuacao():
    assert normalizar_cpf("111.222.333-44") == "111.222.333-44"


@pytest.mark.parametrize(
    "valor",
    [
        "",                 # vazio
        "1112223334",       # curto (10 dígitos)
        "111222333445",     # longo (12 dígitos)
        "1112223334a",      # com letra
        "111.222.333-4a",   # formatado com letra
        "111 222 333 44",   # com espaços
        "123.45678901",     # formato misto
        "111-222-333.44",   # pontuação no lugar errado
        "١١١٢٢٢٣٣٣٤٤",      # dígitos não ASCII
        None,
        11122233344,        # número inteiro
    ],
)
def test_normalizar_cpf_rejeita_valor_invalido(valor):
    with pytest.raises(DadosInvalidos):
        normalizar_cpf(valor)


@pytest.mark.parametrize("valor, esperado", [("sim", True), ("nao", False), (None, False)])
def test_lida_do_banco_vira_bool(valor, esperado):
    assert lida_para_bool(valor) is esperado


@pytest.mark.parametrize("valor, esperado", [(True, "sim"), (False, "nao")])
def test_bool_vira_lida_do_banco(valor, esperado):
    assert bool_para_lida(valor) == esperado


@pytest.mark.parametrize(
    "funcao, texto, esperado",
    [
        (latitude_do_banco, "-15.7801", -15.7801),
        (latitude_do_banco, " 90 ", 90.0),
        (latitude_do_banco, "-90", -90.0),
        (longitude_do_banco, "-47.9292", -47.9292),
        (longitude_do_banco, "180", 180.0),
        (longitude_do_banco, "-180.0", -180.0),
    ],
)
def test_coordenada_do_banco_em_texto_vira_float(funcao, texto, esperado):
    resultado = funcao(texto)
    assert isinstance(resultado, float)
    assert resultado == pytest.approx(esperado)


@pytest.mark.parametrize(
    "funcao, valor, esperado",
    [
        (latitude_do_banco, Decimal("-15.78010000"), -15.7801),
        (latitude_do_banco, Decimal("0E-8"), 0.0),
        (longitude_do_banco, Decimal("-47.92920000"), -47.9292),
        (longitude_do_banco, Decimal("180.00000000"), 180.0),
    ],
)
def test_coordenada_do_banco_em_decimal_vira_float(funcao, valor, esperado):
    """No scriptSistema.sql as coordenadas são DECIMAL(10,8)/DECIMAL(11,8)."""
    resultado = funcao(valor)
    assert isinstance(resultado, float)
    assert resultado == pytest.approx(esperado)


@pytest.mark.parametrize(
    "funcao, valor",
    [
        (latitude_do_banco, None),
        (latitude_do_banco, ""),
        (latitude_do_banco, "abc"),
        (latitude_do_banco, "nan"),
        (latitude_do_banco, "inf"),
        (latitude_do_banco, "90.0001"),
        (latitude_do_banco, "-91"),
        (longitude_do_banco, None),
        (longitude_do_banco, "-15,78"),
        (longitude_do_banco, "-Infinity"),
        (longitude_do_banco, "180.5"),
        (longitude_do_banco, "-181"),
    ],
)
def test_coordenada_do_banco_invalida_vira_none(funcao, valor):
    assert funcao(valor) is None


@pytest.mark.parametrize(
    "funcao, valor, esperado",
    [
        (data_para_iso, date(2026, 11, 13), "2026-11-13"),
        (data_para_iso, None, None),
        (data_hora_para_iso, datetime(2026, 11, 13, 9, 30), "2026-11-13T09:30:00"),
        (data_hora_para_iso, datetime(2026, 11, 13, 9, 30, 5, 123456), "2026-11-13T09:30:05"),
        (data_hora_para_iso, None, None),
    ],
)
def test_datas_viram_texto_iso_8601(funcao, valor, esperado):
    assert funcao(valor) == esperado


@pytest.mark.parametrize(
    "notificacao, esperado",
    [
        (
            {"id": 3, "mensagem": "Ocorrência 1 mudou para Resolvida",
             "data_hora": datetime(2026, 11, 13, 9, 30), "lida": True, "id_ocorrencia": 1},
            {"id": 3, "mensagem": "Ocorrência 1 mudou para Resolvida",
             "data_hora": "2026-11-13T09:30:00", "lida": True, "id_ocorrencia": 1},
        ),
        (
            {"id": 4, "mensagem": None, "data_hora": None, "lida": False, "id_ocorrencia": None},
            {"id": 4, "mensagem": None, "data_hora": None, "lida": False, "id_ocorrencia": None},
        ),
    ],
    ids=["completa", "campos_nulos"],
)
def test_notificacao_para_json_tem_as_chaves_documentadas(notificacao, esperado):
    assert notificacao_para_json(notificacao) == esperado


@pytest.mark.parametrize("valor, esperado", [("true", True), ("false", False), (None, None)])
def test_filtro_lida_da_query_aceita_true_false_ou_ausente(valor, esperado):
    assert filtro_lida_da_query(valor) is esperado


@pytest.mark.parametrize("valor", ["", "sim", "nao", "1", "0", "True", "FALSE", " true"])
def test_filtro_lida_da_query_invalido_gera_dados_invalidos(valor):
    with pytest.raises(DadosInvalidos, match="lida"):
        filtro_lida_da_query(valor)


@pytest.mark.parametrize(
    "valor, esperado",
    [(None, "Aberta"), ("", "Aberta"), ("   ", "Aberta"), ("Aberta", "Aberta"),
     ("Em análise", "Em análise"), ("Resolvida", "Resolvida"), ("Desconhecido", "Desconhecido")],
    ids=["nulo", "vazio", "so_espacos", "aberta", "em_analise", "resolvida", "desconhecido"],
)
def test_status_do_banco_nulo_ou_vazio_vira_aberta(valor, esperado):
    assert status_do_banco(valor) == esperado


@pytest.mark.parametrize(
    "valor, esperado",
    [("aberta", "Aberta"), ("RESOLVIDA", "Resolvida"), (" Em análise ", "Em análise"),
     ("em analise", "Em análise"), ("EM  ANDAMENTO", "Em andamento"), ("cancelada", "Cancelada")],
    ids=["minusculas", "maiusculas", "espacos_nas_bordas", "sem_acento", "espacos_internos",
         "cancelada"],
)
def test_status_do_banco_reconhece_variacoes_de_maiusculas_espacos_e_acento(valor, esperado):
    """Outras partes do sistema podem gravar o status de outro jeito (ex.: ``'aberta'``).
    O valor lido do banco é trocado pela forma oficial."""
    assert status_do_banco(valor) == esperado


@pytest.mark.parametrize(
    "item, esperado",
    [
        (
            {"id_ocorrencia": 1, "tipo": "Buraco", "descricao": "Buraco grande na via",
             "status": "Aberta", "endereco": "Quadra 1, Brasília", "data_inicio": date(2026, 11, 27)},
            {"id_ocorrencia": 1, "tipo": "Buraco", "descricao": "Buraco grande na via",
             "status": "Aberta", "endereco": "Quadra 1, Brasília", "data_inicio": "2026-11-27"},
        ),
        (
            {"id_ocorrencia": 2, "tipo": None, "descricao": None, "status": "Aberta",
             "endereco": None, "data_inicio": None},
            {"id_ocorrencia": 2, "tipo": None, "descricao": None, "status": "Aberta",
             "endereco": None, "data_inicio": None},
        ),
    ],
    ids=["completo", "campos_nulos"],
)
def test_acompanhamento_para_json_tem_as_chaves_documentadas(item, esperado):
    assert acompanhamento_para_json(item) == esperado


def test_inicio_de_acompanhamento_para_json_tem_ocorrencia_e_data_iso():
    resultado = {"id_ocorrencia": 7, "data_inicio": date(2026, 11, 27)}
    assert inicio_de_acompanhamento_para_json(resultado) == {
        "id_ocorrencia": 7, "data_inicio": "2026-11-27",
    }


def test_consulta_de_status_para_json_tem_id_status_e_proximos_status():
    resultado = {"id": 7, "status": "Em análise", "proximos_status": ["Em andamento", "Cancelada"]}
    assert consulta_de_status_para_json(resultado) == {
        "id": 7, "status": "Em análise", "proximos_status": ["Em andamento", "Cancelada"],
    }


def test_consulta_de_status_para_json_de_status_final_tem_lista_vazia():
    assert consulta_de_status_para_json({"id": 1, "status": "Resolvida", "proximos_status": []}) == {
        "id": 1, "status": "Resolvida", "proximos_status": [],
    }


def test_mudanca_de_status_para_json_tem_id_status_anterior_e_status():
    resultado = {"id": 7, "status_anterior": "Aberta", "status": "Em análise"}
    assert mudanca_de_status_para_json(resultado) == {
        "id": 7, "status_anterior": "Aberta", "status": "Em análise",
    }


@pytest.mark.parametrize(
    "corpo, valor",
    [({"status": "Em análise"}, "Em análise"), ({"status": "qualquer"}, "qualquer"),
     ({"status": None}, None), ({"status": "Resolvida", "outra": 1}, "Resolvida")],
    ids=["valido", "texto_qualquer", "null", "chave_a_mais"],
)
def test_novo_status_do_corpo_devolve_o_valor_da_chave_status(corpo, valor):
    """Só lê a chave: quem valida o valor é o serviço de status."""
    assert novo_status_do_corpo(corpo) == valor


@pytest.mark.parametrize(
    "corpo, mensagem",
    [(None, "objeto JSON"), ([], "objeto JSON"), (["status"], "objeto JSON"), ("Resolvida", "objeto JSON"),
     (3, "objeto JSON"), ({}, "Informe o campo status"), ({"Status": "Resolvida"}, "Informe o campo status")],
    ids=["nao_json", "lista_vazia", "lista", "texto", "numero", "sem_chave", "chave_maiuscula"],
)
def test_novo_status_do_corpo_invalido_gera_dados_invalidos(corpo, mensagem):
    with pytest.raises(DadosInvalidos, match=mensagem):
        novo_status_do_corpo(corpo)


# ---------------------------------------------------------------------------
# Alertas por região
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "corpo, esperado",
    [({"latitude": -15.7, "longitude": -47.9, "raio_km": 5, "id_tipo": 1},
      {"latitude": -15.7, "longitude": -47.9, "raio_km": 5, "id_tipo": 1}),
     ({"latitude": 1, "longitude": 2, "raio_km": 3},
      {"latitude": 1, "longitude": 2, "raio_km": 3, "id_tipo": None}),
     ({}, {"latitude": None, "longitude": None, "raio_km": None, "id_tipo": None}),
     ({"latitude": "x", "Latitude": 1, "raio": 9, "id_tipo": None, "outra": True},
      {"latitude": "x", "longitude": None, "raio_km": None, "id_tipo": None})],
    ids=["completo", "sem_id_tipo", "vazio", "chaves_a_mais_ou_erradas"],
)
def test_dados_de_alerta_do_corpo_devolve_as_4_chaves_com_none_nas_ausentes(corpo, esperado):
    """Os valores não são validados aqui (é do serviço); chaves a mais são ignoradas."""
    assert dados_de_alerta_do_corpo(corpo) == esperado


@pytest.mark.parametrize("corpo", [None, [], [{"latitude": 1}], "texto", 5, True], ids=repr)
def test_dados_de_alerta_de_corpo_que_nao_e_objeto_json_gera_dados_invalidos(corpo):
    with pytest.raises(DadosInvalidos, match="O corpo da requisição deve ser um objeto JSON."):
        dados_de_alerta_do_corpo(corpo)


@pytest.mark.parametrize(
    "alerta",
    [{"id": 3, "latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": 1},
     {"id": 4, "latitude": None, "longitude": None, "raio_km": None, "id_tipo": None}],
    ids=["completo", "coordenadas_invalidas_no_banco"],
)
def test_alerta_para_json_tem_id_latitude_longitude_raio_km_e_id_tipo(alerta):
    """Chaves do alerta no JSON; o CPF do dono não aparece."""
    assert alerta_para_json({**alerta, "cpf": "11122233344"}) == alerta


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(0, True), (7, True), (-1, True), (10**30, True),
     (True, False), (False, False), (7.0, False), ("7", False), (None, False), ([7], False)],
    ids=repr,
)
def test_eh_inteiro_aceita_so_int_que_nao_e_bool(valor, esperado):
    """Regra comum de ``id_ocorrencia``, ``raio_km`` e ``id_tipo``."""
    assert eh_inteiro(valor) is esperado
