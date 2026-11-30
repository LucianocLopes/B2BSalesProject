from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from stok.models import Categoria, Loja, Marca, Metrica, StatusLaudo, Veiculo
from django.utils import timezone


class DetalheVeiculoTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("vend", password="x"))
        laudo, _ = StatusLaudo.objects.get_or_create(
            codigo="aprovado",
            defaults={"descricao": "Aprovado", "cor_hex": "00B050", "ordem": 1},
        )
        self.v = Veiculo.objects.create(
            placa="ABC1D23", marca=Marca.objects.create(nome="Fiat"), modelo="Strada", cor="Branca",
            categoria=Categoria.objects.create(nome="Utilitário"), loja=Loja.objects.create(nome="Loja Centro"),
            km=41200, tempo_patio=45, codigo_fipe="001234-5", valor_fipe=Decimal("80000"),
            valor_chamada=Decimal("78000"), desconto_tecnico=Decimal("2500"), laudo=laudo,
            laudo_link="https://laudos.exemplo.com/abc.pdf", observacoes_gerais="Pneus novos")
        self.url = reverse("stok:veiculo_detalhe", args=[self.v.pk])

    def test_mostra_os_dados_do_cadastro(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        for trecho in ("ABC1D23", "Fiat", "Strada", "Branca", "41.200", "45 dia(s)", "001234-5", "Utilitário",
                       "Loja Centro", "Aprovado", "https://laudos.exemplo.com/abc.pdf", "Pneus novos",
                       "R$ 80.000,00", "R$ 78.000,00", "R$ 2.500,00", "R$ 75.500,00"):
            self.assertContains(r, trecho)

    def test_nao_mostra_calculos_nem_campos_inexistentes(self):
        r = self.client.get(self.url)
        for proibido in ("Limite Desconto", "Mínimo Unitário", "Preço de Venda", "Margem:", "Ano / Modelo",
                         "Chassi", "Renavam", "Métrica "):
            self.assertNotContains(r, proibido)

    def test_nao_calcula_limite_mesmo_com_metrica_vigente(self):
        Metrica.objects.update_or_create(
            data=timezone.localdate(),
            defaults={"desconto_tp_longo": Decimal("5")},
        )
        r = self.client.get(self.url)
        self.assertNotContains(r, "Limite Desconto")
        self.assertFalse(any("limite" in contexto for contexto in r.context))

    def test_sem_laudo_e_sem_link(self):
        self.v.laudo = None
        self.v.laudo_link = ""
        self.v.save()
        r = self.client.get(self.url)
        self.assertContains(r, "Sem laudo")
        self.assertNotContains(r, "Abrir laudo (PDF)")

    def test_veiculo_inexistente(self):
        self.assertEqual(self.client.get(reverse("stok:veiculo_detalhe", args=[9999])).status_code, 404)


class MargemNaListaTests(TestCase):
    """Regressão: no SQLite a divisão inteira mostrava 16% em vez de 16,67%."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("vend2", password="x"))
        Veiculo.objects.create(placa="MRG0001", modelo="Uno", valor_fipe=Decimal("60000"),
                               valor_chamada=Decimal("50000"), desconto_tecnico=Decimal("0"))
        Veiculo.objects.create(placa="MRG0002", modelo="Gol", valor_fipe=Decimal("0"),
                               valor_chamada=Decimal("30000"), desconto_tecnico=Decimal("0"))

    def test_percentual_de_margem_com_casas_decimais(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, "16,67%")
        self.assertNotContains(r, "16,00%")

    def test_filtro_de_margem_percentual_usa_o_valor_exato(self):
        r = self.client.get(reverse("stok:estoque"), {"margem_min": "16.5"})
        placas = [v.placa for v in r.context["page"]]
        self.assertIn("MRG0001", placas)
        self.assertNotIn("MRG0002", placas)

    def test_veiculo_sem_fipe_nao_tem_margem(self):
        r = self.client.get(reverse("stok:estoque"), {"modelo": "Gol"})
        v = r.context["page"][0]
        self.assertIsNone(v.margem_pct)
        self.assertIsNone(v.margem_valor)
