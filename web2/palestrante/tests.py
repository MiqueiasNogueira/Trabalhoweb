from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from eventos.models import CategoriaEvento, Evento, Local

from .forms import AtividadeForm, PalestranteForm, PatrocinadorForm
from .models import Atividade, AtividadePalestrante, Palestrante, Patrocinador, Patrocinio

User = get_user_model()


def _make_dt(days_offset=1, hours=10, minutes=0):
    base = timezone.localtime(timezone.now()).replace(
        hour=hours, minute=minutes, second=0, microsecond=0
    )
    return base + timedelta(days=days_offset)


def _grant_perms(user, *codenames):
    perms = Permission.objects.filter(
        content_type__app_label='palestrante',
        codename__in=codenames,
    )
    user.user_permissions.add(*perms)


def _create_evento(titulo='Simpósio Tech', days_offset=2):
    categoria, _ = CategoriaEvento.objects.get_or_create(nome='Tecnologia')
    local, _ = Local.objects.get_or_create(
        nome='Auditório Principal',
        defaults={'endereco': 'Rua Central, 100', 'capacidade_maxima': 200},
    )
    return Evento.objects.create(
        titulo=titulo,
        descricao='Evento de integração.',
        categoria=categoria,
        local=local,
        data_inicio=_make_dt(days_offset=days_offset, hours=8),
        data_fim=_make_dt(days_offset=days_offset, hours=18),
        vagas=100,
    )


