"""Testes de unidade de alertas_regiao.py (sem banco e sem Flask)."""

from __future__ import annotations

from datetime import datetime

import pytest

from .. import alertas_regiao, notificacoes
from ..erros import DadosInvalidos, NaoEncontrado
from .fakes import AlertasFalsos, NotificacoesFalsas

# ---------------------------------------------------------------------------
# Distância (haversine, raio da Terra de 6371 km)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "latitude, longitude",
    [(0.0, 0.0), (-15.7801, -47.9292), (90.0, 0.0), (-90.0, 180.0), (45.5, -179.9)],
)
def test_distancia_entre_pontos_iguais_e_zero(latitude, longitude):
    assert alertas_regiao.distancia_km(latitude, longitude, latitude, longitude) == 0.0


#: 1 grau de arco com raio de 6371 km: 6371 * pi / 180 = 111,1949... km.
UM_GRAU_KM = 111.19


@pytest.mark.parametrize(
    "ponto_1, ponto_2",
    [((0.0, 0.0), (1.0, 0.0)), ((-16.0, -47.9), (-15.0, -47.9)), ((89.0, 120.0), (90.0, 120.0)),
     ((-90.0, 0.0), (-89.0, 0.0))],
    ids=["equador", "brasilia", "polo_norte", "polo_sul"],
)
def test_um_grau_de_latitude_no_mesmo_meridiano_mede_cerca_de_111_19_km(ponto_1, ponto_2):
    assert alertas_regiao.distancia_km(*ponto_1, *ponto_2) == pytest.approx(UM_GRAU_KM, abs=0.01)


@pytest.mark.parametrize(
    "ponto_1, ponto_2",
    [((-15.7801, -47.9292), (-23.5505, -46.6333)), ((60.0, 10.0), (-30.0, 150.0)),
     ((0.0, 179.9), (10.0, -179.9)), ((89.9, 0.0), (-45.0, 90.0))],
    ids=["brasilia_sao_paulo", "hemisferios", "antimeridiano", "perto_do_polo"],
)
def test_distancia_e_simetrica(ponto_1, ponto_2):
    ida = alertas_regiao.distancia_km(*ponto_1, *ponto_2)
    volta = alertas_regiao.distancia_km(*ponto_2, *ponto_1)
    assert ida > 0
    assert ida == pytest.approx(volta, rel=1e-12)


def test_distancia_atravessa_o_antimeridiano_pelo_caminho_curto():
    """De 179,9 a -179,9 no equador são 0,2 grau (cerca de 22,24 km), e não 359,8."""
    distancia = alertas_regiao.distancia_km(0.0, 179.9, 0.0, -179.9)
    assert distancia == pytest.approx(0.2 * 111.19494, abs=0.01)


# ---------------------------------------------------------------------------
# Validação da entrada
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [-90, -90.0, -15.7801, 0, 0.0, 45, 89.999999, 90, 90.0])
def test_latitude_aceita_numeros_de_menos_90_a_90_e_devolve_float(valor):
    latitude = alertas_regiao.validar_latitude(valor)
    assert type(latitude) is float
    assert latitude == valor


#: Valores que não são números JSON finitos. ``True`` e ``False`` são ``int`` em
#: Python; ``NaN`` e ``Infinity`` passam pelo ``json`` do Python.
NAO_SAO_NUMEROS = [None, "10.5", "", True, False, [1], {"valor": 1},
                   float("nan"), float("inf"), float("-inf")]


@pytest.mark.parametrize(
    "valor", [-90.000001, 90.000001, -91, 91, 180, 10 ** 400, -(10 ** 400)] + NAO_SAO_NUMEROS, ids=repr
)
def test_latitude_fora_da_faixa_ausente_ou_que_nao_e_numero_gera_dados_invalidos(valor):
    with pytest.raises(DadosInvalidos, match="Latitude inválida"):
        alertas_regiao.validar_latitude(valor)


@pytest.mark.parametrize("valor", [-180, -180.0, -47.9292, 0, 91, 179.999999, 180, 180.0])
def test_longitude_aceita_numeros_de_menos_180_a_180_e_devolve_float(valor):
    longitude = alertas_regiao.validar_longitude(valor)
    assert type(longitude) is float
    assert longitude == valor


