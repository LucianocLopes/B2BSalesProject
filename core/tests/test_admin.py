from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import reverse

User = get_user_model()

# Hash rápido apenas nos testes (evita lentidão do PBKDF2).
HASH_RAPIDO = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=HASH_RAPIDO)
class AdminAcessoTests(TestCase):
    """Acesso ao Django Admin (/admin/)."""

    @classmethod
    def setUpTestData(cls):
        cls.senha = "senha-de-teste-123"
        cls.superusuario = User.objects.create_superuser(
            username="admin", email="admin@example.com", password=cls.senha
        )
        cls.comum = User.objects.create_user(
            username="comum", email="comum@example.com", password=cls.senha
        )

    def test_anonimo_e_redirecionado_para_login(self):
        response = self.client.get(reverse("admin:index"))
        self.assertRedirects(
            response, f"{reverse('admin:login')}?next={reverse('admin:index')}"
        )

    def test_pagina_de_login_carrega(self):
        response = self.client.get(reverse("admin:login"))
        self.assertEqual(response.status_code, 200)

    def test_superusuario_acessa_o_painel(self):
        self.client.login(username="admin", password=self.senha)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)

    def test_usuario_sem_staff_nao_acessa_o_painel(self):
        self.client.login(username="comum", password=self.senha)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])

    def test_login_com_senha_errada_nao_autentica(self):
        response = self.client.post(
            reverse("admin:login"),
            {"username": "admin", "password": "errada", "next": "/admin/"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_valido_autentica_e_redireciona(self):
        response = self.client.post(
            reverse("admin:login"),
            {"username": "admin", "password": self.senha, "next": "/admin/"},
        )
        self.assertRedirects(response, reverse("admin:index"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_post_sem_csrf_e_rejeitado(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("admin:login"), {"username": "admin", "password": self.senha}
        )
        self.assertEqual(response.status_code, 403)


class AdminRegistroTests(TestCase):
    """Modelos registrados no admin."""

    def test_user_e_group_registrados(self):
        self.assertTrue(admin.site.is_registered(User))
        self.assertTrue(admin.site.is_registered(Group))
