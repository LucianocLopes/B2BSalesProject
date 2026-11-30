from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from crm.models import Cliente
from stok.lotes import aplicar_descontos, criar_proposta, montar_lote, parse_percentual
from stok.models import EscalaQuantidade, ItemProposta, Marca, Metrica, Proposta, Veiculo


def veiculo(placa, tp=45, chamada="50000", dt="0", fipe="60000", modelo="Strada"):
    return Veiculo.objects.create(
        placa=placa, marca=Marca.objects.get_or_create(nome="Fiat")[0], modelo=modelo, cor="Branca", km=1000,
        tempo_patio=tp, valor_fipe=Decimal(fipe), valor_chamada=Decimal(chamada), desconto_tecnico=Decimal(dt))


def metrica_do_dia(curto="3", longo="3"):
    hoje = timezone.localdate()
    Metrica.objects.filter(data=hoje).delete()
    m = Metrica.objects.create(
        data=hoje,
        limite_tp=30,
        desconto_tp_curto=Decimal(curto),
        desconto_tp_longo=Decimal(longo),
        escalonado_para_todos=False,
    )
    EscalaQuantidade.objects.bulk_create([
        EscalaQuantidade(metrica=m, qtd_minima=1, acrescimo=Decimal("0")),
        EscalaQuantidade(metrica=m, qtd_minima=2, acrescimo=Decimal("1")),
        EscalaQuantidade(metrica=m, qtd_minima=3, acrescimo=Decimal("2")),
    ])
    return m


class ParsePercentualTests(TestCase):
    def test_aceita_virgula_e_ponto(self):
        self.assertEqual(parse_percentual("3,5"), Decimal("3.5"))
        self.assertEqual(parse_percentual("3.5"), Decimal("3.5"))
        self.assertEqual(parse_percentual(""), Decimal("0"))
        self.assertEqual(parse_percentual(None), Decimal("0"))

    def test_rejeita_invalido_negativo_e_acima_de_100(self):
        for ruim in ("abc", "-1", "101", "NaN"):
            with self.assertRaises(ValueError, msg=ruim):
                parse_percentual(ruim)


class FormacaoDeLoteTests(TestCase):
    def setUp(self):
        self.m = metrica_do_dia(curto="3", longo="3")  # escalas padrão: 2 veíc +1%, 3+ veíc +2%
        self.v1, self.v2, self.v3 = veiculo("AAA1A11"), veiculo("BBB2B22"), veiculo("CCC3C33")

    def test_um_veiculo_nao_escalona(self):
        _, _, itens = montar_lote([self.v1])
        self.assertEqual(itens[0].desconto.total, Decimal("3"))

    def test_lote_de_tres_escalona_pela_quantidade(self):
        _, _, itens = montar_lote([self.v1, self.v2, self.v3])
        self.assertTrue(all(i.desconto.total == Decimal("5") for i in itens))  # 3% + 2%

    def test_tp_curto_nao_escalona_no_lote(self):
        curto = veiculo("DDD4D44", tp=10)
        _, _, itens = montar_lote([self.v1, self.v2, curto])
        por_placa = {i.veiculo.placa: i.desconto.total for i in itens}
        self.assertEqual(por_placa["DDD4D44"], Decimal("3"))
        self.assertEqual(por_placa["AAA1A11"], Decimal("5"))

    def test_sem_metrica_nao_ha_desconto(self):
        Metrica.objects.all().delete()
        _, _, itens = montar_lote([self.v1])
        self.assertEqual(itens[0].desconto.total, Decimal("0"))

    def test_aplica_descontos_dentro_do_maximo(self):
        _, _, itens = montar_lote([self.v1])
        linhas, erros = aplicar_descontos(itens, {str(self.v1.pk): "2,5"})
        self.assertEqual(erros, [])
        self.assertEqual(linhas[0]["aplicado"], Decimal("2.5"))
        self.assertEqual(linhas[0]["preco_final"], Decimal("48750.00"))  # 50000 × (1 − 2,5%)

    def test_desconto_acima_do_maximo_gera_erro_e_nao_aplica(self):
        _, _, itens = montar_lote([self.v1])
        linhas, erros = aplicar_descontos(itens, {str(self.v1.pk): "9"})
        self.assertTrue(erros)
        self.assertIn("acima do máximo", erros[0])
        self.assertEqual(linhas[0]["preco_final"], Decimal("50000.00"))


class CriarPropostaTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("vend", password="x")
        self.m = metrica_do_dia()
        self.v1, self.v2 = veiculo("AAA1A11"), veiculo("BBB2B22")

    def test_cria_sem_cliente(self):
        p = criar_proposta([self.v1, self.v2], {}, usuario=self.user, metrica=self.m)
        self.assertIsNone(p.cliente)
        self.assertEqual(p.nome_cliente, "Sem cliente vinculado")
        self.assertEqual(p.itens.count(), 2)
        self.assertEqual(p.total_final, p.total_tabela)  # sem desconto pedido

    def test_cria_com_nome_livre(self):
        p = criar_proposta([self.v1], {}, metrica=self.m, cliente_nome="  Locadora Via Certa ")
        self.assertEqual(p.cliente_nome, "Locadora Via Certa")
        self.assertEqual(p.nome_cliente, "Locadora Via Certa")

    def test_cria_com_cliente_cadastrado(self):
        c = Cliente.objects.create(nome="Transportes Rota Sul")
        p = criar_proposta([self.v1], {}, metrica=self.m, cliente=c)
        self.assertEqual(p.nome_cliente, "Transportes Rota Sul")
        self.assertIn(p, c.propostas.all())

    def test_guarda_copia_dos_valores_do_momento(self):
        p = criar_proposta([self.v1], {str(self.v1.pk): "2"}, metrica=self.m)
        self.v1.valor_chamada = Decimal("1")
        self.v1.save()
        item = p.itens.get()
        self.assertEqual(item.valor_tabela, Decimal("50000.00"))
        self.assertEqual((item.desconto_aplicado, item.preco_final), (Decimal("2"), Decimal("49000.00")))
        self.assertEqual(item.placa, "AAA1A11")

    def test_registra_a_metrica_da_ocasiao(self):
        p = criar_proposta([self.v1], {}, metrica=self.m)
        self.assertEqual(p.metrica, self.m)

    def test_desconto_invalido_nao_cria_nada(self):
        with self.assertRaises(ValueError):
            criar_proposta([self.v1, self.v2], {str(self.v1.pk): "99"}, metrica=self.m)
        self.assertEqual(Proposta.objects.count(), 0)
        self.assertEqual(ItemProposta.objects.count(), 0)

    def test_alterar_o_estoque_nao_altera_a_proposta(self):
        p = criar_proposta([self.v1], {}, metrica=self.m)
        self.v1.modelo = "Outro"
        self.v1.save()
        self.assertEqual(p.itens.get().descricao, "Fiat Strada AAA1A11")


class TelasLoteEPropostaTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("vend", password="x")
        self.client.force_login(self.user)
        self.m = metrica_do_dia()
        self.v1, self.v2 = veiculo("AAA1A11"), veiculo("BBB2B22")

    def test_visitante_e_redirecionado(self):
        self.client.logout()
        for nome in ("stok:lote", "stok:proposta_nova", "stok:propostas"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 302, nome)

    def test_lote_sem_selecao_volta_ao_estoque(self):
        r = self.client.get(reverse("stok:lote"), follow=True)
        self.assertRedirects(r, reverse("stok:estoque"))
        self.assertContains(r, "Marque ao menos um veículo")

    def test_lote_mostra_maximos_do_tamanho_do_lote(self):
        r = self.client.get(reverse("stok:lote"), {"ids": [self.v1.pk, self.v2.pk]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["qtd"], 2)
        self.assertEqual(r.context["linhas"][0]["maximo"], Decimal("4"))  # 3% + 1% (lote de 2)
        self.assertContains(r, "Criar proposta com este lote")

    def test_lote_com_erro_mostra_mensagem(self):
        r = self.client.get(reverse("stok:lote"), {"ids": [self.v1.pk], f"desc_{self.v1.pk}": "50"})
        self.assertContains(r, "acima do máximo permitido")

    def test_lote_sem_metrica_avisa(self):
        Metrica.objects.all().delete()
        r = self.client.get(reverse("stok:lote"), {"ids": [self.v1.pk]})
        self.assertContains(r, "Sem métrica vigente")

    def test_proposta_nova_get_mostra_formulario_com_cliente_opcional(self):
        Cliente.objects.create(nome="Locadora Sol")
        r = self.client.get(reverse("stok:proposta_nova"), {"ids": [self.v1.pk]})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "sem vínculo")
        self.assertContains(r, "Locadora Sol")
        self.assertContains(r, 'name="cliente_nome"')

    def test_proposta_sem_cliente_e_registrada(self):
        r = self.client.post(reverse("stok:proposta_nova"), {
            "ids": [self.v1.pk, self.v2.pk], f"desc_{self.v1.pk}": "2", f"desc_{self.v2.pk}": "0",
            "forma_pagamento": "à vista"})
        p = Proposta.objects.get()
        self.assertRedirects(r, reverse("stok:proposta_detalhe", args=[p.pk]))
        self.assertIsNone(p.cliente)
        self.assertEqual(p.forma_pagamento, "à vista")
        self.assertEqual(p.criada_por, self.user)

    def test_proposta_com_cliente_cadastrado(self):
        c = Cliente.objects.create(nome="Auto Center Horizonte")
        self.client.post(reverse("stok:proposta_nova"), {"ids": [self.v1.pk], f"desc_{self.v1.pk}": "1", "cliente": c.pk})
        self.assertEqual(Proposta.objects.get().cliente, c)

    def test_proposta_com_desconto_acima_do_maximo_nao_salva(self):
        r = self.client.post(reverse("stok:proposta_nova"), {"ids": [self.v1.pk], f"desc_{self.v1.pk}": "40"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "acima do máximo permitido")
        self.assertEqual(Proposta.objects.count(), 0)

    def test_proposta_sem_veiculos_volta_ao_estoque(self):
        r = self.client.get(reverse("stok:proposta_nova"))
        self.assertRedirects(r, reverse("stok:estoque"), fetch_redirect_response=False)

    def test_lista_filtra_por_status(self):
        p1 = criar_proposta([self.v1], {}, metrica=self.m)
        p2 = criar_proposta([self.v2], {}, metrica=self.m)
        p2.status = "aceita"
        p2.save()
        r = self.client.get(reverse("stok:propostas"), {"status": "aceita"})
        self.assertEqual(list(r.context["propostas"]), [p2])
        self.assertContains(r, f"#{p2.pk}")

    def test_detalhe_mostra_totais_e_historico_de_metrica(self):
        p = criar_proposta([self.v1, self.v2], {str(self.v1.pk): "2"}, metrica=self.m, cliente_nome="Cliente X")
        r = self.client.get(reverse("stok:proposta_detalhe", args=[p.pk]))
        self.assertContains(r, "Cliente X")
        self.assertContains(r, "sem vínculo com cadastro")
        self.assertContains(r, "Métrica da ocasião")
        self.assertEqual(r.context["p"].total_final, Decimal("49000.00") + Decimal("50000.00"))  # 2% no 1º; 0% no 2º

    def test_status_pode_ser_alterado(self):
        p = criar_proposta([self.v1], {}, metrica=self.m)
        self.client.post(reverse("stok:proposta_detalhe", args=[p.pk]), {"status": "enviada"})
        p.refresh_from_db()
        self.assertEqual(p.status, "enviada")

    def test_status_invalido_nao_altera(self):
        p = criar_proposta([self.v1], {}, metrica=self.m)
        self.client.post(reverse("stok:proposta_detalhe", args=[p.pk]), {"status": "xpto"})
        p.refresh_from_db()
        self.assertEqual(p.status, "rascunho")

    def test_detalhe_inexistente(self):
        self.assertEqual(self.client.get(reverse("stok:proposta_detalhe", args=[9999])).status_code, 404)

    def test_estoque_tem_botoes_de_lote_e_proposta(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, reverse("stok:lote"))
        self.assertContains(r, reverse("stok:proposta_nova"))

    def test_menu_leva_as_propostas(self):
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, f'href="{reverse("stok:propostas")}"')
