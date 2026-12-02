from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


D0 = Decimal("0")
PCT = dict(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])


class _Cadastro(models.Model):
    """Campos e comportamento comuns aos cadastros do estoque."""

    nome = models.CharField(max_length=120, unique=True)

    class Meta:
        abstract = True
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Empresa(_Cadastro):
    """Empresa dona do veículo no estoque (diferente do cliente do CRM)."""

    class Meta(_Cadastro.Meta):
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"


class Categoria(_Cadastro):
    pass


class Marca(_Cadastro):
    pass


class Loja(_Cadastro):
    pass


class StatusLaudo(models.Model):
    """Status do laudo, com a cor usada na planilha (aprovado, apontamento, não conforme, sem laudo)."""
    codigo = models.CharField(max_length=20, unique=True)
    descricao = models.CharField("Descrição", max_length=150)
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
    empresa = models.ForeignKey(Empresa, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    placa = models.CharField(max_length=10, unique=True)
    categoria = models.ForeignKey(Categoria, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    marca = models.ForeignKey(Marca, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    modelo = models.CharField(max_length=150)
    cor = models.CharField(max_length=40, blank=True)
    km = models.PositiveIntegerField("KM", default=0)
    tempo_patio = models.PositiveIntegerField("Tempo de pátio", default=0)
    loja = models.ForeignKey(Loja, null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos")
    codigo_fipe = models.CharField("Código FIPE", max_length=20, blank=True)
    valor_fipe = models.DecimalField("Valor FIPE", max_digits=12, decimal_places=2, default=0)
    valor_chamada = models.DecimalField("Valor chamada", max_digits=12, decimal_places=2)
    desconto_tecnico = models.DecimalField("Desconto técnico", max_digits=12, decimal_places=2, default=0)
    valor_chamada_com_desconto = models.DecimalField("Valor chamada com desconto técnico", max_digits=12,
                                                     decimal_places=2, default=0, editable=False)
    ativo = models.BooleanField(default=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_em = models.DateTimeField(auto_now_add=True, null=True, blank=True)  # entrada no estoque
    observacoes_gerais = models.TextField("Observações gerais do veículo", blank=True)
    laudo = models.ForeignKey("StatusLaudo", null=True, blank=True, on_delete=models.PROTECT, related_name="veiculos",
                              verbose_name="Laudo")
    laudo_link = models.URLField("Link", max_length=500, blank=True)

    class Meta:
        ordering = ["marca__nome", "modelo"]

    def __str__(self):
        return " ".join(filter(None, [str(self.marca) if self.marca else "", self.modelo, self.placa]))

    def save(self, *args, **kwargs):
        self.placa = (self.placa or "").strip().upper()
        self.valor_chamada_com_desconto = self.valor_chamada - self.desconto_tecnico
        super().save(*args, **kwargs)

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


class Proposta(models.Model):
    """Proposta com um ou mais veículos. Pode ter cliente cadastrado, um nome livre ou nenhum dos dois."""
    STATUS = [("rascunho", "Rascunho"), ("enviada", "Enviada"), ("aceita", "Aceita"),
              ("recusada", "Recusada"), ("cancelada", "Cancelada")]

    cliente = models.ForeignKey("crm.Cliente", null=True, blank=True, on_delete=models.SET_NULL, related_name="propostas")
    cliente_nome = models.CharField("Nome do cliente (sem cadastro)", max_length=150, blank=True)
    metrica = models.ForeignKey(Metrica, null=True, blank=True, on_delete=models.PROTECT, related_name="propostas",
                                help_text="Métrica vigente na data da proposta; guardada para o histórico.")
    status = models.CharField(max_length=12, choices=STATUS, default="rascunho")
    faturamento_realizado = models.DecimalField("Faturamento realizado (R$)", max_digits=14, decimal_places=2,
                                                null=True, blank=True)
    entrega_status = models.CharField("Entrega", max_length=16, default="nao_iniciada", choices=[
        ("nao_iniciada", "Não iniciada"), ("parcial", "Parcial"), ("entregue", "Entregue"),
        ("nao_aplicavel", "Não se aplica")])
    criada_em = models.DateTimeField(default=timezone.now)
    validade = models.DateField("Válida até", null=True, blank=True)
    forma_pagamento = models.CharField(max_length=60, blank=True)
    observacoes = models.TextField("Observações", blank=True)
    criada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="propostas_criadas")

    class Meta:
        ordering = ["-criada_em"]
        verbose_name = "proposta"
        verbose_name_plural = "propostas"

    def __str__(self):
        return f"Proposta #{self.pk}"

    @property
    def nome_cliente(self):
        if self.cliente_id:
            return self.cliente.nome
        return self.cliente_nome or "Sem cliente vinculado"

    @property
    def total_tabela(self):
        return sum((i.valor_tabela for i in self.itens.all()), D0)

    @property
    def total_final(self):
        return sum((i.preco_final for i in self.itens.all()), D0)

    @property
    def economia_total(self):
        return self.total_tabela - self.total_final


class ItemProposta(models.Model):
    """Veículo de uma proposta. Guarda cópia dos valores do momento: mudanças no estoque não alteram a proposta."""
    proposta = models.ForeignKey(Proposta, on_delete=models.CASCADE, related_name="itens")
    veiculo = models.ForeignKey(Veiculo, on_delete=models.PROTECT, related_name="itens_proposta")
    placa = models.CharField(max_length=10)
    descricao = models.CharField(max_length=200)
    tempo_patio = models.PositiveIntegerField(default=0)
    valor_chamada = models.DecimalField(max_digits=12, decimal_places=2)
    desconto_tecnico = models.DecimalField(max_digits=12, decimal_places=2)
    valor_tabela = models.DecimalField("Chamada com desconto técnico", max_digits=12, decimal_places=2)
    desconto_maximo = models.DecimalField("Máximo permitido (%)", max_digits=6, decimal_places=2)
    desconto_aplicado = models.DecimalField("Desconto aplicado (%)", max_digits=6, decimal_places=2)
    preco_final = models.DecimalField("Preço final", max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["proposta", "veiculo"], name="veiculo_uma_vez_por_proposta")]

    @property
    def economia(self):
        return self.valor_tabela - self.preco_final


# ============================ Avaliação técnica e material do veículo ============================
class ItemAvaliacao(models.Model):
    """Item avaliado no veículo (teto, motor, pneus...). A lista padrão é criada na primeira avaliação."""
    GRUPOS = [("externo", "Externo"), ("pneus", "Pneus e rodas"), ("interno", "Interior"), ("mecanica", "Mecânica e elétrica")]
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
    nome = models.CharField(max_length=80, unique=True)
    grupo = models.CharField(max_length=10, choices=GRUPOS, default="externo")
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["grupo", "ordem", "nome"]

    def __str__(self):
        return self.nome

    @classmethod
    def garantir_padrao(cls):
        for ordem, (grupo, nome) in enumerate(cls.ITENS_PADRAO):
            cls.objects.get_or_create(nome=nome, defaults={"grupo": grupo, "ordem": ordem})


class AvaliacaoItem(models.Model):
    ESTADOS = [("bom", "Bom"), ("regular", "Regular"), ("ruim", "Ruim")]
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="avaliacoes")
    item = models.ForeignKey(ItemAvaliacao, on_delete=models.PROTECT, related_name="avaliacoes")
    estado = models.CharField("Aspecto", max_length=10, choices=ESTADOS, default="bom")
    gasto_previsto = models.DecimalField("Gasto previsto (R$)", max_digits=12, decimal_places=2, default=0,
                                         validators=[MinValueValidator(0)])
    observacao = models.TextField("Observações", blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["item__grupo", "item__ordem", "item__nome"]
        constraints = [models.UniqueConstraint(fields=["veiculo", "item"], name="avaliacao_unica_por_item")]

    def __str__(self):
        return f"{self.veiculo.placa} · {self.item} · {self.get_estado_display()}"


class NotaTecnica(models.Model):
    """Nota de 0 a 10 do veículo. Guarda cada recálculo com a fonte (regras ou IA) e a justificativa."""
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="notas")
    nota = models.DecimalField(max_digits=4, decimal_places=1)
    gasto_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fonte = models.CharField(max_length=10, default="regras")
    justificativa = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-id"]

    @property
    def fonte_legivel(self):
        return "IA" if self.fonte == "ia" else "Regras"


class MidiaVeiculo(models.Model):
    """Foto ou vídeo do veículo (material de apresentação e de inspeção)."""
    TIPOS = [("foto", "Foto"), ("video", "Vídeo")]
    EXTENSOES = {"foto": (".jpg", ".jpeg", ".png", ".webp"), "video": (".mp4", ".mov", ".webm")}
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="midias")
    tipo = models.CharField(max_length=5, choices=TIPOS, default="foto")
    arquivo = models.FileField(upload_to="veiculos/%Y/%m/")
    legenda = models.CharField(max_length=200, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criado_em", "id"]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.veiculo.placa}"

    def clean(self):
        nome = (self.arquivo.name or "").lower() if self.arquivo else ""
        if nome and not nome.endswith(self.EXTENSOES.get(self.tipo, ())):
            raise ValidationError(f"Arquivo não compatível com “{self.get_tipo_display()}”. "
                                  f"Use {', '.join(self.EXTENSOES[self.tipo])}.")


class ParecerLaudo(models.Model):
    """Parecer da IA sobre o laudo em PDF do veículo. São sugestões: só viram avaliação ao serem salvas."""
    veiculo = models.ForeignKey("Veiculo", on_delete=models.CASCADE, related_name="pareceres")
    url = models.URLField(max_length=500)
    parecer = models.TextField()
    sugestoes = models.JSONField(default=list, blank=True)  # [{item, estado, observacao}]
    pontos = models.JSONField(default=list, blank=True)     # [texto]
    nota_sugerida = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em", "-id"]

    def __str__(self):
        return f"Parecer de {self.veiculo.placa} em {self.criado_em:%d/%m/%Y}"


class LaudoArquivo(models.Model):
    """PDF do laudo guardado no veículo. Vem do download do link ou de envio manual; as análises usam este arquivo."""

    ORIGENS = [("download", "Baixado do link"), ("upload", "Enviado manualmente")]
    veiculo = models.OneToOneField("Veiculo", on_delete=models.CASCADE, related_name="laudo_arquivo")
    arquivo = models.FileField(upload_to="laudos/%Y/%m/")
    origem = models.CharField(max_length=10, choices=ORIGENS)
    url = models.URLField(max_length=500, blank=True)
    tamanho = models.PositiveIntegerField(default=0)
    atualizado_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Laudo de {self.veiculo.placa} ({self.get_origem_display()})"
