# La revisió manual passa a tenir una puntuació per a cada mètrica (fidelitat i rellevància),
# per poder-la comparar amb la del jutge. La taula era buida quan es va fer el canvi.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("experiments", "0002_execucio_tokens_pensament_i_commit"),
    ]

    operations = [
        migrations.RemoveField(model_name="revisiomanual", name="puntuacio_manual"),
        migrations.AddField(
            model_name="revisiomanual", name="fidelitat_manual",
            field=models.FloatField(default=0, help_text="Proporció d'afirmacions sostingudes pel context (0-1)"),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="revisiomanual", name="rellevancia_manual",
            field=models.FloatField(default=0, help_text="Rellevància normalitzada (0-1) a partir d'una escala d'1 a 5"),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="revisiomanual", name="coincideix_amb_jutge",
            field=models.BooleanField(help_text="Les dues mètriques difereixen com a màxim 0,25 de les del jutge"),
        ),
    ]
