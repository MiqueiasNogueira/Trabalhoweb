from django import forms
from django.db.models import Q

from .models import CategoriaEvento, Evento, Local


class _BootstrapFormMixin:
    """Aplica classes de erro de validação nos widgets após full_clean()."""

    def full_clean(self):
        super().full_clean()
        for field_name in self._errors:
            if field_name in self.fields:
                existing = self.fields[field_name].widget.attrs.get('class', '')
                if 'is-invalid' not in existing:
                    self.fields[field_name].widget.attrs['class'] = f'{existing} is-invalid'.strip()


class CategoriaEventoForm(_BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CategoriaEvento
        fields = ['nome', 'descricao', 'ativo']
        widgets = {
            'nome': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Ex.: Simpósio, Workshop, Palestra',
                }
            ),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Descreva brevemente o propósito desta categoria...',
                }
            ),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class LocalForm(_BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Local
        fields = ['nome', 'endereco', 'capacidade_maxima', 'descricao', 'ativo']
        widgets = {
            'nome': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Ex.: Auditório Central, Laboratório 04',
                }
            ),
            'endereco': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Ex.: Bloco A, 2º andar — Campus Principal',
                }
            ),
            'capacidade_maxima': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'min': 1,
                    'placeholder': 'Número máximo de pessoas',
                }
            ),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Informações sobre recursos, acessibilidade ou observações do local...',
                }
            ),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class EventoForm(_BootstrapFormMixin, forms.ModelForm):
    DATETIME_INPUT_FORMATS = [
        '%Y-%m-%dT%H:%M',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d %H:%M:%S',
    ]

    class Meta:
        model = Evento
        fields = [
            'titulo',
            'descricao',
            'categoria',
            'local',
            'data_inicio',
            'data_fim',
            'vagas',
            'status',
        ]
        widgets = {
            'titulo': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Ex.: Semana Acadêmica de Computação 2026',
                }
            ),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Detalhes, objetivos e público-alvo do evento...',
                }
            ),
            'categoria': forms.Select(attrs={'class': 'form-select'}),
            'local': forms.Select(attrs={'class': 'form-select'}),
            'data_inicio': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M',
                attrs={'type': 'datetime-local', 'class': 'form-control'},
            ),
            'data_fim': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M',
                attrs={'type': 'datetime-local', 'class': 'form-control'},
            ),
            'vagas': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'min': 1,
                    'placeholder': 'Quantidade de vagas disponíveis',
                }
            ),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data_inicio'].input_formats = self.DATETIME_INPUT_FORMATS
        self.fields['data_fim'].input_formats = self.DATETIME_INPUT_FORMATS
        self.fields['categoria'].empty_label = 'Selecione uma categoria'
        self.fields['local'].empty_label = 'Selecione um local'

        categoria_qs = CategoriaEvento.objects.filter(ativo=True)
        local_qs = Local.objects.filter(ativo=True)
        if self.instance and self.instance.pk:
            if self.instance.categoria_id:
                categoria_qs = CategoriaEvento.objects.filter(
                    Q(ativo=True) | Q(pk=self.instance.categoria_id)
                )
            if self.instance.local_id:
                local_qs = Local.objects.filter(
                    Q(ativo=True) | Q(pk=self.instance.local_id)
                )
        self.fields['categoria'].queryset = categoria_qs.order_by('nome')
        self.fields['local'].queryset = local_qs.order_by('nome')
