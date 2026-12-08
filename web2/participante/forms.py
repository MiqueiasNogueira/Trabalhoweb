from django import forms
from django.contrib.auth.hashers import make_password
from django.core.validators import EmailValidator
from django.db.models import Q

from eventos.models import Evento

from .models import Participante, Usuario, format_cpf, is_password_hashed


class _InvalidClassMixin:
    """Adiciona a classe CSS 'is-invalid' aos campos com erros após validação."""

    def full_clean(self):
        super().full_clean()
        for field_name in self._errors:
            if field_name in self.fields:
                existing = self.fields[field_name].widget.attrs.get('class', '')
                if 'is-invalid' not in existing.split():
                    self.fields[field_name].widget.attrs['class'] = f'{existing} is-invalid'.strip()


class ParticipanteForm(_InvalidClassMixin, forms.ModelForm):
    class Meta:
        model = Participante
        fields = ['matricula', 'evento', 'status']
        labels = {
            'matricula': 'Participante (Usuário / Matrícula)',
            'evento': 'Evento',
            'status': 'Status da Inscrição',
        }
        widgets = {
            'matricula': forms.Select(attrs={'class': 'form-select'}),
            'evento': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['matricula'].empty_label = 'Selecione um usuário cadastrado'
        eventos_qs = Evento.objects.exclude(
            status__in=[Evento.Status.CANCELADO, Evento.Status.ENCERRADO]
        )
        if self.instance and self.instance.pk and self.instance.evento_id:
            eventos_qs = Evento.objects.filter(
                ~Q(status__in=[Evento.Status.CANCELADO, Evento.Status.ENCERRADO])
                | Q(pk=self.instance.evento_id)
            )
        self.fields['evento'].queryset = eventos_qs.order_by('data_inicio', 'titulo')
        self.fields['evento'].empty_label = 'Selecione um evento'
        self.fields['evento'].required = True


class UsuarioForm(_InvalidClassMixin, forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ['nome', 'matricula', 'cpf', 'email', 'senha']
        labels = {
            'nome': 'Nome Completo',
            'matricula': 'Matrícula',
            'cpf': 'CPF',
            'email': 'E-mail',
            'senha': 'Senha',
        }
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nome completo'}),
            'matricula': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 20260001'}),
            'cpf': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '000.000.000-00'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'usuario@exemplo.com'}),
            'senha': forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Defina uma senha'}),
        }

    def clean_nome(self):
        nome = (self.cleaned_data.get('nome') or '').strip()
        if not nome:
            raise forms.ValidationError('Informe o nome completo.')
        return nome

    def clean_matricula(self):
        matricula = (self.cleaned_data.get('matricula') or '').strip()
        if not matricula:
            raise forms.ValidationError('Informe a matrícula.')
        return matricula

    def clean_cpf(self):
        return format_cpf(self.cleaned_data.get('cpf'))

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        validator = EmailValidator(message='Informe um endereço de e-mail válido.')
        validator(email)
        return email

    def clean_senha(self):
        senha = self.cleaned_data.get('senha') or ''
        if not senha.strip():
            raise forms.ValidationError('Informe uma senha válida.')
        return senha

    def save(self, commit=True):
        usuario = super().save(commit=False)
        senha = self.cleaned_data['senha']
        if senha and not is_password_hashed(senha):
            usuario.senha = make_password(senha)
        if commit:
            usuario.save()
        return usuario


class FiltroInscricaoForm(forms.Form):
    evento = forms.ModelChoiceField(
        queryset=Evento.objects.all().order_by('data_inicio', 'titulo'),
        required=False,
        label='Evento',
        empty_label='Todos os eventos',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    matricula = forms.CharField(
        required=False,
        max_length=100,
        label='Matrícula ou Nome',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Buscar por matrícula ou nome',
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label='Status',
        choices=[('', 'Todos os status')] + list(Participante.STATUS_CHOICES),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['evento'].queryset = Evento.objects.all().order_by('data_inicio', 'titulo')
