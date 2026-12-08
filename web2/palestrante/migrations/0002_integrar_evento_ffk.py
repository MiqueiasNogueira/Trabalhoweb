import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('eventos', '0001_initial'),
        ('palestrante', '0001_initial'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='patrocinio',
            name='programacao_patrocinio_evento_unico',
        ),
        migrations.RemoveField(
            model_name='atividade',
            name='evento_id',
        ),
        migrations.RemoveField(
            model_name='patrocinio',
            name='evento_id',
        ),
        migrations.AddField(
            model_name='atividade',
            name='evento',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='atividades',
                to='eventos.evento',
                verbose_name='Evento',
            ),
        ),
        migrations.AddField(
            model_name='patrocinio',
            name='evento',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='patrocinios',
                to='eventos.evento',
                verbose_name='Evento',
            ),
        ),
        migrations.AddConstraint(
            model_name='patrocinio',
            constraint=models.UniqueConstraint(
                fields=('patrocinador', 'evento'),
                name='programacao_patrocinio_evento_unico',
            ),
        ),
    ]
