"""Integração de leitura com MySQL por injeção do cursor já existente.

Não modifica o banco e não conhece as credenciais de conexão.
"""
from datetime import date, datetime
import unicodedata

from .calculos import (
    contar_ocorrencias_por_dia,
    contar_ocorrencias_por_mes,
    contar_ocorrencias_por_regiao,
    contar_ocorrencias_por_tipo,
    contar_pesquisas_por_regiao,
    contar_pesquisas_por_termo,
    contar_usuarios_com_ocorrencias,
    contar_usuarios_por_perfil,
    gerar_indicadores_gerais,
)


def _rotulo_status(valor):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError('Status inválido na ocorrência.')
    base = unicodedata.normalize('NFKD', valor.strip())
    base = ''.join(c for c in base if not unicodedata.combining(c)).casefold()
    conhecidos = {
        'aberta': 'Aberta', 'aberto': 'Aberta',
        'em analise': 'Em análise', 'em andamento': 'Em andamento',
        'resolvida': 'Resolvida', 'resolvido': 'Resolvida',
        'fechada': 'Fechada', 'fechado': 'Fechada',
    }
    return conhecidos.get(base, valor.strip())


def _data_iso(valor):
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor).isoformat()
        except ValueError as exc:
            raise ValueError('Data de ocorrência inválida.') from exc
    raise ValueError('Data de ocorrência ausente ou inválida.')


def _localizacao(registro):
    """Agrupa por local cadastrado (endereço e coordenadas), não por bairro."""
    endereco = str(registro.get('endereco') or 'Endereço não informado').strip()
    latitude_value = registro.get('latitude')
    longitude_value = registro.get('longitude')
    latitude = '' if latitude_value is None else str(latitude_value).strip()
    longitude = '' if longitude_value is None else str(longitude_value).strip()
    if latitude and longitude:
        return f'{endereco} ({latitude}, {longitude})'
    return endereco


def normalizar_ocorrencias(registros):
    """Converte linhas SQL para os dicionários esperados pelos cálculos existentes."""
    resultado = []
    for r in registros:
        if not isinstance(r, dict):
            raise TypeError('Ocorrência deve ser um dicionário.')
        autor = r.get('Usuario_CPF')
        tipo = r.get('tipo')
        if not isinstance(autor, str) or not autor.strip():
            raise ValueError('Autor inválido.')
        if not isinstance(tipo, str) or not tipo.strip():
            raise ValueError('Tipo inválido.')
        resultado.append({
            'usuario_id': autor,
            'status': _rotulo_status(r.get('status')),
            'tipo': tipo,
            'data': _data_iso(r.get('data')),
            'regiao': _localizacao(r),
        })
    return resultado


class EstatisticasServico:
    """Serviço independente de Flask que utiliza database.get_db_cursor."""

    def __init__(self, obter_cursor):
        self._obter_cursor = obter_cursor

    def _consultar(self, sql):
        with self._obter_cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall()

    def ocorrencias(self):
        linhas = self._consultar('''
            SELECT o.Usuario_CPF, o.tipo, o.status, o.data,
                   l.endereco, l.latitude, l.longitude
              FROM Ocorrencia o
              JOIN Local l ON l.codigo = o.Local_codigo
        ''')
        return normalizar_ocorrencias(linhas)

    def usuarios(self):
        linhas = self._consultar('SELECT CPF, tipo FROM Usuario')
        return [{'id': str(r['CPF']), 'perfil': str(r['tipo'])}
                for r in linhas]

    def pesquisas(self):
        linhas = self._consultar(
            'SELECT termoPesquisado, regiaoConsultada FROM pesquisa'
        )
        # Campo opcional é registrado como "Não informado" na agregação.
        def texto(v):
            return str(v).strip() if v is not None and str(v).strip() else 'Não informado'
        return [{'termo': texto(r['termoPesquisado']),
                 'regiao': texto(r['regiaoConsultada'])} for r in linhas]

    def resumo(self, ocorrencias=None):
        registros = self.ocorrencias() if ocorrencias is None else ocorrencias
        return gerar_indicadores_gerais(registros)

    def tipos(self, ocorrencias=None):
        registros = self.ocorrencias() if ocorrencias is None else ocorrencias
        return contar_ocorrencias_por_tipo(registros)

    def locais(self, ocorrencias=None):
        registros = self.ocorrencias() if ocorrencias is None else ocorrencias
        return contar_ocorrencias_por_regiao(registros)

    def evolucao(self, periodo='mes', ocorrencias=None):
        if periodo not in ('dia', 'mes'):
            raise ValueError('Período deve ser dia ou mes.')
        registros = self.ocorrencias() if ocorrencias is None else ocorrencias
        func = contar_ocorrencias_por_dia if periodo == 'dia' else contar_ocorrencias_por_mes
        return func(registros)

    def usuarios_resumo(self, usuarios=None, ocorrencias=None):
        pessoas = self.usuarios() if usuarios is None else usuarios
        casos = self.ocorrencias() if ocorrencias is None else ocorrencias
        return {
            'total_cadastrados': len(pessoas),
            'por_perfil': contar_usuarios_por_perfil(pessoas),
            'autores_distintos': contar_usuarios_com_ocorrencias(casos),
        }

    def pesquisas_resumo(self, pesquisas=None):
        registros = self.pesquisas() if pesquisas is None else pesquisas
        return {
            'total_pesquisas': len(registros),
            'por_termo': contar_pesquisas_por_termo(registros),
            'por_regiao_consultada': contar_pesquisas_por_regiao(registros),
        }

    def relatorio(self):
        """Agrega indicadores; cada tabela é lida uma vez nesta chamada."""
        casos = self.ocorrencias()
        pessoas = self.usuarios()
        pesquisas = self.pesquisas()
        return {
            'resumo': self.resumo(casos),
            'tipos': self.tipos(casos),
            'locais': self.locais(casos),
            'evolucao_mensal': self.evolucao('mes', casos),
            'usuarios': self.usuarios_resumo(pessoas, casos),
            'pesquisas': self.pesquisas_resumo(pesquisas),
        }
