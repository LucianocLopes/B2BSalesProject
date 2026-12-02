from django.conf import settings
from django.db import models
from django.utils import timezone

ETAPAS = [
    ("prospectado", "Prospectado"),
    ("lista_enviada", "Lista enviada"),
    ("follow_up", "Follow-up Dia 1-7"),
    ("lead_quente", "Lead quente"),
    ("comprador_ativo", "Comprador ativo"),
    ("sem_interesse", "Sem interesse no momento"),
]
STATUS_WHATSAPP = [
    ("salvo", "Salvo / vê Status"),
    ("nao_salvo", "Número não salvo"),
    ("nao_verificado", "Não verificado"),
]
CANAIS = [
    ("ligacao", "Ligação"),
    ("whatsapp", "WhatsApp"),
    ("audio", "Áudio no WhatsApp"),
    ("status", "Status do WhatsApp"),
    ("visita", "Visita"),
    ("email", "E-mail"),
]


class Cliente(models.Model):
    """Cliente do CRM: loja ou empresa compradora (lojista de repasse). Antes ficava no app core."""

    nome = models.CharField("Loja / razão social", max_length=150)
    regiao = models.CharField("Região / cidade", max_length=120, blank=True)
    documento = models.CharField("CNPJ / CPF", max_length=18, blank=True)
    telefone_comercial = models.CharField("Telefone comercial", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    comprador = models.CharField("Comprador / decisor", max_length=120, blank=True)
    whatsapp_direto = models.CharField("WhatsApp direto", max_length=30, blank=True)
    perfil_compra = models.CharField("Perfil de compra (modelos / faixa)", max_length=200, blank=True)
    margem_desejada = models.CharField("Margem média desejada (% / R$)", max_length=80, blank=True)
    frequencia_compra = models.CharField("Frequência de compra", max_length=80, blank=True)
    faixa_preco_ano = models.CharField("Faixa de preço / ano alvo", max_length=120, blank=True)
    etapa = models.CharField("Etapa do funil", max_length=20, choices=ETAPAS, default="prospectado")
    status_whatsapp = models.CharField("Status no WhatsApp", max_length=20, choices=STATUS_WHATSAPP,
                                       default="nao_verificado")
    proxima_acao = models.CharField("Próxima ação / follow-up", max_length=200, blank=True)
    objecao = models.TextField("Objeção / histórico de negociação", blank=True)
    data_ultimo_contato = models.DateField("Data do último contato", null=True, blank=True)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="clientes_prospectados")
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return self.nome

    @property
    def contatos_feitos(self):
        return self.interacoes.count()

    @property
    def link_whatsapp(self):
        numero = "".join(ch for ch in (self.whatsapp_direto or "") if ch.isdigit())
        if len(numero) in (10, 11):
            numero = "55" + numero
        return f"https://wa.me/{numero}" if len(numero) >= 12 else ""

    @property
    def link_telefone(self):
        numero = "".join(ch for ch in (self.telefone_comercial or "") if ch.isdigit())
        return f"tel:+55{numero}" if len(numero) >= 10 else ""


class Interacao(models.Model):
    """Cada contato registrado com a empresa. Alimenta a cadência e a data do último contato."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="interacoes")
    canal = models.CharField(max_length=12, choices=CANAIS, default="whatsapp")
    data = models.DateTimeField(default=timezone.now)
    resumo = models.TextField("O que foi conversado")
    resultado = models.CharField("Resultado", max_length=200, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-data", "-id"]

    def __str__(self):
        return f"{self.get_canal_display()} · {self.cliente}"


TIPOS_AGENDA = [("ligacao", "Ligação"), ("visita", "Visita"), ("reuniao", "Reunião")]
STATUS_AGENDA = [("previsto", "Previsto"), ("confirmado", "Confirmado"), ("realizado", "Realizado"),
                 ("cancelado", "Cancelado")]


class Agendamento(models.Model):
    """Ligação, visita ou reunião marcada com um cliente. Alimenta os indicadores do painel."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="agendamentos")
    tipo = models.CharField(max_length=10, choices=TIPOS_AGENDA, default="ligacao")
    data_hora = models.DateTimeField("Data e hora")
    status = models.CharField(max_length=12, choices=STATUS_AGENDA, default="previsto")
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="agendamentos")
    observacao = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["data_hora"]
        verbose_name = "agendamento"
        verbose_name_plural = "agendamentos"

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.cliente} · {self.data_hora:%d/%m %H:%M}"
