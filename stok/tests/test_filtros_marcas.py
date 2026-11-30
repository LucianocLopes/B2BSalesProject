from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from stok.models import Loja, Marca, Veiculo
from stok.views import _filtros_legiveis


class FiltrosMarcasLojasTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("f", password="x"))
        self.fiat, self.vw, self.gm = Marca.objects.create(nome="Fiat"), Marca.objects.create(nome="VW"), Marca.objects.create(nome="GM")
        self.norte, self.sul = Loja.objects.create(nome="Loja Norte"), Loja.objects.create(nome="Loja Sul")
        self.a = Veiculo.objects.create(placa="FLT0001", marca=self.fiat, modelo="Uno", loja=self.norte, cor="Prata", valor_chamada=Decimal("1"))
        self.b = Veiculo.objects.create(placa="FLT0002", marca=self.vw, modelo="Gol", loja=self.sul, cor="Preto", valor_chamada=Decimal("1"))
        self.c = Veiculo.objects.create(placa="FLT0003", marca=self.gm, modelo="Onix", loja=self.norte, cor="Branco", valor_chamada=Decimal("1"))

    def placas(self, **params):
        r = self.client.get(reverse("stok:estoque"), params)
        return sorted(v.placa for v in r.context["page"])

    def test_marca_aceita_uma_escolha(self):
        self.assertEqual(self.placas(marca=[self.fiat.pk]), ["FLT0001"])

    def test_marca_aceita_varias_escolhas(self):
        self.assertEqual(self.placas(marca=[self.fiat.pk, self.gm.pk]), ["FLT0001", "FLT0003"])

    def test_loja_aceita_varias_escolhas(self):
        self.assertEqual(self.placas(loja=[self.norte.pk, self.sul.pk]), ["FLT0001", "FLT0002", "FLT0003"])

    def test_marca_e_loja_combinadas(self):
        self.assertEqual(self.placas(marca=[self.fiat.pk, self.vw.pk], loja=[self.norte.pk]), ["FLT0001"])

    def test_filtro_por_cor_foi_removido(self):
        r = self.client.get(reverse("stok:estoque"), {"cor": "Prata"})
        placas = [v.placa for v in r.context["page"].paginator.object_list]
        for placa in ("FLT0001", "FLT0002", "FLT0003"):
            self.assertIn(placa, placas)
        self.assertNotContains(self.client.get(reverse("stok:estoque")), 'name="cor"')

    def test_tela_usa_os_nomes_marcas_e_lojas(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, "Marcas")
        self.assertContains(r, "Lojas")
        self.assertContains(r, 'name="marca" value=')

    def test_marcadas_ficam_marcadas(self):
        r = self.client.get(reverse("stok:estoque"), {"marca": [self.fiat.pk]})
        self.assertContains(r, f'name="marca" value="{self.fiat.pk}" checked')

    def test_rotulo_no_relatorio(self):
        from django.http import QueryDict
        q = QueryDict(f"marca={self.fiat.pk}&marca={self.gm.pk}&loja={self.norte.pk}")
        self.assertIn("Marcas: Fiat, GM", _filtros_legiveis(q))
        self.assertIn("Lojas: Loja Norte", _filtros_legiveis(q))
