from django.db import migrations, models
import django.db.models.deletion
from django.db.models import F


def apontar_para_empresa(apps, schema_editor):
    Proposta = apps.get_model("stok", "Proposta")
    Proposta.objects.update(cliente_empresa_id=F("cliente_id"))  # ids preservados na cópia


class Migration(migrations.Migration):
    dependencies = [
        ("stok", "0005_parecer_laudo"),
        ("crm", "0002_copia_clientes_do_core"),
    ]
    operations = [
        migrations.AddField(
            model_name="proposta", name="cliente_empresa",
            field=models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="propostas_tmp", to="crm.empresa"),
        ),
        migrations.RunPython(apontar_para_empresa, migrations.RunPython.noop),
        migrations.RemoveField(model_name="proposta", name="cliente"),
        migrations.RenameField(model_name="proposta", old_name="cliente_empresa", new_name="cliente"),
        migrations.AlterField(
            model_name="proposta", name="cliente",
            field=models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="propostas", to="crm.empresa"),
        ),
    ]
