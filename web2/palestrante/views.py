from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import AtividadeForm, PalestranteForm, PatrocinadorForm
from .models import Atividade, Palestrante, Patrocinador


@login_required
@require_GET
def index(request):
    if request.user.has_perm('palestrante.view_atividade'):
        return redirect('programacao:lista_atividades')
    if request.user.has_perm('palestrante.view_palestrante'):
        return redirect('programacao:lista_palestrantes')
    if request.user.has_perm('palestrante.view_patrocinador'):
        return redirect('programacao:lista_patrocinadores')
    raise PermissionDenied


# ---------------------------------------------------------------------------
# Palestrantes
# ---------------------------------------------------------------------------


@login_required
@permission_required('palestrante.view_palestrante', raise_exception=True)
@require_GET
def lista_palestrantes(request):
    palestrantes = Palestrante.objects.all().order_by('nome', 'id')
    return render(
        request,
        'programacao/palestrantes/lista.html',
        {'palestrantes': palestrantes},
    )


@login_required
@permission_required('palestrante.add_palestrante', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_palestrante(request):
    if request.method == 'POST':
        form = PalestranteForm(request.POST)
        if form.is_valid():
            palestrante = form.save()
            messages.success(
                request,
                f'Palestrante "{palestrante.nome}" cadastrado com sucesso.',
            )
            return redirect('programacao:lista_palestrantes')
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = PalestranteForm()

    return render(
        request,
        'programacao/palestrantes/form.html',
        {'form': form, 'palestrante': None},
    )


@login_required
@permission_required('palestrante.view_palestrante', raise_exception=True)
@require_GET
def detalhe_palestrante(request, pk):
    palestrante = get_object_or_404(Palestrante, pk=pk)
    atividades = palestrante.atividades.select_related('evento').order_by('inicio', 'id')
    return render(
        request,
        'programacao/palestrantes/detalhe.html',
        {'palestrante': palestrante, 'atividades': atividades},
    )


@login_required
@permission_required('palestrante.change_palestrante', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_palestrante(request, pk):
    palestrante = get_object_or_404(Palestrante, pk=pk)
    if request.method == 'POST':
        form = PalestranteForm(request.POST, instance=palestrante)
        if form.is_valid():
            palestrante = form.save()
            messages.success(
                request,
                f'Palestrante "{palestrante.nome}" atualizado com sucesso.',
            )
            return redirect('programacao:detalhe_palestrante', pk=palestrante.pk)
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = PalestranteForm(instance=palestrante)

    return render(
        request,
        'programacao/palestrantes/form.html',
        {'form': form, 'palestrante': palestrante},
    )


@login_required
@permission_required('palestrante.delete_palestrante', raise_exception=True)
@require_POST
def excluir_palestrante(request, pk):
    palestrante = get_object_or_404(Palestrante, pk=pk)
    nome = palestrante.nome
    try:
        palestrante.delete()
    except ProtectedError:
        messages.error(
            request,
            f'Não é possível excluir o palestrante "{nome}" pois ele está vinculado a uma ou mais atividades.',
        )
        return redirect('programacao:detalhe_palestrante', pk=pk)

    messages.success(request, f'Palestrante "{nome}" excluído com sucesso.')
    return redirect('programacao:lista_palestrantes')


# ---------------------------------------------------------------------------
# Atividades
# ---------------------------------------------------------------------------


@login_required
@permission_required('palestrante.view_atividade', raise_exception=True)
@require_GET
def lista_atividades(request):
    atividades = (
        Atividade.objects.select_related('evento')
        .prefetch_related('palestrantes')
        .order_by('inicio', 'id')
    )
    return render(
        request,
        'programacao/atividades/lista.html',
        {'atividades': atividades},
    )


@login_required
@permission_required('palestrante.add_atividade', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_atividade(request):
    if request.method == 'POST':
        form = AtividadeForm(request.POST)
        if form.is_valid():
            atividade = form.save()
            messages.success(
                request,
                f'Atividade "{atividade.titulo}" cadastrada com sucesso.',
            )
            return redirect('programacao:lista_atividades')
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = AtividadeForm()

    return render(
        request,
        'programacao/atividades/form.html',
        {'form': form, 'atividade': None},
    )


@login_required
@permission_required('palestrante.view_atividade', raise_exception=True)
@require_GET
def detalhe_atividade(request, pk):
    atividade = get_object_or_404(
        Atividade.objects.select_related('evento').prefetch_related('palestrantes'),
        pk=pk,
    )
    return render(
        request,
        'programacao/atividades/detalhe.html',
        {'atividade': atividade},
    )


@login_required
@permission_required('palestrante.change_atividade', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_atividade(request, pk):
    atividade = get_object_or_404(
        Atividade.objects.select_related('evento').prefetch_related('palestrantes'),
        pk=pk,
    )
    if request.method == 'POST':
        form = AtividadeForm(request.POST, instance=atividade)
        if form.is_valid():
            atividade = form.save()
            messages.success(
                request,
                f'Atividade "{atividade.titulo}" atualizada com sucesso.',
            )
            return redirect('programacao:detalhe_atividade', pk=atividade.pk)
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = AtividadeForm(instance=atividade)

    return render(
        request,
        'programacao/atividades/form.html',
        {'form': form, 'atividade': atividade},
    )


@login_required
@permission_required('palestrante.delete_atividade', raise_exception=True)
@require_POST
def excluir_atividade(request, pk):
    atividade = get_object_or_404(Atividade, pk=pk)
    titulo = atividade.titulo
    atividade.delete()
    messages.success(request, f'Atividade "{titulo}" excluída com sucesso.')
    return redirect('programacao:lista_atividades')


# ---------------------------------------------------------------------------
# Patrocinadores
# ---------------------------------------------------------------------------


@login_required
@permission_required('palestrante.view_patrocinador', raise_exception=True)
@require_GET
def lista_patrocinadores(request):
    patrocinadores = (
        Patrocinador.objects.prefetch_related('patrocinios__evento').order_by('nome', 'id')
    )
    return render(
        request,
        'programacao/patrocinadores/lista.html',
        {'patrocinadores': patrocinadores},
    )


@login_required
@permission_required('palestrante.add_patrocinador', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def criar_patrocinador(request):
    if request.method == 'POST':
        form = PatrocinadorForm(request.POST)
        if form.is_valid():
            patrocinador = form.save()
            messages.success(
                request,
                f'Patrocinador "{patrocinador.nome}" cadastrado com sucesso.',
            )
            return redirect('programacao:lista_patrocinadores')
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = PatrocinadorForm()

    return render(
        request,
        'programacao/patrocinadores/form.html',
        {'form': form, 'patrocinador': None},
    )


@login_required
@permission_required('palestrante.view_patrocinador', raise_exception=True)
@require_GET
def detalhe_patrocinador(request, pk):
    patrocinador = get_object_or_404(
        Patrocinador.objects.prefetch_related('patrocinios__evento'),
        pk=pk,
    )
    return render(
        request,
        'programacao/patrocinadores/detalhe.html',
        {'patrocinador': patrocinador},
    )


@login_required
@permission_required('palestrante.change_patrocinador', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def editar_patrocinador(request, pk):
    patrocinador = get_object_or_404(
        Patrocinador.objects.prefetch_related('patrocinios__evento'),
        pk=pk,
    )
    if request.method == 'POST':
        form = PatrocinadorForm(request.POST, instance=patrocinador)
        if form.is_valid():
            patrocinador = form.save()
            messages.success(
                request,
                f'Patrocinador "{patrocinador.nome}" atualizado com sucesso.',
            )
            return redirect('programacao:detalhe_patrocinador', pk=patrocinador.pk)
        messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = PatrocinadorForm(instance=patrocinador)

    return render(
        request,
        'programacao/patrocinadores/form.html',
        {'form': form, 'patrocinador': patrocinador},
    )


@login_required
@permission_required('palestrante.delete_patrocinador', raise_exception=True)
@require_POST
def excluir_patrocinador(request, pk):
    patrocinador = get_object_or_404(Patrocinador, pk=pk)
    nome = patrocinador.nome
    patrocinador.delete()
    messages.success(request, f'Patrocinador "{nome}" excluído com sucesso.')
    return redirect('programacao:lista_patrocinadores')
