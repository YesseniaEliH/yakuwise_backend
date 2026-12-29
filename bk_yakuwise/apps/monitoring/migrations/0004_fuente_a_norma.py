from django.db import migrations

NORMAS = [
    ('ECA', 'DS N° 004-2017-MINAM', 'Estándares de Calidad Ambiental para agua'),
    (
        'LMP',
        'DS N° 003-2010-MINAM',
        'Límites Máximos Permisibles para efluentes de PTAR domésticas o municipales',
    ),
]


def fuente_a_norma(apps, schema_editor):
    Norma = apps.get_model('monitoring', 'Norma')
    LimiteParametro = apps.get_model('monitoring', 'LimiteParametro')
    for codigo, nombre, descripcion in NORMAS:
        norma = Norma.objects.create(
            abreviatura=codigo, nombre_norma=nombre, descripcion=descripcion
        )
        LimiteParametro.objects.filter(fuente=codigo).update(id_norma=norma)


class Migration(migrations.Migration):

    dependencies = [('monitoring', '0003_norma_limiteparametro_id_norma')]

    operations = [migrations.RunPython(fuente_a_norma)]
