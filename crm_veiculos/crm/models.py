from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

D0 = Decimal("0")


TIPOS_NEGOCIO = [("loja_veiculos", "Loja de veículos"), ("locadora", "Pequena locadora"),
                 ("transporte", "Empresa de transporte"), ("autopecas", "Autopeças"), ("oficina", "Mecânica / reparadora")]


class Empresa(models.Model):
    razao_social = models.CharField("Razão social", max_length=200)
    nome_fantasia = models.CharField("Nome fantasia", max_length=200, blank=True)
    cnpj = models.CharField("CNPJ", max_length=18, blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    endereco = models.CharField("Endereço", max_length=250, blank=True)
    cidade = models.CharField(max_length=100, blank=True)
    uf = models.CharField("UF", max_length=2, blank=True)
    tipo_negocio = models.CharField("Tipo de negócio", max_length=20, choices=TIPOS_NEGOCIO, blank=True)
    segmento = models.CharField("Segmento / perfil de frota", max_length=150, blank=True)
    observacoes = models.TextField("Observações", blank=True)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    verbose_name="Vendedor responsável")
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome_fantasia", "razao_social"]

    def __str__(self):
        return self.nome_fantasia or self.razao_social

    @property
    def ultima_interacao(self):
        itens = list(self.interacoes.all())  # ordenado por -data
        return itens[0] if itens else None

    @property
    def dias_sem_contato(self):
        u = self.ultima_interacao
        base = u.data if u else self.criado_em
        return (timezone.now() - base).days

    @property
    def proximo_contato(self):
        """Data limite: agendada na última interação ou último contato + 30 dias (o que vier antes)."""
        u = self.ultima_interacao
        limite = (u.data if u else self.criado_em).date() + timedelta(days=settings.CRM_DIAS_MAX)
        if u and u.proximo_contato:
            return min(limite, u.proximo_contato)
        return limite

    @property
    def status_cadencia(self):
        d = self.dias_sem_contato
        if d >= settings.CRM_DIAS_MAX:
            return "vencido"
        if d >= settings.CRM_DIAS_ALERTA or self.proximo_contato <= timezone.localdate():
            return "ligar"
        return "ok"


