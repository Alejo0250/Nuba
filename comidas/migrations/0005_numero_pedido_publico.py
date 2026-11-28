from django.db import migrations, models


def asignar_numeros_existentes(apps, schema_editor):
    Pedido = apps.get_model("comidas", "Pedido")
    for pedido in Pedido.objects.all().iterator():
        pedido.numero_pedido = pedido.pk
        pedido.save(update_fields=["numero_pedido"])


class Migration(migrations.Migration):
    dependencies = [
        ("comidas", "0004_alter_pedido_estado_pago"),
    ]

    operations = [
        migrations.AddField(
            model_name="pedido",
            name="numero_pedido",
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.RunPython(asignar_numeros_existentes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="pedido",
            name="numero_pedido",
            field=models.PositiveIntegerField(),
        ),
        migrations.AddConstraint(
            model_name="pedido",
            constraint=models.UniqueConstraint(
                fields=("usuario", "numero_pedido"),
                name="pedido_numero_usuario_unico",
            ),
        ),
    ]
