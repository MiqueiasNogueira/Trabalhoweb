from datetime import timedelta

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from eventos.models import CategoriaEvento, Evento, Local
from palestrante.models import Atividade, Palestrante
from participante.models import Participante, Usuario

from .roles import (
    GERENTE_APP_LABELS,
    PALESTRANTE_PERMISSIONS,
    PARTICIPANTE_PERMISSIONS,
    ROLE_GERENTE,
    ROLE_PALESTRANTE,
    ROLE_PARTICIPANTE,
    ensure_role_groups,
)

User = get_user_model()


def _create_base_evento(titulo='Evento Teste'):
    categoria, _ = CategoriaEvento.objects.get_or_create(nome='Tecnologia')
    local, _ = Local.objects.get_or_create(
        nome='Auditório Central',
        defaults={'endereco': 'Av. Principal, 100', 'capacidade_maxima': 150},
    )
    inicio = timezone.now() + timedelta(days=3)
    fim = inicio + timedelta(hours=4)
    return categoria, local, Evento.objects.create(
        titulo=titulo,
        descricao='Descrição do evento.',
        categoria=categoria,
        local=local,
        data_inicio=inicio,
        data_fim=fim,
        vagas=50,
    )


class RoleGroupsTests(TestCase):
    def _assert_role_groups_state(self):
        self.assertEqual(
            Group.objects.filter(
                name__in=[ROLE_PARTICIPANTE, ROLE_PALESTRANTE, ROLE_GERENTE]
            ).count(),
            3,
        )

        grupo_part = Group.objects.get(name=ROLE_PARTICIPANTE)
        grupo_pal = Group.objects.get(name=ROLE_PALESTRANTE)
        grupo_ger = Group.objects.get(name=ROLE_GERENTE)

        part_perms = set(
            grupo_part.permissions.values_list('content_type__app_label', 'codename')
        )
        self.assertEqual(part_perms, set(PARTICIPANTE_PERMISSIONS))
        self.assertFalse(
            grupo_part.permissions.filter(content_type__app_label='eventos').exists()
        )
        self.assertFalse(
            grupo_part.permissions.filter(content_type__app_label='palestrante').exists()
        )

        pal_perms = set(
            grupo_pal.permissions.values_list('content_type__app_label', 'codename')
        )
        self.assertEqual(pal_perms, set(PALESTRANTE_PERMISSIONS))
        self.assertFalse(
            grupo_pal.permissions.filter(content_type__app_label='eventos').exists()
        )

        expected_ger_perms = set(
            Permission.objects.filter(
                content_type__app_label__in=GERENTE_APP_LABELS
            ).values_list('content_type__app_label', 'codename')
        )
        self.assertTrue(expected_ger_perms)
        ger_perms = set(
            grupo_ger.permissions.values_list('content_type__app_label', 'codename')
        )
        self.assertEqual(ger_perms, expected_ger_perms)
        self.assertIn(('eventos', 'add_evento'), ger_perms)
        self.assertIn(('palestrante', 'add_palestrante'), ger_perms)
        self.assertIn(('participante', 'add_usuario'), ger_perms)

    def test_grupos_padrao_provisionados_automaticamente_no_migrate_e_idempotentes(self):
        # Os 3 grupos e todas as suas permissões já devem existir logo após a migração do banco,
        # antes de qualquer chamada manual a ensure_role_groups().
        self._assert_role_groups_state()

        # Chamadas manuais repetidas devem ser idempotentes.
        ensure_role_groups()
        ensure_role_groups()
        self._assert_role_groups_state()

    def test_post_migrate_reprovisiona_grupos_quando_disparado_por_app_negocio(self):
        Group.objects.filter(name=ROLE_PALESTRANTE).delete()
        grupo_ger = Group.objects.get(name=ROLE_GERENTE)
        grupo_ger.permissions.clear()

        participante_app = apps.get_app_config('participante')
        post_migrate.send(
            sender=participante_app,
            app_config=participante_app,
            verbosity=0,
            interactive=False,
            using='default',
        )

        self._assert_role_groups_state()