class ModelsTestCase(TestCase):
    def setUp(self):
        self.evento = _create_evento('Simpósio de Computação')
        self.palestrante = Palestrante.objects.create(
            nome='Ana Carolina Silva',
            email='ana@universidade.edu.br',
            telefone='(11) 99999-0001',
            especialidade='Sistemas Distribuídos',
            instituicao='UFPR',
            biografia='Pesquisadora em computação distribuída.',
        )
        self.inicio = _make_dt(days_offset=2, hours=9)
        self.fim = _make_dt(days_offset=2, hours=11)
        self.atividade = Atividade.objects.create(
            evento=self.evento,
            titulo='Arquitetura de Microsserviços',
            descricao='Estudo prático.',
            tipo='palestra',
            inicio=self.inicio,
            fim=self.fim,
        )
        self.vinculo = AtividadePalestrante.objects.create(
            atividade=self.atividade,
            palestrante=self.palestrante,
        )
        self.patrocinador = Patrocinador.objects.create(
            nome='Tech Brasil',
            email='contato@techbrasil.com.br',
            site='https://techbrasil.com.br',
        )
        self.patrocinio = Patrocinio.objects.create(
            patrocinador=self.patrocinador,
            evento=self.evento,
        )

    def test_str_e_iniciais(self):
        self.assertEqual(str(self.palestrante), 'Ana Carolina Silva')
        self.assertEqual(self.palestrante.iniciais, 'AS')
        self.assertEqual(str(self.atividade), 'Arquitetura de Microsserviços')
        self.assertIn(str(self.atividade.id), str(self.vinculo))
        self.assertIn(str(self.palestrante.id), str(self.vinculo))
        self.assertEqual(str(self.patrocinador), 'Tech Brasil')
        self.assertIn('Tech Brasil', str(self.patrocinio))
        self.assertIn('Simpósio de Computação', str(self.patrocinio))

    def test_atividade_clean_rejeita_fim_menor_ou_igual_inicio(self):
        atividade_igual = Atividade(
            evento=self.evento,
            titulo='Inválida',
            tipo='workshop',
            inicio=self.inicio,
            fim=self.inicio,
        )
        with self.assertRaises(ValidationError) as ctx:
            atividade_igual.clean()
        self.assertIn('fim', ctx.exception.message_dict)

        atividade_anterior = Atividade(
            evento=self.evento,
            titulo='Inválida 2',
            tipo='minicurso',
            inicio=self.fim,
            fim=self.inicio,
        )
        with self.assertRaises(ValidationError) as ctx2:
            atividade_anterior.clean()
        self.assertIn('fim', ctx2.exception.message_dict)

    def test_unique_constraints(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AtividadePalestrante.objects.create(
                    atividade=self.atividade,
                    palestrante=self.palestrante,
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Patrocinio.objects.create(
                    patrocinador=self.patrocinador,
                    evento=self.evento,
                )

    def test_palestrante_email_unico(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Palestrante.objects.create(
                    nome='Outro Nome',
                    email='ana@universidade.edu.br',
                    especialidade='Dados',
                )

    def test_exclusao_palestrante_vinculado_bloqueada_por_protect(self):
        with self.assertRaises(ProtectedError):
            self.palestrante.delete()
        self.assertTrue(Palestrante.objects.filter(pk=self.palestrante.pk).exists())

    def test_exclusao_evento_com_atividade_bloqueada_por_protect(self):
        with self.assertRaises(ProtectedError):
            self.evento.delete()
        self.assertTrue(Evento.objects.filter(pk=self.evento.pk).exists())

    def test_exclusao_evento_sem_atividade_remove_patrocinio_em_cascade(self):
        outro_evento = _create_evento('Evento Patrocinado Sem Atividade', days_offset=4)
        patrocinio = Patrocinio.objects.create(
            patrocinador=self.patrocinador,
            evento=outro_evento,
        )
        outro_evento.delete()
        self.assertFalse(Patrocinio.objects.filter(pk=patrocinio.pk).exists())

    def test_exclusao_atividade_cascade_preserva_palestrante(self):
        atividade_id = self.atividade.id
        palestrante_id = self.palestrante.id
        self.atividade.delete()
        self.assertFalse(Atividade.objects.filter(pk=atividade_id).exists())
        self.assertFalse(AtividadePalestrante.objects.filter(atividade_id=atividade_id).exists())
        self.assertTrue(Palestrante.objects.filter(pk=palestrante_id).exists())

    def test_exclusao_patrocinador_cascade_remove_patrocinios(self):
        patrocinador_id = self.patrocinador.id
        self.patrocinador.delete()
        self.assertFalse(Patrocinador.objects.filter(pk=patrocinador_id).exists())
        self.assertFalse(Patrocinio.objects.filter(patrocinador_id=patrocinador_id).exists())


class FormsTestCase(TestCase):
    def setUp(self):
        self.e1 = _create_evento('Evento Alfa', days_offset=2)
        self.e2 = _create_evento('Evento Beta', days_offset=3)
        self.e3 = _create_evento('Evento Gama', days_offset=4)
        self.e4 = _create_evento('Evento Delta', days_offset=5)
        self.p1 = Palestrante.objects.create(
            nome='Bruno Costa',
            email='bruno@teste.edu.br',
            especialidade='IA',
        )
        self.p2 = Palestrante.objects.create(
            nome='Carla Dias',
            email='carla@teste.edu.br',
            especialidade='Segurança',
        )

    def test_palestrante_form_valido(self):
        form = PalestranteForm(
            data={
                'nome': 'Diego Lima',
                'email': 'diego@teste.edu.br',
                'telefone': '(41) 98888-1234',
                'especialidade': 'Banco de Dados',
                'instituicao': 'UTFPR',
                'biografia': 'Professor de BD.',
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        salvo = form.save()
        self.assertEqual(salvo.nome, 'Diego Lima')

    def test_atividade_form_validacoes_e_salvamento_m2m(self):
        inicio_str = _make_dt(3, 14, 0).strftime('%Y-%m-%dT%H:%M')
        fim_str = _make_dt(3, 16, 0).strftime('%Y-%m-%dT%H:%M')

        # Fim <= inicio
        form_invalido = AtividadeForm(
            data={
                'evento': self.e1.pk,
                'titulo': 'Workshop Django',
                'descricao': '',
                'tipo': 'workshop',
                'inicio': fim_str,
                'fim': inicio_str,
                'palestrantes': [self.p1.pk],
            }
        )
        self.assertFalse(form_invalido.is_valid())
        self.assertIn('fim', form_invalido.errors)

        # Sem palestrantes
        form_sem_pal = AtividadeForm(
            data={
                'evento': self.e1.pk,
                'titulo': 'Workshop Django',
                'tipo': 'workshop',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [],
            }
        )
        self.assertFalse(form_sem_pal.is_valid())
        self.assertIn('palestrantes', form_sem_pal.errors)

        # Evento inexistente
        form_evento_invalido = AtividadeForm(
            data={
                'evento': 999999,
                'titulo': 'Workshop Django',
                'tipo': 'workshop',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [self.p1.pk],
            }
        )
        self.assertFalse(form_evento_invalido.is_valid())
        self.assertIn('evento', form_evento_invalido.errors)

        # Válido
        form_ok = AtividadeForm(
            data={
                'evento': self.e1.pk,
                'titulo': 'Workshop Django',
                'descricao': 'Hands-on',
                'tipo': 'workshop',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [self.p1.pk, self.p2.pk],
            }
        )
        self.assertTrue(form_ok.is_valid(), form_ok.errors)
        atividade = form_ok.save()
        self.assertEqual(set(atividade.palestrantes.values_list('pk', flat=True)), {self.p1.pk, self.p2.pk})

        # Edição pré-carregando e atualizando via .set()
        form_edit_get = AtividadeForm(instance=atividade)
        self.assertEqual(
            set(form_edit_get.fields['palestrantes'].initial.values_list('pk', flat=True)),
            {self.p1.pk, self.p2.pk},
        )
        form_edit_post = AtividadeForm(
            data={
                'evento': self.e2.pk,
                'titulo': 'Workshop Django Avançado',
                'descricao': 'Atualizado',
                'tipo': 'minicurso',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [self.p2.pk],
            },
            instance=atividade,
        )
        self.assertTrue(form_edit_post.is_valid(), form_edit_post.errors)
        atividade_atualizada = form_edit_post.save()
        self.assertEqual(list(atividade_atualizada.palestrantes.values_list('pk', flat=True)), [self.p2.pk])
        self.assertEqual(atividade_atualizada.evento_id, self.e2.pk)

    def test_patrocinador_form_validacoes_e_sincronizacao(self):
        # Evento inexistente
        form_inv = PatrocinadorForm(data={'nome': 'Empresa X', 'eventos': [999999]})
        self.assertFalse(form_inv.is_valid())
        self.assertIn('eventos', form_inv.errors)

        # Criação válida
        form_create = PatrocinadorForm(
            data={
                'nome': 'Inova Labs',
                'email': 'contato@inova.com',
                'site': 'https://inova.com',
                'eventos': [self.e3.pk, self.e1.pk, self.e2.pk],
            }
        )
        self.assertTrue(form_create.is_valid(), form_create.errors)
        patrocinador = form_create.save()
        self.assertEqual(
            set(patrocinador.patrocinios.values_list('evento_id', flat=True)),
            {self.e1.pk, self.e2.pk, self.e3.pk},
        )

        # Guardar PK do vínculo do evento 2 para verificar que não é recriado
        vinculo_evento_2_pk = patrocinador.patrocinios.get(evento=self.e2).pk

        # Edição: inicial preenchido e sincronização incremental (remove e1/e3, mantém e2, adiciona e4)
        form_edit_get = PatrocinadorForm(instance=patrocinador)
        self.assertEqual(
            set(form_edit_get.fields['eventos'].initial.values_list('pk', flat=True)),
            {self.e1.pk, self.e2.pk, self.e3.pk},
        )

        form_edit_post = PatrocinadorForm(
            data={
                'nome': 'Inova Labs SA',
                'email': 'contato@inova.com',
                'site': 'https://inova.com',
                'eventos': [self.e2.pk, self.e4.pk],
            },
            instance=patrocinador,
        )
        self.assertTrue(form_edit_post.is_valid(), form_edit_post.errors)
        form_edit_post.save()
        self.assertEqual(
            set(patrocinador.patrocinios.values_list('evento_id', flat=True)),
            {self.e2.pk, self.e4.pk},
        )
        self.assertEqual(patrocinador.patrocinios.get(evento=self.e2).pk, vinculo_evento_2_pk)


class ViewsAndPermissionsTestCase(TestCase):
    def setUp(self):
        self.evento_1 = _create_evento('Simpósio Nacional', days_offset=5)
        self.evento_2 = _create_evento('Congresso Python', days_offset=6)
        self.evento_3 = _create_evento('Semana de Engenharia', days_offset=7)

        self.user_sem_perm = User.objects.create_user(
            username='semperm',
            password='password123',
        )
        self.user_full = User.objects.create_user(
            username='gestor',
            password='password123',
        )
        _grant_perms(
            self.user_full,
            'view_palestrante',
            'add_palestrante',
            'change_palestrante',
            'delete_palestrante',
            'view_atividade',
            'add_atividade',
            'change_atividade',
            'delete_atividade',
            'view_patrocinador',
            'add_patrocinador',
            'change_patrocinador',
            'delete_patrocinador',
        )

        self.palestrante = Palestrante.objects.create(
            nome='Dra. Helena Rocha',
            email='helena@uf.edu.br',
            especialidade='Ciência de Dados',
            instituicao='UFMG',
        )
        self.atividade = Atividade.objects.create(
            evento=self.evento_1,
            titulo='Abertura do Simpósio',
            tipo='palestra',
            inicio=_make_dt(5, 9, 0),
            fim=_make_dt(5, 10, 30),
        )
        AtividadePalestrante.objects.create(
            atividade=self.atividade,
            palestrante=self.palestrante,
        )
        self.patrocinador = Patrocinador.objects.create(
            nome='Fundação Ciência',
            email='contato@fciencia.org',
            site='https://fciencia.org',
        )
        Patrocinio.objects.create(patrocinador=self.patrocinador, evento=self.evento_1)

    def test_acesso_anonimo_redireciona_para_login(self):
        urls_get = [
            reverse('programacao:index'),
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:criar_palestrante'),
            reverse('programacao:detalhe_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:editar_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:lista_atividades'),
            reverse('programacao:criar_atividade'),
            reverse('programacao:detalhe_atividade', args=[self.atividade.pk]),
            reverse('programacao:editar_atividade', args=[self.atividade.pk]),
            reverse('programacao:lista_patrocinadores'),
            reverse('programacao:criar_patrocinador'),
            reverse('programacao:detalhe_patrocinador', args=[self.patrocinador.pk]),
            reverse('programacao:editar_patrocinador', args=[self.patrocinador.pk]),
        ]
        for url in urls_get:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f'Esperado 302 em {url}')
            self.assertIn('/accounts/login/', resp['Location'])

    def test_usuario_sem_permissao_recebe_403(self):
        self.client.force_login(self.user_sem_perm)
        urls_get = [
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:criar_palestrante'),
            reverse('programacao:detalhe_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:editar_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:lista_atividades'),
            reverse('programacao:criar_atividade'),
            reverse('programacao:detalhe_atividade', args=[self.atividade.pk]),
            reverse('programacao:editar_atividade', args=[self.atividade.pk]),
            reverse('programacao:lista_patrocinadores'),
            reverse('programacao:criar_patrocinador'),
            reverse('programacao:detalhe_patrocinador', args=[self.patrocinador.pk]),
            reverse('programacao:editar_patrocinador', args=[self.patrocinador.pk]),
        ]
        for url in urls_get:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f'Esperado 403 em GET {url}')

        urls_post = [
            reverse('programacao:excluir_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:excluir_atividade', args=[self.atividade.pk]),
            reverse('programacao:excluir_patrocinador', args=[self.patrocinador.pk]),
        ]
        for url in urls_post:
            resp = self.client.post(url)
            self.assertEqual(resp.status_code, 403, f'Esperado 403 em POST {url}')

    def test_metodos_http_estritos_retornam_405(self):
        self.client.force_login(self.user_full)
        for url in [
            reverse('programacao:excluir_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:excluir_atividade', args=[self.atividade.pk]),
            reverse('programacao:excluir_patrocinador', args=[self.patrocinador.pk]),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 405)

        for url in [
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:detalhe_palestrante', args=[self.palestrante.pk]),
            reverse('programacao:lista_atividades'),
            reverse('programacao:detalhe_atividade', args=[self.atividade.pk]),
            reverse('programacao:lista_patrocinadores'),
            reverse('programacao:detalhe_patrocinador', args=[self.patrocinador.pk]),
        ]:
            resp = self.client.post(url)
            self.assertEqual(resp.status_code, 405)

    def test_index_redireciona_para_lista_atividades(self):
        self.client.force_login(self.user_full)
        resp = self.client.get(reverse('programacao:index'))
        self.assertRedirects(resp, reverse('programacao:lista_atividades'))

    def test_crud_palestrantes_e_protected_error(self):
        self.client.force_login(self.user_full)

        resp = self.client.get(reverse('programacao:lista_palestrantes'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/palestrantes/lista.html')
        self.assertContains(resp, 'Dra. Helena Rocha')

        resp = self.client.get(reverse('programacao:criar_palestrante'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/palestrantes/form.html')

        resp = self.client.post(
            reverse('programacao:criar_palestrante'),
            data={
                'nome': 'Duplicado',
                'email': 'helena@uf.edu.br',
                'especialidade': 'Redes',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(resp.context['form'], 'email', 'Palestrante com este E-mail já existe.')

        resp = self.client.post(
            reverse('programacao:criar_palestrante'),
            data={
                'nome': 'Prof. Lucas Mendes',
                'email': 'lucas@uf.edu.br',
                'telefone': '(41) 97777-0000',
                'especialidade': 'Engenharia Web',
                'instituicao': 'UTFPR',
                'biografia': 'Docente.',
            },
        )
        self.assertRedirects(resp, reverse('programacao:lista_palestrantes'))
        novo = Palestrante.objects.get(email='lucas@uf.edu.br')

        resp = self.client.get(reverse('programacao:detalhe_palestrante', args=[self.palestrante.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/palestrantes/detalhe.html')
        self.assertContains(resp, 'Abertura do Simpósio')
        self.assertContains(resp, 'Simpósio Nacional')

        resp = self.client.post(
            reverse('programacao:editar_palestrante', args=[novo.pk]),
            data={
                'nome': 'Prof. Dr. Lucas Mendes',
                'email': 'lucas@uf.edu.br',
                'telefone': '(41) 97777-0000',
                'especialidade': 'Engenharia Web',
                'instituicao': 'UTFPR',
                'biografia': 'Atualizado.',
            },
        )
        self.assertRedirects(resp, reverse('programacao:detalhe_palestrante', args=[novo.pk]))
        novo.refresh_from_db()
        self.assertEqual(novo.nome, 'Prof. Dr. Lucas Mendes')

        resp = self.client.post(
            reverse('programacao:excluir_palestrante', args=[self.palestrante.pk]),
            follow=True,
        )
        self.assertRedirects(resp, reverse('programacao:detalhe_palestrante', args=[self.palestrante.pk]))
        self.assertTrue(Palestrante.objects.filter(pk=self.palestrante.pk).exists())
        msgs = [str(m) for m in resp.context['messages']]
        self.assertTrue(any('vinculado' in m for m in msgs))

        resp = self.client.post(reverse('programacao:excluir_palestrante', args=[novo.pk]))
        self.assertRedirects(resp, reverse('programacao:lista_palestrantes'))
        self.assertFalse(Palestrante.objects.filter(pk=novo.pk).exists())

    def test_crud_atividades(self):
        self.client.force_login(self.user_full)

        resp = self.client.get(reverse('programacao:lista_atividades'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/atividades/lista.html')
        self.assertContains(resp, 'Abertura do Simpósio')
        self.assertContains(resp, 'Simpósio Nacional')

        inicio_str = _make_dt(6, 14, 0).strftime('%Y-%m-%dT%H:%M')
        fim_str = _make_dt(6, 17, 0).strftime('%Y-%m-%dT%H:%M')

        resp = self.client.post(
            reverse('programacao:criar_atividade'),
            data={
                'evento': self.evento_2.pk,
                'titulo': 'Minicurso Python',
                'tipo': 'minicurso',
                'inicio': fim_str,
                'fim': inicio_str,
                'palestrantes': [self.palestrante.pk],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['form'].errors.get('fim'))

        resp = self.client.post(
            reverse('programacao:criar_atividade'),
            data={
                'evento': self.evento_2.pk,
                'titulo': 'Minicurso Python',
                'descricao': 'Introdução prática.',
                'tipo': 'minicurso',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [self.palestrante.pk],
            },
        )
        self.assertRedirects(resp, reverse('programacao:lista_atividades'))
        nova = Atividade.objects.get(titulo='Minicurso Python')
        self.assertEqual(nova.evento, self.evento_2)
        self.assertEqual(list(nova.palestrantes.all()), [self.palestrante])

        resp = self.client.get(reverse('programacao:detalhe_atividade', args=[nova.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/atividades/detalhe.html')
        self.assertContains(resp, 'Congresso Python')

        resp = self.client.post(
            reverse('programacao:editar_atividade', args=[nova.pk]),
            data={
                'evento': self.evento_3.pk,
                'titulo': 'Minicurso Python & Django',
                'descricao': 'Atualizado.',
                'tipo': 'workshop',
                'inicio': inicio_str,
                'fim': fim_str,
                'palestrantes': [self.palestrante.pk],
            },
        )
        self.assertRedirects(resp, reverse('programacao:detalhe_atividade', args=[nova.pk]))
        nova.refresh_from_db()
        self.assertEqual(nova.titulo, 'Minicurso Python & Django')
        self.assertEqual(nova.evento, self.evento_3)

        resp = self.client.post(reverse('programacao:excluir_atividade', args=[nova.pk]))
        self.assertRedirects(resp, reverse('programacao:lista_atividades'))
        self.assertFalse(Atividade.objects.filter(pk=nova.pk).exists())
        self.assertTrue(Palestrante.objects.filter(pk=self.palestrante.pk).exists())

    def test_crud_patrocinadores(self):
        self.client.force_login(self.user_full)

        resp = self.client.get(reverse('programacao:lista_patrocinadores'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/patrocinadores/lista.html')
        self.assertContains(resp, 'Fundação Ciência')

        resp = self.client.post(
            reverse('programacao:criar_patrocinador'),
            data={
                'nome': 'Apoio Dev',
                'eventos': [999999],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['form'].errors.get('eventos'))

        resp = self.client.post(
            reverse('programacao:criar_patrocinador'),
            data={
                'nome': 'Apoio Dev',
                'email': 'contato@apoiodev.com',
                'telefone': '(11) 3000-1000',
                'site': 'https://apoiodev.com',
                'descricao': 'Patrocinador ouro.',
                'eventos': [self.evento_2.pk, self.evento_3.pk],
            },
        )
        self.assertRedirects(resp, reverse('programacao:lista_patrocinadores'))
        novo = Patrocinador.objects.get(nome='Apoio Dev')
        self.assertEqual(
            set(novo.patrocinios.values_list('evento_id', flat=True)),
            {self.evento_2.pk, self.evento_3.pk},
        )

        resp = self.client.get(reverse('programacao:detalhe_patrocinador', args=[novo.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'programacao/patrocinadores/detalhe.html')
        self.assertContains(resp, 'Congresso Python')
        self.assertContains(resp, 'Semana de Engenharia')

        resp = self.client.post(
            reverse('programacao:editar_patrocinador', args=[novo.pk]),
            data={
                'nome': 'Apoio Dev Brasil',
                'email': 'contato@apoiodev.com',
                'telefone': '(11) 3000-1000',
                'site': 'https://apoiodev.com',
                'descricao': 'Atualizado.',
                'eventos': [self.evento_1.pk, self.evento_3.pk],
            },
        )
        self.assertRedirects(resp, reverse('programacao:detalhe_patrocinador', args=[novo.pk]))
        novo.refresh_from_db()
        self.assertEqual(novo.nome, 'Apoio Dev Brasil')
        self.assertEqual(
            set(novo.patrocinios.values_list('evento_id', flat=True)),
            {self.evento_1.pk, self.evento_3.pk},
        )

        resp = self.client.post(reverse('programacao:excluir_patrocinador', args=[novo.pk]))
        self.assertRedirects(resp, reverse('programacao:lista_patrocinadores'))
        self.assertFalse(Patrocinador.objects.filter(pk=novo.pk).exists())
        self.assertFalse(Patrocinio.objects.filter(patrocinador_id=novo.pk).exists())
