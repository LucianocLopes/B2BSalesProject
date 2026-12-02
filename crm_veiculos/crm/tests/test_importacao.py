import io
from decimal import Decimal

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase

from crm.models import Categoria, EmpresaEstoque, Loja, Marca, Veiculo
from crm.services import _dec, _norm, importar_estoque

CAB = ("Empresa;Placa;Categoria;Marca;Modelo;Cor;KM;TP;Loja;Código FIPE;Valor FIPE;Valor Chamada;Desconto Técnico\n")
MIN = "Placa;Modelo;Valor Chamada\n"


def linha(placa, modelo="Strada", marca="Fiat", chamada="50000", desc="0", tp="10", empresa="Grupo Alfa", categoria="Utilitário", loja="Loja Centro"):
    return f"{empresa};{placa};{categoria};{marca};{modelo};Branca;1000;{tp};{loja};001234-5;60000;{chamada};{desc}\n"


def csv_file(texto, nome="estoque.csv", enc="utf-8"):
    return SimpleUploadedFile(nome, texto.encode(enc))


def xlsx_file(linhas, nome="estoque.xlsx"):
    wb = openpyxl.Workbook()
    for linha in linhas:
        wb.active.append(linha)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(nome, buf.getvalue())


class NormalizacaoTests(SimpleTestCase):
    def test_norm_remove_acentos_pontuacao_e_caixa(self):
        self.assertEqual(_norm("Código"), "codigo")
        self.assertEqual(_norm("  Desconto Técnico "), "desconto tecnico")
        self.assertEqual(_norm("Desc. Técnico"), "desc tecnico")
        self.assertEqual(_norm(None), "")

    def test_dec_formato_brasileiro(self):
        self.assertEqual(_dec("R$ 1.234,56"), Decimal("1234.56"))
        self.assertEqual(_dec("78.000,00"), Decimal("78000.00"))
        self.assertEqual(_dec("-1.500,00"), Decimal("-1500.00"))
        self.assertEqual(_dec("0,5"), Decimal("0.5"))

    def test_dec_milhar_sem_decimais(self):
        self.assertEqual(_dec("78.000"), Decimal("78000"))
        self.assertEqual(_dec("R$ 1.234.567"), Decimal("1234567"))

    def test_dec_ponto_decimal_e_numeros(self):
        self.assertEqual(_dec("1234.56"), Decimal("1234.56"))
        self.assertEqual(_dec("12.5"), Decimal("12.5"))
        self.assertEqual(_dec(10), Decimal("10"))
        self.assertEqual(_dec(12.5), Decimal("12.5"))
        self.assertEqual(_dec(Decimal("3.1")), Decimal("3.1"))

    def test_dec_vazio_ou_invalido_vira_zero(self):
        for v in (None, "", "abc", "R$"):
            self.assertEqual(_dec(v), Decimal("0"))


