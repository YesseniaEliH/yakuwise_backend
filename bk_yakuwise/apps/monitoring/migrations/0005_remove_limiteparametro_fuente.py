from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [('monitoring', '0004_fuente_a_norma')]

    operations = [migrations.RemoveField(model_name='limiteparametro', name='fuente')]
