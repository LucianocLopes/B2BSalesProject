from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from crm.forms import MidiaForm, VisitaForm
from crm.models import Decisor, Visita
from .factories import criar_empresa, criar_usuario


class LinkWhatsappTests(TestCase):
    def setUp(self):
        self.e = criar_empresa()

    def decisor(self, **kw):
        return Decisor.objects.create(empresa=self.e, nome="Ana", **kw)

    def test_numero_celular_com_ddd_ganha_codigo_do_pais(self):
        self.assertEqual(self.decisor(whatsapp="(11) 98765-4321").link_whatsapp, "https://wa.me/5511987654321")

    def test_numero_fixo_com_ddd(self):
        self.assertEqual(self.decisor(telefone="62 3333-4444").link_whatsapp, "https://wa.me/556233334444")

    def test_numero_com_codigo_do_pais_nao_repete(self):
        self.assertEqual(self.decisor(whatsapp="+55 62 99999-0000").link_whatsapp, "https://wa.me/5562999990000")

    def test_prefere_whatsapp_ao_telefone(self):
        d = self.decisor(telefone="(62) 3333-4444", whatsapp="(62) 99999-0000")
        self.assertTrue(d.link_whatsapp.endswith("62999990000"))

    def test_sem_numero_valido_nao_gera_link(self):
        self.assertEqual(self.decisor(whatsapp="123").link_whatsapp, "")
        self.assertEqual(self.decisor().link_whatsapp, "")

    def test_detalhe_da_empresa_mostra_o_botao(self):
        self.client.force_login(criar_usuario())
        self.decisor(whatsapp="(62) 99999-0000")
        self.assertContains(self.client.get(reverse("empresa_detalhe", args=[self.e.pk])), "https://wa.me/5562999990000")


class VisitaLocalizacaoTests(TestCase):
    def setUp(self):
        self.user = criar_usuario()
        self.client.force_login(self.user)
        self.e = criar_empresa()

    def dados(self, **extra):
        d = {"data": timezone.localdate().isoformat(), "espaco_fisico": "Pátio", "resumo": "Visita"}
        d.update(extra)
        return d

    def test_grava_latitude_e_longitude(self):
        self.client.post(reverse("visita_nova", args=[self.e.pk]), self.dados(latitude="-16.686900", longitude="-49.264800"))
        v = Visita.objects.get()
        self.assertEqual((v.latitude, v.longitude), (Decimal("-16.686900"), Decimal("-49.264800")))

    def test_coordenadas_invalidas_sao_descartadas(self):
        self.client.post(reverse("visita_nova", args=[self.e.pk]), self.dados(latitude="200", longitude="-49"))
        v = Visita.objects.get()
        self.assertEqual((v.latitude, v.longitude), (None, None))

    def test_visita_sem_localizacao_continua_valida(self):
        self.client.post(reverse("visita_nova", args=[self.e.pk]), self.dados())
        self.assertEqual(Visita.objects.count(), 1)

    def test_formulario_de_visita_tem_botao_de_localizacao(self):
        r = self.client.get(reverse("visita_nova", args=[self.e.pk]))
        self.assertContains(r, 'id="btn-localizacao"')
        self.assertContains(r, 'id="id_latitude"')

    def test_outros_formularios_nao_pedem_localizacao(self):
        r = self.client.get(reverse("empresa_nova"))
        self.assertNotContains(r, 'id="btn-localizacao"')


class CameraTests(SimpleTestCase):
    def test_midia_do_estoque_aceita_foto_e_video_pela_camera(self):
        attrs = MidiaForm().fields["arquivo"].widget.attrs
        self.assertEqual(attrs["accept"], "image/*,video/*")
        self.assertEqual(attrs["capture"], "environment")


class PwaTests(TestCase):
    def setUp(self):
        self.client.force_login(criar_usuario())

    def test_paginas_declaram_manifesto_e_icones(self):
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, 'rel="manifest"')
        self.assertContains(r, 'rel="apple-touch-icon"')
        self.assertContains(r, 'name="theme-color"')

    def test_registra_service_worker(self):
        self.assertContains(self.client.get(reverse("dashboard")), "navigator.serviceWorker.register")

    def test_arquivos_estaticos_existem(self):
        from pathlib import Path
        base = Path(__file__).resolve().parents[1] / "static" / "crm"
        for arq in ("manifest.webmanifest", "sw.js", "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png"):
            self.assertTrue((base / arq).is_file(), arq)


class LayoutTailwindTests(TestCase):
    def setUp(self):
        self.client.force_login(criar_usuario())

    def test_menu_lateral_com_as_telas_principais(self):
        r = self.client.get(reverse("dashboard"))
        for trecho in ("Painel", "Clientes", "Estoque", "Propostas", "Métrica do dia", 'id="menu-lateral"'):
            self.assertContains(r, trecho)

    def test_sair_dentro_de_nav(self):
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "<nav")
        self.assertContains(r, ">Sair<")

    def test_conteudo_fica_dentro_de_main(self):
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "<main")
        self.assertContains(r, "Ligações a fazer")

    def test_visitante_ve_login_sem_menu(self):
        self.client.logout()
        r = self.client.get(reverse("login"))
        self.assertContains(r, 'id="id_username"')
        self.assertNotContains(r, 'id="menu-lateral"')

    def test_tailwind_icones_e_overlay_de_processamento(self):
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "cdn.tailwindcss.com")
        self.assertContains(r, "lucide@0.383.0")
        self.assertContains(r, 'id="overlay-processando"')
        self.assertContains(r, "crm/js/app.js")

    def test_nao_usa_mais_o_tema_admiro(self):
        r = self.client.get(reverse("dashboard"))
        self.assertNotContains(r, "admiro", status_code=200, msg_prefix="")
        self.assertNotContains(r, "/theme/")

    def test_base_declara_o_bloco_de_conteudo_uma_vez(self):
        from pathlib import Path
        base = (Path(__file__).resolve().parents[1] / "templates" / "crm" / "base.html").read_text()
        self.assertEqual(base.count("{% block content %}"), 1)