class CadastroContaTests(TestCase):
    def test_tela_cadastro_exibe_opcoes_e_links(self):
        resp = self.client.get(reverse('cadastro'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'registration/cadastro.html')
        self.assertContains(resp, 'Participante')
        self.assertContains(resp, 'Palestrante')
        self.assertContains(resp, 'Gerente')

        resp_login = self.client.get(reverse('login'))
        self.assertEqual(resp_login.status_code, 200)
        self.assertContains(resp_login, reverse('cadastro'))

    def test_criar_conta_participante_cria_usuario_e_grupo(self):
        resp = self.client.post(
            reverse('cadastro'),
            data={
                'username': 'joao_part',
                'email': 'joao@exemplo.com',
                'tipo_conta': ROLE_PARTICIPANTE,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertRedirects(resp, reverse('home'))

        user = User.objects.get(username='joao_part')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.groups.filter(name=ROLE_PARTICIPANTE).exists())

        usuario = Usuario.objects.get(email='joao@exemplo.com')
        self.assertEqual(usuario.nome, 'joao_part')
        self.assertTrue(usuario.matricula)
        self.assertTrue(usuario.cpf)

    def test_criar_conta_palestrante_cria_palestrante_e_grupo(self):
        resp = self.client.post(
            reverse('cadastro'),
            data={
                'username': 'maria_pal',
                'email': 'maria@exemplo.com',
                'tipo_conta': ROLE_PALESTRANTE,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertRedirects(resp, reverse('home'))

        user = User.objects.get(username='maria_pal')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.groups.filter(name=ROLE_PALESTRANTE).exists())

        palestrante = Palestrante.objects.get(email='maria@exemplo.com')
        self.assertEqual(palestrante.nome, 'maria_pal')
        self.assertEqual(palestrante.especialidade, 'A definir')

    def test_criar_conta_gerente_cria_usuario_com_permissao_eventos(self):
        resp = self.client.post(
            reverse('cadastro'),
            data={
                'username': 'carlos_ger',
                'email': 'carlos@exemplo.com',
                'tipo_conta': ROLE_GERENTE,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertRedirects(resp, reverse('home'))

        user = User.objects.get(username='carlos_ger')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.groups.filter(name=ROLE_GERENTE).exists())
        self.assertTrue(user.has_perm('eventos.add_evento'))

    def test_cadastro_rejeita_email_duplicado_em_palestrante_ou_usuario(self):
        Palestrante.objects.create(
            nome='Palestrante Existente',
            email='duplicado@exemplo.com',
            especialidade='Cloud',
        )
        resp = self.client.post(
            reverse('cadastro'),
            data={
                'username': 'novo_pal',
                'email': 'DUPLICADO@exemplo.com',
                'tipo_conta': ROLE_PALESTRANTE,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='novo_pal').exists())
        self.assertTrue(resp.context['form'].errors.get('email'))

        Usuario.objects.create(
            nome='Usuario Existente',
            matricula='20269999',
            cpf='123.456.789-00',
            email='partdup@exemplo.com',
            senha='SenhaForte123!',
        )
        resp_part = self.client.post(
            reverse('cadastro'),
            data={
                'username': 'novo_part',
                'email': 'partdup@exemplo.com',
                'tipo_conta': ROLE_PARTICIPANTE,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertEqual(resp_part.status_code, 200)
        self.assertFalse(User.objects.filter(username='novo_part').exists())
        self.assertTrue(resp_part.context['form'].errors.get('email'))


class VisibilidadeEAcessoPorPerfilTests(TestCase):
    def setUp(self):
        self.categoria, self.local, self.evento = _create_base_evento('Congresso Web')

    def _signup_user(self, username, email, tipo_conta):
        resp = self.client.post(
            reverse('cadastro'),
            data={
                'username': username,
                'email': email,
                'tipo_conta': tipo_conta,
                'password1': 'SenhaForte123!',
                'password2': 'SenhaForte123!',
            },
        )
        self.assertEqual(resp.status_code, 302)
        return User.objects.get(username=username)

    def test_usuario_nao_autenticado_ve_apenas_login_e_cadastro_na_home(self):
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, reverse('login'))
        self.assertContains(resp, reverse('cadastro'))
        self.assertNotContains(resp, reverse('eventos:lista_eventos'))
        self.assertNotContains(resp, reverse('programacao:index'))
        self.assertNotContains(resp, reverse('participante:cadastrar_participante'))
        self.assertNotContains(resp, 'Acessar Eventos')
        self.assertNotContains(resp, 'Acessar Programação')
        self.assertNotContains(resp, 'Acessar Participantes')

    def test_participante_ve_apenas_modulo_participante_e_acessa_sem_403(self):
        self._signup_user('part_user', 'part_user@exemplo.com', ROLE_PARTICIPANTE)

        resp_home = self.client.get(reverse('home'))
        self.assertEqual(resp_home.status_code, 200)
        self.assertNotContains(resp_home, reverse('eventos:lista_eventos'))
        self.assertNotContains(resp_home, reverse('programacao:index'))
        self.assertContains(resp_home, reverse('participante:cadastrar_participante'))
        self.assertNotContains(resp_home, 'Acessar Eventos')
        self.assertNotContains(resp_home, 'Acessar Programação')
        self.assertContains(resp_home, 'Acessar Participantes')

        # Acessa fluxo completo de participante sem 403
        resp_part = self.client.get(reverse('participante:cadastrar_participante'))
        self.assertEqual(resp_part.status_code, 200)

        usuario = Usuario.objects.get(email='part_user@exemplo.com')
        resp_insc = self.client.post(
            reverse('participante:cadastrar_participante'),
            data={
                'matricula': usuario.pk,
                'evento': self.evento.pk,
                'status': Participante.STATUS_CONFIRMADO,
            },
        )
        self.assertRedirects(resp_insc, reverse('participante:listar_inscricoes'))
        inscricao = Participante.objects.get(matricula=usuario, evento=self.evento)

        resp_list = self.client.get(reverse('participante:listar_inscricoes'))
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, 'Congresso Web')

        resp_sair = self.client.post(
            reverse('participante:sair_evento', args=[inscricao.pk])
        )
        self.assertRedirects(resp_sair, reverse('participante:listar_inscricoes'))
        self.assertFalse(Participante.objects.filter(pk=inscricao.pk).exists())

        # Acesso direto a outros módulos é bloqueado (403)
        for url in [
            reverse('eventos:lista_eventos'),
            reverse('eventos:criar_evento'),
            reverse('programacao:index'),
            reverse('programacao:lista_atividades'),
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:lista_patrocinadores'),
        ]:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Esperado 403 em {url}')

    def test_palestrante_ve_palestrante_e_participante_e_bloqueia_eventos(self):
        self._signup_user('pal_user', 'pal_user@exemplo.com', ROLE_PALESTRANTE)

        resp_home = self.client.get(reverse('home'))
        self.assertEqual(resp_home.status_code, 200)
        self.assertNotContains(resp_home, reverse('eventos:lista_eventos'))
        self.assertContains(resp_home, reverse('programacao:index'))
        self.assertContains(resp_home, reverse('participante:cadastrar_participante'))
        self.assertNotContains(resp_home, 'Acessar Eventos')
        self.assertContains(resp_home, 'Acessar Programação')
        self.assertContains(resp_home, 'Acessar Participantes')

        # Acessa módulos permitidos sem 403
        self.assertRedirects(
            self.client.get(reverse('programacao:index')),
            reverse('programacao:lista_atividades'),
        )
        for url in [
            reverse('programacao:lista_atividades'),
            reverse('programacao:criar_atividade'),
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:lista_patrocinadores'),
            reverse('participante:cadastrar_participante'),
            reverse('participante:listar_inscricoes'),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Esperado 200 em {url}')

        # Cria uma atividade via POST sem possuir permissões eventos.*
        palestrante = Palestrante.objects.get(email='pal_user@exemplo.com')
        inicio_ativ = (timezone.now() + timedelta(days=3, hours=1)).strftime('%Y-%m-%dT%H:%M')
        fim_ativ = (timezone.now() + timedelta(days=3, hours=2)).strftime('%Y-%m-%dT%H:%M')
        resp_create_ativ = self.client.post(
            reverse('programacao:criar_atividade'),
            data={
                'evento': self.evento.pk,
                'titulo': 'Palestra de Abertura',
                'descricao': 'Conteúdo técnico sobre Web2.',
                'tipo': 'palestra',
                'inicio': inicio_ativ,
                'fim': fim_ativ,
                'palestrantes': [palestrante.pk],
            },
        )
        self.assertRedirects(resp_create_ativ, reverse('programacao:lista_atividades'))
        self.assertTrue(
            Atividade.objects.filter(
                titulo='Palestra de Abertura',
                evento=self.evento,
                palestrantes=palestrante,
            ).exists()
        )

        # Acesso direto a eventos é bloqueado (403)
        for url in [
            reverse('eventos:lista_eventos'),
            reverse('eventos:criar_evento'),
            reverse('eventos:lista_categorias'),
            reverse('eventos:lista_locais'),
        ]:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Esperado 403 em {url}')

    def test_gerente_ve_3_modulos_acessa_tudo_e_cria_evento(self):
        self._signup_user('ger_user', 'ger_user@exemplo.com', ROLE_GERENTE)

        resp_home = self.client.get(reverse('home'))
        self.assertEqual(resp_home.status_code, 200)
        self.assertContains(resp_home, reverse('eventos:lista_eventos'))
        self.assertContains(resp_home, reverse('programacao:index'))
        self.assertContains(resp_home, reverse('participante:cadastrar_participante'))
        self.assertNotContains(resp_home, reverse('admin:index'))

        for url in [
            reverse('eventos:lista_eventos'),
            reverse('eventos:criar_evento'),
            reverse('eventos:lista_categorias'),
            reverse('eventos:lista_locais'),
            reverse('programacao:lista_atividades'),
            reverse('programacao:lista_palestrantes'),
            reverse('programacao:lista_patrocinadores'),
            reverse('participante:cadastrar_participante'),
            reverse('participante:listar_inscricoes'),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Esperado 200 em {url}')

        inicio = (timezone.now() + timedelta(days=10)).strftime('%Y-%m-%dT%H:%M')
        fim = (timezone.now() + timedelta(days=10, hours=3)).strftime('%Y-%m-%dT%H:%M')
        resp_create = self.client.post(
            reverse('eventos:criar_evento'),
            data={
                'titulo': 'Evento Criado pelo Gerente',
                'descricao': 'Teste de criação.',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': inicio,
                'data_fim': fim,
                'vagas': 40,
                'status': Evento.Status.PLANEJADO,
            },
        )
        self.assertRedirects(resp_create, reverse('eventos:lista_eventos'))
        self.assertTrue(
            Evento.objects.filter(titulo='Evento Criado pelo Gerente').exists()
        )
