from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
import tempfile

from crm.forms import ClienteForm, ClienteDocumentoForm, SocioForm
from crm.models import Cliente, ClienteDocumento, ContatoDecisor, Socio
from crm.validators import cnpj_valido, cpf_valido, validar_inscricao_estadual

CNPJ = "11.222.333/0001-81"
CNPJ_OUTRO = "11.444.777/0001-61"
MEDIA = tempfile.mkdtemp(prefix="crm-gem-")


class ValidadoresTests(SimpleTestCase):
    def test_cnpj_com_digitos_verificadores(self):
        self.assertTrue(cnpj_valido(CNPJ))
        self.assertTrue(cnpj_valido("11222333000181"))
        self.assertFalse(cnpj_valido("11.222.333/0001-82"))
        self.assertFalse(cnpj_valido("11111111111111"))
        self.assertFalse(cnpj_valido("123"))

    def test_cpf_com_digitos_verificadores(self):
        self.assertTrue(cpf_valido("529.982.247-25"))
        self.assertFalse(cpf_valido("123.456.789-00"))
        self.assertFalse(cpf_valido("000.000.000-00"))

    def test_inscricao_estadual_numero_ou_isento(self):
        validar_inscricao_estadual("123.456.789.110")
        validar_inscricao_estadual("ISENTO")
        validar_inscricao_estadual("")
        with self.assertRaises(ValidationError):
            validar_inscricao_estadual("!!!")


class ClienteCnpjTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana@empresa.com", password="x")
        self.client.force_login(self.user)

    def dados(self, **extra):
        return {"nome": "Auto Premier", "razao_social": "Auto Premier Ltda", "cnpj": CNPJ,
                "inscricao_estadual": "ISENTO", "etapa": "prospectado", "status_whatsapp": "nao_verificado",
                "ativo": "on", **extra}

    def test_cnpj_invalido_nao_salva(self):
        form = ClienteForm(self.dados(cnpj="11.222.333/0001-82"))
        self.assertFalse(form.is_valid())
        self.assertIn("cnpj", form.errors)

    def test_cnpj_repetido_tem_mensagem_clara(self):
        Cliente.objects.create(nome="Outra", cnpj=CNPJ)
        form = ClienteForm(self.dados())
        self.assertFalse(form.is_valid())
        self.assertIn("já está cadastrado", str(form.errors["cnpj"]))

    def test_cnpj_valido_e_inscricao_isenta_salvam(self):
        form = ClienteForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)

    def test_restricao_do_banco_impede_cnpj_repetido(self):
        from django.db import IntegrityError, transaction
        Cliente.objects.create(nome="A", cnpj=CNPJ)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Cliente.objects.create(nome="B", cnpj=CNPJ)

    def test_clientes_sem_cnpj_podem_coexistir(self):
        Cliente.objects.create(nome="Sem CNPJ 1")
        Cliente.objects.create(nome="Sem CNPJ 2")
        self.assertEqual(Cliente.objects.filter(cnpj="").count(), 2)


class DecisorTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana@empresa.com", password="x")
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nome="Auto Premier")

    def test_decisor_nao_precisa_ser_socio(self):
        self.client.post(reverse("crm:decisor_novo", args=[self.cliente.pk]),
                         {"nome": "Helena Cruz", "telefone": "(41) 99999-0000", "email": "helena@auto.com"})
        decisor = ContatoDecisor.objects.get()
        self.assertEqual((decisor.nome, decisor.cliente), ("Helena Cruz", self.cliente))
        self.assertEqual(Socio.objects.count(), 0)

    def test_editar_e_remover_decisor(self):
        decisor = ContatoDecisor.objects.create(cliente=self.cliente, nome="Helena")
        self.client.post(reverse("crm:decisor_editar", args=[decisor.pk]), {"nome": "Helena Cruz"})
        decisor.refresh_from_db()
        self.assertEqual(decisor.nome, "Helena Cruz")
        self.client.post(reverse("crm:decisor_excluir", args=[decisor.pk]))
        self.assertFalse(ContatoDecisor.objects.exists())

    def test_ficha_tem_as_quatro_abas(self):
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        for aba in ("dados", "decisores", "administradores", "documentos"):
            self.assertContains(r, f'data-aba="{aba}"')


class ParticipacaoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana@empresa.com", password="x")
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nome="Auto Premier")

    def socio(self, nome, percentual, administrador=True):
        return {"nome": nome, "papel": "socio", "administrador": "on" if administrador else "",
                "porcentagem_empresa": str(percentual), "grau_influencia": "ALTO"}

    def test_soma_acima_de_100_e_bloqueada(self):
        Socio.objects.create(cliente=self.cliente, nome="A", administrador=True, porcentagem_empresa=Decimal("70"))
        r = self.client.post(reverse("crm:socio_novo", args=[self.cliente.pk]), self.socio("B", 40))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Socio.objects.count(), 1)

    def test_soma_ate_100_e_aceita(self):
        Socio.objects.create(cliente=self.cliente, nome="A", administrador=True, porcentagem_empresa=Decimal("60"))
        self.client.post(reverse("crm:socio_novo", args=[self.cliente.pk]), self.socio("B", 40))
        self.assertEqual(Socio.objects.count(), 2)

    def test_soma_abaixo_de_100_mostra_alerta(self):
        Socio.objects.create(cliente=self.cliente, nome="A", administrador=True, porcentagem_empresa=Decimal("60"))
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        self.assertContains(r, "A soma das participações é 60")

    def test_soma_exata_nao_mostra_alerta(self):
        Socio.objects.create(cliente=self.cliente, nome="A", administrador=True, porcentagem_empresa=Decimal("100"))
        r = self.client.get(reverse("crm:detalhe", args=[self.cliente.pk]))
        self.assertNotContains(r, "A soma das participações é")
        self.assertContains(r, "Participação dos administradores: 100")

    def test_socio_com_grau_e_dados_pessoais(self):
        self.client.post(reverse("crm:socio_novo", args=[self.cliente.pk]),
                         {**self.socio("C", 10), "data_nascimento": "1980-05-02", "estado_civil": "CASADO",
                          "cpf": "529.982.247-25"})
        s = Socio.objects.get(nome="C")
        self.assertEqual((s.grau_influencia, s.estado_civil), ("ALTO", "CASADO"))
        self.assertEqual(str(s.data_nascimento), "1980-05-02")


@override_settings(MEDIA_ROOT=MEDIA)
class DocumentoVinculadoTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nome="Auto Premier")
        self.admin = Socio.objects.create(cliente=self.cliente, nome="Marcelo", administrador=True)
        self.outro = Cliente.objects.create(nome="Outra")
        self.outro_admin = Socio.objects.create(cliente=self.outro, nome="Outro", administrador=True)

    def test_documento_so_vincula_administrador_do_proprio_cliente(self):
        form = ClienteDocumentoForm(cliente=self.cliente)
        self.assertIn(self.admin, form.fields["administrador"].queryset)
        self.assertNotIn(self.outro_admin, form.fields["administrador"].queryset)

    def test_cnh_vinculada_ao_administrador(self):
        self.client = self.client_class()
        self.client.force_login(get_user_model().objects.create_user("ana@empresa.com", password="x"))
        arq = SimpleUploadedFile("cnh.pdf", b"%PDF-1.4 cnh", content_type="application/pdf")
        self.client.post(reverse("crm:documento_novo", args=[self.cliente.pk]),
                         {"tipo": "cnh_socio", "administrador": self.admin.pk, "arquivo": arq, "descricao": "CNH"})
        doc = ClienteDocumento.objects.get()
        self.assertEqual(doc.administrador, self.admin)
