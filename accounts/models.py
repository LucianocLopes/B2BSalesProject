from decimal import Decimal

from django.conf import settings
from django.db import models

# Apps que podem ser liberados a um usuário. O código é usado no menu e nas permissões.
APPS_LIBERAVEIS = [
    ("crm", "CRM de clientes"),
    ("stok", "Estoque e precificação"),
]
# Paletas de cores que o usuário pode escolher. O código é usado em static/css/paletas.css.
PALETAS = [
    ("indigo", "Índigo (padrão)"),
    ("azul_marinho", "Azul marinho, marfim e ouro antigo"),
    ("menta", "Menta pálida, azul meia-noite e coral salmão"),
    ("creme", "Creme quente, oliva profundo e laranja tijolo"),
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
    paleta = models.CharField("Paleta de cores", max_length=20, choices=PALETAS, default="indigo")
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


class ObjetivoDiario(models.Model):
    """Metas de ligações, visitas e agendamentos de um dia. Usadas como objetivo no painel."""

    data = models.DateField(unique=True)
    ligacoes = models.PositiveIntegerField("Ligações", default=0)
    visitas = models.PositiveIntegerField("Visitas", default=0)
    agendamentos = models.PositiveIntegerField("Agendamentos", default=0)

    class Meta:
        ordering = ["-data"]
        verbose_name = "objetivo diário"
        verbose_name_plural = "objetivos diários"

    def __str__(self):
        return f"Objetivo de {self.data:%d/%m/%Y}"
