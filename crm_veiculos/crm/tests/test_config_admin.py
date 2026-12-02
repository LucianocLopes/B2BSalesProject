from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import resolve, reverse

from crm.admin import PerguntaInline, RoteiroAdmin
from crm.models import (AnaliseIA, Atendimento, Categoria, Decisor, Empresa, EmpresaEstoque, FotoVisita, Interacao,
                        Loja, Marca, Metrica, Roteiro, Veiculo, Visita)
from .factories import criar_empresa, criar_metrica, criar_roteiro, criar_veiculo


class ConfiguracaoTests(SimpleTestCase):
    def test_parametros_da_cadencia(self):
        self.assertEqual(settings.CRM_DIAS_MAX, 30)
        self.assertEqual(settings.CRM_DIAS_ALERTA, 25)
        self.assertLess(settings.CRM_DIAS_ALERTA, settings.CRM_DIAS_MAX)

    def test_localizacao(self):
        self.assertEqual(settings.LANGUAGE_CODE, "pt-br")
        self.assertEqual(settings.TIME_ZONE, "America/Sao_Paulo")

    def test_todas_as_urls_resolvem(self):
        for nome, args in [("dashboard", []), ("empresa_lista", []), ("empresa_nova", []), ("empresa_detalhe", [1]),
                           ("empresa_editar", [1]), ("empresa_analisar", [1]), ("decisor_novo", [1]),
                           ("decisor_editar", [1, 2]), ("interacao_nova", [1]), ("visita_nova", [1]),
                           ("atendimento_novo", [1]), ("estoque", []), ("lote", []), ("estoque_importar", []), ("metrica", [])]:
            self.assertEqual(resolve(reverse(nome, args=args)).url_name, nome)


class AdminTests(TestCase):
    def test_modelos_registrados(self):
        for m in (Empresa, Decisor, Interacao, Visita, FotoVisita, AnaliseIA, Metrica, Veiculo, Roteiro, Atendimento,
                  EmpresaEstoque, Categoria, Marca, Loja):
            self.assertTrue(admin.site.is_registered(m), m.__name__)

    def test_roteiro_edita_perguntas_inline(self):
        self.assertIn(PerguntaInline, RoteiroAdmin.inlines)
        self.assertIn("tipo_negocio", RoteiroAdmin.list_display)

    def test_paginas_do_admin_abrem(self):
        su = get_user_model().objects.create_superuser("root", "r@x.com", "senha-teste")
        self.client.force_login(su)
        r = criar_roteiro(perguntas=[("texto", "P")])
        e = criar_empresa()
        for nome, args in [("admin:crm_roteiro_changelist", []), ("admin:crm_roteiro_change", [r.pk]),
                           ("admin:crm_empresa_changelist", []), ("admin:crm_empresa_change", [e.pk]),
                           ("admin:crm_atendimento_changelist", []), ("admin:crm_veiculo_changelist", []),
                           ("admin:crm_veiculo_change", [criar_veiculo().pk]),
                           ("admin:crm_metrica_change", [criar_metrica(faixas=((10, 20, 1, True),)).pk]),
                           ("admin:crm_marca_changelist", [])]:
            self.assertEqual(self.client.get(reverse(nome, args=args)).status_code, 200, nome)