class Decisor(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="decisores")
    nome = models.CharField(max_length=150)
    cargo = models.CharField(max_length=100, blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    papel_na_compra = models.CharField("Papel na compra", max_length=100, blank=True,
                                       help_text="Ex.: decide, influencia, aprova orçamento")
    observacoes = models.TextField("Observações", blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name_plural = "decisores"

    @property
    def link_whatsapp(self):
        """Link wa.me para abrir a conversa. Usa o WhatsApp cadastrado ou, se não houver, o telefone."""
        numero = "".join(ch for ch in (self.whatsapp or self.telefone or "") if ch.isdigit())
        if len(numero) in (10, 11):  # sem código do país: assume Brasil
            numero = "55" + numero
        if len(numero) < 12:
            return ""
        return f"https://wa.me/{numero}"

    def __str__(self):
        return f"{self.nome} ({self.cargo})" if self.cargo else self.nome


class Interacao(models.Model):
    TIPOS = [("ligacao", "Ligação"), ("visita", "Visita presencial"), ("whatsapp", "WhatsApp"), ("email", "E-mail")]
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="interacoes")
    decisor = models.ForeignKey(Decisor, null=True, blank=True, on_delete=models.SET_NULL)
    tipo = models.CharField(max_length=10, choices=TIPOS, default="ligacao")
    data = models.DateTimeField(default=timezone.now)
    resumo = models.TextField("O que foi conversado")
    resposta_cliente = models.TextField("Respostas / necessidades do cliente", blank=True)
    proximo_contato = models.DateField("Agendar próximo contato", null=True, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-data"]
        verbose_name_plural = "interações"


class Visita(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="visitas")
    interacao = models.OneToOneField(Interacao, null=True, on_delete=models.SET_NULL, related_name="visita")
    decisor = models.ForeignKey(Decisor, null=True, blank=True, on_delete=models.SET_NULL)
    data = models.DateField(default=timezone.localdate)
    latitude = models.DecimalField("Latitude", max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField("Longitude", max_digits=9, decimal_places=6, null=True, blank=True)
    espaco_fisico = models.TextField("Espaço físico", blank=True, help_text="Pátio, vagas, oficina, showroom...")
    veiculos_observados = models.TextField("Veículos observados / frota atual", blank=True)
    referencias = models.TextField("Referências", blank=True, help_text="Concorrentes, indicações, o que já compra e de quem")
    necessidades = models.TextField("Necessidades identificadas", blank=True)
    resumo = models.TextField("Resumo da visita", blank=True)
    proximo_contato = models.DateField(null=True, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-data"]


class FotoVisita(models.Model):
    visita = models.ForeignKey(Visita, on_delete=models.CASCADE, related_name="fotos")
    imagem = models.ImageField(upload_to="visitas/%Y/%m/")
    legenda = models.CharField(max_length=200, blank=True)


class AnaliseIA(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="analises")
    texto = models.TextField()
    fonte = models.CharField(max_length=30, default="regras")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]


PCT = dict(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])


class _Cadastro(models.Model):
    nome = models.CharField(max_length=120, unique=True)

    class Meta:
        abstract = True
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class EmpresaEstoque(_Cadastro):
    """Empresa dona do veículo no estoque (diferente do cliente do CRM)."""

    class Meta(_Cadastro.Meta):
        verbose_name = "Empresa (dona do veículo)"
        verbose_name_plural = "Empresas (donas dos veículos)"


class Categoria(_Cadastro):
    pass


class Marca(_Cadastro):
    pass


class Loja(_Cadastro):
    pass


class Metrica(models.Model):
    """Regras de desconto do dia, definidas pela coordenação/diretoria. Todos os % são descontos máximos
    sobre o valor de chamada com desconto técnico."""
    data = models.DateField(default=timezone.localdate, unique=True)
    limite_tp = models.PositiveSmallIntegerField("Limite de tempo de pátio (dias)", default=30)
    desconto_tp_curto = models.DecimalField("Desconto máx. (%) para TP até o limite", default=Decimal("3"), **PCT)
    desconto_tp_longo = models.DecimalField("Desconto (%) para TP acima do limite", default=Decimal("3"), **PCT)
    escalonado_para_todos = models.BooleanField(
        "Escalonamento por quantidade vale para todos (mesmo TP até o limite)", default=False)
    observacao = models.CharField("Observação", max_length=200, blank=True)
    definido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-data"]

    @classmethod
    def vigente(cls):
        return cls.objects.filter(data__lte=timezone.localdate()).first()

    @classmethod
    def criar_para(cls, data, usuario=None):
        """Cria a métrica do dia copiando a vigente (regras, escalas e faixas) ou, se não há, com o padrão."""
        base = cls.vigente()
        campos = {}
        if base:
            campos = {c: getattr(base, c) for c in
                      ("limite_tp", "desconto_tp_curto", "desconto_tp_longo", "escalonado_para_todos")}
        m = cls.objects.create(data=data, definido_por=usuario, **campos)
        if base:
            EscalaQuantidade.objects.bulk_create(
                [EscalaQuantidade(metrica=m, qtd_minima=e.qtd_minima, acrescimo=e.acrescimo) for e in base.escalas.all()])
            FaixaTempoPatio.objects.bulk_create(
                [FaixaTempoPatio(metrica=m, descricao=f.descricao, tp_min=f.tp_min, tp_max=f.tp_max,
                                 acrescimo=f.acrescimo, entra_no_escalonamento=f.entra_no_escalonamento)
                 for f in base.faixas.all()])
        else:
            EscalaQuantidade.objects.bulk_create(
                [EscalaQuantidade(metrica=m, qtd_minima=q, acrescimo=Decimal(a)) for q, a in ((1, "0"), (2, "1"), (3, "2"))])
        return m


class EscalaQuantidade(models.Model):
    """Acréscimo de desconto a partir de N veículos no lote (vale a maior qtd_minima atingida)."""
    metrica = models.ForeignKey(Metrica, on_delete=models.CASCADE, related_name="escalas")
    qtd_minima = models.PositiveSmallIntegerField("A partir de (qtd. de veículos)", validators=[MinValueValidator(1)])
    acrescimo = models.DecimalField("Acréscimo (%)", default=Decimal("0"), **PCT)

    class Meta:
        ordering = ["qtd_minima"]
        constraints = [models.UniqueConstraint(fields=["metrica", "qtd_minima"], name="escala_unica_por_qtd")]


class FaixaTempoPatio(models.Model):
    """Acréscimo de desconto para um período específico de tempo de pátio."""
    metrica = models.ForeignKey(Metrica, on_delete=models.CASCADE, related_name="faixas")
    descricao = models.CharField("Descrição", max_length=100, blank=True)
    tp_min = models.PositiveIntegerField("TP de (dias)", default=0)
    tp_max = models.PositiveIntegerField("TP até (dias)", null=True, blank=True, help_text="Vazio = sem limite")
    acrescimo = models.DecimalField("Acréscimo (%)", default=Decimal("0"), **PCT)
    entra_no_escalonamento = models.BooleanField("Participa do escalonamento por quantidade", default=True)

    class Meta:
        ordering = ["tp_min"]

    def clean(self):
        if self.tp_max is not None and self.tp_max < self.tp_min:
            raise ValidationError("TP final não pode ser menor que o TP inicial.")


class StatusLaudo(models.Model):
    """Status do laudo, com a cor usada na planilha (aprovado, apontamento, não conforme, sem laudo)."""
    codigo = models.CharField(max_length=20, unique=True)
    descricao = models.CharField("Descrição", max_length=60)
    cor_hex = models.CharField("Cor (hex, sem #)", max_length=6, default="000000",
                               validators=[RegexValidator(r"^[0-9A-Fa-f]{6}$", "Use 6 dígitos hexadecimais, ex.: 00B050.")])
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem"]
        verbose_name = "status de laudo"
        verbose_name_plural = "status de laudo"

    def __str__(self):
        return self.descricao


class Veiculo(models.Model):
    empresa = models.ForeignKey(EmpresaEstoque, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    placa = models.CharField(max_length=10, unique=True)
    categoria = models.ForeignKey(Categoria, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    marca = models.ForeignKey(Marca, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    modelo = models.CharField(max_length=150)
    cor = models.CharField(max_length=40, blank=True)
    km = models.PositiveIntegerField("KM", default=0)
    tempo_patio = models.PositiveIntegerField("Tempo de pátio (TP, dias)", default=0)
    loja = models.ForeignKey(Loja, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    codigo_fipe = models.CharField("Código FIPE", max_length=20, blank=True)
    valor_fipe = models.DecimalField("Valor FIPE", max_digits=12, decimal_places=2, default=0)
    valor_chamada = models.DecimalField("Valor chamada", max_digits=12, decimal_places=2)
    desconto_tecnico = models.DecimalField("Desconto técnico", max_digits=12, decimal_places=2, default=0)
    valor_chamada_com_desconto = models.DecimalField("Valor chamada com desconto técnico", max_digits=12,
                                                     decimal_places=2, default=0, editable=False)
    ativo = models.BooleanField(default=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    observacoes_gerais = models.TextField("Observações gerais do veículo", blank=True)
    laudo = models.ForeignKey("StatusLaudo", null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos",
                              verbose_name="Laudo")
    laudo_link = models.URLField("Link do laudo (PDF)", max_length=500, blank=True)

    class Meta:
        ordering = ["marca__nome", "modelo"]

    def __str__(self):
        return " ".join(filter(None, [str(self.marca) if self.marca else "", self.modelo, self.placa]))

    def save(self, *args, **kwargs):
        self.placa = (self.placa or "").strip().upper()
        self.valor_chamada_com_desconto = self.valor_chamada - self.desconto_tecnico
        super().save(*args, **kwargs)


class Roteiro(models.Model):
    """Roteiro de um ciclo de contato: cada ciclo agrega novas informações ao cadastro do cliente."""
    CANAIS = [("ligacao", "Ligação"), ("visita", "Visita"), ("ambos", "Ligação ou visita")]
    nome = models.CharField(max_length=120)
    ciclo = models.PositiveSmallIntegerField(help_text="Ordem na sequência: 1, 2, 3... O último ciclo se repete como manutenção.")
    canal = models.CharField(max_length=10, choices=CANAIS, default="ligacao")
    tipo_negocio = models.CharField("Aplica-se a", max_length=20, choices=[("todos", "Todos os tipos")] + TIPOS_NEGOCIO, default="todos")
    objetivo = models.TextField(blank=True)
    abertura = models.TextField("Abertura (como iniciar)", blank=True)
    encerramento = models.TextField("Encerramento (como finalizar)", blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["ciclo", "nome"]

    def __str__(self):
        return f"Ciclo {self.ciclo} — {self.nome}"


class Pergunta(models.Model):
    TIPOS = [("sim_nao", "Sim / Não"), ("opcoes", "Lista de opções"), ("texto", "Resposta descritiva")]
    roteiro = models.ForeignKey(Roteiro, on_delete=models.CASCADE, related_name="perguntas")
    ordem = models.PositiveSmallIntegerField(default=1)
    texto = models.CharField(max_length=300)
    tipo = models.CharField(max_length=10, choices=TIPOS, default="sim_nao")
    opcoes = models.TextField(blank=True, help_text="Uma opção por linha (tipo 'Lista de opções')")
    dica = models.CharField("Dica ao vendedor", max_length=300, blank=True)
    obrigatoria = models.BooleanField(default=False)

    class Meta:
        ordering = ["roteiro", "ordem"]

    def __str__(self):
        return self.texto

    def lista_opcoes(self):
        return [o.strip() for o in self.opcoes.splitlines() if o.strip()]


class Atendimento(models.Model):
    """Execução de um roteiro com um cliente (gera também uma Interacao)."""
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="atendimentos")
    roteiro = models.ForeignKey(Roteiro, on_delete=models.PROTECT)
    interacao = models.OneToOneField(Interacao, null=True, on_delete=models.SET_NULL)
    decisor = models.ForeignKey(Decisor, null=True, blank=True, on_delete=models.SET_NULL)
    canal = models.CharField(max_length=10, default="ligacao")
    observacoes = models.TextField(blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    data = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-data"]


class Resposta(models.Model):
    atendimento = models.ForeignKey(Atendimento, on_delete=models.CASCADE, related_name="respostas")
    pergunta = models.ForeignKey(Pergunta, null=True, on_delete=models.SET_NULL)
    pergunta_texto = models.CharField(max_length=300)  # cópia: o histórico não muda se o roteiro for editado
    valor = models.TextField(blank=True)


# ============================ Avaliação técnica e mídia do estoque ============================
class ItemAvaliacao(models.Model):
    """Itens avaliados de um veículo. A lista padrão está em ITENS_PADRAO e pode ser complementada no admin."""
    ITENS_PADRAO = [
        ("externo", "Teto"), ("externo", "Capô"), ("externo", "Para-choque dianteiro"), ("externo", "Para-choque traseiro"),
        ("externo", "Portas"), ("externo", "Laterais"), ("externo", "Colunas"), ("externo", "Paralamas"),
        ("externo", "Vidros"), ("externo", "Faróis e lanternas"), ("externo", "Pintura"),
        ("pneus", "Pneus"), ("pneus", "Estepe"), ("pneus", "Rodas"),
        ("interno", "Bancos"), ("interno", "Painel e acabamento"), ("interno", "Ar condicionado"),
        ("interno", "Ferramentas e macaco"), ("interno", "Tapetes e forros"),
        ("mecanica", "Motor"), ("mecanica", "Câmbio / transmissão"), ("mecanica", "Suspensão"),
        ("mecanica", "Freios"), ("mecanica", "Direção"), ("mecanica", "Parte elétrica"),
        ("mecanica", "Peças internas / vazamentos"),
    ]
    GRUPOS = [("externo", "Externo"), ("pneus", "Pneus e rodas"), ("interno", "Interior"), ("mecanica", "Mecânica e elétrica")]
    nome = models.CharField(max_length=80, unique=True)
    grupo = models.CharField(max_length=10, choices=GRUPOS, default="externo")
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["grupo", "ordem", "nome"]

    def __str__(self):
        return self.nome


class AvaliacaoItem(models.Model):
    ESTADOS = [("bom", "Bom"), ("regular", "Regular"), ("ruim", "Ruim")]
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="avaliacoes")
    item = models.ForeignKey(ItemAvaliacao, on_delete=models.PROTECT, related_name="avaliacoes")
    estado = models.CharField("Aspecto", max_length=10, choices=ESTADOS, default="bom")
    gasto_previsto = models.DecimalField("Previsão de gasto (R$)", max_digits=12, decimal_places=2, default=0,
                                         validators=[MinValueValidator(0)])
    observacao = models.TextField("Observações", blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["item__grupo", "item__ordem", "item__nome"]
        constraints = [models.UniqueConstraint(fields=["veiculo", "item"], name="avaliacao_unica_por_item")]

    def __str__(self):
        return f"{self.veiculo.placa} · {self.item} · {self.get_estado_display()}"


class MidiaVeiculo(models.Model):
    TIPOS = [("foto", "Foto"), ("video", "Vídeo")]
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="midias")
    tipo = models.CharField(max_length=5, choices=TIPOS, default="foto")
    arquivo = models.FileField(upload_to="estoque/%Y/%m/")
    legenda = models.CharField(max_length=200, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criado_em"]

    EXTENSOES = {"foto": (".jpg", ".jpeg", ".png", ".webp"), "video": (".mp4", ".mov", ".webm")}

    def clean(self):
        nome = (self.arquivo.name or "").lower()
        if nome and not nome.endswith(self.EXTENSOES[self.tipo]):
            raise ValidationError(f"Arquivo não compatível com '{self.get_tipo_display()}'.")


class NotaTecnica(models.Model):
    """Nota de qualificação do veículo (0 a 10), calculada a partir das avaliações e dos gastos previstos."""
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="notas")
    nota = models.DecimalField(max_digits=4, decimal_places=1)
    gasto_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fonte = models.CharField(max_length=10, default="regras")  # regras ou ia
    justificativa = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]


# ============================ Propostas e negociação ============================
class Proposta(models.Model):
    """Proposta enviada a um cliente, com os veículos, as condições e a métrica usada no momento."""
    STATUS = [("rascunho", "Rascunho"), ("enviada", "Enviada"), ("negociando", "Em negociação"),
              ("aceita", "Aceita"), ("recusada", "Recusada"), ("cancelada", "Cancelada")]
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="propostas")
    decisor = models.ForeignKey(Decisor, null=True, blank=True, on_delete=models.SET_NULL, related_name="propostas")
    metrica = models.ForeignKey(Metrica, null=True, blank=True, on_delete=models.PROTECT, related_name="propostas",
                                help_text="Métrica vigente no momento da proposta (registrada para histórico)")
    status = models.CharField(max_length=12, choices=STATUS, default="rascunho")
    criada_em = models.DateTimeField(default=timezone.now)
    validade = models.DateField("Válida até", null=True, blank=True)
    forma_pagamento = models.CharField("Forma de pagamento", max_length=60, blank=True)
    condicoes = models.TextField("Condições gerais", blank=True)
    observacoes = models.TextField("Observações", blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="propostas")

    class Meta:
        ordering = ["-criada_em"]
        verbose_name_plural = "propostas"

    def __str__(self):
        return f"Proposta #{self.pk} — {self.empresa}"

    @property
    def total_final(self):
        return sum((i.preco_final for i in self.itens.all()), D0)


class ItemProposta(models.Model):
    """Veículo negociado em uma proposta. Guarda uma cópia dos valores e dos limites do momento."""
    proposta = models.ForeignKey(Proposta, on_delete=models.CASCADE, related_name="itens")
    veiculo = models.ForeignKey("Veiculo", on_delete=models.PROTECT, related_name="itens_proposta")
    placa = models.CharField(max_length=10)
    descricao = models.CharField(max_length=200)
    tempo_patio = models.PositiveIntegerField(default=0)
    valor_chamada = models.DecimalField(max_digits=12, decimal_places=2)
    desconto_tecnico = models.DecimalField(max_digits=12, decimal_places=2)
    valor_tabela = models.DecimalField("Valor chamada com DT", max_digits=12, decimal_places=2)
    desconto_maximo = models.DecimalField("Desconto máximo da métrica (%)", max_digits=6, decimal_places=2)
    desconto_aplicado = models.DecimalField("Desconto aplicado (%)", max_digits=6, decimal_places=2)
    preco_final = models.DecimalField("Preço negociado", max_digits=12, decimal_places=2)
    nota_tecnica = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["proposta", "veiculo"], name="veiculo_uma_vez_por_proposta")]

    @property
    def economia(self):
        return self.valor_tabela - self.preco_final


class HistoricoNegociacao(models.Model):
    """Cada ajuste de percentual feito durante a negociação, com o limite permitido naquele momento."""
    item = models.ForeignKey(ItemProposta, on_delete=models.CASCADE, related_name="historico")
    de = models.DecimalField("De (%)", max_digits=6, decimal_places=2)
    para = models.DecimalField("Para (%)", max_digits=6, decimal_places=2)
    limite_permitido = models.DecimalField("Limite permitido (%)", max_digits=6, decimal_places=2)
    motivo = models.CharField(max_length=200, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    criado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["criado_em"]
