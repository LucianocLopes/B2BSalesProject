from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

TEMPO_CACHE = 300  # segundos


class PreferenciaUsuario(models.Model):
    """Preferências pessoais de visualização e de trabalho de cada usuário."""
    TEMAS = [("sistema", "Seguir o aparelho"), ("claro", "Claro"), ("escuro", "Escuro")]
    CORES = [("indigo", "Índigo"), ("esmeralda", "Esmeralda"), ("azul", "Azul"), ("rosa", "Rosa"), ("ambar", "Âmbar")]
    ITENS_POR_PAGINA = [(10, "10"), (20, "20"), (30, "30"), (40, "40"), (50, "50"), (100, "100")]

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preferencias")
    tema = models.CharField("Tema", max_length=10, choices=TEMAS, default="sistema")
    cor_destaque = models.CharField("Cor de destaque", max_length=12, choices=CORES, default="indigo")
    itens_por_pagina = models.PositiveSmallIntegerField("Itens por página", choices=ITENS_POR_PAGINA, default=20)
    desconto_adicional_padrao = models.DecimalField(
        "Desconto adicional padrão (%)", max_digits=5, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Sugerido ao vendedor nas negociações; nunca passa do máximo da métrica.")
    compacto = models.BooleanField("Tabelas compactas", default=False)

    class Meta:
        verbose_name = "preferência do usuário"
        verbose_name_plural = "preferências dos usuários"

    def __str__(self):
        return f"Preferências de {self.usuario}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete(chave_cache_preferencias(self.usuario_id))

    def delete(self, *args, **kwargs):
        cache.delete(chave_cache_preferencias(self.usuario_id))
        return super().delete(*args, **kwargs)


def chave_cache_preferencias(usuario_id):
    return f"configuracoes:preferencias:{usuario_id}"


def preferencias_de(usuario):
    """Preferências do usuário, com cache. Visitante ou usuário sem registro recebe os valores padrão."""
    if usuario is None or not usuario.is_authenticated:
        return PreferenciaUsuario()  # instância não salva: apenas os padrões
    chave = chave_cache_preferencias(usuario.pk)
    pref = cache.get(chave)
    if pref is None:
        pref, _ = PreferenciaUsuario.objects.get_or_create(usuario=usuario)
        cache.set(chave, pref, TEMPO_CACHE)
    return pref


class ParametroGlobal(models.Model):
    """Parâmetro do sistema editável pela coordenação, sem precisar mudar código."""
    chave = models.CharField(max_length=60, unique=True)
    valor = models.CharField(max_length=200)
    descricao = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["chave"]
        verbose_name = "parâmetro global"
        verbose_name_plural = "parâmetros globais"

    def __str__(self):
        return f"{self.chave} = {self.valor}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete(chave_cache_parametro(self.chave))


PARAMETROS_PADRAO = {
    "dias_alerta_contato": ("25", "Dias sem contato a partir dos quais o cliente entra na fila de ligação."),
    "dias_max_sem_contato": ("30", "Limite de dias sem interação com um cliente."),
}


def chave_cache_parametro(chave):
    return f"configuracoes:parametro:{chave}"


def parametro(chave, padrao=None):
    """Valor de um parâmetro global, com cache. Se não existir, usa o padrão cadastrado."""
    cache_chave = chave_cache_parametro(chave)
    valor = cache.get(cache_chave)
    if valor is None:
        obj = ParametroGlobal.objects.filter(chave=chave).first()
        valor = obj.valor if obj else (padrao if padrao is not None else PARAMETROS_PADRAO.get(chave, ("",))[0])
        cache.set(cache_chave, valor, TEMPO_CACHE)
    return valor
