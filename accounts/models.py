from decimal import Decimal

from django.conf import settings
from django.db import models

# Apps que podem ser liberados a um usuário. O código é usado no menu e nas permissões.
APPS_LIBERAVEIS = [
    ("crm", "CRM de clientes"),
    ("stok", "Estoque e precificação"),
]
# Liberações padrão de quem se cadastra. Administrador libera ou retira na área de contas.
APPS_PADRAO_NOVO_USUARIO = ["crm", "stok"]


class PerfilUsuario(models.Model):
    """Dados do usuário e acessos liberados. Um perfil por usuário."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    telefone = models.CharField(max_length=30, blank=True)
    cargo = models.CharField(max_length=80, blank=True)
    apps_liberados = models.JSONField("Apps liberados", default=list, blank=True)
    email_confirmado = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "perfil de usuário"
        verbose_name_plural = "perfis de usuários"

    def __str__(self):
        return f"Perfil de {self.usuario.get_username()}"


class MetaMensal(models.Model):
    """Objetivo de vendas e de faturamento de um mês. Usado no dashboard."""

    ano = models.PositiveSmallIntegerField()
    mes = models.PositiveSmallIntegerField()
    vendas_objetivo = models.PositiveIntegerField("Vendas (quantidade)", default=0)
    faturamento_objetivo = models.DecimalField("Faturamento (R$)", max_digits=14, decimal_places=2,
                                               default=Decimal("0"))

    class Meta:
        unique_together = [("ano", "mes")]
        ordering = ["-ano", "-mes"]
        verbose_name = "meta mensal"
        verbose_name_plural = "metas mensais"

    def __str__(self):
        return f"Meta {self.mes:02d}/{self.ano}"