class ImportarCsvTests(TestCase):
    def test_cria_veiculo_com_todos_os_campos(self):
        arq = csv_file(CAB + "Grupo Alfa;abc1d23;Utilitário;Fiat;Strada Freedom;Branca;41.200;45;Loja Centro;001234-5;R$ 80.000,00;R$ 78.000,00;R$ 2.500,00\n"
                       + linha("DEF4G56", "Saveiro", "VW") + linha("GHI7J89", "Onix", "GM"))
        self.assertEqual(importar_estoque(arq), (3, 0, 0))
        v = Veiculo.objects.get(placa="ABC1D23")
        self.assertEqual((str(v.empresa), str(v.categoria), str(v.marca), str(v.loja)),
                         ("Grupo Alfa", "Utilitário", "Fiat", "Loja Centro"))
        self.assertEqual((v.modelo, v.cor, v.km, v.tempo_patio, v.codigo_fipe), ("Strada Freedom", "Branca", 41200, 45, "001234-5"))
        self.assertEqual((v.valor_fipe, v.valor_chamada, v.desconto_tecnico), (Decimal("80000"), Decimal("78000"), Decimal("2500")))
        self.assertEqual(v.valor_chamada_com_desconto, Decimal("75500.00"))
        self.assertTrue(v.ativo)

    def test_cria_cadastros_auxiliares_sem_duplicar(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11", marca="Fiat") + linha("BBB2B22", marca="fiat", loja="LOJA CENTRO")
                                  + linha("CCC3C33", marca="FIAT", categoria="utilitário", empresa="grupo alfa")))
        self.assertEqual((Marca.objects.count(), Loja.objects.count(), Categoria.objects.count(),
                          EmpresaEstoque.objects.count()), (1, 1, 1, 1))
        self.assertEqual(Veiculo.objects.filter(marca__nome="Fiat").count(), 3)

    def test_valores_em_branco_nos_cadastros_ficam_sem_vinculo(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11", marca="", loja="") + linha("BBB2B22") + linha("CCC3C33")))
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((v.marca, v.loja), (None, None))

    def test_ignora_coluna_de_valor_com_desconto_do_arquivo(self):
        arq = csv_file("Placa;Modelo;Valor Chamada;Desconto Técnico;Valor Chamada com Desconto Técnico\n"
                       "AAA1A11;Uno;1000;100;999999\nBBB2B22;Gol;2000;200;999999\nCCC3C33;Palio;3000;300;999999\n")
        importar_estoque(arq)
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").valor_chamada_com_desconto, Decimal("900.00"))

    def test_reimportar_atualiza_por_placa_sem_duplicar(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("BBB2B22") + linha("CCC3C33")))
        res = importar_estoque(csv_file(CAB + linha("AAA1A11", chamada="55000", desc="1000", tp="40") + linha("BBB2B22")
                                        + linha("ZZZ9Z99", "Ka", "Ford")))
        self.assertEqual(res, (1, 2, 0))
        self.assertEqual(Veiculo.objects.count(), 4)
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((v.valor_chamada, v.tempo_patio, v.valor_chamada_com_desconto), (Decimal("55000"), 40, Decimal("54000.00")))

    def test_linhas_sem_placa_ou_sem_modelo_sao_ignoradas(self):
        arq = csv_file(CAB + linha("AAA1A11") + linha("") + linha("CCC3C33", modelo="") + linha("DDD4D44", "Gol", "VW"))
        self.assertEqual(importar_estoque(arq), (2, 0, 2))

    def test_substituir_desativa_ausentes(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("BBB2B22") + linha("CCC3C33")))
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("CCC3C33") + linha("DDD4D44")), substituir=True)
        self.assertFalse(Veiculo.objects.get(placa="BBB2B22").ativo)
        self.assertTrue(Veiculo.objects.get(placa="AAA1A11").ativo)

    def test_sem_substituir_mantem_ausentes_ativos(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("BBB2B22") + linha("CCC3C33")))
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("CCC3C33") + linha("DDD4D44")))
        self.assertTrue(Veiculo.objects.get(placa="BBB2B22").ativo)

    def test_reativa_veiculo_inativo_presente_no_arquivo(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("BBB2B22") + linha("CCC3C33")))
        Veiculo.objects.update(ativo=False)
        importar_estoque(csv_file(CAB + linha("AAA1A11") + linha("BBB2B22") + linha("CCC3C33")))
        self.assertEqual(Veiculo.objects.filter(ativo=True).count(), 3)

    def test_coluna_ausente_nao_altera_dados_existentes(self):
        importar_estoque(csv_file(CAB + linha("AAA1A11", marca="Fiat", tp="45") + linha("BBB2B22") + linha("CCC3C33")))
        importar_estoque(csv_file(MIN + "AAA1A11;Strada Nova;70000\nBBB2B22;Strada;1\nCCC3C33;Strada;1\n"))
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((str(v.marca), v.tempo_patio, v.cor, v.modelo, v.valor_chamada),
                         ("Fiat", 45, "Branca", "Strada Nova", Decimal("70000")))

    def test_delimitador_virgula(self):
        arq = csv_file("Placa,Modelo,Valor Chamada\nAAA1A11,Uno,30000\nBBB2B22,Gol,40000\nCCC3C33,Palio,50000\n")
        self.assertEqual(importar_estoque(arq), (3, 0, 0))

    def test_aceita_bom_utf8_e_latin1(self):
        texto = CAB + linha("AAA1A11", "Fiorino Furgão") + linha("BBB2B22") + linha("CCC3C33")
        importar_estoque(csv_file(texto, enc="utf-8-sig"))
        Veiculo.objects.all().delete()
        importar_estoque(csv_file(texto, enc="latin-1"))
        self.assertTrue(Veiculo.objects.filter(modelo="Fiorino Furgão").exists())

    def test_apelidos_de_colunas(self):
        arq = csv_file("Placa;Fabricante;Modelo;Tempo de Pátio (TP);Valor da Chamada;DT;Quilometragem;Cód. FIPE;Fipe\n"
                       "AAA1A11;Fiat;Toro;62;R$ 120.000,00;3.000,00;12.000;007;130.000,00\n"
                       "BBB2B22;VW;Polo;5;80000;1000;5.000;008;85000\nCCC3C33;GM;Tracker;9;90000;0;9.000;009;95000\n")
        importar_estoque(arq)
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((str(v.marca), v.tempo_patio, v.km, v.codigo_fipe), ("Fiat", 62, 12000, "007"))
        self.assertEqual((v.valor_chamada, v.desconto_tecnico, v.valor_fipe), (Decimal("120000"), Decimal("3000"), Decimal("130000")))

    def test_codigo_fipe_e_cor_sao_truncados(self):
        importar_estoque(csv_file("Placa;Modelo;Valor Chamada;Código FIPE\nAAA1A11;Uno;1;" + "9" * 40 + "\nBBB2B22;Gol;1;1\nCCC3C33;Ka;1;1\n"))
        self.assertEqual(len(Veiculo.objects.get(placa="AAA1A11").codigo_fipe), 20)

    def test_km_e_tp_negativos_viram_zero(self):
        importar_estoque(csv_file("Placa;Modelo;Valor Chamada;KM;TP\nAAA1A11;Uno;1;-5;-3\nBBB2B22;Gol;1;1;1\nCCC3C33;Ka;1;1;1\n"))
        v = Veiculo.objects.get(placa="AAA1A11")
        self.assertEqual((v.km, v.tempo_patio), (0, 0))

    def test_colunas_obrigatorias(self):
        for cab in ("Modelo;Valor Chamada", "Placa;Valor Chamada", "Placa;Modelo"):
            with self.assertRaisesMessage(ValueError, "Colunas obrigatórias"):
                importar_estoque(csv_file(cab + "\nx;y\n"))

    def test_arquivo_vazio(self):
        with self.assertRaisesMessage(ValueError, "vazio"):
            importar_estoque(csv_file(""))


