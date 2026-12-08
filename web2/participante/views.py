from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from eventos.models import Evento

from .forms import FiltroInscricaoForm, ParticipanteForm, UsuarioForm
from .models import Participante, Usuario


@login_required
@permission_required('participante.add_participante', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def cadastrar_participante(request):
    form = ParticipanteForm()
    usuario_form = UsuarioForm(prefix='usuario')
    mostrar_cadastro_usuario = False

    if request.method == 'POST':
        if request.POST.get('form_type') == 'usuario':
            if not request.user.has_perm('participante.add_usuario'):
                raise PermissionDenied
            usuario_form = UsuarioForm(request.POST, prefix='usuario')
            mostrar_cadastro_usuario = True
            if usuario_form.is_valid():
                novo_usuario = usuario_form.save()
                messages.success(
                    request,
                    f'Usuário "{novo_usuario.nome}" cadastrado com sucesso. Agora você pode inscrevê-lo em um evento.',
                )
                return redirect('participante:cadastrar_participante')
            messages.error(request, 'Não foi possível cadastrar o usuário. Verifique os campos informados.')
        else:
            form = ParticipanteForm(request.POST)
            if form.is_valid():
                try:
                    with transaction.atomic():
                        evento_travado = Evento.objects.select_for_update().get(
                            pk=form.cleaned_data['evento'].pk
                        )
                        participante = form.save(commit=False)
                        participante.evento = evento_travado
                        participante.full_clean()
                        participante.save()
                except Evento.DoesNotExist:
                    form.add_error('evento', 'O evento selecionado não está mais disponível.')
                    messages.error(
                        request,
                        'O evento selecionado não está mais disponível.',
                    )
                except ValidationError as exc:
                    if hasattr(exc, 'message_dict'):
                        for field, field_errors in exc.message_dict.items():
                            target = field if field in form.fields else None
                            for err in field_errors:
                                form.add_error(target, err)
                    else:
                        form.add_error(None, exc)
                    messages.error(
                        request,
                        'Não foi possível concluir a inscrição. Verifique as regras do evento.',
                    )
                except IntegrityError:
                    form.add_error(None, 'Este participante já está inscrito neste evento.')
                    messages.error(
                        request,
                        'Este participante já está inscrito neste evento.',
                    )
                else:
                    messages.success(request, 'Inscrição realizada com sucesso!')
                    return redirect('participante:listar_inscricoes')
            else:
                messages.error(
                    request,
                    'Não foi possível concluir a inscrição. Verifique os campos informados.',
                )

    context = {
        'form': form,
        'usuario_form': usuario_form,
        'mostrar_cadastro_usuario': mostrar_cadastro_usuario,
        'total_usuarios': Usuario.objects.count(),
    }
    return render(request, 'participante/inscricao_evento.html', context)


@login_required
@permission_required('participante.view_participante', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def listar_inscricoes(request):
    participantes = Participante.objects.select_related('matricula', 'evento').all()
    filtro_form = FiltroInscricaoForm()
    filtros_ativos = False

    if request.method == 'POST':
        filtro_form = FiltroInscricaoForm(request.POST)
        if filtro_form.is_valid():
            evento = filtro_form.cleaned_data.get('evento')
            matricula = (filtro_form.cleaned_data.get('matricula') or '').strip()
            status = filtro_form.cleaned_data.get('status')

            if evento is not None:
                participantes = participantes.filter(evento=evento)
                filtros_ativos = True

            if matricula:
                participantes = participantes.filter(
                    Q(matricula__matricula__icontains=matricula)
                    | Q(matricula__nome__icontains=matricula)
                )
                filtros_ativos = True

            if status:
                participantes = participantes.filter(status=status)
                filtros_ativos = True

    context = {
        'participantes': participantes,
        'filtro_form': filtro_form,
        'filtros_ativos': filtros_ativos,
    }
    return render(request, 'participante/eventos_inscritos.html', context)


@login_required
@permission_required('participante.delete_participante', raise_exception=True)
@require_POST
def sair_evento(request, participante_id):
    participante = get_object_or_404(Participante, id=participante_id)
    participante.delete()
    messages.success(request, 'Você saiu do evento com sucesso.')
    return redirect('participante:listar_inscricoes')
