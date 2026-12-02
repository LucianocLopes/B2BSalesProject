"""Testes de navegador (Selenium + Chrome/Firefox headless) do fluxo principal.

Rodar só estes:      python manage.py test --tag e2e
Rodar sem estes:     python manage.py test --exclude-tag e2e
Firefox:             E2E_BROWSER=firefox python manage.py test --tag e2e
Pular sempre:        E2E_SKIP=1
Sem Selenium/navegador instalado, os testes são pulados automaticamente.
"""
import base64
import os
import re
import shutil
import tempfile
from datetime import timedelta
from io import StringIO
from unittest import SkipTest

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.management import call_command
from django.test import override_settings, tag
from django.utils import timezone

from crm.models import Atendimento, Empresa, Pergunta, Visita
from .factories import criar_empresa, criar_interacao, criar_usuario

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import Select, WebDriverWait
except ImportError:  # pragma: no cover
    webdriver = None

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
SENHA = "senha-teste"
ROTEIRO = "Pequena locadora — Descoberta"
MEDIA_TMP = tempfile.mkdtemp()


def _criar_driver():
    if os.environ.get("E2E_BROWSER", "chrome").lower() == "firefox":
        op = webdriver.FirefoxOptions()
        op.add_argument("-headless")
        drv = webdriver.Firefox(options=op)
    else:
        op = webdriver.ChromeOptions()
        for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,1000"):
            op.add_argument(arg)
        drv = webdriver.Chrome(options=op)
    drv.implicitly_wait(2)
    return drv


