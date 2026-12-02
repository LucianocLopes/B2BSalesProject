"""Exportação do estoque em PDF. A biblioteca é importada só ao gerar, para o restante do sistema não depender dela."""
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from xml.sax.saxutils import escape

CAB = ["Placa", "Veículo", "FIPE", "Preço final", "Margem (FIPE − preço final)"]


def _moeda(valor):
    v = Decimal(valor or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def linha_pdf(v):
    """Uma linha do PDF: placa com link e cor do laudo; veículo (marca, modelo, cor, KM, loja); FIPE;
    preço mínimo; margem em reais = FIPE − preço mínimo (— quando não há FIPE)."""
    cor = v.laudo.cor_hex if v.laudo_id else "000000"
    link = v.laudo_link if (v.laudo_link or "").startswith(("http://", "https://")) else ""
    fipe = Decimal(v.valor_fipe or 0)
    minimo = Decimal(v.valor_chamada_com_desconto or 0)
    partes = [str(v.marca) if v.marca_id else "", v.modelo, v.cor, f"{v.km} km", str(v.loja) if v.loja_id else ""]
    return {
        "placa": v.placa, "cor": cor, "link": link,
        "veiculo": " · ".join(p for p in partes if p.strip()),
        "fipe": _moeda(fipe),
        "minimo": _moeda(minimo),
        "margem": _moeda(fipe - minimo) if fipe > 0 else "—",
    }


def gerar_pdf_estoque(linhas, filtros, gerado_em):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.5 * cm, title="Estoque de veículos")
    base = getSampleStyleSheet()
    titulo = base["Title"]
    normal = ParagraphStyle("n", parent=base["Normal"], fontSize=9, leading=11)
    pequeno = ParagraphStyle("p", parent=base["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#555555"))

    historia = [Paragraph("Estoque de veículos", titulo),
                Paragraph(f"Gerado em {gerado_em:%d/%m/%Y %H:%M} · {len(linhas)} veículo(s)", pequeno)]
    if filtros:
        historia.append(Paragraph("Filtros: " + escape("; ".join(filtros)), pequeno))
    historia.append(Spacer(1, 0.4 * cm))

    dados = [[Paragraph(f"<b>{c}</b>", normal) for c in CAB]]
    estilo_placa = []
    for i, l in enumerate(linhas, start=1):
        placa = f'<font color="#{l["cor"]}"><b>{escape(l["placa"])}</b></font>'
        if l["link"]:
            placa = f'<a href="{escape(l["link"])}" color="#{l["cor"]}">{placa}</a>'
        dados.append([Paragraph(placa, normal), Paragraph(escape(l["veiculo"]), normal),
                      Paragraph(l["fipe"], normal), Paragraph(l["minimo"], normal), Paragraph(l["margem"], normal)])
    tabela = Table(dados, colWidths=[3.2 * cm, 9.5 * cm, 4 * cm, 4.2 * cm, 3.5 * cm], repeatRows=1)
    tabela.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E5E7EB")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#BBBBBB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
    ] + estilo_placa))
    historia.append(tabela)
    doc.build(historia)
    return buf.getvalue()
