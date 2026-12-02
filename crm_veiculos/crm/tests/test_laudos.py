import io
from decimal import Decimal

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from crm.laudos import PADROES, classificar_cor
from crm.models import StatusLaudo, Veiculo
from crm.services import importar_estoque, status_laudo_por_codigo

CAB = ["Empresa", "Placa", "Categoria", "Marca", "Modelo", "Cor", "KM", "TP", "Loja", "Código FIPE", "Valor FIPE",
       "Valor Chamada", "Desconto Técnico"]


def linha(placa, modelo="Strada"):
    return ["Grupo Alfa", placa, "Utilitário", "Fiat", modelo, "Branca", 1000, 10, "Loja Centro", "001", 60000, 50000, 1000]


def planilha(linhas):
    wb = openpyxl.Workbook()
    for r in [CAB] + linhas:
        wb.active.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def arquivo(dados, nome="estoque.xlsx"):
    return SimpleUploadedFile(nome, dados)


def colorir(celula, rgb=None, link=None, formula=None):
    from openpyxl.styles import Font
    if rgb:
        celula.font = Font(color=rgb)
    if link:
        celula.hyperlink = link
    if formula:
        celula.value = formula


class ClassificarCorTests(SimpleTestCase):
    def test_verde_aprovado(self):
        self.assertEqual(classificar_cor("FF00B050"), "aprovado")
        self.assertEqual(classificar_cor("FF70AD47"), "aprovado")

    def test_laranja_apontamento(self):
        self.assertEqual(classificar_cor("FFFFA500"), "apontamento")
        self.assertEqual(classificar_cor("FFED7D31"), "apontamento")

    def test_vermelho_nao_conforme(self):
        self.assertEqual(classificar_cor("FFFF0000"), "nao_conforme")
        self.assertEqual(classificar_cor("FFC00000"), "nao_conforme")

    def test_preto_cinza_branco_e_sem_cor_sao_sem_laudo(self):
        for cor in ("FF000000", "FF808080", "FFFFFFFF", "FFD9D9D9", None, "", "xyz", "Values must be of type"):
            self.assertEqual(classificar_cor(cor), "sem_laudo", cor)

    def test_outras_cores_nao_contam_como_status(self):
        self.assertEqual(classificar_cor("FF0000FF"), "sem_laudo")  # azul
        self.assertEqual(classificar_cor("FFFFFF00"), "sem_laudo")  # amarelo

    def test_aceita_rgb_sem_canal_alfa(self):
        self.assertEqual(classificar_cor("00B050"), "aprovado")

    def test_padroes_cobrem_os_quatro_status(self):
        self.assertEqual({c for c, _, _, _ in PADROES}, {"aprovado", "apontamento", "nao_conforme", "sem_laudo"})


class StatusLaudoBancoTests(TestCase):
    def test_garante_os_quatro_status_com_cores_da_planilha(self):
        status = status_laudo_por_codigo()
        self.assertEqual(StatusLaudo.objects.count(), 4)
        self.assertEqual(status["aprovado"].cor_hex, "00B050")
        self.assertEqual(status["apontamento"].cor_hex, "FFA500")
        self.assertEqual(status["nao_conforme"].cor_hex, "FF0000")
        self.assertEqual(status["sem_laudo"].cor_hex, "000000")

    def test_garantir_nao_duplica(self):
        status_laudo_por_codigo()
        status_laudo_por_codigo()
        self.assertEqual(StatusLaudo.objects.count(), 4)

    def test_cor_invalida_e_recusada(self):
        from django.core.exceptions import ValidationError
        s = StatusLaudo(codigo="x", descricao="X", cor_hex="ZZZ")
        with self.assertRaises(ValidationError):
            s.full_clean()


class ImportacaoLaudoTests(TestCase):
    def test_cor_e_link_da_placa_viram_status_e_link(self):
        from openpyxl.styles import Font
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(CAB)
        ws.append(linha("AAA1A11"))
        ws.append(linha("BBB2B22"))
        ws.append(linha("CCC3C33"))
        ws.append(linha("DDD4D44"))
        colorir(ws["B2"], "FF00B050", link="https://laudos.exemplo.com/aaa.pdf")
        colorir(ws["B3"], "FFFFA500", link="https://laudos.exemplo.com/bbb.pdf")
        colorir(ws["B4"], "FFFF0000", link="https://laudos.exemplo.com/ccc.pdf")
        # DDD4D44: sem cor e sem link
        import io as _io
        buf = _io.BytesIO()
        wb.save(buf)
        self.assertEqual(importar_estoque(arquivo(buf.getvalue())), (4, 0, 0))
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").laudo.codigo, "aprovado")
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").laudo_link, "https://laudos.exemplo.com/aaa.pdf")
        self.assertEqual(Veiculo.objects.get(placa="BBB2B22").laudo.codigo, "apontamento")
        self.assertEqual(Veiculo.objects.get(placa="CCC3C33").laudo.codigo, "nao_conforme")
        sem = Veiculo.objects.get(placa="DDD4D44")
        self.assertEqual((sem.laudo.codigo, sem.laudo_link), ("sem_laudo", ""))

    def test_link_por_formula_hyperlink(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(CAB)
        ws.append(linha("AAA1A11"))
        ws.append(linha("BBB2B22"))
        ws.append(linha("CCC3C33"))
        colorir(ws["B2"], "FF00B050", formula='=HYPERLINK("https://laudos.exemplo.com/f.pdf";"AAA1A11")')
        import io as _io
        buf = _io.BytesIO()
        wb.save(buf)
        importar_estoque(arquivo(buf.getvalue()))
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").laudo_link, "https://laudos.exemplo.com/f.pdf")

    def test_reimportar_atualiza_o_status_do_laudo(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(CAB)
        ws.append(linha("AAA1A11"))
        ws.append(linha("BBB2B22"))
        ws.append(linha("CCC3C33"))
        colorir(ws["B2"], "FFFF0000", link="https://x.exemplo/1.pdf")
        import io as _io
        buf = _io.BytesIO()
        wb.save(buf)
        importar_estoque(arquivo(buf.getvalue()))
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").laudo.codigo, "nao_conforme")
        # o laudo foi aprovado: nova planilha, agora verde e com outro link
        wb2 = openpyxl.Workbook()
        ws2 = wb2.active
        ws2.append(CAB)
        ws2.append(linha("AAA1A11"))
        ws2.append(linha("BBB2B22"))
        ws2.append(linha("CCC3C33"))
        colorir(ws2["B2"], "FF00B050", link="https://x.exemplo/2.pdf")
        buf2 = _io.BytesIO()
        wb2.save(buf2)
        importar_estoque(arquivo(buf2.getvalue()))
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((v.laudo.codigo, v.laudo_link), ("aprovado", "https://x.exemplo/2.pdf"))
        self.assertEqual(Veiculo.objects.count(), 3)

    def test_csv_nao_altera_o_laudo(self):
        arq = SimpleUploadedFile("e.csv", "Placa;Modelo;Valor Chamada\nAAA1A11;Uno;1000\nBBB2B22;Gol;2000\nCCC3C33;Ka;3000\n".encode())
        importar_estoque(arq)
        self.assertIsNone(Veiculo.objects.get(placa="AAA1A11").laudo)
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").laudo_link, "")