@pytest.mark.parametrize(
    "valor", [-180.000001, 180.000001, -181, 181, 360, 10 ** 400] + NAO_SAO_NUMEROS, ids=repr
)
def test_longitude_fora_da_faixa_ausente_ou_que_nao_e_numero_gera_dados_invalidos(valor):
    with pytest.raises(DadosInvalidos, match="Longitude inválida"):
        alertas_regiao.validar_longitude(valor)


@pytest.mark.parametrize("valor", [1, 2, 10, 49, 50])
def test_raio_aceita_inteiros_de_1_a_50(valor):
    raio = alertas_regiao.validar_raio_km(valor)
    assert type(raio) is int
    assert raio == valor


@pytest.mark.parametrize(
    "valor",
    [0, 51, -1, -50, 10 ** 400, 5.0, 10.0, 1.5, 50.0, True, False, "5", "", None, [5],
     float("nan"), float("inf")],
    ids=repr,
)
def test_raio_fora_de_1_a_50_ou_que_nao_e_inteiro_gera_dados_invalidos(valor):
    """``5.0`` e ``True`` também são rejeitados: o raio é um inteiro JSON."""
    with pytest.raises(DadosInvalidos, match="Raio inválido"):
        alertas_regiao.validar_raio_km(valor)


def test_id_tipo_nulo_significa_todos_os_tipos_sem_consultar_o_banco():
    repo = AlertasFalsos(tipos=[1, 2])
    assert alertas_regiao.validar_id_tipo(repo, None) is None
    assert repo.tipos_consultados == []


@pytest.mark.parametrize("id_tipo", [1, 2])
def test_id_tipo_existente_e_aceito(id_tipo):
    repo = AlertasFalsos(tipos=[1, 2])
    assert alertas_regiao.validar_id_tipo(repo, id_tipo) == id_tipo
    assert repo.tipos_consultados == [id_tipo]


@pytest.mark.parametrize("id_tipo", [3, 0, -1, 99])
def test_id_tipo_inexistente_gera_dados_invalidos(id_tipo):
    """Tipo informado e inexistente responde 400, e não 404."""
    with pytest.raises(DadosInvalidos, match="Tipo de ocorrência não encontrado"):
        alertas_regiao.validar_id_tipo(AlertasFalsos(tipos=[1, 2]), id_tipo)


@pytest.mark.parametrize("id_tipo", [True, False, 1.0, 1.5, "1", "", [1], {"id": 1}], ids=repr)
def test_id_tipo_que_nao_e_inteiro_gera_dados_invalidos_sem_consultar_o_banco(id_tipo):
    repo = AlertasFalsos(tipos=[1, 2])
    with pytest.raises(DadosInvalidos, match="id_tipo inválido"):
        alertas_regiao.validar_id_tipo(repo, id_tipo)
    assert repo.tipos_consultados == []


# ---------------------------------------------------------------------------
# Gerenciar alertas (criar, listar, remover)
# ---------------------------------------------------------------------------

CPF = "111.222.333-44"
OUTRO_CPF = "555.666.777-88"
TERCEIRO_CPF = "999.888.777-66"


@pytest.mark.parametrize(
    "latitude, longitude, raio_km, id_tipo, latitude_gravada, longitude_gravada",
    [(-15.7801, -47.9292, 5, 1, "-15.7801", "-47.9292"),
     (10, -180, 1, None, "10", "-180"),
     (-90.0, 180.0, 50, 2, "-90.0", "180.0")],
    ids=["decimais_com_tipo", "inteiros_todos_os_tipos", "limites"],
)
def test_criar_alerta_grava_coordenadas_como_texto_e_devolve_o_alerta(
    latitude, longitude, raio_km, id_tipo, latitude_gravada, longitude_gravada
):
    repo = AlertasFalsos(tipos=[1, 2], alertas=[
        {"id": 4, "cpf": OUTRO_CPF, "latitude": "0", "longitude": "0", "raio_km": 3, "id_tipo": None},
    ])
    alerta = alertas_regiao.criar_alerta(repo, CPF, latitude, longitude, raio_km, id_tipo)
    assert alerta == {"id": 5, "latitude": float(latitude), "longitude": float(longitude),
                      "raio_km": raio_km, "id_tipo": id_tipo}
    assert type(alerta["latitude"]) is float and type(alerta["longitude"]) is float
    assert repo.linhas[-1] == {"id": 5, "cpf": CPF, "latitude": latitude_gravada,
                               "longitude": longitude_gravada, "raio_km": raio_km, "id_tipo": id_tipo}


