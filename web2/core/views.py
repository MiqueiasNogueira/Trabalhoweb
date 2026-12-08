from django.contrib import messages
from django.contrib.auth import login
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from palestrante.models import Palestrante
from participante.models import Usuario

from .forms import CadastroContaForm
from .roles import (
    ROLE_PALESTRANTE,
    ROLE_PARTICIPANTE,
    assign_user_role,
)


def _generate_unique_matricula(seed_id):
    seq = max(1, int(seed_id))
    while True:
        candidate = f'USR{seq:013d}'[:16]
        if not Usuario.objects.filter(matricula=candidate).exists():
            return candidate
        seq += 1


def _generate_unique_cpf(seed_id):
    seq = max(1, int(seed_id))
    while True:
        digits = f'{seq:011d}'[-11:]
        candidate = f'{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}'
        if not Usuario.objects.filter(cpf=candidate).exists():
            return candidate
        seq += 1


@require_http_methods(['GET', 'POST'])
def cadastro(request):
    if request.method == 'POST':
        form = CadastroContaForm(request.POST)
        if form.is_valid():
            tipo_conta = form.cleaned_data['tipo_conta']
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.email = form.cleaned_data['email']
                    user.is_staff = False
                    user.is_superuser = False
                    user.save()

                    assign_user_role(user, tipo_conta)

                    if tipo_conta == ROLE_PARTICIPANTE:
                        usuario = Usuario(
                            nome=(user.username or 'Participante')[:100],
                            email=user.email,
                            senha=user.password,
                            matricula=_generate_unique_matricula(user.id),
                            cpf=_generate_unique_cpf(user.id),
                        )
                        usuario.full_clean()
                        usuario.save()
                    elif tipo_conta == ROLE_PALESTRANTE:
                        palestrante = Palestrante(
                            nome=(user.username or 'Palestrante')[:150],
                            email=user.email,
                            especialidade='A definir',
                        )
                        palestrante.full_clean()
                        palestrante.save()
            except IntegrityError:
                form.add_error(
                    None,
                    'Não foi possível concluir o cadastro com os dados informados. Verifique se o usuário ou e-mail já existem.',
                )
                messages.error(request, 'Não foi possível concluir o cadastro.')
            else:
                login(request, user)
                messages.success(
                    request,
                    f'Conta criada com sucesso! Bem-vindo(a), {user.username}.',
                )
                return redirect('home')
        else:
            messages.error(request, 'Verifique os erros no formulário abaixo.')
    else:
        form = CadastroContaForm()

    return render(request, 'registration/cadastro.html', {'form': form})