@tag("e2e")
class NavegadorTestCase(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("E2E_SKIP") == "1":
            raise SkipTest("E2E_SKIP=1")
        if webdriver is None:
            raise SkipTest("selenium não instalado (pip install -r requirements-dev.txt)")
        try:
            cls.driver = _criar_driver()
        except Exception as e:
            raise SkipTest(f"navegador indisponível: {e}")
        try:
            super().setUpClass()
        except Exception:
            cls.driver.quit()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.driver.quit()
        super().tearDownClass()

    # --- auxiliares ---
    def abrir(self, caminho):
        self.driver.get(self.live_server_url + caminho)

    def campo(self, id_):
        return self.driver.find_element(By.ID, id_)

    def preencher(self, id_, valor):
        c = self.campo(id_)
        c.clear()
        c.send_keys(valor)

    def escolher(self, id_, texto=None, valor=None):
        s = Select(self.campo(id_))
        s.select_by_visible_text(texto) if texto is not None else s.select_by_value(valor)

    def data(self, id_, iso):
        self.driver.execute_script("arguments[0].value = arguments[1];", self.campo(id_), iso)

    def enviar(self):
        self.driver.find_element(By.CSS_SELECTOR, "main form button.btn-primary").click()

    def texto(self):
        return self.driver.find_element(By.TAG_NAME, "body").text

    def esperar_texto(self, trecho, tempo=10):
        WebDriverWait(self.driver, tempo).until(lambda d: trecho in self.texto())

    def esperar_url(self, trecho, tempo=10):
        WebDriverWait(self.driver, tempo).until(lambda d: trecho in d.current_url)

    def entrar(self, username, senha=SENHA):
        self.abrir("/contas/login/")
        self.preencher("id_username", username)
        self.preencher("id_password", senha)
        self.enviar()

    def login_ok(self, username):
        self.entrar(username)
        WebDriverWait(self.driver, 10).until(lambda d: "/contas/login/" not in d.current_url)

    def pergunta(self, texto, roteiro=ROTEIRO):
        return Pergunta.objects.get(roteiro__nome=roteiro, texto=texto)

    def sim_nao(self, texto, sim=True):
        self.campo(f"id_p_{self.pergunta(texto).pk}_{0 if sim else 1}").click()

    def opcao(self, texto, valor):
        self.escolher(f"id_p_{self.pergunta(texto).pk}", texto=valor)

    def resposta_texto(self, texto, valor):
        self.preencher(f"id_p_{self.pergunta(texto).pk}", valor)


class FluxoPrincipalTests(NavegadorTestCase):
    def test_cadastrar_cliente_decisor_e_concluir_roteiro(self):
        call_command("seed_roteiros", stdout=StringIO())
        criar_usuario("vendedor")
        self.login_ok("vendedor")

        # 1) cadastra a empresa (tipo locadora)
        self.abrir("/empresas/nova/")
        self.preencher("id_razao_social", "Via Certa Locações Ltda")
        self.preencher("id_nome_fantasia", "Via Certa")
        self.escolher("id_tipo_negocio", valor="locadora")
        self.preencher("id_cidade", "Goiânia")
        self.enviar()
        self.esperar_texto("Pequena locadora")
        self.assertTrue(Empresa.objects.filter(nome_fantasia="Via Certa", tipo_negocio="locadora").exists())

        # 2) adiciona o decisor de compra
        self.driver.find_element(By.LINK_TEXT, "+ adicionar").click()
        self.preencher("id_nome", "Marcos Lima")
        self.preencher("id_cargo", "Sócio")
        self.preencher("id_papel_na_compra", "decide")
        self.enviar()
        self.esperar_texto("Marcos Lima")

        # 3) abre o roteiro de ligação do ciclo 1 e responde
        self.driver.find_element(By.PARTIAL_LINK_TEXT, "Roteiro de ligação").click()
        self.esperar_texto(ROTEIRO)
        self.assertIn("Abertura", self.texto())
        self.escolher("id_decisor", texto="Marcos Lima (Sócio)")
        self.sim_nao("Você é o responsável pela frota e compras?", True)
        self.opcao("Tamanho da frota", "11–30")
        self.opcao("Perfil dos contratos", "Motoristas de aplicativo")
        self.opcao("Categoria predominante", "Sedãs")
        self.resposta_texto("Idade e quilometragem média da frota", "2 anos e 40 mil km")
        self.opcao("Ciclo de renovação", "24 meses")
        self.sim_nao("Pretende ampliar a frota nos próximos 12 meses?", True)
        self.preencher("id_observacoes", "Cliente receptivo, quer proposta.")
        self.data("id_proximo_contato", (timezone.localdate() + timedelta(days=7)).isoformat())
        self.enviar()

        # 4) ficha mostra as respostas e o próximo ciclo
        self.esperar_texto("Roteiros respondidos")
        corpo = self.texto()
        self.assertIn("registrado", corpo)
        self.assertIn("Tamanho da frota: 11–30", corpo)
        self.assertIn("Pretende ampliar a frota nos próximos 12 meses?: Sim", corpo)
        self.assertIn("Último contato há 0 dias", corpo)
        self.assertIn("ciclo 2", corpo)

        a = Atendimento.objects.get()
        respostas = {r.pergunta_texto: r.valor for r in a.respostas.all()}
        self.assertEqual(respostas["Ciclo de renovação"], "24 meses")
        self.assertEqual(a.decisor.nome, "Marcos Lima")

        # 5) o próximo roteiro de ligação é o ciclo 2
        self.driver.find_element(By.PARTIAL_LINK_TEXT, "Roteiro de ligação").click()
        self.esperar_texto("Necessidades e orçamento")

    def test_roteiro_exige_pergunta_obrigatoria_e_mantem_na_tela(self):
        from .factories import criar_roteiro
        criar_roteiro(ciclo=1, nome="Obrigatório", perguntas=[("sim_nao", "Decide a compra?", "", True)])
        e = criar_empresa()
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.abrir(f"/empresas/{e.pk}/roteiro/")
        self.esperar_texto("Obrigatório")
        self.enviar()
        self.assertIn("/roteiro/", self.driver.current_url)  # não avançou
        self.assertEqual(Atendimento.objects.count(), 0)


class PainelTests(NavegadorTestCase):
    def test_painel_lista_vencidos_e_abre_a_ficha(self):
        vencido = criar_empresa(razao_social="Auto Center Horizonte", nome_fantasia="Auto Center Horizonte")
        criar_interacao(vencido, dias=31)
        criar_interacao(criar_empresa(razao_social="Em Dia Ltda", nome_fantasia="Em Dia"), dias=3)
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.esperar_texto("Ligações a fazer")
        corpo = self.texto()
        self.assertIn("Auto Center Horizonte", corpo)
        self.assertIn("31 dias", corpo)
        self.assertNotIn("Em Dia", corpo)
        self.driver.find_element(By.PARTIAL_LINK_TEXT, "Auto Center").click()
        self.esperar_texto("Último contato há 31 dias")

    def test_busca_de_clientes(self):
        criar_empresa(razao_social="Alfa Transportes", nome_fantasia="Alfa", cidade="Santos")
        criar_empresa(razao_social="Beta Peças", nome_fantasia="Beta", cidade="Campinas")
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.abrir("/empresas/")
        busca = self.driver.find_element(By.NAME, "q")
        busca.send_keys("santos", Keys.ENTER)
        self.esperar_texto("Alfa")
        self.assertNotIn("Beta", self.texto())


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class EstoqueEVisitaTests(NavegadorTestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def arquivo(self, nome, conteudo, modo="w"):
        caminho = os.path.join(self.tmp, nome)
        with open(caminho, modo + ("b" if isinstance(conteudo, bytes) else ""),
                  **({} if isinstance(conteudo, bytes) else {"encoding": "utf-8"})) as f:
            f.write(conteudo)
        return caminho

    CSV = ("Empresa;Placa;Categoria;Marca;Modelo;Cor;KM;TP;Loja;Código FIPE;Valor FIPE;Valor Chamada;Desconto Técnico\n"
           "Grupo Alfa;AAA1A11;Utilitário;Fiat;Strada;Branca;41200;45;Loja Centro;001;80000;78000;2500\n"
           "Grupo Alfa;BBB2B22;Utilitário;VW;Saveiro;Prata;58900;60;Loja Centro;002;70000;69000;1800\n"
           "Grupo Alfa;CCC3C33;Hatch;GM;Onix;Preta;30000;10;Loja Sul;003;65000;62500;2000\n")

    def importar_estoque(self):
        self.abrir("/estoque/importar/")
        self.driver.find_element(By.NAME, "arquivo").send_keys(self.arquivo("estoque.csv", self.CSV))
        self.enviar()
        self.esperar_texto("3 novos")

    def test_coordenacao_define_metrica_e_importa_estoque_com_preco(self):
        criar_usuario("coord", staff=True)
        self.login_ok("coord")
        self.abrir("/estoque/metrica/")
        self.preencher("id_desconto_tp_curto", "3")
        self.preencher("id_desconto_tp_longo", "3")
        self.enviar()
        self.esperar_texto("Métrica vigente")
        self.importar_estoque()
        corpo = self.texto()
        # preço mínimo sem métrica = chamada - desconto técnico: Strada 75.500 ; Onix 60.500
        self.assertRegex(corpo, r"75[.\s]?500[.,]00")
        self.assertRegex(corpo, r"60[.\s]?500[.,]00")
        self.assertNotIn("Estoque vazio", corpo)
        for cadastro in ("Grupo Alfa", "Loja Sul", "Hatch"):
            self.assertIn(cadastro, corpo)

    def test_formacao_de_lote_com_escalonamento(self):
        criar_usuario("coord", staff=True)
        self.login_ok("coord")
        self.abrir("/estoque/metrica/")
        self.enviar()  # salva o padrão: 3% / 3% e escalonamento 2 un. +1%, 3+ un. +2%
        self.esperar_texto("Métrica vigente")
        self.importar_estoque()
        for caixa in self.driver.find_elements(By.NAME, "ids"):
            caixa.click()
        self.driver.find_element(By.XPATH, "//button[contains(., 'Simular lote')]").click()
        self.esperar_texto("Simulação de lote")
        corpo = self.texto()
        self.assertIn("3 veículos", corpo)
        self.assertIn("não se aplica", corpo)  # Onix (TP 10) não entra no escalonamento
        self.assertRegex(corpo, r"5[,.]00%")    # Strada e Saveiro: máximo 3% + 2% no lote de 3
        self.assertRegex(corpo, r"71[.\s]?725[,.]00")  # Strada: 75.500 com 5% de desconto

    def test_simular_lote_sem_selecao_avisa(self):
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.abrir("/estoque/")
        self.driver.find_element(By.XPATH, "//button[contains(., 'Simular lote')]").click()
        self.esperar_texto("Selecione ao menos um veículo")

    def test_registra_visita_com_foto(self):
        e = criar_empresa(nome_fantasia="Oficina Costa")
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.abrir(f"/empresas/{e.pk}/visita/")
        self.preencher("id_espaco_fisico", "Pátio coberto com 6 vagas")
        self.preencher("id_veiculos_observados", "3 vans e 1 utilitário")
        self.preencher("id_necessidades", "Renovar as vans")
        self.driver.find_element(By.NAME, "fotos").send_keys(self.arquivo("foto.png", PNG))
        self.enviar()
        self.esperar_texto("Pátio coberto com 6 vagas")
        self.assertEqual(Visita.objects.count(), 1)
        self.assertEqual(len(self.driver.find_elements(By.CSS_SELECTOR, "img[src*='/media/visitas/']")), 1)


class AcessoTests(NavegadorTestCase):
    def test_visitante_vai_para_o_login(self):
        self.abrir("/estoque/")
        self.esperar_url("/contas/login/")
        self.assertIn("next=", self.driver.current_url)

    def test_senha_errada_mostra_erro_e_nao_entra(self):
        criar_usuario("vendedor")
        self.entrar("vendedor", "senha-errada")
        self.assertIn("/contas/login/", self.driver.current_url)
        self.assertTrue(self.driver.find_elements(By.CLASS_NAME, "errorlist"))

    def test_usuario_comum_nao_define_metrica(self):
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.abrir("/estoque/metrica/")
        self.esperar_url("/contas/login/")

    def test_sair_encerra_a_sessao(self):
        criar_usuario("vendedor")
        self.login_ok("vendedor")
        self.driver.find_element(By.XPATH, "//nav//button[contains(., 'Sair')]").click()
        self.esperar_url("/contas/login/")
        self.abrir("/")
        self.esperar_url("/contas/login/")
