from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import MetaMensal, PerfilUsuario
from accounts.services import apps_do_usuario, perfil_de
from crm.models import Agendamento, Cliente
from stok.models import ItemProposta, Marca, Metrica, Proposta, Veiculo

SENHA = "Senha-forte-2026"
User = get_user_model()


def criar_usuario(email="ana@empresa.com", ativo=True, staff=False, apps=None):
    usuario = User.objects.create_user(email, email=email, password=SENHA, is_active=ativo, is_staff=staff,
                                       first_name="Ana", last_name="Souza")
    perfil = perfil_de(usuario)
    perfil.email_confirmado = ativo
    if apps is not None:
        perfil.apps_liberados = apps
    perfil.save()
    return usuario


class CadastroTests(TestCase):
    dados = {"nome": "Bruno Lima", "email": "bruno@loja.com", "telefone": "(41) 99999-0000", "cargo": "Comprador",
             "senha1": SENHA, "senha2": SENHA}

    def test_cadastro_cria_conta_inativa_e_envia_confirmacao(self):
        r = self.client.post(reverse("accounts:cadastro"), self.dados)
        self.assertRedirects(r, reverse("accounts:cadastro_enviado"))
        usuario = User.objects.get(email="bruno@loja.com")
        self.assertFalse(usuario.is_active)
        self.assertEqual(usuario.perfil.apps_liberados, ["crm", "stok"])
        self.assertEqual(usuario.perfil.cargo, "Comprador")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/contas/confirmar/", mail.outbox[0].body)

    def test_email_repetido_e_senhas_diferentes_sao_recusados(self):
        criar_usuario("bruno@loja.com")
        r = self.client.post(reverse("accounts:cadastro"), self.dados)
        self.assertContains(r, "Já existe uma conta com este e-mail")
        r = self.client.post(reverse("accounts:cadastro"), {**self.dados, "email": "novo@x.com", "senha2": "outra"})
        self.assertContains(r, "As senhas não conferem")

    def test_senha_fraca_e_recusada(self):
        r = self.client.post(reverse("accounts:cadastro"), {**self.dados, "senha1": "123", "senha2": "123"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="bruno@loja.com").exists())

    def test_confirmacao_ativa_a_conta(self):
        self.client.post(reverse("accounts:cadastro"), self.dados)
        usuario = User.objects.get(email="bruno@loja.com")
        uid = urlsafe_base64_encode(force_bytes(usuario.pk))
        token = default_token_generator.make_token(usuario)
        r = self.client.get(reverse("accounts:confirmar", args=[uid, token]))
        self.assertRedirects(r, reverse("accounts:login"))
        usuario.refresh_from_db()
        self.assertTrue(usuario.is_active)
        self.assertTrue(usuario.perfil.email_confirmado)

    def test_link_invalido_nao_ativa(self):
        r = self.client.get(reverse("accounts:confirmar", args=["MQ", "token-errado"]))
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Link inválido ou expirado", status_code=400)


