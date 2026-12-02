from datetime import date

from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from crm.cadencia import CADENCIA, proximo_passo
from crm.models import Cliente, Interacao
from crm.rotina import ROTINA, total_minutos


def usuario(nome="vend"):
    return get_user_model().objects.create_user(nome, password="x")


class ClienteModelTests(TestCase):
    def test_padroes(self):
        e = Cliente.objects.create(nome="Auto Premier")
        self.assertEqual((e.etapa, e.status_whatsapp, e.ativo), ("prospectado", "nao_verificado", True))

    def test_link_whatsapp_com_codigo_do_pais(self):
        self.assertEqual(Cliente(whatsapp_direto="(41) 99812-4455").link_whatsapp, "https://wa.me/5541998124455")
        self.assertEqual(Cliente(whatsapp_direto="123").link_whatsapp, "")

    def test_link_telefone(self):
        self.assertEqual(Cliente(telefone_comercial="(41) 3344-1200").link_telefone, "tel:+554133441200")
        self.assertEqual(Cliente().link_telefone, "")

    def test_contatos_feitos_conta_interacoes(self):
        e = Cliente.objects.create(nome="X")
        Interacao.objects.create(cliente=e, resumo="a")
        Interacao.objects.create(cliente=e, resumo="b")
        self.assertEqual(e.contatos_feitos, 2)


class CadenciaERotinaTests(SimpleTestCase):
    def test_cadencia_tem_cinco_passos_da_planilha(self):
        self.assertEqual([p["etapa"] for p in CADENCIA],
                         ["Dia 1 (manhã)", "Dia 1 (tarde)", "Dia 3", "Dia 5", "Dia 7 (manhã)"])

    def test_proximo_passo_avanca_e_encerra(self):
        self.assertEqual(proximo_passo(0)["etapa"], "Dia 1 (manhã)")
        self.assertEqual(proximo_passo(2)["etapa"], "Dia 3")
        self.assertIsNone(proximo_passo(5))

    def test_rotina_soma_60_minutos(self):
        self.assertEqual(total_minutos(), 60)
        self.assertEqual(len(ROTINA), 6)


class CrmViewsTests(TestCase):
    def setUp(self):
        self.user = usuario()
        self.client.force_login(self.user)
        self.e = Cliente.objects.create(nome="Auto Premier", regiao="Curitiba - PR", etapa="lead_quente",
                                        comprador="Marcelo Silveira")
        self.outra = Cliente.objects.create(nome="Horizonte", regiao="São Paulo - SP", etapa="follow_up")

    def test_exige_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("crm:lista")).status_code, 302)

    def test_indicadores_e_filtros(self):
        r = self.client.get(reverse("crm:lista"))
        self.assertEqual(dict(r.context["indicadores"])["Leads quentes"], 1)
        self.assertEqual(dict(r.context["indicadores"])["Prospectados"], 2)
        r = self.client.get(reverse("crm:lista"), {"etapa": "follow_up"})
        self.assertEqual(list(r.context["clientes"]), [self.outra])
        r = self.client.get(reverse("crm:lista"), {"q": "Marcelo"})
        self.assertEqual(list(r.context["clientes"]), [self.e])

    def test_criar_cliente_define_responsavel(self):
        r = self.client.post(reverse("crm:nova"), {
            "nome": "Capital Motors", "regiao": "Belo Horizonte - MG", "etapa": "prospectado",
            "status_whatsapp": "nao_verificado", "ativo": "on"})
        nova = Cliente.objects.get(nome="Capital Motors")
        self.assertRedirects(r, reverse("crm:detalhe", args=[nova.pk]))
        self.assertEqual(nova.responsavel, self.user)

    def test_detalhe_mostra_o_proximo_passo_da_cadencia(self):
        r = self.client.get(reverse("crm:detalhe", args=[self.e.pk]))
        self.assertContains(r, "Dia 1 (manhã)")

    def test_registrar_contato_atualiza_ultimo_contato_e_proxima_acao(self):
        self.client.post(reverse("crm:interacao", args=[self.e.pk]), {
            "canal": "whatsapp", "resumo": "Pediu tabela do Onix", "resultado": "tabela enviada",
            "proxima_acao": "enviar laudo do Polo"})
        self.e.refresh_from_db()
        self.assertEqual(self.e.data_ultimo_contato, timezone.localdate())
        self.assertEqual(self.e.proxima_acao, "enviar laudo do Polo")
        self.assertEqual(self.e.interacoes.count(), 1)
        self.assertEqual(self.e.interacoes.get().usuario, self.user)

    def test_contato_sem_resumo_nao_grava(self):
        self.client.post(reverse("crm:interacao", args=[self.e.pk]), {"canal": "ligacao", "resumo": ""})
        self.assertEqual(self.e.interacoes.count(), 0)

    def test_cadencia_e_rotina_abrem(self):
        self.assertContains(self.client.get(reverse("crm:cadencia")), "Cadência de follow-up")
        self.assertContains(self.client.get(reverse("crm:rotina")), "60 min")

    def test_menu_do_stok_leva_ao_crm(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, f'href="{reverse("crm:lista")}"')

    def test_modelo_cliente_saiu_do_core(self):
        with self.assertRaises(LookupError):
            apps.get_model("core", "Cliente")
