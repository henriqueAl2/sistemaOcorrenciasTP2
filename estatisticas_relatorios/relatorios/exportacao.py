"""Exportação de relatórios de estatísticas sem acesso ao banco."""
import csv
from io import BytesIO, StringIO
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def _linhas(relatorio):
    linhas = [('Seção', 'Indicador', 'Categoria', 'Valor')]
    for secao, dados in relatorio.items():
        if not isinstance(dados, dict):
            continue
        for indicador, valor in dados.items():
            if isinstance(valor, dict):
                for categoria, numero in sorted(valor.items()):
                    linhas.append((secao, indicador, str(categoria), str(numero)))
            else:
                linhas.append((secao, indicador, '', str(valor)))
    return linhas


def _csv_seguro(v):
    """Impede interpretação de categorias como fórmulas em planilhas."""
    texto = str(v)
    if texto.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + texto
    return texto


def gerar_csv(relatorio):
    """Produz CSV UTF-8 com BOM, pronto para download pelo Flask."""
    buffer = StringIO(newline='')
    escritor = csv.writer(buffer, delimiter=';')
    escritor.writerows([tuple(_csv_seguro(x) for x in linha)
                        for linha in _linhas(relatorio)])
    return ('\ufeff' + buffer.getvalue()).encode('utf-8')


def gerar_pdf(relatorio):
    """Produz PDF A4 administrativo legível, em memória."""
    buffer = BytesIO()
    documento = SimpleDocTemplate(buffer, pagesize=(595.28, 841.89),
                                   leftMargin=44, rightMargin=44,
                                   topMargin=42, bottomMargin=42)
    estilos = getSampleStyleSheet()
    elementos = [Paragraph('Relatório administrativo de ocorrências', estilos['Title']),
                 Spacer(1, 15)]
    for secao, dados in relatorio.items():
        if not isinstance(dados, dict):
            continue
        elementos.append(Paragraph(secao.replace('_', ' ').title(), estilos['Heading2']))
        linhas = [['Indicador', 'Categoria', 'Valor']]
        for indicador, valor in dados.items():
            if isinstance(valor, dict):
                for categoria, numero in sorted(valor.items()):
                    linhas.append([indicador, str(categoria), str(numero)])
            else:
                linhas.append([indicador, '', str(valor)])
        tabela = Table([
            [Paragraph(str(c), estilos['BodyText']) for c in linha]
            for linha in linhas
        ], colWidths=[150, 245, 100], repeatRows=1, hAlign='LEFT')
        tabela.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e9edf2')),
            ('GRID', (0, 0), (-1, -1), .3, colors.lightgrey),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 7),
            ('RIGHTPADDING', (0, 0), (-1, -1), 7),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        elementos.extend([tabela, Spacer(1, 12)])
    documento.build(elementos)
    return buffer.getvalue()
