from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_lotes_propostas_cliente"),
        ("crm", "0002_copia_clientes_do_core"),
        ("stok", "0006_proposta_cliente_crm"),
    ]
    operations = [migrations.DeleteModel(name="Cliente")]
