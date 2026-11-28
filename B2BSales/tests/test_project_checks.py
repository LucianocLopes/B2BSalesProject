from io import StringIO

from django.core.management import call_command
from django.test import TestCase


class ChecagensDoProjetoTests(TestCase):
    """Verificações automáticas do Django: pegam erros de configuração cedo."""

    def test_system_check_sem_problemas(self):
        call_command("check", stdout=StringIO(), stderr=StringIO())

    def test_nao_ha_migrations_pendentes_de_criar(self):
        """Falha se um model foi alterado e esqueceram de rodar makemigrations."""
        saida = StringIO()
        try:
            call_command(
                "makemigrations", "--check", "--dry-run", stdout=saida, stderr=saida
            )
        except SystemExit:
            self.fail(f"Há alterações de models sem migration:\n{saida.getvalue()}")

    def test_banco_de_teste_nao_tem_migrations_nao_aplicadas(self):
        # O runner já migrou o banco de teste; `migrate --check` sai com erro
        # (SystemExit) se sobrar alguma migration sem aplicar.
        call_command("migrate", "--check", stdout=StringIO(), stderr=StringIO())