class ImportarExcelTests(TestCase):
    CAB = ["Empresa", "Placa", "Categoria", "Marca", "Modelo", "Cor", "KM", "TP", "Loja", "Código FIPE", "Valor FIPE",
           "Valor Chamada", "Desconto Técnico"]

    def test_importa_xlsx_com_numeros(self):
        arq = xlsx_file([self.CAB,
                         ["Grupo Alfa", "abc1d23", "Utilitário", "Fiat", "Strada", "Branca", 41200, 45, "Loja Centro", "001", 80000, 78000.5, 2500],
                         ["Grupo Alfa", "def4g56", "Utilitário", "VW", "Saveiro", "Prata", 58900, 20, "Loja Sul", "002", 70000, 69000, 1800],
                         [None, None, None, None, "Sem placa", None, None, None, None, None, None, 100, None]])
        self.assertEqual(importar_estoque(arq), (2, 0, 1))
        v = Veiculo.objects.get(placa="ABC1D23")
        self.assertEqual((v.km, v.tempo_patio, v.valor_chamada, v.valor_chamada_com_desconto),
                         (41200, 45, Decimal("78000.50"), Decimal("75500.50")))
        self.assertEqual(Loja.objects.count(), 2)

    def test_xlsx_atualiza_existente(self):
        cab = ["Placa", "Modelo", "Valor Chamada"]
        importar_estoque(xlsx_file([cab, ["AAA1A11", "Uno", 1000], ["BBB2B22", "Gol", 2000]]))
        res = importar_estoque(xlsx_file([cab, ["AAA1A11", "Uno", 1500], ["CCC3C33", "Palio", 3000]]))
        self.assertEqual(res, (1, 1, 0))
        self.assertEqual(Veiculo.objects.get(placa="AAA1A11").valor_chamada, Decimal("1500"))

    def test_xlsx_sem_colunas_obrigatorias(self):
        with self.assertRaises(ValueError):
            importar_estoque(xlsx_file([["Marca"], ["Fiat"]]))
