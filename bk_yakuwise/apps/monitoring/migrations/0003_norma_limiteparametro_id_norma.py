import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('monitoring', '0002_parametropuntomuestreo_uq_parametro_punto_horario'),
    ]

    operations = [
        migrations.CreateModel(
            name='Norma',
            fields=[
                ('id_norma', models.AutoField(primary_key=True, serialize=False)),
                ('nombre_norma', models.CharField(max_length=150)),
                ('abreviatura', models.CharField(max_length=20)),
                ('descripcion', models.TextField(blank=True)),
                ('estado', models.BooleanField(default=True)),
            ],
            options={
                'verbose_name': 'Norma',
                'verbose_name_plural': 'Normas',
                'db_table': 'norma',
                'ordering': ['id_norma'],
            },
        ),
        migrations.AddField(
            model_name='limiteparametro',
            name='id_norma',
            field=models.ForeignKey(
                blank=True,
                db_column='id_norma',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='limites',
                to='monitoring.norma',
            ),
        ),
    ]
