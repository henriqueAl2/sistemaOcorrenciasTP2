"""Testes unitários sem banco e sem servidor real."""
from contextlib import contextmanager
from datetime import date
from io import BytesIO
import csv
from estatisticas.integracao import EstatisticasServico, normalizar_ocorrencias
from relatorios.exportacao import gerar_csv, gerar_pdf


DADOS = {
    'Ocorrencia': [
        {'Usuario_CPF': '00123456789', 'tipo': 'Buraco', 'status': 'aberta',
         'data': date(2026, 11, 13), 'endereco': 'Av. A',
         'latitude': '-15.7', 'longitude': '-47.9'},
        {'Usuario_CPF': '00123456789', 'tipo': 'Buraco', 'status': 'resolvida',
         'data': date(2026, 11, 14), 'endereco': 'Av. A',
         'latitude': '-15.7', 'longitude': '-47.9'},
    ],
    'Usuario': [{'CPF': '00123456789', 'tipo': 'user'},
                {'CPF': '00000000000', 'tipo': 'admin'}],
    'pesquisa': [{'termoPesquisado': 'lixo', 'regiaoConsultada': 'Centro'},
                 {'termoPesquisado': 'lixo', 'regiaoConsultada': 'Centro'}],
}


class CursorFalso:
    def execute(self, sql):
        self.tabela = next(t for t in DADOS if f'FROM {t}' in sql)

    def fetchall(self):
        return DADOS[self.tabela]


@contextmanager
def obter_cursor_falso():
    yield CursorFalso()


def test_normalizar_data_e_status():
    linhas = normalizar_ocorrencias(DADOS['Ocorrencia'])
    assert linhas[0]['status'] == 'Aberta'
    assert linhas[1]['status'] == 'Resolvida'
    assert linhas[0]['data'] == '2026-11-13'
    assert 'Av. A' in linhas[0]['regiao']


def test_relatorio_completo():
    dados = EstatisticasServico(obter_cursor_falso).relatorio()
    assert dados['resumo']['total'] == 2
    assert dados['resumo']['taxa_resolucao'] == 50.0
    assert dados['usuarios']['total_cadastrados'] == 2
    assert dados['usuarios']['autores_distintos'] == 1
    assert dados['pesquisas']['total_pesquisas'] == 2
    assert dados['evolucao_mensal'] == {'2026-11': 2}
    assert len(dados['locais']) == 1


def test_csv_e_pdf():
    relatorio = EstatisticasServico(obter_cursor_falso).relatorio()
    csv_bytes = gerar_csv(relatorio)
    assert csv_bytes.startswith(b'\xef\xbb\xbf')
    assert 'total' in csv_bytes.decode('utf-8')
    pdf_bytes = gerar_pdf(relatorio)
    assert pdf_bytes.startswith(b'%PDF')
    assert len(pdf_bytes) > 500


def test_csv_escapa_formulas():
    csv_bytes = gerar_csv({'tipos': {'por_tipo': {'=2+2': 1}}})
    assert "'=2+2" in csv_bytes.decode('utf-8')
