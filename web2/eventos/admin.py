from django.contrib import admin

from .models import CategoriaEvento, Evento, Local


@admin.register(CategoriaEvento)
class CategoriaEventoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'ativo', 'criado_em', 'atualizado_em')
    list_filter = ('ativo',)
    search_fields = ('nome', 'descricao')
    ordering = ('nome',)


@admin.register(Local)
class LocalAdmin(admin.ModelAdmin):
    list_display = ('nome', 'endereco', 'capacidade_maxima', 'ativo', 'criado_em')
    list_filter = ('ativo',)
    search_fields = ('nome', 'endereco', 'descricao')
    ordering = ('nome',)


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'categoria', 'local', 'data_inicio', 'data_fim', 'vagas', 'status')
    list_filter = ('status', 'categoria', 'local')
    search_fields = ('titulo', 'descricao', 'categoria__nome', 'local__nome')
    ordering = ('data_inicio',)
    autocomplete_fields = ('categoria', 'local')
