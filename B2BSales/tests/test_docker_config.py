import re
from pathlib import Path

from django.test import SimpleTestCase

RAIZ = Path(__file__).resolve().parent.parent.parent


def ler(nome):
    return (RAIZ / nome).read_text(encoding="utf-8")


class ArquivosDeDockerTests(SimpleTestCase):
    """Consistência dos arquivos de Docker, CI e Git (não executa o Docker)."""

    def test_arquivos_necessarios_existem(self):
        for nome in (
            "Dockerfile",
            "docker-compose.yml",
            "docker-compose.override.yml",
            ".dockerignore",
            ".gitattributes",
            "docker/entrypoint.sh",
            "requirements-docker.txt",
            ".github/workflows/ci.yml",
            "env.example",
        ):
            with self.subTest(arquivo=nome):
                self.assertTrue((RAIZ / nome).is_file(), f"{nome} não encontrado")

    def test_dockerignore_protege_segredos_e_lixo(self):
        linhas = {l.strip() for l in ler(".dockerignore").splitlines()}
        for item in (".env", ".venv", ".git", "__pycache__/", "db.sqlite3"):
            with self.subTest(item=item):
                self.assertIn(item, linhas)

    def test_dockerfile_nao_roda_como_root(self):
        self.assertRegex(ler("Dockerfile"), r"(?m)^USER app$")

    def test_dockerfile_executa_gunicorn_com_o_wsgi_do_projeto(self):
        texto = ler("Dockerfile")
        self.assertIn("gunicorn", texto)
        self.assertIn("B2BSales.wsgi:application", texto)

    def test_dockerfile_copia_requirements_antes_do_codigo(self):
        # Garante o cache de camadas: dependências antes de "COPY . ."
        texto = ler("Dockerfile")
        self.assertLess(texto.index("COPY requirements.txt"), texto.index("COPY --chown=app:app . ."))

    def test_dockerfile_faz_collectstatic(self):
        self.assertIn("collectstatic --noinput", ler("Dockerfile"))

    def test_entrypoint_entrega_controle_ao_comando_principal(self):
        texto = ler("docker/entrypoint.sh")
        self.assertTrue(texto.startswith("#!/bin/sh"))
        self.assertIn('exec "$@"', texto)
        self.assertIn("migrate --noinput", texto)

    def test_gitattributes_forca_lf_nos_scripts(self):
        self.assertIn("*.sh text eol=lf", ler(".gitattributes"))

    def test_requirements_docker_inclui_pacotes_de_producao(self):
        texto = ler("requirements-docker.txt")
        self.assertIn("-r requirements.txt", texto)
        for pacote in ("gunicorn", "whitenoise", "psycopg"):
            with self.subTest(pacote=pacote):
                self.assertIn(pacote, texto)

    def test_variaveis_do_compose_estao_documentadas_no_env_example(self):
        usadas = set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)", ler("docker-compose.yml")))
        self.assertTrue(usadas, "nenhuma variável encontrada no compose")
        documentadas = set(
            re.findall(r"(?m)^#?\s*([A-Z][A-Z0-9_]*)=", ler("env.example"))
        )
        faltando = usadas - documentadas
        self.assertFalse(faltando, f"Falta documentar no env.example: {sorted(faltando)}")

    def test_compose_espera_o_banco_ficar_saudavel(self):
        texto = ler("docker-compose.yml")
        self.assertIn("condition: service_healthy", texto)
        self.assertIn("pg_isready", texto)

    def test_override_de_desenvolvimento_usa_runserver(self):
        self.assertIn("runserver 0.0.0.0:8000", ler("docker-compose.override.yml"))

    def test_ci_roda_check_e_testes_django(self):
        texto = ler(".github/workflows/ci.yml")
        self.assertIn("manage.py check", texto)
        self.assertIn("manage.py test", texto)
        self.assertIn("docker build", texto)
