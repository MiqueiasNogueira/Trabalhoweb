import re

from django.contrib.auth.hashers import identify_hasher, make_password
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

from eventos.models import Evento


CPF_PATTERN = re.compile(r'^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$')

cpf_validator = RegexValidator(
    regex=CPF_PATTERN,
    message='Informe um CPF válido com 11 dígitos (ex.: 000.000.000-00).',
)

matricula_validator = RegexValidator(
    regex=r'^[A-Za-z0-9._-]+$',
    message='A matrícula deve conter apenas letras, números ou os caracteres ., _ e -.',
)


def is_password_hashed(value):
    if not value:
        return False
    try:
        identify_hasher(value)
        return True
    except ValueError:
        return False


def format_cpf(value):
    cleaned = (value or '').strip()
    if CPF_PATTERN.match(cleaned):
        digits = re.sub(r'\D', '', cleaned)
        return f'{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}'
    return cleaned


class Usuario(models.Model):
    id = models.AutoField(primary_key=True)
    cpf = models.CharField(
        'CPF',
        max_length=255,
        unique=True,
        validators=[cpf_validator],
    )
    matricula = models.CharField(
        'Matrícula',
        max_length=16,
        unique=True,
        validators=[matricula_validator],
    )
    email = models.EmailField('E-mail', max_length=140, unique=True)
    senha = models.CharField('Senha', max_length=256)
    nome = models.CharField('Nome', max_length=100)

    class Meta:
        verbose_name = 'Usuário'
        verbose_name_plural = 'Usuários'
        ordering = ['nome']

    def __str__(self):
        return f'{self.nome} ({self.matricula})'

    def clean(self):
        super().clean()
        if self.nome:
            self.nome = self.nome.strip()
        if self.matricula:
            self.matricula = self.matricula.strip()
        if self.email:
            self.email = self.email.strip().lower()
        if self.cpf:
            self.cpf = format_cpf(self.cpf)

    def save(self, *args, **kwargs):
        if self.nome:
            self.nome = self.nome.strip()
        if self.matricula:
            self.matricula = self.matricula.strip()
        if self.email:
            self.email = self.email.strip().lower()
        if self.cpf:
            self.cpf = format_cpf(self.cpf)
        if self.senha and not is_password_hashed(self.senha):
            self.senha = make_password(self.senha)
        super().save(*args, **kwargs)


class Participante(models.Model):
    STATUS_EM_BREVE = 'em_breve'
    STATUS_CONFIRMADO = 'confirmado'
    STATUS_CANCELADO = 'cancelado'

    STATUS_CHOICES = [
        (STATUS_EM_BREVE, 'Em breve'),
        (STATUS_CONFIRMADO, 'Confirmado'),
        (STATUS_CANCELADO, 'Cancelado'),
    ]

    id = models.AutoField(primary_key=True)
    evento = models.ForeignKey(
        'eventos.Evento',
        on_delete=models.CASCADE,
        related_name='participantes',
        verbose_name='Evento',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_EM_BREVE,
    )
    matricula = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='participacoes',
    )

    class Meta:
        verbose_name = 'Participante'
        verbose_name_plural = 'Participantes'
        ordering = ['-id']
        constraints = [
            models.UniqueConstraint(
                fields=['matricula', 'evento'],
                name='participante_usuario_evento_unico',
                violation_error_message='Este participante já está inscrito neste evento.',
            ),
        ]

    def __str__(self):
        return f'{self.matricula.nome} - {self.evento.titulo} ({self.get_status_display()})'

    def clean(self):
        super().clean()
        errors = {}

        if self.evento_id:
            original = None
            if self.pk:
                original = (
                    Participante.objects.filter(pk=self.pk)
                    .only('evento_id', 'status')
                    .first()
                )

            is_new_or_reactivating = (
                original is None
                or original.evento_id != self.evento_id
                or (
                    original.status == self.STATUS_CANCELADO
                    and self.status != self.STATUS_CANCELADO
                )
            )

            if is_new_or_reactivating:
                if self.evento.status == Evento.Status.CANCELADO:
                    errors['evento'] = 'Não é possível realizar inscrições em um evento cancelado.'
                elif self.evento.status == Evento.Status.ENCERRADO:
                    errors['evento'] = 'Não é possível realizar inscrições em um evento encerrado.'
                elif self.status != self.STATUS_CANCELADO:
                    ocupadas = (
                        Participante.objects.filter(evento_id=self.evento_id)
                        .exclude(status=self.STATUS_CANCELADO)
                        .exclude(pk=self.pk)
                        .count()
                    )
                    if ocupadas >= self.evento.vagas:
                        errors['evento'] = (
                            f'Não há vagas disponíveis para o evento "{self.evento.titulo}" '
                            f'(limite de {self.evento.vagas} vaga(s) atingido).'
                        )

        if errors:
            raise ValidationError(errors)