@pytest.mark.parametrize(
    "dados, mensagem",
    [((None, -47.9, 5, None), "Latitude inválida"), (("-15.7", -47.9, 5, None), "Latitude inválida"),
     ((True, -47.9, 5, None), "Latitude inválida"), ((float("nan"), -47.9, 5, 1), "Latitude inválida"),
     ((-15.7, None, 5, None), "Longitude inválida"), ((-15.7, 181, 5, None), "Longitude inválida"),
     ((-15.7, float("inf"), 5, None), "Longitude inválida"), ((-15.7, -47.9, None, None), "Raio inválido"),
     ((-15.7, -47.9, 5.0, None), "Raio inválido"), ((-15.7, -47.9, 51, None), "Raio inválido"),
     ((-15.7, -47.9, 5, "1"), "id_tipo inválido"), ((-15.7, -47.9, 5, 99), "Tipo de ocorrência não encontrado"),
     ((91, 181, 0, 99), "Latitude inválida"), ((0, 181, 0, 99), "Longitude inválida"),
     ((0, 0, 0, 99), "Raio inválido")],
    ids=["lat_ausente", "lat_texto", "lat_bool", "lat_nan", "lon_ausente", "lon_fora", "lon_inf",
         "raio_ausente", "raio_float", "raio_fora", "tipo_texto", "tipo_inexistente",
         "ordem_lat", "ordem_lon", "ordem_raio"],
)
def test_criar_alerta_com_dados_invalidos_gera_dados_invalidos_e_nao_grava(dados, mensagem):
    """Ordem das verificações: latitude, longitude, raio e, por último, o tipo
    (o único que consulta o banco)."""
    repo = AlertasFalsos(tipos=[1, 2])
    with pytest.raises(DadosInvalidos, match=mensagem):
        alertas_regiao.criar_alerta(repo, CPF, *dados)
    assert repo.linhas == []
    if mensagem not in ("id_tipo inválido", "Tipo de ocorrência não encontrado"):
        assert repo.tipos_consultados == []


def _alerta(id_, cpf, latitude="-15.7801", longitude="-47.9292", raio_km=5, id_tipo=None):
    """Linha de ``AlertaRegiao`` como o banco a devolve (coordenadas em texto)."""
    return {"id": id_, "cpf": cpf, "latitude": latitude, "longitude": longitude,
            "raio_km": raio_km, "id_tipo": id_tipo}


def test_listar_alertas_devolve_so_os_do_usuario_em_ordem_de_id():
    repo = AlertasFalsos(alertas=[
        _alerta(3, CPF, "10", "-20", 50, 2), _alerta(1, CPF), _alerta(2, OUTRO_CPF),
    ])
    assert alertas_regiao.listar_alertas(repo, CPF) == [
        {"id": 1, "latitude": -15.7801, "longitude": -47.9292, "raio_km": 5, "id_tipo": None},
        {"id": 3, "latitude": 10.0, "longitude": -20.0, "raio_km": 50, "id_tipo": 2},
    ]
    assert alertas_regiao.listar_alertas(repo, TERCEIRO_CPF) == []


def test_listar_alertas_mostra_coordenada_invalida_no_banco_como_none():
    """Linhas gravadas fora da API (texto inválido, NULL, fora da faixa) são
    listadas, com a coordenada como ``None`` (como em ``latitude_do_banco``)."""
    repo = AlertasFalsos(alertas=[_alerta(1, CPF, "abc", None), _alerta(2, CPF, "-91", "-15,5")])
    assert [(a["latitude"], a["longitude"]) for a in alertas_regiao.listar_alertas(repo, CPF)] == [
        (None, None), (None, None),
    ]


def test_remover_o_proprio_alerta_apaga_so_ele():
    repo = AlertasFalsos(alertas=[_alerta(1, CPF), _alerta(2, CPF), _alerta(3, OUTRO_CPF)])
    assert alertas_regiao.remover_alerta(repo, CPF, 2) is None
    assert [linha["id"] for linha in repo.linhas] == [1, 3]


