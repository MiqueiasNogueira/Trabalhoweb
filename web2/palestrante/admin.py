from django.contrib import admin

from .models import Atividade, AtividadePalestrante, Palestrante, Patrocinador, Patrocinio


class AtividadePalestranteInline(admin.TabularInline):
    model = AtividadePalestrante
    extra = 1


class PatrocinioInline(admin.TabularInline):
    model = Patrocinio
    extra = 1


@admin.register(Palestrante)
class PalestranteAdmin(admin.ModelAdmin):
    list_display = ('nome', 'email', 'especialidade', 'instituicao', 'telefone')
    search_fields = ('nome', 'email', 'especialidade', 'instituicao')
    ordering = ('nome', 'id')


@admin.register(Atividade)
class AtividadeAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'tipo', 'evento', 'inicio', 'fim')
    list_filter = ('tipo', 'evento', 'inicio')
    search_fields = ('titulo', 'descricao', 'evento__titulo')
    ordering = ('inicio', 'id')
    inlines = [AtividadePalestranteInline]


@admin.register(AtividadePalestrante)
class AtividadePalestranteAdmin(admin.ModelAdmin):
    list_display = ('id', 'atividade', 'palestrante')
    search_fields = ('atividade__titulo', 'palestrante__nome')


@admin.register(Patrocinador)
class PatrocinadorAdmin(admin.ModelAdmin):
    list_display = ('nome', 'email', 'telefone', 'site')
    search_fields = ('nome', 'email', 'site')
    ordering = ('nome', 'id')
    inlines = [PatrocinioInline]


@admin.register(Patrocinio)
class PatrocinioAdmin(admin.ModelAdmin):
    list_display = ('id', 'patrocinador', 'evento')
    list_filter = ('evento',)
    search_fields = ('patrocinador__nome', 'evento__titulo')
