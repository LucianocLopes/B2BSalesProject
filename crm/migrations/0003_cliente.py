import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Renomeia o modelo do CRM de Empresa para Cliente (Empresa continua no stok, como proprietário do veículo)."""

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("crm", "0002_copia_clientes_do_core"),
    ]
    operations = [
        migrations.RenameModel(old_name="Empresa", new_name="Cliente"),
        migrations.RenameField(model_name="interacao", old_name="empresa", new_name="cliente"),
        migrations.AlterModelOptions(
            name="cliente",
            options={"ordering": ["nome"], "verbose_name": "cliente", "verbose_name_plural": "clientes"},
        ),
        migrations.AlterField(
            model_name="cliente", name="responsavel",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="clientes_prospectados", to=settings.AUTH_USER_MODEL),
        ),
    ]
