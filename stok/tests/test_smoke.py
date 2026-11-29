from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from stok.models import Veiculo


class SmokeTelasStokTests(TestCase):
    """Todas as telas do módulo abrem (status 200 ou redirecionamento esperado) com usuário logado."""

    def setUp(self):
        self.staff = get_user_model().objects.create_user("coord", password="x", is_staff=True)
        self.client.force_login(self.staff)
        self.v = Veiculo.objects.create(placa="SMK0001", modelo="Uno", valor_chamada=50000, valor_fipe=60000)

    def test_telas_abrem(self):
        for nome, args in (("stok:estoque", []), ("stok:estoque_importar", []),
                           ("stok:metrica_nova", []), ("stok:veiculo_detalhe", [self.v.pk]),
                           ("stok:veiculo_calcular", [self.v.pk]), ("stok:propostas", [])):
            r = self.client.get(reverse(nome, args=args))
            self.assertEqual(r.status_code, 200, nome)

    def test_pdf_do_estoque_gera_ou_avisa_biblioteca_ausente(self):
        """Com a biblioteca instalada, devolve PDF. Sem ela (ImportError), a tela avisa e volta ao estoque."""
        r = self.client.get(reverse("stok:estoque_pdf"))
        if r.status_code == 200:
            self.assertEqual(r["Content-Type"], "application/pdf")
        else:
            self.assertEqual(r.status_code, 302)
            self.assertRedirects(r, reverse("stok:estoque"), fetch_redirect_response=False)

    def test_lote_e_proposta_com_um_veiculo(self):
        params = {"ids": [self.v.pk]}
        self.assertEqual(self.client.get(reverse("stok:lote"), params).status_code, 200)
        self.assertEqual(self.client.get(reverse("stok:proposta_nova"), params).status_code, 200)

    def test_rotas_de_midia_removidas(self):
        from django.urls import NoReverseMatch
        with self.assertRaises(NoReverseMatch):
            reverse("stok:veiculo_midia", args=[self.v.pk])