@pytest.mark.parametrize("id_alerta", [3, 99], ids=["de_outro_usuario", "inexistente"])
def test_remover_alerta_de_outro_usuario_ou_inexistente_gera_nao_encontrado(id_alerta):
    """Mesma resposta nos dois casos, para não revelar que o alerta existe."""
    repo = AlertasFalsos(alertas=[_alerta(1, CPF), _alerta(3, OUTRO_CPF)])
    with pytest.raises(NaoEncontrado, match="^Alerta não encontrado.$"):
        alertas_regiao.remover_alerta(repo, CPF, id_alerta)
    assert [linha["id"] for linha in repo.linhas] == [1, 3]


# ---------------------------------------------------------------------------
# Notificar nova ocorrência (HU4)
# ---------------------------------------------------------------------------

AGORA = datetime(2026, 11, 27, 21, 0, 0)
#: Local da ocorrência de teste (Brasília) e quantos graus de latitude dão 1 km.
LATITUDE, LONGITUDE = -15.7801, -47.9292
GRAUS_POR_KM = 1 / 111.19492664455873


def _ocorrencia(cpf_autor=TERCEIRO_CPF, id_tipo=1, latitude=str(LATITUDE), longitude=str(LONGITUDE)):
    return {"cpf_autor": cpf_autor, "id_tipo": id_tipo, "latitude": latitude, "longitude": longitude}


def _alerta_a(km_ao_norte, id_, cpf, raio_km=5, id_tipo=None):
    """Alerta centrado ``km_ao_norte`` km ao norte da ocorrência, no mesmo meridiano."""
    return _alerta(id_, cpf, str(LATITUDE + km_ao_norte * GRAUS_POR_KM), str(LONGITUDE), raio_km, id_tipo)


class CenarioDeNotificacao:
    """Alertas e ocorrências em memória; ``notificar`` grava pelo serviço de
    notificações (validando a mensagem com o ``TextoCurto``) e registra cada chamada."""

    def __init__(self, alertas=(), ocorrencias=None):
        self.alertas = AlertasFalsos(tipos=[1, 2], alertas=alertas,
                                     ocorrencias={7: _ocorrencia()} if ocorrencias is None else ocorrencias)
        self.notificacoes = NotificacoesFalsas(usuarios=[CPF, OUTRO_CPF, TERCEIRO_CPF], ocorrencias=[7, 999999])
        self.chamadas = []

    def notificar(self, cpf, mensagem, id_ocorrencia):
        self.chamadas.append((cpf, mensagem, id_ocorrencia))
        return notificacoes.registrar_notificacao(self.notificacoes, cpf, mensagem, id_ocorrencia, agora=AGORA)

    def executar(self, id_ocorrencia=7):
        return alertas_regiao.notificar_alertas_da_regiao(self.alertas, id_ocorrencia, self.notificar)

    def notificados(self):
        return [cpf for cpf, _, _ in self.chamadas]


@pytest.mark.parametrize("id_ocorrencia", [8, 99])
def test_notificar_ocorrencia_inexistente_gera_nao_encontrado(id_ocorrencia):
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(0, 1, CPF)])
    with pytest.raises(NaoEncontrado, match="Ocorrência não encontrada"):
        cenario.executar(id_ocorrencia)
    assert cenario.chamadas == []


@pytest.mark.parametrize("km, raio_km", [(0, 1), (3, 5), (-4.9, 5), (30, 50)],
                         ids=["no_ponto", "ao_norte", "ao_sul", "raio_maximo"])
def test_alerta_com_a_ocorrencia_dentro_do_raio_notifica(km, raio_km):
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(km, 1, CPF, raio_km)])
    assert cenario.executar() == 1
    assert cenario.notificados() == [CPF]


@pytest.mark.parametrize("km, raio_km", [(1.5, 1), (5.2, 5), (-6, 5), (51, 50), (3000, 50)],
                         ids=["raio_1", "ao_norte", "ao_sul", "raio_maximo", "longe"])
def test_alerta_com_a_ocorrencia_fora_do_raio_nao_notifica(km, raio_km):
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(km, 1, CPF, raio_km)])
    assert cenario.executar() == 0
    assert cenario.chamadas == []
    assert cenario.notificacoes.linhas == []


