import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('eventos', '0001_initial'),
        ('participante', '0001_initial'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='participante',
            name='evento_id',
        ),
        migrations.AddField(
            model_name='participante',
            name='evento',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='participantes',
                to='eventos.evento',
                verbose_name='Evento',
            ),
        ),
    ]
