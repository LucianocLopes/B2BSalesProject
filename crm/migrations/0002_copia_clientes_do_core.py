from django.db import migrations


def copiar_clientes(apps, schema_editor):
    """Copia os Cliente do app core para Empresa, mantendo o mesmo id (propostas continuam ligadas)."""
    try:
        Cliente = apps.get_model("core", "Cliente")
    except LookupError:
        return
    Empresa = apps.get_model("crm", "Empresa")
    for c in Cliente.objects.all().iterator():
        Empresa.objects.update_or_create(pk=c.pk, defaults={
            "nome": c.nome, "documento": c.documento, "telefone_comercial": c.telefone,
            "email": c.email, "objecao": c.observacoes, "ativo": c.ativo, "criado_em": c.criado_em,
        })


class Migration(migrations.Migration):
    dependencies = [
        ("crm", "0001_inicial"),
        ("core", "0001_lotes_propostas_cliente"),
    ]
    operations = [migrations.RunPython(copiar_clientes, migrations.RunPython.noop)]
