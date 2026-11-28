from datetime import date, datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.contrib.messages import constants as message_constants
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.template import engines
from django.test import SimpleTestCase
from django.utils import formats, timezone

from .helpers import carregar_settings

RAIZ_DO_PROJETO = Path(__file__).resolve().parent.parent.parent


class SettingsGeraisTests(SimpleTestCase):
    """Valores fixos de B2BSales/settings.py."""

    def test_apps_instalados(self):
        for app in (
            "django.contrib.admin",
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "django.contrib.sessions",
            "django.contrib.messages",
            "django.contrib.staticfiles",
            "django.contrib.humanize",
            "core",
        ):
            with self.subTest(app=app):
                self.assertIn(app, settings.INSTALLED_APPS)

    def test_idioma_e_fuso_horario(self):
        self.assertEqual(settings.LANGUAGE_CODE, "pt-br")
        self.assertEqual(settings.TIME_ZONE, "America/Sao_Paulo")
        self.assertTrue(settings.USE_I18N)
        self.assertTrue(settings.USE_TZ)

    def test_urlconf_e_wsgi(self):
        self.assertEqual(settings.ROOT_URLCONF, "B2BSales.urls")
        self.assertEqual(settings.WSGI_APPLICATION, "B2BSales.wsgi.application")

    def test_default_auto_field(self):
        self.assertEqual(settings.DEFAULT_AUTO_FIELD, "django.db.models.BigAutoField")

    def test_urls_de_static_e_media(self):
        self.assertEqual(settings.STATIC_URL, "/static/")
        self.assertEqual(settings.MEDIA_URL, "/media/")

    def test_banco_padrao_e_sqlite(self):
        self.assertEqual(
            settings.DATABASES["default"]["ENGINE"], "django.db.backends.sqlite3"
        )

    def test_message_tags_mapeia_error_para_danger(self):
        self.assertEqual(settings.MESSAGE_TAGS[message_constants.ERROR], "danger")

    def test_configuracao_do_motor_de_templates(self):
        config = settings.TEMPLATES[0]
        self.assertEqual(
            config["BACKEND"], "django.template.backends.django.DjangoTemplates"
        )
        self.assertTrue(config["APP_DIRS"])
        processors = config["OPTIONS"]["context_processors"]
        for esperado in (
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ):
            with self.subTest(processor=esperado):
                self.assertIn(esperado, processors)


class MiddlewareTests(SimpleTestCase):
    def test_middlewares_essenciais_presentes(self):
        for mw in (
            "django.middleware.security.SecurityMiddleware",
            "django.contrib.sessions.middleware.SessionMiddleware",
            "django.middleware.csrf.CsrfViewMiddleware",
            "django.contrib.auth.middleware.AuthenticationMiddleware",
            "django.contrib.messages.middleware.MessageMiddleware",
            "django.middleware.clickjacking.XFrameOptionsMiddleware",
        ):
            with self.subTest(middleware=mw):
                self.assertIn(mw, settings.MIDDLEWARE)

    def test_ordem_dos_middlewares(self):
        mw = settings.MIDDLEWARE
        idx = mw.index
        self.assertEqual(idx("django.middleware.security.SecurityMiddleware"), 0)
        self.assertLess(
            idx("django.contrib.sessions.middleware.SessionMiddleware"),
            idx("django.contrib.auth.middleware.AuthenticationMiddleware"),
        )
        self.assertLess(
            idx("django.contrib.sessions.middleware.SessionMiddleware"),
            idx("django.contrib.messages.middleware.MessageMiddleware"),
        )


class ValidadoresDeSenhaTests(SimpleTestCase):
    def test_quatro_validadores_configurados(self):
        self.assertEqual(len(settings.AUTH_PASSWORD_VALIDATORS), 4)

    def test_rejeita_senha_curta(self):
        with self.assertRaises(ValidationError):
            validate_password("abc1")

    def test_rejeita_senha_comum(self):
        with self.assertRaises(ValidationError):
            validate_password("password")

    def test_rejeita_senha_so_numerica(self):
        with self.assertRaises(ValidationError):
            validate_password("98712345678")

    def test_aceita_senha_forte(self):
        validate_password("c0mplexa-e-longa-9183")


class LocalizacaoTests(SimpleTestCase):
    """Efeitos práticos de pt-br + America/Sao_Paulo."""

    def test_data_formatada_em_portugues(self):
        # Compara sem diferenciar maiúsculas: o locale pt-br do Django pode
        # capitalizar o mês ("Novembro") dependendo da versão.
        self.assertEqual(
            formats.date_format(date(2026, 11, 27)).lower(), "27 de novembro de 2026"
        )

    def test_fuso_de_sao_paulo_e_utc_menos_3(self):
        utc = datetime(2026, 11, 27, 12, 0, tzinfo=dt_timezone.utc)
        local = timezone.localtime(utc)
        self.assertEqual(local.hour, 9)
        self.assertEqual(local.utcoffset().total_seconds(), -3 * 3600)

    def test_humanize_intcomma_usa_separador_brasileiro(self):
        template = engines["django"].from_string(
            "{% load humanize %}{{ valor|intcomma }}"
        )
        self.assertEqual(template.render({"valor": 1234567}), "1.234.567")


