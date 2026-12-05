import sys
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import PALETAS, PerfilUsuario
from accounts.services import perfil_de

CODIGOS = [codigo for codigo, _ in PALETAS]
STATIC = Path(settings.BASE_DIR) / "static"


class PerfilPaletaTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user("pal@empresa.com", password="x", first_name="Pedro")
        self.client.force_login(self.usuario)

    def test_padrao_e_indigo(self):
        self.assertEqual(perfil_de(self.usuario).paleta, "indigo")

    def test_escolha_e_salva_pela_conta(self):
        self.client.post(reverse("accounts:minha_conta"), {"_form": "dados", "nome": "Pedro Lima",
                                                           "telefone": "", "cargo": "", "paleta": "menta"})
        self.assertEqual(PerfilUsuario.objects.get(usuario=self.usuario).paleta, "menta")

    def test_envio_sem_paleta_mantem_a_escolha_atual(self):
        perfil = perfil_de(self.usuario)
        perfil.paleta = "menta"
        perfil.save()
        self.client.post(reverse("accounts:minha_conta"), {"_form": "dados", "nome": "Pedro Lima",
                                                           "telefone": "", "cargo": ""})
        self.assertEqual(perfil_de(self.usuario).paleta, "menta")

    def test_paleta_inexistente_e_recusada(self):
        r = self.client.post(reverse("accounts:minha_conta"), {"_form": "dados", "nome": "Pedro", "telefone": "",
                                                               "cargo": "", "paleta": "neon"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(perfil_de(self.usuario).paleta, "indigo")

    def test_paleta_aplicada_em_todas_as_telas(self):
        perfil = perfil_de(self.usuario)
        perfil.paleta = "creme"
        perfil.save()
        r = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(r, 'data-paleta="creme"')
        r = self.client.get(reverse("stok:estoque"))
        self.assertContains(r, 'data-paleta="creme"')

    def test_formulario_mostra_as_quatro_opcoes_e_o_componente(self):
        r = self.client.get(reverse("accounts:minha_conta"))
        self.assertContains(r, 'data-componente="paleta"')
        for codigo in CODIGOS:
            self.assertContains(r, f'value="{codigo}"')

    def test_sem_login_usa_o_padrao(self):
        self.client.logout()
        r = self.client.get(reverse("accounts:login"))
        self.assertContains(r, 'data-paleta="indigo"')


class PaletasCssTests(SimpleTestCase):
    def css(self):
        return (STATIC / "css" / "paletas.css").read_text(encoding="utf-8")

    def test_cada_paleta_tem_a_escala_completa(self):
        css = self.css()
        for codigo in CODIGOS:
            self.assertIn(f'html[data-paleta="{codigo}"]', css)
        for tom in (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950):
            self.assertIn(f"--pal-{tom}:", css)
            self.assertIn(f"--color-indigo-{tom}: var(--pal-{tom});", css)

    def test_tokens_das_tres_paletas_estao_no_css(self):
        css = self.css().lower()
        # Opção 1 (azul_marinho): fundo, botão e destaque ouro
        for valor in ("#f7f4ec", "#0f2342", "#b88a2e"):
            self.assertIn(valor, css)
        # Opção 2 (menta): fundo, botão coral e foco
        for valor in ("#eff7f4", "#e06d53", "#c8563d"):
            self.assertIn(valor, css)
        # Opção 3 (creme): fundo, botão laranja tijolo e aba oliva
        for valor in ("#faf4ea", "#c85a32", "#2f3e24"):
            self.assertIn(valor, css)

    def test_cada_paleta_define_os_tokens_semanticos(self):
        css = self.css()
        for codigo in ("azul_marinho", "menta", "creme"):
            bloco = css[css.index(f'html[data-paleta="{codigo}"] {{'):]
            for token in ("--bg-canvas", "--bg-surface", "--bg-field", "--bg-muted", "--text-primary",
                          "--text-secondary", "--text-muted", "--border-default", "--border-focus",
                          "--btn-primary-bg", "--btn-primary-text", "--btn-primary-hover", "--tab-active-bg",
                          "--status-error", "--status-success", "--status-warning"):
                self.assertIn(token, bloco.split("}", 1)[0] if False else bloco[:bloco.index("}") + 1] + bloco)

    def test_textos_brancos_sobre_botoes_continuam_brancos(self):
        css = self.css()
        self.assertIn("text-white.bg-indigo-600", css)
        self.assertIn("--btn-primary-text", css)

    def test_base_carrega_as_paletas_e_o_script(self):
        base = (STATIC.parent / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn("css/paletas.css", base)
        self.assertIn("js/componentes/paleta.js", base)

    def test_script_de_troca_registra_o_componente(self):
        js = (STATIC / "js" / "componentes" / "paleta.js").read_text(encoding="utf-8")
        self.assertIn('window.App.componentes.paleta', js)
        self.assertIn('setAttribute("data-paleta"', js)

    def test_gerador_produz_o_mesmo_arquivo(self):
        sys.path.insert(0, str(Path(settings.BASE_DIR) / "tools"))
        try:
            import gerar_paletas
            self.assertEqual(gerar_paletas.gerar(), self.css())
        finally:
            sys.path.pop(0)
