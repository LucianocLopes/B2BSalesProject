from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
import tempfile

from crm.models import ClienteDocumento, Cliente, Socio
from stok.models import Proposta, Veiculo

MEDIA = tempfile.mkdtemp(prefix="crm-media-")


class ClienteCompletoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana@empresa.com", password="x", first_name="Ana")
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nome="Auto Premier", razao_social="Auto Premier Ltda",
                                              cnpj="12.345.678/0001-90", logradouro="Rua A", numero="10",
                                              cidade="Curitiba", uf="PR", cep="80000-000")

    def test_endereco_e_cnpj_de_exibicao(self):
        self.assertEqual(self.cliente.endereco_completo, "Rua A, 10, Curitiba/PR, 80000-000")
        self.assertEqual(self.cliente.cnpj_exibicao, "12.345.678/0001-90")
        self.assertEqual(Cliente(documento="111").cnpj_exibicao, "111")

    def test_socio_com_administrador_e_decisor(self):
        self.client.post(reverse("crm:socio_novo", args=[self.cliente.pk]), {
            "nome": "Marcelo Silveira", "papel": "representante", "cpf": "529.982.247-25", "rg": "MG-1234567",
            "orgao_expedidor": "SSP/PR", "endereco": "Rua B, 20", "email": "marcelo@auto.com",
            "telefone": "(41) 99999-1111", "administrador": "on", "decisor": "on"})
        socio = Socio.objects.get(nome="Marcelo Silveira")
        self.assertTrue(socio.administrador and socio.decisor)
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        self.assertContains(r, "Administrador")
        self.assertContains(r, "Decisor")

    def test_editar_e_remover_socio(self):
        socio = Socio.objects.create(cliente=self.cliente, nome="Joana")
        self.client.post(reverse("crm:socio_editar", args=[socio.pk]), {"nome": "Joana Prado", "papel": "socio"})
        socio.refresh_from_db()
        self.assertEqual(socio.nome, "Joana Prado")
        self.client.post(reverse("crm:socio_excluir", args=[socio.pk]))
        self.assertFalse(Socio.objects.filter(pk=socio.pk).exists())

    @override_settings(MEDIA_ROOT=MEDIA)
    def test_anexar_documento_pdf(self):
        arq = SimpleUploadedFile("cartao_cnpj.pdf", b"%PDF-1.4 conteudo", content_type="application/pdf")
        self.client.post(reverse("crm:documento_novo", args=[self.cliente.pk]),
                         {"tipo": "cartao_cnpj", "arquivo": arq, "descricao": "Cartão de 2026"})
        doc = ClienteDocumento.objects.get()
        self.assertEqual(doc.tipo, "cartao_cnpj")
        self.assertTrue(doc.nome_arquivo.startswith("cartao_cnpj"))

    @override_settings(MEDIA_ROOT=MEDIA)
    def test_documento_de_tipo_invalido_nao_grava(self):
        arq = SimpleUploadedFile("virus.exe", b"x", content_type="application/octet-stream")
        self.client.post(reverse("crm:documento_novo", args=[self.cliente.pk]), {"tipo": "outro", "arquivo": arq})
        self.assertEqual(ClienteDocumento.objects.count(), 0)

    def test_fichas_do_cliente_listam_socios_documentos_e_propostas(self):
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        for trecho in ("Dados da empresa", "Administradores e sócios", "Contatos decisores", "Documentos", "Propostas e resultado",
                       "Inscrição estadual", "Ana"):
            self.assertContains(r, trecho)


class PropostaResultadoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana@empresa.com", password="x", first_name="Ana")
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nome="Auto Premier")
        self.proposta = Proposta.objects.create(status="enviada", cliente=self.cliente)

    def test_registrar_venda_com_faturamento_e_entrega(self):
        self.client.post(reverse("stok:proposta_resultado", args=[self.proposta.pk]),
                         {"status": "aceita", "faturamento_realizado": "52000,00", "entrega_status": "entregue"})
        self.proposta.refresh_from_db()
        self.assertEqual((self.proposta.status, self.proposta.faturamento_realizado, self.proposta.entrega_status),
                         ("aceita", Decimal("52000.00"), "entregue"))

    def test_aceita_exige_faturamento(self):
        r = self.client.post(reverse("stok:proposta_resultado", args=[self.proposta.pk]),
                             {"status": "aceita", "faturamento_realizado": "", "entrega_status": "nao_iniciada"})
        self.assertContains(r, "Informe o faturamento realizado")
        self.proposta.refresh_from_db()
        self.assertEqual(self.proposta.status, "enviada")

    def test_resultado_aparece_na_ficha_do_cliente(self):
        self.client.post(reverse("stok:proposta_resultado", args=[self.proposta.pk]),
                         {"status": "recusada", "faturamento_realizado": "", "entrega_status": "nao_aplicavel"})
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        self.assertContains(r, "Sem êxito")

    def test_resumo_de_exito_e_sem_exito(self):
        from crm.views import _propostas_do_cliente, _resumo_propostas
        Proposta.objects.create(status="aceita", cliente=self.cliente, faturamento_realizado=Decimal("1000"))
        Proposta.objects.create(status="cancelada", cliente=self.cliente)
        resumo = _resumo_propostas(_propostas_do_cliente(self.cliente))
        self.assertEqual((resumo["total"], resumo["exito"], resumo["sem_exito"]), (3, 1, 1))
        self.assertEqual(resumo["faturado"], Decimal("1000"))

    def test_resultado_abre_em_modal(self):
        r = self.client.get(reverse("stok:proposta_resultado", args=[self.proposta.pk]))
        self.assertContains(r, 'id="modal-form-wrapper"')
