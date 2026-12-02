from datetime import timedelta
from decimal import Decimal as D

from django.test import TestCase
from django.utils import timezone

from crm.models import AvaliacaoItem, HistoricoNegociacao, ItemAvaliacao, ItemProposta, MidiaVeiculo, NotaTecnica, Proposta
from crm.services import atualizar_nota, criar_proposta, limite_para_veiculo, negociar_item
from .factories import criar_empresa, criar_metrica, criar_usuario, criar_veiculo


def avaliar_tudo(veiculo, estado="bom", gasto="0"):
    for i, item in enumerate(ItemAvaliacao.objects.all() or [ItemAvaliacao.objects.create(nome=f"Item {n}", grupo="externo", ordem=n) for n in range(3)]):
        AvaliacaoItem.objects.get_or_create(veiculo=veiculo, item=item, defaults={"estado": estado, "gasto_previsto": D(gasto)})


class ItemAvaliacaoTests(TestCase):
    def test_lista_padrao_cobre_os_grupos_pedidos(self):
        nomes = {n for _, n in ItemAvaliacao.ITENS_PADRAO}
        for esperado in ("Teto", "Capô", "Para-choque dianteiro", "Portas", "Laterais", "Colunas", "Paralamas", "Pneus",
                         "Estepe", "Bancos", "Ar condicionado", "Motor", "Parte elétrica", "Peças internas / vazamentos"):
            self.assertIn(esperado, nomes)

    def test_avaliacao_unica_por_item_e_veiculo(self):
        from django.db import IntegrityError, transaction
        v, item = criar_veiculo(), ItemAvaliacao.objects.create(nome="Motor", grupo="mecanica")
        AvaliacaoItem.objects.create(veiculo=v, item=item)
        with self.assertRaises(IntegrityError), transaction.atomic():
            AvaliacaoItem.objects.create(veiculo=v, item=item)

    def test_estado_padrao_e_opcoes(self):
        self.assertEqual([c for c, _ in AvaliacaoItem.ESTADOS], ["bom", "regular", "ruim"])
        a = AvaliacaoItem(veiculo=criar_veiculo(), item=ItemAvaliacao.objects.create(nome="X"))
        self.assertEqual(a.estado, "bom")


