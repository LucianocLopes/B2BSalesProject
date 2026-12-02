import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from configuracoes.models import ParametroGlobal, PreferenciaUsuario, parametro, preferencias_de


def usuario(nome="ana"):
    return get_user_model().objects.create_user(nome, password="senha-teste")


class PadroesTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_padroes_de_um_usuario_novo(self):
        p, _ = PreferenciaUsuario.objects.get_or_create(usuario=usuario())
        self.assertEqual((p.tema, p.cor_destaque, p.itens_por_pagina, p.compacto), ("sistema", "indigo", 20, False))
        self.assertEqual(p.desconto_adicional_padrao, Decimal("0"))

    def test_visitante_recebe_padroes_sem_gravar(self):
        from django.contrib.auth.models import AnonymousUser
        p = preferencias_de(AnonymousUser())
        self.assertEqual(p.tema, "sistema")
        self.assertIsNone(p.pk)
        self.assertEqual(PreferenciaUsuario.objects.count(), 0)


class ValidacaoTests(TestCase):
    def setUp(self):
        self.p = PreferenciaUsuario(usuario=usuario())

    def test_escolhas_validas(self):
        self.p.tema, self.p.cor_destaque, self.p.itens_por_pagina = "escuro", "esmeralda", 50
        self.p.full_clean()

    def test_tema_invalido(self):
        self.p.tema = "neon"
        with self.assertRaises(ValidationError):
            self.p.full_clean()

    def test_itens_por_pagina_fora_das_opcoes(self):
        self.p.itens_por_pagina = 25
        with self.assertRaises(ValidationError):
            self.p.full_clean()

    def test_desconto_padrao_entre_0_e_100(self):
        for valor in (Decimal("-1"), Decimal("101")):
            self.p.desconto_adicional_padrao = valor
            with self.assertRaises(ValidationError):
                self.p.full_clean()


class CacheTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = usuario()

    def test_segunda_leitura_vem_do_cache(self):
        preferencias_de(self.u)
        with self.assertNumQueries(0):
            preferencias_de(self.u)

    def test_salvar_atualiza_o_cache(self):
        p = preferencias_de(self.u)
        p.tema = "escuro"
        p.save()
        self.assertEqual(preferencias_de(self.u).tema, "escuro")


class ParametroGlobalTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_usa_padrao_quando_nao_cadastrado(self):
        self.assertEqual(parametro("dias_max_sem_contato"), "30")
        self.assertEqual(parametro("dias_alerta_contato"), "25")

    def test_valor_cadastrado_sobrepoe_o_padrao(self):
        ParametroGlobal.objects.create(chave="dias_max_sem_contato", valor="45")
        self.assertEqual(parametro("dias_max_sem_contato"), "45")

    def test_alterar_parametro_invalida_o_cache(self):
        obj = ParametroGlobal.objects.create(chave="dias_max_sem_contato", valor="45")
        self.assertEqual(parametro("dias_max_sem_contato"), "45")
        obj.valor = "60"
        obj.save()
        self.assertEqual(parametro("dias_max_sem_contato"), "60")

    def test_parametro_desconhecido_sem_padrao(self):
        self.assertEqual(parametro("nao_existe"), "")


class TelaEAjaxTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = usuario()
        self.client.force_login(self.u)
        self.url = reverse("configuracoes:salvar_preferencias")

    def test_tela_mostra_as_opcoes(self):
        r = self.client.get(reverse("configuracoes:preferencias"))
        self.assertContains(r, "Minhas preferências")
        self.assertContains(r, 'name="cor_destaque"')
        self.assertContains(r, 'data-ajax')

    def test_salva_tema_parcial_por_ajax(self):
        r = self.client.post(self.url, json.dumps({"tema": "escuro"}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["tema"], "escuro")
        p = PreferenciaUsuario.objects.get(usuario=self.u)
        self.assertEqual((p.tema, p.itens_por_pagina), ("escuro", 20))  # demais campos mantidos

    def test_valor_invalido_devolve_erro_em_json(self):
        r = self.client.post(self.url, json.dumps({"itens_por_pagina": 7}), content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("erro", r.json())

    def test_json_invalido(self):
        r = self.client.post(self.url, "{quebrado", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_lista_em_vez_de_objeto_e_rejeitada(self):
        r = self.client.post(self.url, json.dumps(["x"]), content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_so_aceita_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_visitante_e_redirecionado(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, "{}", content_type="application/json").status_code, 302)

    def test_tema_escuro_aplicado_no_html(self):
        PreferenciaUsuario.objects.create(usuario=self.u, tema="escuro")
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, '<html lang="pt-br" class="dark">')

    def test_tema_claro_nao_aplica_classe(self):
        PreferenciaUsuario.objects.create(usuario=self.u, tema="claro")
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, '<html lang="pt-br" class="">')