@pytest.mark.parametrize("distancia, notifica", [(5.0, True), (4.999999999, True), (5.000000001, False)],
                         ids=["igual_ao_raio", "logo_abaixo", "logo_acima"])
def test_distancia_igual_ao_raio_notifica(monkeypatch, distancia, notifica):
    """A comparação é ``distância <= raio``. A distância é fixada por
    ``monkeypatch``, porque pontos reais quase nunca dão exatamente 5 km."""
    monkeypatch.setattr(alertas_regiao, "distancia_km", lambda *coordenadas: distancia)
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(5, 1, CPF, raio_km=5)])
    assert cenario.executar() == (1 if notifica else 0)


@pytest.mark.parametrize("km, notifica", [(4.999, True), (5.001, False)], ids=["4_999_km", "5_001_km"])
def test_pontos_reais_logo_abaixo_e_logo_acima_do_raio(km, notifica):
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(km, 1, CPF, raio_km=5)])
    assert cenario.executar() == (1 if notifica else 0)


@pytest.mark.parametrize(
    "tipo_do_alerta, tipo_da_ocorrencia, notifica",
    [(None, 1, True), (None, 2, True), (1, 1, True), (2, 2, True), (2, 1, False), (1, 2, False)],
    ids=["nulo_tipo_1", "nulo_tipo_2", "igual_1", "igual_2", "diferente_2_1", "diferente_1_2"],
)
def test_tipo_do_alerta_nulo_vale_para_qualquer_tipo_e_senao_precisa_ser_igual(
    tipo_do_alerta, tipo_da_ocorrencia, notifica
):
    cenario = CenarioDeNotificacao(
        alertas=[_alerta_a(0, 1, CPF, id_tipo=tipo_do_alerta)],
        ocorrencias={7: _ocorrencia(id_tipo=tipo_da_ocorrencia)},
    )
    assert cenario.executar() == (1 if notifica else 0)
    assert cenario.notificados() == ([CPF] if notifica else [])


def test_autor_da_ocorrencia_nao_e_notificado_mesmo_com_alerta_que_se_aplica():
    cenario = CenarioDeNotificacao(
        alertas=[_alerta_a(0, 1, TERCEIRO_CPF), _alerta_a(1, 2, TERCEIRO_CPF, id_tipo=1), _alerta_a(2, 3, CPF)],
        ocorrencias={7: _ocorrencia(cpf_autor=TERCEIRO_CPF)},
    )
    assert cenario.executar() == 1
    assert cenario.notificados() == [CPF]


def test_usuario_com_varios_alertas_que_se_aplicam_recebe_uma_unica_notificacao():
    cenario = CenarioDeNotificacao(alertas=[
        _alerta_a(0, 1, CPF), _alerta_a(1, 2, CPF, id_tipo=1), _alerta_a(-2, 3, CPF, raio_km=50),
    ])
    assert cenario.executar() == 1
    assert cenario.notificados() == [CPF]
    assert len(cenario.notificacoes.linhas) == 1


def test_varios_usuarios_recebem_uma_notificacao_cada_em_ordem_de_cpf():
    cenario = CenarioDeNotificacao(alertas=[
        _alerta_a(0, 1, OUTRO_CPF), _alerta_a(1, 2, CPF), _alerta_a(2, 3, OUTRO_CPF, id_tipo=1),
        _alerta_a(40, 4, CPF, raio_km=5),
    ])
    assert cenario.executar() == 2
    assert cenario.notificados() == [CPF, OUTRO_CPF]


@pytest.mark.parametrize(
    "latitude, longitude",
    [("abc", str(LONGITUDE)), (str(LATITUDE), None), (None, None), ("-15,78", "-47,93"),
     ("91", str(LONGITUDE)), (str(LATITUDE), "nan")],
    ids=["latitude_texto", "longitude_nula", "ambas_nulas", "virgula_decimal", "fora_da_faixa", "nan"],
)
def test_local_com_coordenadas_invalidas_nao_notifica_ninguem_e_devolve_zero(latitude, longitude):
    cenario = CenarioDeNotificacao(
        alertas=[_alerta_a(0, 1, CPF, raio_km=50), _alerta(2, OUTRO_CPF, "abc", "0", 50)],
        ocorrencias={7: _ocorrencia(latitude=latitude, longitude=longitude)},
    )
    assert cenario.executar() == 0
    assert cenario.chamadas == []


