from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("comidas", "0005_numero_pedido_publico"),
    ]

    operations = [
        migrations.AddField(
            model_name="pedido",
            name="clave_borrador",
            field=models.CharField(blank=True, max_length=32, null=True, unique=True),
        ),
    ]
