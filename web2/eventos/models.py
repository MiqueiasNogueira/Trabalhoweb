from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class CategoriaEvento(models.Model):
    id = models.AutoField(primary_key=True)
    nome = models.CharField('Nome', max_length=100, unique=True)
    descricao = models.TextField('Descrição', blank=True)
    ativo = models.BooleanField('Ativo', default=True)
    criado_em = models.DateTimeField('Criado em', auto_now_add=True)
    atualizado_em = models.DateTimeField('Atualizado em', auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Categoria de Evento'
        verbose_name_plural = 'Categorias de Evento'

    def __str__(self):
        return self.nome


class Local(models.Model):
    id = models.AutoField(primary_key=True)
    nome = models.CharField('Nome', max_length=120)
    endereco = models.CharField('Endereço', max_length=255)
    capacidade_maxima = models.PositiveIntegerField(
        'Capacidade máxima',
        default=1,
        validators=[MinValueValidator(1)],
    )
    descricao = models.TextField('Descrição', blank=True)
    ativo = models.BooleanField('Ativo', default=True)
    criado_em = models.DateTimeField('Criado em', auto_now_add=True)
    atualizado_em = models.DateTimeField('Atualizado em', auto_now=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Local'
        verbose_name_plural = 'Locais'

    def __str__(self):
        return self.nome

    def clean(self):
        super().clean()
        if self.pk and self.capacidade_maxima is not None:
            maior_vagas = (
                self.eventos.order_by('-vagas')
                .values_list('vagas', flat=True)
                .first()
            )
            if maior_vagas is not None and self.capacidade_maxima < maior_vagas:
                raise ValidationError(
                    {
                        'capacidade_maxima': (
                            f'A capacidade máxima ({self.capacidade_maxima}) não pode ser menor que o '
                            f'número de vagas ({maior_vagas}) de eventos já associados a este local.'
                        )
                    }
                )


class Evento(models.Model):
    class Status(models.TextChoices):
        PLANEJADO = 'planejado', 'Planejado'
        EM_ANDAMENTO = 'em_andamento', 'Em andamento'
        ENCERRADO = 'encerrado', 'Encerrado'
        CANCELADO = 'cancelado', 'Cancelado'

    id = models.AutoField(primary_key=True)
    titulo = models.CharField('Título', max_length=150)
    descricao = models.TextField('Descrição', blank=True)
    categoria = models.ForeignKey(
        'CategoriaEvento',
        on_delete=models.PROTECT,
        related_name='eventos',
        verbose_name='Categoria',
    )
    local = models.ForeignKey(
        'Local',
        on_delete=models.PROTECT,
        related_name='eventos',
        verbose_name='Local',
    )
    data_inicio = models.DateTimeField('Data e hora de início')
    data_fim = models.DateTimeField('Data e hora de término')
    vagas = models.PositiveIntegerField(
        'Vagas',
        default=1,
        validators=[MinValueValidator(1)],
    )
    status = models.CharField(
        'Status',
        max_length=20,
        choices=Status.choices,
        default=Status.PLANEJADO,
    )
    criado_em = models.DateTimeField('Criado em', auto_now_add=True)
    atualizado_em = models.DateTimeField('Atualizado em', auto_now=True)

    class Meta:
        ordering = ['data_inicio']
        verbose_name = 'Evento'
        verbose_name_plural = 'Eventos'

    def __str__(self):
        return self.titulo

    def clean(self):
        super().clean()
        errors = {}

        if self.data_inicio and self.data_fim and self.data_fim <= self.data_inicio:
            errors['data_fim'] = 'A data de término deve ser posterior à data de início.'

        if self.local_id and self.vagas is not None:
            if self.vagas > self.local.capacidade_maxima:
                errors['vagas'] = (
                    f'O número de vagas ({self.vagas}) não pode exceder a '
                    f'capacidade máxima do local ({self.local.capacidade_maxima}).'
                )

        original = None
        if self.pk:
            original = (
                Evento.objects.filter(pk=self.pk)
                .only('categoria_id', 'local_id')
                .first()
            )

        if self.categoria_id and not self.categoria.ativo:
            if original is None or original.categoria_id != self.categoria_id:
                errors['categoria'] = 'Não é possível selecionar uma categoria inativa.'

        if self.local_id and not self.local.ativo:
            if original is None or original.local_id != self.local_id:
                errors['local'] = 'Não é possível selecionar um local inativo.'

        if errors:
            raise ValidationError(errors)
