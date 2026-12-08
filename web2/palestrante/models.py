from django.core.exceptions import ValidationError
from django.db import models


class Palestrante(models.Model):
    id = models.AutoField(primary_key=True)
    nome = models.CharField('Nome', max_length=150)
    email = models.EmailField('E-mail', max_length=254, unique=True)
    telefone = models.CharField('Telefone', max_length=20, blank=True)
    especialidade = models.CharField('Especialidade', max_length=120)
    instituicao = models.CharField('Instituição', max_length=150, blank=True)
    biografia = models.TextField('Biografia', blank=True)

    class Meta:
        ordering = ['nome', 'id']
        verbose_name = 'Palestrante'
        verbose_name_plural = 'Palestrantes'

    def __str__(self):
        return self.nome

    @property
    def iniciais(self):
        partes = [parte[0].upper() for parte in self.nome.split() if parte]
        if not partes:
            return 'P'
        if len(partes) == 1:
            return partes[0]
        return f'{partes[0]}{partes[-1]}'


class Atividade(models.Model):
    TIPOS = [
        ('palestra', 'Palestra'),
        ('minicurso', 'Minicurso'),
        ('workshop', 'Workshop'),
        ('outro', 'Outro'),
    ]

    id = models.AutoField(primary_key=True)
    evento = models.ForeignKey(
        'eventos.Evento',
        on_delete=models.PROTECT,
        related_name='atividades',
        verbose_name='Evento',
    )
    titulo = models.CharField('Título', max_length=150)
    descricao = models.TextField('Descrição', blank=True)
    tipo = models.CharField('Tipo', max_length=20, choices=TIPOS, default='palestra')
    inicio = models.DateTimeField('Início')
    fim = models.DateTimeField('Término')
    palestrantes = models.ManyToManyField(
        to='Palestrante',
        through='AtividadePalestrante',
        related_name='atividades',
        verbose_name='Palestrantes',
    )

    class Meta:
        ordering = ['inicio', 'id']
        verbose_name = 'Atividade'
        verbose_name_plural = 'Atividades'

    def __str__(self):
        return self.titulo

    def clean(self):
        super().clean()
        if self.inicio and self.fim and self.fim <= self.inicio:
            raise ValidationError(
                {'fim': 'A data/hora de término deve ser posterior à data/hora de início.'}
            )


class AtividadePalestrante(models.Model):
    id = models.AutoField(primary_key=True)
    atividade = models.ForeignKey(
        'Atividade',
        on_delete=models.CASCADE,
        related_name='vinculos_palestrantes',
        verbose_name='Atividade',
    )
    palestrante = models.ForeignKey(
        'Palestrante',
        on_delete=models.PROTECT,
        related_name='vinculos_atividades',
        verbose_name='Palestrante',
    )

    class Meta:
        ordering = ['id']
        verbose_name = 'Vínculo Atividade-Palestrante'
        verbose_name_plural = 'Vínculos Atividade-Palestrante'
        constraints = [
            models.UniqueConstraint(
                fields=['atividade', 'palestrante'],
                name='programacao_atividade_palestrante_unico',
            ),
        ]

    def __str__(self):
        return f'Atividade #{self.atividade_id} - Palestrante #{self.palestrante_id}'


class Patrocinador(models.Model):
    id = models.AutoField(primary_key=True)
    nome = models.CharField('Nome', max_length=150)
    email = models.EmailField('E-mail', max_length=254, blank=True)
    telefone = models.CharField('Telefone', max_length=20, blank=True)
    site = models.URLField('Site', max_length=200, blank=True)
    descricao = models.TextField('Descrição', blank=True)

    class Meta:
        ordering = ['nome', 'id']
        verbose_name = 'Patrocinador'
        verbose_name_plural = 'Patrocinadores'

    def __str__(self):
        return self.nome


class Patrocinio(models.Model):
    id = models.AutoField(primary_key=True)
    patrocinador = models.ForeignKey(
        'Patrocinador',
        on_delete=models.CASCADE,
        related_name='patrocinios',
        verbose_name='Patrocinador',
    )
    evento = models.ForeignKey(
        'eventos.Evento',
        on_delete=models.CASCADE,
        related_name='patrocinios',
        verbose_name='Evento',
    )

    class Meta:
        ordering = ['id']
        verbose_name = 'Patrocínio'
        verbose_name_plural = 'Patrocínios'
        constraints = [
            models.UniqueConstraint(
                fields=['patrocinador', 'evento'],
                name='programacao_patrocinio_evento_unico',
            ),
        ]

    def __str__(self):
        return f'{self.patrocinador} - {self.evento}'