class SettingsPorAmbienteTests(SimpleTestCase):
    """Comportamento do settings conforme as variáveis de ambiente."""

    def test_debug_ligado_por_padrao(self):
        cfg = carregar_settings({})
        self.assertTrue(cfg.DEBUG)
        self.assertEqual(cfg.ALLOWED_HOSTS, ["*"])

    def test_debug_ligado_com_valor_1(self):
        cfg = carregar_settings({"DJANGO_DEBUG": "1"})
        self.assertTrue(cfg.DEBUG)

    def test_debug_desligado_com_valor_0(self):
        cfg = carregar_settings({"DJANGO_DEBUG": "0"})
        self.assertFalse(cfg.DEBUG)

    def test_debug_desligado_com_valor_invalido(self):
        # Qualquer coisa diferente de "1" desliga: falha segura.
        for valor in ("true", "True", "yes", ""):
            with self.subTest(valor=valor):
                self.assertFalse(carregar_settings({"DJANGO_DEBUG": valor}).DEBUG)

    def test_secret_key_vem_do_ambiente(self):
        cfg = carregar_settings({"DJANGO_SECRET_KEY": "chave-de-teste"})
        self.assertEqual(cfg.SECRET_KEY, "chave-de-teste")

    def test_secret_key_padrao_de_desenvolvimento(self):
        self.assertEqual(carregar_settings({}).SECRET_KEY, "dev-insegura")

    def test_allowed_hosts_em_producao_lista_separada_por_virgula(self):
        # As duas variáveis são definidas para o teste valer antes e depois de
        # corrigir o nome da variável (ver ProblemasConhecidosDoSettingsTests).
        cfg = carregar_settings(
            {
                "DJANGO_DEBUG": "0",
                "ALLOWED_HOSTS": "a.com,b.com",
                "DJANGO_ALLOWED_HOSTS": "a.com,b.com",
            }
        )
        self.assertEqual(cfg.ALLOWED_HOSTS, ["a.com", "b.com"])


class ProblemasConhecidosDoSettingsTests(SimpleTestCase):
    """Testes que FALHAM de propósito enquanto o settings tiver os problemas abaixo.

    Cada teste descreve o comportamento correto esperado. Quando o problema for
    corrigido em settings.py, o teste passa a ser verde.
    """

    def test_base_dir_aponta_para_a_raiz_do_projeto(self):
        """settings.py usa .parent 3 vezes; deveriam ser 2 (settings -> B2BSales -> raiz).

        Efeito atual: db.sqlite3 e media/ são criados UMA PASTA ACIMA do projeto.
        Correção: BASE_DIR = Path(__file__).resolve().parent.parent
        """
        self.assertEqual(settings.BASE_DIR, RAIZ_DO_PROJETO)

    def test_allowed_hosts_le_a_variavel_documentada_no_env(self):
        """.env/env.example definem DJANGO_ALLOWED_HOSTS, mas o settings lê ALLOWED_HOSTS.

        Efeito atual: com DJANGO_DEBUG=0 o valor do .env é ignorado.
        Correção: os.environ.get("DJANGO_ALLOWED_HOSTS", "")
        """
        cfg = carregar_settings(
            {"DJANGO_DEBUG": "0", "DJANGO_ALLOWED_HOSTS": "app.exemplo.com.br"}
        )
        self.assertEqual(cfg.ALLOWED_HOSTS, ["app.exemplo.com.br"])

    def test_allowed_hosts_em_producao_sem_variavel_nao_tem_item_vazio(self):
        """"".split(",") devolve [""]; o ideal é uma lista vazia (ou erro explícito)."""
        cfg = carregar_settings({"DJANGO_DEBUG": "0"})
        self.assertNotIn("", cfg.ALLOWED_HOSTS)

    def test_diretorios_de_templates_sao_caminhos_absolutos(self):
        """DIRS = ['templates'] é relativo ao diretório de execução (cwd).

        Efeito atual: rodar o servidor/testes de outra pasta quebra o base.html.
        Correção: [BASE_DIR / "templates"] (já com o BASE_DIR corrigido).
        """
        for diretorio in settings.TEMPLATES[0]["DIRS"]:
            with self.subTest(diretorio=str(diretorio)):
                self.assertTrue(Path(diretorio).is_absolute())
