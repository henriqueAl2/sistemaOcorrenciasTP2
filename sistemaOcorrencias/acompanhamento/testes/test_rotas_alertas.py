"""Testes de integração das rotas de alertas por região."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from .. import _dependencias
from .conftest import CPF_INEXISTENTE, CPF_OUTRO_USUARIO, CPF_USUARIO, cabecalho_usuario

pytestmark = pytest.mark.integracao

URL = "/api/alertas-regiao"
INSERIR = (
    "INSERT INTO AlertaRegiao (idAlertaRegiao, latitudeCentro, longitudeCentro, raioKM, "
    "Usuario_CPF, tipoOcorrencia_idtipoOcorrencia) VALUES (%s, %s, %s, %s, %s, %s)"
)


def _inserir(*linhas):
    with _dependencias.get_db_cursor(commit=True) as cursor:
        cursor.executemany(INSERIR, linhas)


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


@pytest.mark.parametrize(
    "corpo, resposta_esperada, gravado",
    [({"latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": 1},
      {"id": 1, "latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": 1},
      (1, D("-15.7801"), D("-47.9292"), 5, CPF_USUARIO, 1)),
     ({"latitude": -15, "longitude": 180, "raio_km": 50},
      {"id": 1, "latitude": -15.0, "longitude": 180.0, "raio_km": 50, "id_tipo": None},
      (1, D("-15"), D("180"), 50, CPF_USUARIO, None)),
     ({"latitude": 0.5, "longitude": -0.5, "raio_km": 1, "id_tipo": None, "nome": "casa"},
      {"id": 1, "latitude": 0.5, "longitude": -0.5, "raio_km": 1, "id_tipo": None},
      (1, D("0.5"), D("-0.5"), 1, CPF_USUARIO, None))],
    ids=["com_tipo", "inteiros_sem_id_tipo", "id_tipo_null_e_chave_a_mais"],
)
def test_post_alerta_responde_201_com_o_alerta_e_grava_no_banco(como_usuario, corpo, resposta_esperada, gravado):
    resposta = como_usuario("POST", URL, json=corpo)
    assert resposta.status_code == 201
    assert resposta.get_json() == resposta_esperada
    assert _alertas_no_banco() == [gravado]


VALIDO = {"latitude": -15.7801, "longitude": -47.9292, "raio_km": 5}


@pytest.mark.parametrize(
    "mudanca, mensagem",
    [({"latitude": None}, "Latitude inválida: informe um número de -90 a 90."),
     ({"latitude": "-15.78"}, "Latitude inválida: informe um número de -90 a 90."),
     ({"latitude": True}, "Latitude inválida: informe um número de -90 a 90."),
     ({"latitude": 90.5}, "Latitude inválida: informe um número de -90 a 90."),
     ({"longitude": -180.01}, "Longitude inválida: informe um número de -180 a 180."),
     ({"longitude": False}, "Longitude inválida: informe um número de -180 a 180."),
     ({"raio_km": 5.0}, "Raio inválido: informe um número inteiro de 1 a 50 (km)."),
     ({"raio_km": 0}, "Raio inválido: informe um número inteiro de 1 a 50 (km)."),
     ({"raio_km": 51}, "Raio inválido: informe um número inteiro de 1 a 50 (km)."),
     ({"raio_km": "5"}, "Raio inválido: informe um número inteiro de 1 a 50 (km)."),
     ({"id_tipo": 99}, "Tipo de ocorrência não encontrado."),
     ({"id_tipo": "1"}, "id_tipo inválido: informe o número inteiro de um tipo de ocorrência."),
     ({"id_tipo": True}, "id_tipo inválido: informe o número inteiro de um tipo de ocorrência.")],
    ids=["lat_null", "lat_texto", "lat_bool", "lat_fora", "lon_fora", "lon_bool", "raio_5_0",
         "raio_0", "raio_51", "raio_texto", "tipo_inexistente", "tipo_texto", "tipo_bool"],
)
def test_post_alerta_com_dados_invalidos_responde_400_e_nao_grava(como_usuario, mudanca, mensagem):
    resposta = como_usuario("POST", URL, json={**VALIDO, **mudanca})
    assert resposta.status_code == 400
    assert resposta.get_json() == {"erro": mensagem}
    assert _alertas_no_banco() == []


@pytest.mark.parametrize("ausente", ["latitude", "longitude", "raio_km"])
def test_post_alerta_sem_campo_obrigatorio_responde_400(como_usuario, ausente):
    corpo = {chave: valor for chave, valor in VALIDO.items() if chave != ausente}
    resposta = como_usuario("POST", URL, json=corpo)
    assert resposta.status_code == 400
    assert "inválid" in resposta.get_json()["erro"]
    assert _alertas_no_banco() == []


@pytest.mark.parametrize(
    "texto", ['{"latitude": NaN, "longitude": 1, "raio_km": 5}',
              '{"latitude": 1, "longitude": Infinity, "raio_km": 5}',
              '{"latitude": 1, "longitude": 1, "raio_km": -Infinity}'],
    ids=["nan", "infinity", "menos_infinity"],
)
def test_post_alerta_com_nan_ou_infinity_no_json_responde_400(como_usuario, texto):
    """O ``json`` do Python aceita ``NaN`` e ``Infinity``; a validação os recusa."""
    resposta = como_usuario("POST", URL, data=texto, content_type="application/json")
    assert resposta.status_code == 400
    assert _alertas_no_banco() == []


@pytest.mark.parametrize(
    "kwargs",
    [{}, {"data": "latitude=1", "content_type": "text/plain"},
     {"data": "{latitude: 1", "content_type": "application/json"}, {"json": [VALIDO]},
     {"json": "texto"}, {"json": 5}, {"json": None}],
    ids=["sem_corpo", "text_plain", "json_malformado", "lista", "texto_json", "numero_json", "null_json"],
)
def test_post_alerta_com_corpo_que_nao_e_objeto_json_responde_400(como_usuario, kwargs):
    resposta = como_usuario("POST", URL, **kwargs)
    assert resposta.status_code == 400
    assert resposta.get_json() == {"erro": "O corpo da requisição deve ser um objeto JSON."}
    assert _alertas_no_banco() == []


def test_get_alertas_responde_200_so_com_os_do_usuario_em_ordem_de_id(como_usuario):
    _inserir(
        (3, "10", "20", 50, CPF_USUARIO, 2), (1, "-15.7801", "-47.9292", 5, CPF_USUARIO, None),
        (2, "0", "0", 3, CPF_OUTRO_USUARIO, 1), (4, None, None, 7, CPF_USUARIO, None),
    )
    resposta = como_usuario("GET", URL)
    assert resposta.status_code == 200
    assert resposta.get_json() == [
        {"id": 1, "latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": None},
        {"id": 3, "latitude": 10.0, "longitude": 20.0, "raio_km": 50, "id_tipo": 2},
        {"id": 4, "latitude": None, "longitude": None, "raio_km": 7, "id_tipo": None},
    ]


def test_get_alertas_sem_alertas_responde_lista_vazia(como_usuario):
    _inserir((1, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    resposta = como_usuario("GET", URL)
    assert (resposta.status_code, resposta.get_json()) == (200, [])


def test_post_e_depois_get_mostram_o_mesmo_alerta(como_usuario):
    criado = como_usuario("POST", URL, json={"latitude": -15.78, "longitude": -47.93, "raio_km": 10}).get_json()
    assert como_usuario("GET", URL).get_json() == [criado]


def test_delete_alerta_do_dono_responde_204_sem_corpo_e_remove_so_ele(como_usuario):
    _inserir((1, "0", "0", 3, CPF_USUARIO, None), (2, "1", "1", 3, CPF_USUARIO, None),
             (3, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    resposta = como_usuario("DELETE", f"{URL}/2")
    assert resposta.status_code == 204
    assert resposta.data == b""
    assert [linha[0] for linha in _alertas_no_banco()] == [1, 3]


@pytest.mark.parametrize("id_alerta", [3, 99], ids=["de_outro_usuario", "inexistente"])
def test_delete_alerta_de_outro_usuario_ou_inexistente_responde_404(como_usuario, id_alerta):
    """Mesma resposta nos dois casos."""
    _inserir((1, "0", "0", 3, CPF_USUARIO, None), (3, "0", "0", 3, CPF_OUTRO_USUARIO, None))
    resposta = como_usuario("DELETE", f"{URL}/{id_alerta}")
    assert resposta.status_code == 404
    assert resposta.get_json() == {"erro": "Alerta não encontrado."}
    assert [linha[0] for linha in _alertas_no_banco()] == [1, 3]


#: As 3 rotas, com corpos que dariam 201, 400, 200, 204 e 404 para um usuário
#: identificado: o 401 vem antes de tudo.
ROTAS_DE_USUARIO = [
    ("POST", URL, {"json": VALIDO}),
    ("POST", URL, {"json": {"latitude": "x"}}),
    ("POST", URL, {"data": "não é JSON", "content_type": "text/plain"}),
    ("GET", URL, {}),
    ("DELETE", f"{URL}/1", {}),
    ("DELETE", f"{URL}/99", {}),
]


@pytest.mark.parametrize("cabecalhos", [{}, {"X-Usuario-CPF": "123"}, cabecalho_usuario(CPF_INEXISTENTE)],
                         ids=["sem_cabecalho", "cpf_invalido", "usuario_inexistente"])
@pytest.mark.parametrize("metodo, url, kwargs", ROTAS_DE_USUARIO,
                         ids=["post_valido", "post_invalido", "post_nao_json", "get", "delete", "delete_inexistente"])
def test_rotas_de_alertas_sem_usuario_identificado_respondem_401_sem_alterar_nada(
    cliente, cabecalhos, metodo, url, kwargs
):
    _inserir((1, "0", "0", 3, CPF_USUARIO, None))
    resposta = cliente.open(url, method=metodo, headers=cabecalhos, **kwargs)
    assert resposta.status_code == 401
    assert resposta.get_json() == {"erro": "Usuário não identificado."}
    assert _alertas_no_banco() == [(1, D("0"), D("0"), 3, CPF_USUARIO, None)]
