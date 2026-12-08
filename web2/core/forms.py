from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from palestrante.models import Palestrante
from participante.models import Usuario

from .roles import ROLE_CHOICES, ROLE_PALESTRANTE, ROLE_PARTICIPANTE

User = get_user_model()


class CadastroContaForm(UserCreationForm):
    email = forms.EmailField(
        label='E-mail',
        max_length=140,
        required=True,
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'seuemail@exemplo.com',
                'autocomplete': 'email',
            }
        ),
    )
    tipo_conta = forms.ChoiceField(
        label='Tipo de conta',
        choices=ROLE_CHOICES,
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'tipo_conta')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Usuário'
        self.fields['username'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Nome de usuário',
                'autocomplete': 'username',
            }
        )
        self.fields['password1'].label = 'Senha'
        self.fields['password1'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Crie uma senha segura',
                'autocomplete': 'new-password',
            }
        )
        self.fields['password2'].label = 'Confirmar senha'
        self.fields['password2'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': 'Repita a senha',
                'autocomplete': 'new-password',
            }
        )

    def full_clean(self):
        super().full_clean()
        for field_name in self._errors:
            if field_name in self.fields:
                existing = self.fields[field_name].widget.attrs.get('class', '')
                if 'is-invalid' not in existing.split():
                    self.fields[field_name].widget.attrs['class'] = (
                        f'{existing} is-invalid'.strip()
                    )

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            raise forms.ValidationError('Informe um endereço de e-mail válido.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Já existe uma conta cadastrada com este e-mail.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        tipo_conta = cleaned_data.get('tipo_conta')

        if email and tipo_conta == ROLE_PARTICIPANTE:
            if Usuario.objects.filter(email__iexact=email).exists():
                self.add_error(
                    'email',
                    'Já existe um participante cadastrado com este e-mail.',
                )
        elif email and tipo_conta == ROLE_PALESTRANTE:
            if Palestrante.objects.filter(email__iexact=email).exists():
                self.add_error(
                    'email',
                    'Já existe um palestrante cadastrado com este e-mail.',
                )

        return cleaned_data