@pytest.mark.parametrize(
    "latitude, longitude, raio_km",
    [("abc", str(LONGITUDE), 5), (str(LATITUDE), None, 5), ("-15,78", str(LONGITUDE), 5),
     (str(LATITUDE), "181", 5), ("inf", str(LONGITUDE), 5), (str(LATITUDE), str(LONGITUDE), None)],
    ids=["latitude_texto", "longitude_nula", "virgula_decimal", "fora_da_faixa", "infinito", "raio_nulo"],
)
def test_alerta_com_coordenadas_ou_raio_invalidos_no_banco_e_ignorado(latitude, longitude, raio_km):
    """O alerta inválido é pulado, sem erro; os outros alertas continuam valendo."""
    cenario = CenarioDeNotificacao(alertas=[
        _alerta(1, OUTRO_CPF, latitude, longitude, raio_km), _alerta_a(0, 2, CPF),
    ])
    assert cenario.executar() == 1
    assert cenario.notificados() == [CPF]


@pytest.mark.parametrize("id_ocorrencia", [7, 999999], ids=["id_7", "pior_caso_999999"])
def test_mensagem_segue_o_modelo_de_alerta_e_grava_o_id_da_ocorrencia(id_ocorrencia):
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(0, 1, CPF)],
                                   ocorrencias={id_ocorrencia: _ocorrencia()})
    cenario.executar(id_ocorrencia)
    mensagem = notificacoes.mensagem_nova_ocorrencia(id_ocorrencia)
    assert mensagem == f"Nova ocorrência {id_ocorrencia} na sua região"
    assert [(n["cpf"], n["mensagem"], n["id_ocorrencia"], n["lida"], n["data_hora"])
            for n in cenario.notificacoes.linhas] == [(CPF, mensagem, id_ocorrencia, "nao", AGORA)]


def test_devolve_o_numero_de_notificacoes_criadas():
    """Conta usuários notificados, e não alertas que se aplicam (5 alertas, 3 usuários)."""
    cenario = CenarioDeNotificacao(alertas=[
        _alerta_a(0, 1, CPF), _alerta_a(1, 2, CPF), _alerta_a(2, 3, OUTRO_CPF),
        _alerta_a(3, 4, OUTRO_CPF), _alerta_a(4, 5, TERCEIRO_CPF), _alerta_a(60, 6, TERCEIRO_CPF),
    ], ocorrencias={7: _ocorrencia(cpf_autor="123.456.789-01")})
    assert cenario.executar() == 3 == len(cenario.notificacoes.linhas)
    assert cenario.notificados() == [CPF, OUTRO_CPF, TERCEIRO_CPF]


@pytest.mark.parametrize("id_ocorrencia", [None, "7", 7.0, True, [7]], ids=repr)
def test_id_de_ocorrencia_que_nao_e_inteiro_gera_dados_invalidos_sem_consultar_o_repositorio(id_ocorrencia):
    """Como ``criar_notificacao``: o registro de ocorrências deve passar o ``idOcorrencia`` inteiro.
    ``True`` seria 1 e ``"7"`` seria convertido pelo MySQL; os dois são recusados."""
    cenario = CenarioDeNotificacao(alertas=[_alerta_a(0, 1, CPF)], ocorrencias={1: _ocorrencia(), 7: _ocorrencia()})
    consultas = []
    cenario.alertas.buscar_ocorrencia_com_local = lambda id_: consultas.append(id_)
    with pytest.raises(DadosInvalidos, match="id_ocorrencia deve ser um número inteiro"):
        cenario.executar(id_ocorrencia)
    assert consultas == [] and cenario.chamadas == []


def test_notificar_nova_ocorrencia_e_exportada_pelo_pacote_da_parte3():
    from .. import __all__ as exportados
    from .. import notificar_nova_ocorrencia

    assert notificar_nova_ocorrencia is alertas_regiao.notificar_nova_ocorrencia
    assert "notificar_nova_ocorrencia" in exportados
