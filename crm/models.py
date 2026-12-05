from django.conf import settings
from django.db import models
from django.db.models import Q

from .validators import validar_cnpj, validar_cpf, validar_inscricao_estadual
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

    nome = models.CharField("Nome de exibição (fantasia)", max_length=150)
    razao_social = models.CharField("Razão social", max_length=150, blank=True)
    nome_fantasia = models.CharField("Nome fantasia", max_length=150, blank=True)
    cnpj = models.CharField("CNPJ", max_length=18, blank=True, validators=[validar_cnpj])
    inscricao_estadual = models.CharField("Inscrição estadual", max_length=30, blank=True,
                                          validators=[validar_inscricao_estadual])
    logradouro = models.CharField("Logradouro", max_length=150, blank=True)
    numero = models.CharField("Número", max_length=20, blank=True)
    complemento = models.CharField("Complemento", max_length=80, blank=True)
    bairro = models.CharField("Bairro", max_length=80, blank=True)
    cidade = models.CharField("Cidade", max_length=80, blank=True)
    uf = models.CharField("UF", max_length=2, blank=True)
    cep = models.CharField("CEP", max_length=9, blank=True)
    regiao = models.CharField("Região / cidade", max_length=120, blank=True)
    documento = models.CharField("CNPJ / CPF (legado)", max_length=18, blank=True)
    telefone_comercial = models.CharField("Telefone comercial", max_length=30, blank=True)
    email = models.EmailField(blank=True)
    comprador = models.CharField("Comprador / decisor", max_length=120, blank=True)
    whatsapp_direto = models.CharField("WhatsApp direto", max_length=30, blank=True)
    perfil_compra = models.CharField("Perfil de compra (modelos / faixa)", max_length=200, blank=True)
    perfil_detalhe = models.JSONField("Detalhes do perfil de compra", default=dict, blank=True)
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
        constraints = [models.UniqueConstraint(fields=["cnpj"], condition=~Q(cnpj=""), name="cliente_cnpj_unico")]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return self.nome

    @property
    def endereco_completo(self):
        partes = [self.logradouro, self.numero, self.complemento, self.bairro,
                  f"{self.cidade}/{self.uf}" if self.cidade and self.uf else self.cidade, self.cep]
        return ", ".join(p for p in partes if p)

    @property
    def cnpj_exibicao(self):
        return self.cnpj or self.documento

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


PAPEIS_SOCIO = [("socio", "Sócio"), ("representante", "Representante legal"), ("procurador", "Procurador / autorizado")]
TIPOS_DOCUMENTO = [
    ("cartao_cnpj", "Cartão CNPJ"),
    ("contrato_social", "Contrato social"),
    ("cnh_socio", "CNH de representante / sócio"),
    ("autorizacao_retirada", "Autorização para retirada"),
    ("documento_autorizado", "Documento de pessoa autorizada"),
    ("outro", "Outro"),
]


class Socio(models.Model):
    """Sócio, representante ou pessoa autorizada do cliente. Marca quem administra e quem decide a compra."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="socios")
    nome = models.CharField(max_length=150)
    papel = models.CharField(max_length=20, choices=PAPEIS_SOCIO, default="socio")
    cpf = models.CharField("CPF", max_length=14, blank=True, validators=[validar_cpf])
    rg = models.CharField("RG / documento de identidade", max_length=30, blank=True)
    orgao_expedidor = models.CharField("Órgão expedidor", max_length=20, blank=True)
    data_nascimento = models.DateField("Data de nascimento", null=True, blank=True)
    estado_civil = models.CharField("Estado civil", max_length=20, blank=True, choices=[
        ("SOLTEIRO", "Solteiro(a)"), ("CASADO", "Casado(a)"), ("DIVORCIADO", "Divorciado(a)"),
        ("VIUVO", "Viúvo(a)"), ("UNIAO_ESTAVEL", "União estável")])
    endereco = models.CharField("Endereço completo", max_length=255, blank=True)
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    administrador = models.BooleanField("Administrador", default=False)
    porcentagem_empresa = models.DecimalField("Participação na empresa (%)", max_digits=5, decimal_places=2,
                                              default=0, blank=True)
    grau_influencia = models.CharField("Grau de influência", max_length=10, default="MEDIO", blank=True, choices=[
        ("BAIXO", "Baixo"), ("MEDIO", "Médio"), ("ALTO", "Alto"), ("CRITICO", "Crítico / decisivo")])
    decisor = models.BooleanField("Decisor de compra", default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-administrador", "-decisor", "nome"]
        verbose_name = "sócio / representante"
        verbose_name_plural = "sócios / representantes"

    def __str__(self):
        return f"{self.nome} ({self.get_papel_display()})"


class ClienteDocumento(models.Model):
    """Arquivo do cliente: cartão CNPJ, contrato social, CNH de sócio, autorizações, etc."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="documentos")
    tipo = models.CharField(max_length=24, choices=TIPOS_DOCUMENTO)
    administrador = models.ForeignKey(Socio, null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="documentos", help_text="Ex.: CNH de um administrador")
    arquivo = models.FileField(upload_to="crm/documentos/%Y/%m/")
    descricao = models.CharField(max_length=150, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["tipo", "-criado_em"]
        verbose_name = "documento do cliente"
        verbose_name_plural = "documentos do cliente"

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.cliente}"

    @property
    def nome_arquivo(self):
        return self.arquivo.name.rsplit("/", 1)[-1] if self.arquivo else ""



class ContatoDecisor(models.Model):
    """Pessoa que decide a compra. Pode não ser sócia nem administradora."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="decisores")
    nome = models.CharField(max_length=150)
    telefone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    observacoes = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "contato decisor"
        verbose_name_plural = "contatos decisores"

    def __str__(self):
        return f"{self.nome} ({self.cliente})"
