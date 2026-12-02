from django.test import SimpleTestCase, override_settings

from ia import services


class IaServicesTests(SimpleTestCase):
    @override_settings(ANTHROPIC_API_KEY="")
    def test_sem_chave_nao_disponivel_e_nao_chama_a_api(self):
        self.assertFalse(services.disponivel())
        self.assertIsNone(services.gerar_texto("sistema", "conteudo"))

    @override_settings(ANTHROPIC_API_KEY="chave-falsa-sem-rede")
    def test_falha_de_rede_devolve_none(self):
        self.assertTrue(services.disponivel())
        self.assertIsNone(services.gerar_texto("sistema", "conteudo"))
