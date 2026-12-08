from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .forms import CategoriaEventoForm, EventoForm, LocalForm
from .models import CategoriaEvento, Evento, Local


# ==============================================================================
# Eventos
# ==============================================================================


@login_required
@permission_required('eventos.view_evento', raise_exception=True)
@require_GET
def lista_eventos(request):
    eventos = Evento.objects.select_related('categoria', 'local').all().order_by('data_inicio')
    return render(request, 'eventos/lista.html', {'eventos': eventos})


@login_required
@permission_required('eventos.add_evento', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_evento(request):
    if request.method == 'POST':
        form = EventoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Evento cadastrado com sucesso.')
            return redirect('eventos:lista_eventos')
        messages.error(request, 'Não foi possível salvar o evento. Verifique os campos informados.')
    else:
        form = EventoForm()
    return render(
        request,
        'eventos/form.html',
        {'form': form, 'titulo_pagina': 'Novo Evento'},
    )


@login_required
@permission_required('eventos.view_evento', raise_exception=True)
@require_GET
def detalhe_evento(request, pk):
    evento = get_object_or_404(
        Evento.objects.select_related('categoria', 'local'),
        pk=pk,
    )
    return render(request, 'eventos/detalhe.html', {'evento': evento})


@login_required
@permission_required('eventos.change_evento', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    if request.method == 'POST':
        form = EventoForm(request.POST, instance=evento)
        if form.is_valid():
            form.save()
            messages.success(request, 'Evento atualizado com sucesso.')
            return redirect('eventos:detalhe_evento', pk=evento.pk)
        messages.error(request, 'Não foi possível atualizar o evento. Verifique os campos informados.')
    else:
        form = EventoForm(instance=evento)
    return render(
        request,
        'eventos/form.html',
        {'form': form, 'evento': evento, 'titulo_pagina': 'Editar Evento'},
    )


@login_required
@permission_required('eventos.delete_evento', raise_exception=True)
@require_POST
def excluir_evento(request, pk):
    evento = get_object_or_404(Evento, pk=pk)
    try:
        evento.delete()
        messages.success(request, f'Evento "{evento.titulo}" excluído com sucesso.')
    except ProtectedError:
        messages.error(
            request,
            f'Não é possível excluir o evento "{evento.titulo}" pois existem registros vinculados a ele.',
        )
    return redirect('eventos:lista_eventos')


# ==============================================================================
# Categorias de Evento
# ==============================================================================


@login_required
@permission_required('eventos.view_categoriaevento', raise_exception=True)
@require_GET
def lista_categorias(request):
    categorias = CategoriaEvento.objects.all().order_by('nome')
    return render(request, 'eventos/categorias/lista.html', {'categorias': categorias})


@login_required
@permission_required('eventos.add_categoriaevento', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_categoria(request):
    if request.method == 'POST':
        form = CategoriaEventoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Categoria cadastrada com sucesso.')
            return redirect('eventos:lista_categorias')
        messages.error(request, 'Não foi possível salvar a categoria. Verifique os campos informados.')
    else:
        form = CategoriaEventoForm()
    return render(
        request,
        'eventos/categorias/form.html',
        {'form': form, 'titulo_pagina': 'Nova Categoria'},
    )


@login_required
@permission_required('eventos.view_categoriaevento', raise_exception=True)
@require_GET
def detalhe_categoria(request, pk):
    categoria = get_object_or_404(CategoriaEvento, pk=pk)
    eventos_relacionados = categoria.eventos.select_related('local').all()
    return render(
        request,
        'eventos/categorias/detalhe.html',
        {'categoria': categoria, 'eventos_relacionados': eventos_relacionados},
    )


@login_required
@permission_required('eventos.change_categoriaevento', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_categoria(request, pk):
    categoria = get_object_or_404(CategoriaEvento, pk=pk)
    if request.method == 'POST':
        form = CategoriaEventoForm(request.POST, instance=categoria)
        if form.is_valid():
            form.save()
            messages.success(request, 'Categoria atualizada com sucesso.')
            return redirect('eventos:detalhe_categoria', pk=categoria.pk)
        messages.error(request, 'Não foi possível atualizar a categoria. Verifique os campos informados.')
    else:
        form = CategoriaEventoForm(instance=categoria)
    return render(
        request,
        'eventos/categorias/form.html',
        {'form': form, 'categoria': categoria, 'titulo_pagina': 'Editar Categoria'},
    )


@login_required
@permission_required('eventos.delete_categoriaevento', raise_exception=True)
@require_POST
def excluir_categoria(request, pk):
    categoria = get_object_or_404(CategoriaEvento, pk=pk)
    try:
        categoria.delete()
        messages.success(request, f'Categoria "{categoria.nome}" excluída com sucesso.')
    except ProtectedError:
        messages.error(
            request,
            f'Não é possível excluir a categoria "{categoria.nome}" pois existem eventos vinculados a ela.',
        )
    return redirect('eventos:lista_categorias')


# ==============================================================================
# Locais
# ==============================================================================


@login_required
@permission_required('eventos.view_local', raise_exception=True)
@require_GET
def lista_locais(request):
    locais = Local.objects.all().order_by('nome')
    return render(request, 'eventos/locais/lista.html', {'locais': locais})


@login_required
@permission_required('eventos.add_local', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_local(request):
    if request.method == 'POST':
        form = LocalForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Local cadastrado com sucesso.')
            return redirect('eventos:lista_locais')
        messages.error(request, 'Não foi possível salvar o local. Verifique os campos informados.')
    else:
        form = LocalForm()
    return render(
        request,
        'eventos/locais/form.html',
        {'form': form, 'titulo_pagina': 'Novo Local'},
    )


@login_required
@permission_required('eventos.view_local', raise_exception=True)
@require_GET
def detalhe_local(request, pk):
    local = get_object_or_404(Local, pk=pk)
    eventos_relacionados = local.eventos.select_related('categoria').all()
    return render(
        request,
        'eventos/locais/detalhe.html',
        {'local': local, 'eventos_relacionados': eventos_relacionados},
    )


@login_required
@permission_required('eventos.change_local', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_local(request, pk):
    local = get_object_or_404(Local, pk=pk)
    if request.method == 'POST':
        form = LocalForm(request.POST, instance=local)
        if form.is_valid():
            form.save()
            messages.success(request, 'Local atualizado com sucesso.')
            return redirect('eventos:detalhe_local', pk=local.pk)
        messages.error(request, 'Não foi possível atualizar o local. Verifique os campos informados.')
    else:
        form = LocalForm(instance=local)
    return render(
        request,
        'eventos/locais/form.html',
        {'form': form, 'local': local, 'titulo_pagina': 'Editar Local'},
    )


@login_required
@permission_required('eventos.delete_local', raise_exception=True)
@require_POST
def excluir_local(request, pk):
    local = get_object_or_404(Local, pk=pk)
    try:
        local.delete()
        messages.success(request, f'Local "{local.nome}" excluído com sucesso.')
    except ProtectedError:
        messages.error(
            request,
            f'Não é possível excluir o local "{local.nome}" pois existem eventos vinculados a ele.',
        )
    return redirect('eventos:lista_locais')