class LoginLogoutTests(TestCase):
    def test_conta_inativa_nao_entra_e_recebe_aviso(self):
        criar_usuario(ativo=False)
        r = self.client.post(reverse("accounts:login"), {"username": "ana@empresa.com", "password": SENHA})
        self.assertContains(r, "Confirme seu e-mail antes de entrar")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_leva_ao_painel(self):
        criar_usuario()
        r = self.client.post(reverse("accounts:login"), {"username": "ana@empresa.com", "password": SENHA})
        self.assertRedirects(r, reverse("accounts:dashboard"), fetch_redirect_response=False)

    def test_senha_errada(self):
        criar_usuario()
        r = self.client.post(reverse("accounts:login"), {"username": "ana@empresa.com", "password": "errada"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_sair_so_por_post(self):
        criar_usuario()
        self.client.login(username="ana@empresa.com", password=SENHA)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        r = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(r, reverse("accounts:login"), fetch_redirect_response=False)

    def test_painel_exige_login(self):
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertRedirects(r, f"{reverse('accounts:login')}?next={reverse('accounts:dashboard')}",
                             fetch_redirect_response=False)


class RecuperacaoSenhaTests(TestCase):
    def test_pedido_envia_link_para_conta_existente(self):
        criar_usuario()
        r = self.client.post(reverse("accounts:senha_esqueci"), {"email": "ana@empresa.com"})
        self.assertRedirects(r, "/contas/senha/enviada/", fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/contas/senha/redefinir/", mail.outbox[0].body)

    def test_pedido_para_email_desconhecido_nao_revela_a_existencia(self):
        r = self.client.post(reverse("accounts:senha_esqueci"), {"email": "ninguem@x.com"})
        self.assertRedirects(r, "/contas/senha/enviada/", fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 0)

    def test_telas_de_senha_abrem(self):
        for nome in ("accounts:senha_esqueci", "accounts:cadastro", "accounts:login"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)


class MenuEAcessoTests(TestCase):
    def test_menu_mostra_so_os_apps_liberados(self):
        usuario = criar_usuario(apps=["crm"])
        self.client.force_login(usuario)
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(r, "CRM de clientes")
        self.assertNotContains(r, 'href="/stok/"')
        self.assertNotContains(r, "Propostas")

    def test_admin_ve_todos_os_apps(self):
        admin = criar_usuario(staff=True, apps=[])
        self.assertEqual(apps_do_usuario(admin), ["crm", "stok"])

    def test_app_nao_liberado_responde_403(self):
        usuario = criar_usuario(apps=["stok"])
        self.client.force_login(usuario)
        self.assertEqual(self.client.get(reverse("crm:lista")).status_code, 403)
        self.assertEqual(self.client.get(reverse("crm:cadencia")).status_code, 403)

    def test_cabecalho_mostra_a_marca_e_o_login(self):
        usuario = criar_usuario()
        self.client.force_login(usuario)
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(r, "B2B Sales")
        self.assertContains(r, "Ana")
        self.assertNotContains(r, "Souza")
        self.assertContains(r, 'data-open-modal="/contas/minha-conta/"')


class DashboardTests(TestCase):
    def setUp(self):
        self.hoje = timezone.localdate()
        self.usuario = criar_usuario()
        self.client.force_login(self.usuario)
        self.cliente = Cliente.objects.create(nome="Auto Premier")
        Cliente.objects.create(nome="Inativa", ativo=False)
        Agendamento.objects.create(cliente=self.cliente, tipo="ligacao", data_hora=timezone.now(), status="realizado")
        Agendamento.objects.create(cliente=self.cliente, tipo="ligacao", data_hora=timezone.now(), status="previsto")
        Agendamento.objects.create(cliente=self.cliente, tipo="visita", data_hora=timezone.now(), status="confirmado")
        Agendamento.objects.create(cliente=self.cliente, tipo="visita", data_hora=timezone.now() + timedelta(days=3))
        self.marca = Marca.objects.create(nome="Fiat")
        self.v1 = Veiculo.objects.create(placa="DSH0001", marca=self.marca, modelo="Uno", valor_chamada=Decimal("50000"),
                                         valor_fipe=Decimal("60000"))
        Veiculo.objects.filter(pk=self.v1.pk).update(criado_em=timezone.now())
        Veiculo.objects.create(placa="DSH0002", marca=self.marca, modelo="Gol", valor_chamada=Decimal("30000"),
                               valor_fipe=Decimal("40000"))
        Veiculo.objects.filter(placa="DSH0002").update(criado_em=timezone.now() - timedelta(days=9))
        Metrica.criar_para(self.hoje)
        MetaMensal.objects.create(ano=self.hoje.year, mes=self.hoje.month, vendas_objetivo=10,
                                  faturamento_objetivo=Decimal("500000"))
        proposta = Proposta.objects.create(status="aceita", cliente=self.cliente, faturamento_realizado=Decimal("48500"))
        ItemProposta.objects.create(proposta=proposta, veiculo=self.v1, placa="DSH0001", descricao="Uno",
                                    valor_chamada=Decimal("50000"), desconto_tecnico=Decimal("0"),
                                    valor_tabela=Decimal("50000"), desconto_maximo=Decimal("3"),
                                    desconto_aplicado=Decimal("0"), preco_final=Decimal("48500"))

    def test_indicadores_de_clientes_agenda_e_ligacoes(self):
        from accounts.models import ObjetivoDiario
        ObjetivoDiario.objects.create(data=self.hoje, ligacoes=2, visitas=2, agendamentos=4)
        ind = self.client.get(reverse("accounts:dashboard")).context["ind"]
        self.assertEqual(ind["clientes"], 1)
        self.assertEqual((ind["ligacoes_previstas"], ind["ligacoes_realizadas"]), (2, 1))
        self.assertEqual(ind["ligacoes_progresso"], 50)
        self.assertEqual((ind["visitas_previstas"], ind["visitas_realizadas"]), (1, 0))
        self.assertEqual((ind["agenda_previstos"], ind["agenda_confirmados"], ind["agenda_realizados"]), (1, 1, 1))

    def test_indicadores_de_estoque_entrada_e_metrica(self):
        ind = self.client.get(reverse("accounts:dashboard")).context["ind"]
        self.assertEqual(ind["veiculos_estoque"], 2)
        self.assertEqual(ind["veiculos_entrantes"], 1)
        self.assertEqual(ind["metrica"].data, self.hoje)

    def test_vendas_e_faturamento_contra_objetivo(self):
        ind = self.client.get(reverse("accounts:dashboard")).context["ind"]
        self.assertEqual((ind["vendas_realizadas"], ind["vendas_objetivo"]), (1, 10))
        self.assertEqual(ind["vendas_progresso"], 10)
        self.assertEqual(ind["faturamento_realizado"], Decimal("48500"))
        self.assertEqual(ind["faturamento_objetivo"], Decimal("500000"))

    def test_painel_sem_apps_liberados_mostra_aviso(self):
        self.usuario.perfil.apps_liberados = []
        self.usuario.perfil.save()
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(r, "Nenhum app liberado para o seu usuário")

    def test_painel_so_com_crm_nao_calcula_estoque(self):
        self.usuario.perfil.apps_liberados = ["crm"]
        self.usuario.perfil.save()
        ind = self.client.get(reverse("accounts:dashboard")).context["ind"]
        self.assertIn("clientes", ind)
        self.assertNotIn("veiculos_estoque", ind)


class MinhaContaTests(TestCase):
    def test_atualiza_nome_e_contato(self):
        usuario = criar_usuario()
        self.client.force_login(usuario)
        self.client.post(reverse("accounts:minha_conta"), {"nome": "Ana Paula Souza", "telefone": "(11) 4000-1000",
                                                           "cargo": "Gerente"})
        usuario.refresh_from_db()
        self.assertEqual((usuario.first_name, usuario.last_name), ("Ana", "Paula Souza"))
        self.assertEqual(usuario.perfil.cargo, "Gerente")
        self.assertEqual(PerfilUsuario.objects.get(usuario=usuario).telefone, "(11) 4000-1000")


class PainelCorrecoesTests(TestCase):
    def setUp(self):
        self.usuario = criar_usuario()
        self.client.force_login(self.usuario)

    def test_minha_conta_nao_esta_no_menu_lateral(self):
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertNotContains(r, 'title="Minha conta" class')
        self.assertNotContains(r, ">Minha conta</span>")

    def test_nome_do_usuario_abre_minha_conta_em_modal(self):
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(r, 'id="app-modal"')
        self.assertContains(r, 'id="app-modal-content"')
        self.assertContains(r, 'data-open-modal="/contas/minha-conta/"')

    def test_minha_conta_devolve_o_bloco_do_modal(self):
        r = self.client.get(reverse("accounts:minha_conta"))
        self.assertContains(r, 'id="modal-form-wrapper"')
        self.assertContains(r, "data-fechar-modal")

    def test_menu_recolhe_para_icones_no_painel_e_no_estoque(self):
        for url in (reverse("accounts:dashboard"), reverse("stok:estoque")):
            r = self.client.get(url)
            self.assertContains(r, 'id="toggle-sidebar"')
            self.assertContains(r, 'id="sidebar"')
            self.assertContains(r, "is-collapsed")

    def test_marca_b2b_sales_em_todas_as_telas(self):
        for url in (reverse("accounts:dashboard"), reverse("stok:estoque"), reverse("crm:lista")):
            r = self.client.get(url)
            self.assertContains(r, "B2B Sales")
            self.assertNotContains(r, "STOK PRO")

    def test_telas_tem_retorno_ao_painel(self):
        for url in (reverse("stok:estoque"), reverse("crm:lista"), reverse("stok:propostas")):
            r = self.client.get(url)
            self.assertContains(r, reverse("accounts:dashboard"))
            self.assertContains(r, "Voltar ao painel")


class ModalDaContaTests(TestCase):
    def setUp(self):
        self.usuario = criar_usuario(staff=True)
        self.client.force_login(self.usuario)

    def test_modal_tem_as_tres_abas(self):
        r = self.client.get(reverse("accounts:minha_conta"))
        for aba in ("dados", "diario", "mensal"):
            self.assertContains(r, f'data-aba="{aba}"')
        self.assertContains(r, 'data-componente="abas"')

    def test_admin_salva_objetivos_do_dia_e_do_mes(self):
        from accounts.models import MetaMensal, ObjetivoDiario
        self.client.post(reverse("accounts:minha_conta"), {"_form": "diario", "ligacoes": "40", "visitas": "3",
                                                           "agendamentos": "5"})
        self.assertEqual(ObjetivoDiario.objects.get(data=timezone.localdate()).ligacoes, 40)
        hoje = timezone.localdate()
        self.client.post(reverse("accounts:minha_conta"), {"_form": "mensal", "vendas_objetivo": "12",
                                                           "faturamento_objetivo": "250000"})
        meta = MetaMensal.objects.get(ano=hoje.year, mes=hoje.month)
        self.assertEqual((meta.vendas_objetivo, meta.faturamento_objetivo), (12, Decimal("250000")))

    def test_vendedor_nao_altera_objetivos(self):
        from accounts.models import ObjetivoDiario
        vendedor = criar_usuario("vend@empresa.com")
        self.client.force_login(vendedor)
        self.client.post(reverse("accounts:minha_conta"), {"_form": "diario", "ligacoes": "99", "visitas": "0",
                                                           "agendamentos": "0"})
        self.assertFalse(ObjetivoDiario.objects.filter(ligacoes=99).exists())

    def test_dashboard_mostra_objetivo_do_dia(self):
        from accounts.models import ObjetivoDiario
        ObjetivoDiario.objects.create(data=timezone.localdate(), ligacoes=30, visitas=2, agendamentos=4)
        ind = self.client.get(reverse("accounts:dashboard")).context["ind"]
        self.assertEqual(ind["ligacoes_objetivo"], 30)


class EntradaSemDiferenciarMaiusculasTests(TestCase):
    """Regressão: o login por e-mail não encontrava a conta quando o texto tinha letras maiúsculas
    ou quando o nome de usuário era diferente do e-mail (ex.: administrador criado pelo createsuperuser)."""

    def setUp(self):
        self.usuario = User.objects.create_user("ana.souza", email="ana@empresa.com", password=SENHA, is_active=True)
        perfil_de(self.usuario).email_confirmado = True

    def entrar(self, usuario, senha=SENHA):
        return self.client.post(reverse("accounts:login"), {"username": usuario, "password": senha})

    def test_email_com_maiusculas_entra(self):
        r = self.entrar("Ana@Empresa.COM")
        self.assertRedirects(r, reverse("accounts:dashboard"), fetch_redirect_response=False)

    def test_nome_de_usuario_diferente_do_email_entra_pelo_email(self):
        r = self.entrar("ana@empresa.com")
        self.assertRedirects(r, reverse("accounts:dashboard"), fetch_redirect_response=False)

    def test_senha_continua_diferenciando_maiusculas(self):
        r = self.entrar("ana@empresa.com", SENHA.upper())
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_usuario_inexistente_recusa(self):
        r = self.entrar("ninguem@empresa.com")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
