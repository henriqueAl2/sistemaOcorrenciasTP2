"""Rotas registráveis no Flask existente, sem criar nova aplicação."""
from io import BytesIO
from flask import Blueprint, jsonify, request, send_file
if __package__ == "estatisticas":
    from estatisticas.integracao import EstatisticasServico
    from relatorios.exportacao import gerar_csv, gerar_pdf
else:
    from .integracao import EstatisticasServico
    from ..relatorios.exportacao import gerar_csv, gerar_pdf


def criar_blueprint(obter_cursor, autorizar_admin=None):
    """Injeta get_db_cursor do grupo; rotas administrativas negadas por padrão."""
    blueprint = Blueprint('estatisticas', __name__)
    servico = EstatisticasServico(obter_cursor)

    def permitido_admin():
        return autorizar_admin is not None and autorizar_admin() is True

    @blueprint.get('/api/statistics/summary')
    def resumo():
        return jsonify(servico.resumo())

    @blueprint.get('/api/statistics/types')
    def tipos():
        return jsonify(servico.tipos())

    @blueprint.get('/api/statistics/regions')
    def regioes():
        # Retorna dados agrupados por endereço + coordenadas, não por bairro.
        return jsonify(servico.locais())

    @blueprint.get('/api/statistics/timeline')
    def evolucao():
        periodo = request.args.get('period', 'mes')
        if periodo not in ('dia', 'mes'):
            return jsonify({'erro': 'period deve ser dia ou mes'}), 400
        return jsonify(servico.evolucao(periodo))

    @blueprint.get('/api/statistics/users')
    def usuarios():
        if not permitido_admin():
            return jsonify({'erro': 'Acesso administrativo necessário'}), 403
        return jsonify(servico.usuarios_resumo())

    @blueprint.get('/api/statistics/searches')
    def pesquisas():
        if not permitido_admin():
            return jsonify({'erro': 'Acesso administrativo necessário'}), 403
        return jsonify(servico.pesquisas_resumo())

    @blueprint.get('/api/reports/csv')
    def csv():
        if not permitido_admin():
            return jsonify({'erro': 'Acesso administrativo necessário'}), 403
        dados = gerar_csv(servico.relatorio())
        return send_file(BytesIO(dados), mimetype='text/csv; charset=utf-8',
                         as_attachment=True, download_name='relatorio_ocorrencias.csv')

    @blueprint.get('/api/reports/pdf')
    def pdf():
        if not permitido_admin():
            return jsonify({'erro': 'Acesso administrativo necessário'}), 403
        dados = gerar_pdf(servico.relatorio())
        return send_file(BytesIO(dados), mimetype='application/pdf',
                         as_attachment=True, download_name='relatorio_ocorrencias.pdf')

    return blueprint
