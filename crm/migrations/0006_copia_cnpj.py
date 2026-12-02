from django.db import migrations


def copiar_documento_para_cnpj(apps, schema_editor):
    """O campo documento (legado) passa a ser cnpj; mantém o que já estava cadastrado."""
    Cliente = apps.get_model("crm", "Cliente")
    for c in Cliente.objects.exclude(documento="").filter(cnpj=""):
        c.cnpj = c.documento
        c.save(update_fields=["cnpj"])


class Migration(migrations.Migration):
    dependencies = [("crm", "0005_cliente_completo")]
    operations = [migrations.RunPython(copiar_documento_para_cnpj, migrations.RunPython.noop)]
