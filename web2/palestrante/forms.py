from django import forms
from django.db import transaction
from django.utils import timezone

from eventos.models import Evento

from .models import Atividade, Palestrante, Patrocinador, Patrocinio


class _InvalidClassMixin:
    """Adiciona a classe CSS 'is-invalid' aos campos com erros após validação."""

    def full_clean(self):
        super().full_clean()
        for field_name in self.errors:
            if field_name in self.fields:
                widget = self.fields[field_name].widget
                css_class = widget.attrs.get('class', '')
                if 'is-invalid' not in css_class.split():
                    widget.attrs['class'] = f'{css_class} is-invalid'.strip()


class PalestranteForm(_InvalidClassMixin, forms.ModelForm):
    class Meta:
        model = Palestrante
        fields = ['nome', 'email', 'telefone', 'especialidade', 'instituicao', 'biografia']
        widgets = {
            'nome': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'Nome completo do palestrante'}
            ),
            'email': forms.EmailInput(
                attrs={'class': 'form-control', 'placeholder': 'email@instituicao.edu.br'}
            ),
            'telefone': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': '(00) 00000-0000'}
            ),
            'especialidade': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'Ex.: Inteligência Artificial, Engenharia de Software'}
            ),
            'instituicao': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'Universidade, instituto ou empresa'}
            ),
            'biografia': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Resumo da trajetória acadêmica e profissional...',
                }
            ),
        }


class AtividadeForm(_InvalidClassMixin, forms.ModelForm):
    evento = forms.ModelChoiceField(
        queryset=Evento.objects.all().order_by('data_inicio', 'titulo'),
        required=True,
        label='Evento',
        empty_label='Selecione um evento',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    palestrantes = forms.ModelMultipleChoiceField(
        queryset=Palestrante.objects.all(),
        required=True,
        label='Palestrantes',
        help_text='Selecione pelo menos um palestrante (segure Ctrl/Cmd para múltiplos).',
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': 5}),
    )

    class Meta:
        model = Atividade
        fields = ['evento', 'titulo', 'descricao', 'tipo', 'inicio', 'fim', 'palestrantes']
        widgets = {
            'titulo': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'Título da atividade'}
            ),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Ementa, objetivos e detalhes da atividade...',
                }
            ),
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'inicio': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M',
                attrs={'type': 'datetime-local', 'class': 'form-control'},
            ),
            'fim': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M',
                attrs={'type': 'datetime-local', 'class': 'form-control'},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        datetime_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']
        self.fields['inicio'].input_formats = datetime_formats
        self.fields['fim'].input_formats = datetime_formats
        self.fields['evento'].queryset = Evento.objects.all().order_by('data_inicio', 'titulo')
        self.fields['palestrantes'].queryset = Palestrante.objects.all().order_by('nome', 'id')

        if self.instance and self.instance.pk:
            self.fields['palestrantes'].initial = self.instance.palestrantes.all()
            if self.instance.inicio:
                inicio_local = (
                    timezone.localtime(self.instance.inicio)
                    if timezone.is_aware(self.instance.inicio)
                    else self.instance.inicio
                )
                self.initial['inicio'] = inicio_local.strftime('%Y-%m-%dT%H:%M')
            if self.instance.fim:
                fim_local = (
                    timezone.localtime(self.instance.fim)
                    if timezone.is_aware(self.instance.fim)
                    else self.instance.fim
                )
                self.initial['fim'] = fim_local.strftime('%Y-%m-%dT%H:%M')

    def clean(self):
        cleaned_data = super().clean()
        inicio = cleaned_data.get('inicio')
        fim = cleaned_data.get('fim')
        if inicio and fim and fim <= inicio:
            self.add_error(
                'fim',
                'A data/hora de término deve ser posterior à data/hora de início.',
            )
        return cleaned_data

    def save(self, commit=True):
        if not commit:
            return super().save(commit=False)

        with transaction.atomic():
            atividade = super().save(commit=False)
            atividade.save()
            atividade.palestrantes.set(self.cleaned_data['palestrantes'])
        return atividade


class PatrocinadorForm(_InvalidClassMixin, forms.ModelForm):
    eventos = forms.ModelMultipleChoiceField(
        queryset=Evento.objects.all().order_by('data_inicio', 'titulo'),
        required=False,
        label='Eventos Patrocinados',
        help_text='Selecione os eventos patrocinados (segure Ctrl/Cmd para múltiplos). Deixe vazio se não houver vínculos.',
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': 5}),
    )

    class Meta:
        model = Patrocinador
        fields = ['nome', 'email', 'telefone', 'site', 'descricao']
        widgets = {
            'nome': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': 'Nome da empresa ou instituição patrocinadora'}
            ),
            'email': forms.EmailInput(
                attrs={'class': 'form-control', 'placeholder': 'contato@patrocinador.com.br'}
            ),
            'telefone': forms.TextInput(
                attrs={'class': 'form-control', 'placeholder': '(00) 0000-0000'}
            ),
            'site': forms.URLInput(
                attrs={'class': 'form-control', 'placeholder': 'https://www.patrocinador.com.br'}
            ),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Informações sobre o patrocinador e sua parceria...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['eventos'].queryset = Evento.objects.all().order_by('data_inicio', 'titulo')
        if self.instance and self.instance.pk:
            self.fields['eventos'].initial = Evento.objects.filter(
                patrocinios__patrocinador=self.instance
            )

    def save(self, commit=True):
        if not commit:
            return super().save(commit=False)

        with transaction.atomic():
            patrocinador = super().save(commit=False)
            patrocinador.save()

            novos_ids = set(
                evento.pk for evento in self.cleaned_data.get('eventos', [])
            )
            atuais_ids = set(
                patrocinador.patrocinios.values_list('evento_id', flat=True)
            )

            remover_ids = atuais_ids - novos_ids
            criar_ids = novos_ids - atuais_ids

            if remover_ids:
                patrocinador.patrocinios.filter(evento_id__in=remover_ids).delete()

            for evento_id in sorted(criar_ids):
                Patrocinio.objects.create(patrocinador=patrocinador, evento_id=evento_id)

        return patrocinador
