from django.db import models


class Cliente(models.Model):
    """Cliente do negócio. O vínculo com propostas é opcional: uma proposta pode existir sem cliente cadastrado."""

    nome = models.CharField("Nome / razão social", max_length=150)
    documento = models.CharField("CNPJ / CPF", max_length=18, blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    observacoes = models.TextField("Observações", blank=True)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return self.nome