class MidiaTests(TestCase):
    def test_aceita_extensao_compativel(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.exceptions import ValidationError
        v = criar_veiculo()
        MidiaVeiculo(veiculo=v, tipo="foto", arquivo=SimpleUploadedFile("a.jpg", b"x")).full_clean()
        MidiaVeiculo(veiculo=v, tipo="video", arquivo=SimpleUploadedFile("a.mp4", b"x")).full_clean()
        with self.assertRaises(ValidationError):
            MidiaVeiculo(veiculo=v, tipo="foto", arquivo=SimpleUploadedFile("a.mp4", b"x")).full_clean()
        with self.assertRaises(ValidationError):
            MidiaVeiculo(veiculo=v, tipo="video", arquivo=SimpleUploadedFile("a.exe", b"x")).full_clean()


class NotaVeiculoTests(TestCase):
    def test_atualizar_nota_grava_registro_por_regras(self):
        v = criar_veiculo(valor_fipe=D("50000"))
        avaliar_tudo(v, "bom", "0")
        n = atualizar_nota(v)
        self.assertEqual((n.nota, n.fonte), (D("10.0"), "regras"))
        self.assertEqual(NotaTecnica.objects.filter(veiculo=v).count(), 1)

    def test_nota_usa_chamada_quando_nao_ha_fipe(self):
        v = criar_veiculo(valor_fipe=D("0"), valor_chamada=D("50000"))
        avaliar_tudo(v, "regular", "25000")
        self.assertLess(atualizar_nota(v).nota, D("5"))

    def test_nova_nota_mantem_historico(self):
        v = criar_veiculo()
        avaliar_tudo(v, "bom")
        atualizar_nota(v)
        atualizar_nota(v)
        self.assertEqual(v.notas.count(), 2)
        self.assertEqual(v.notas.first().criado_em >= v.notas.last().criado_em, True)

    def test_sem_avaliacao_nota_zero(self):
        v = criar_veiculo()
        self.assertEqual(atualizar_nota(v).nota, D("0.0"))


class LimitePorModeloTests(TestCase):
    def test_limite_e_o_desconto_maximo_da_metrica_para_o_tp(self):
        criar_metrica(curto="3", longo="3", escalas=((1, 0), (2, 1), (3, 2)))
        self.assertEqual(limite_para_veiculo(criar_veiculo(tempo_patio=10)).maximo, D("3"))
        self.assertEqual(limite_para_veiculo(criar_veiculo(tempo_patio=40)).maximo, D("3"))

    def test_limite_considera_faixa_de_tp(self):
        criar_metrica(faixas=((45, 60, 1, False),))
        self.assertEqual(limite_para_veiculo(criar_veiculo(tempo_patio=50)).maximo, D("4"))

    def test_sem_metrica_limite_zero(self):
        self.assertEqual(limite_para_veiculo(criar_veiculo()).maximo, D("0"))


class PropostaTests(TestCase):
    def setUp(self):
        self.user = criar_usuario("vendedor")
        self.empresa = criar_empresa()
        self.metrica = criar_metrica()
        self.v1 = criar_veiculo(tempo_patio=45, valor_chamada=D("50000"), desconto_tecnico=D("2000"))
        self.v2 = criar_veiculo(tempo_patio=50, valor_chamada=D("30000"), desconto_tecnico=D("0"))

    def test_proposta_comeca_sem_desconto_e_guarda_o_maximo(self):
        p = criar_proposta(self.empresa, [self.v1, self.v2], self.user, forma_pagamento="Financiamento")
        self.assertEqual(p.metrica, self.metrica)
        self.assertEqual(p.itens.count(), 2)
        for it in p.itens.all():
            self.assertEqual(it.desconto_aplicado, D("0"))
            self.assertEqual(it.preco_final, it.valor_tabela)
            self.assertFalse(it.historico.exists())
        i1 = p.itens.get(veiculo=self.v1)
        self.assertEqual(i1.valor_tabela, D("48000.00"))
        self.assertEqual(i1.desconto_maximo, D("5"))  # 3% + 2% pelo lote de 2
        self.assertEqual(i1.preco_final, D("48000.00"))

    def test_copia_dados_do_momento(self):
        p = criar_proposta(self.empresa, [self.v1], self.user)
        i = p.itens.get()
        self.v1.valor_chamada = D("1")
        self.v1.save()
        i.refresh_from_db()
        self.assertEqual((i.valor_chamada, i.placa, i.tempo_patio), (D("50000"), self.v1.placa, 45))

    def test_guarda_nota_tecnica_do_veiculo(self):
        avaliar_tudo(self.v1, "bom")
        atualizar_nota(self.v1)
        p = criar_proposta(self.empresa, [self.v1], self.user)
        self.assertEqual(p.itens.get().nota_tecnica, D("10.0"))

    def test_desconto_inicial_menor_gera_historico(self):
        p = criar_proposta(self.empresa, [self.v1, self.v2], self.user, descontos={self.v1.pk: "2.5"})
        i = p.itens.get(veiculo=self.v1)
        self.assertEqual((i.desconto_aplicado, i.desconto_maximo), (D("2.5"), D("5")))
        self.assertEqual(i.historico.get().motivo, "Desconto inicial")

    def test_desconto_invalido_nao_cria_proposta(self):
        with self.assertRaisesMessage(ValueError, "inválido"):
            criar_proposta(self.empresa, [self.v1], self.user, descontos={self.v1.pk: "abc"})
        self.assertEqual(Proposta.objects.count(), 0)

    def test_desconto_inicial_acima_do_maximo_nao_cria_proposta(self):
        with self.assertRaisesMessage(ValueError, "fora do limite"):
            criar_proposta(self.empresa, [self.v1], self.user, descontos={self.v1.pk: "9"})
        self.assertEqual(Proposta.objects.count(), 0)

    def test_negociacao_reduz_e_registra_historico(self):
        p = criar_proposta(self.empresa, [self.v1], self.user)
        item = p.itens.get()
        negociar_item(item, "3.5", self.user, "Cliente pediu")
        item.refresh_from_db()
        self.assertEqual((item.desconto_aplicado, item.preco_final), (D("3.5"), D("46320.00")))
        h = HistoricoNegociacao.objects.filter(item=item).last()
        self.assertEqual((h.de, h.para, h.limite_permitido, h.motivo, h.usuario),
                         (D("0"), D("3.5"), D("5"), "Cliente pediu", self.user))

    def test_negociacao_pode_voltar_a_zero(self):
        item = criar_proposta(self.empresa, [self.v1], self.user).itens.get()
        negociar_item(item, "0", self.user)
        item.refresh_from_db()
        self.assertEqual((item.desconto_aplicado, item.preco_final), (D("0"), D("48000.00")))

    def test_negociacao_nao_passa_do_limite_do_modelo(self):
        item = criar_proposta(self.empresa, [self.v1], self.user).itens.get()
        with self.assertRaises(ValueError):
            negociar_item(item, "5.01", self.user)
        item.refresh_from_db()
        self.assertEqual(item.desconto_aplicado, D("5"))
        self.assertEqual(item.historico.count(), 0)

    def test_limite_acompanha_a_metrica_da_proposta_nao_a_de_hoje(self):
        p = criar_proposta(self.empresa, [self.v1], self.user)
        self.metrica.desconto_tp_curto = D("1")
        self.metrica.desconto_tp_longo = D("1")
        self.metrica.save()
        item = p.itens.get()
        negociar_item(item, "5", self.user)  # ainda permitido: a métrica da proposta vale
        self.assertEqual(item.historico.last().limite_permitido, D("5"))

    def test_veiculo_nao_repete_na_mesma_proposta(self):
        from django.db import IntegrityError, transaction
        p = criar_proposta(self.empresa, [self.v1], self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemProposta.objects.create(proposta=p, veiculo=self.v1, placa="X", descricao="x", valor_chamada=1,
                                        desconto_tecnico=0, valor_tabela=1, desconto_maximo=0, desconto_aplicado=0,
                                        preco_final=1)

    def test_proposta_sem_metrica(self):
        self.metrica.delete()
        p = criar_proposta(self.empresa, [self.v1], self.user)
        self.assertIsNone(p.metrica)
        self.assertEqual(p.itens.get().preco_final, D("48000.00"))

    def test_validade_e_status_padrao(self):
        p = criar_proposta(self.empresa, [self.v1], self.user, validade=timezone.localdate() + timedelta(days=7))
        self.assertEqual((p.status, p.validade > timezone.localdate()), ("rascunho", True))
