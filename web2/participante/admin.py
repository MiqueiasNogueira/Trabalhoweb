from django import forms
from django.contrib import admin
from django.contrib.auth.hashers import make_password

from .models import Participante, Usuario, is_password_hashed


class UsuarioAdminForm(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = '__all__'
        widgets = {
            'senha': forms.PasswordInput(
                render_value=False,
                attrs={'autocomplete': 'new-password'},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['senha'].required = False
            self.fields['senha'].help_text = (
                'Deixe em branco para manter a senha atual (armazenada com hash seguro).'
            )
        else:
            self.fields['senha'].help_text = 'A senha será armazenada com hash seguro.'

    def clean_senha(self):
        senha = self.cleaned_data.get('senha')
        if not senha:
            if self.instance and self.instance.pk:
                return self.instance.senha
            raise forms.ValidationError('Informe uma senha.')
        if not senha.strip():
            raise forms.ValidationError('Informe uma senha válida.')
        if not is_password_hashed(senha):
            return make_password(senha)
        return senha


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    form = UsuarioAdminForm
    list_display = ('id', 'nome', 'matricula', 'email', 'cpf')
    search_fields = ('nome', 'matricula', 'email', 'cpf')
    ordering = ('nome',)

    def save_model(self, request, obj, form, change):
        if obj.senha and not is_password_hashed(obj.senha):
            obj.senha = make_password(obj.senha)
        super().save_model(request, obj, form, change)


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ('id', 'matricula', 'evento', 'status')
    list_filter = ('status', 'evento')
    search_fields = ('matricula__nome', 'matricula__matricula', 'evento__titulo')
    ordering = ('-id',)
