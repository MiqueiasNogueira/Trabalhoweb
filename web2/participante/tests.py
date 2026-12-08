from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, close_old_connections, transaction
from django.test import Client, RequestFactory, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from eventos.models import CategoriaEvento, Evento, Local

from .admin import UsuarioAdmin, UsuarioAdminForm
from .forms import FiltroInscricaoForm, ParticipanteForm, UsuarioForm
from .models import Participante, Usuario

User = get_user_model()


def _create_evento(
    titulo='Congresso de Tecnologia',
    days_offset=2,
    vagas=150,
    status=Evento.Status.PLANEJADO,
):
    categoria, _ = CategoriaEvento.objects.get_or_create(nome='Tecnologia')
    local, _ = Local.objects.get_or_create(
        nome='Auditório Central',
        defaults={'endereco': 'Av. Principal, 500', 'capacidade_maxima': 300},
    )
    inicio = timezone.now() + timedelta(days=days_offset)
    fim = inicio + timedelta(hours=4)
    return Evento.objects.create(
        titulo=titulo,
        descricao='Evento para testes de integração.',
        categoria=categoria,
        local=local,
        data_inicio=inicio,
        data_fim=fim,
        vagas=vagas,
        status=status,
    )


def _grant_participante_perms(user, *codenames):
    qs = Permission.objects.filter(content_type__app_label='participante')
    if codenames:
        qs = qs.filter(codename__in=codenames)
    user.user_permissions.set(qs)


class ParticipanteModelTest(TestCase):
    def setUp(self):
        self.evento = _create_evento('Hackathon Web')
        self.usuario = Usuario.objects.create(
            cpf='123.456.789-00',
            matricula='20260001',
            email='maria@exemplo.com',
            senha='hashed_password_example',
            nome='Maria Silva',
        )

    def test_criar_usuario_e_str(self):
        self.assertEqual(str(self.usuario), 'Maria Silva (20260001)')
        self.assertIsNotNone(self.usuario.id)

    def test_usuario_hash_automatico_sem_duplo_hash(self):
        self.assertNotEqual(self.usuario.senha, 'hashed_password_example')
        self.assertTrue(check_password('hashed_password_example', self.usuario.senha))
        hash_original = self.usuario.senha

        self.usuario.nome = 'Maria Silva Atualizada'
        self.usuario.save()
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.senha, hash_original)
        self.assertTrue(check_password('hashed_password_example', self.usuario.senha))

    def test_usuario_rejeita_cpf_e_email_invalidos_e_duplicados(self):
        invalido = Usuario(
            cpf='not-a-cpf',
            matricula='20269999',
            email='nao-e-email',
            senha='senha123',
            nome='Teste Inválido',
        )
        with self.assertRaises(ValidationError) as ctx:
            invalido.full_clean()
        self.assertIn('cpf', ctx.exception.message_dict)
        self.assertIn('email', ctx.exception.message_dict)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Usuario.objects.create(
                    cpf='12345678900',
                    matricula='20269998',
                    email='outro@exemplo.com',
                    senha='senha123',
                    nome='CPF Duplicado',
                )

    def test_criar_participante_com_status_padrao_e_fk_evento(self):
        participante = Participante.objects.create(
            evento=self.evento,
            matricula=self.usuario,
        )
        self.assertEqual(participante.status, 'em_breve')
        self.assertEqual(participante.evento, self.evento)
        self.assertEqual(participante.matricula, self.usuario)
        self.assertIn(participante, self.usuario.participacoes.all())
        self.assertIn(participante, self.evento.participantes.all())
        self.assertIn('Maria Silva', str(participante))
        self.assertIn('Hackathon Web', str(participante))

    def test_impede_inscricao_duplicada_mesmo_usuario_e_evento(self):
        Participante.objects.create(evento=self.evento, matricula=self.usuario)

        duplicado = Participante(evento=self.evento, matricula=self.usuario)
        with self.assertRaises(ValidationError):
            duplicado.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Participante.objects.create(evento=self.evento, matricula=self.usuario)

    def test_impede_inscricao_em_evento_cancelado_ou_encerrado(self):
        ev_cancelado = _create_evento('Evento Cancelado', status=Evento.Status.CANCELADO)
        ev_encerrado = _create_evento('Evento Encerrado', status=Evento.Status.ENCERRADO)

        p_cancelado = Participante(evento=ev_cancelado, matricula=self.usuario)
        with self.assertRaises(ValidationError) as ctx1:
            p_cancelado.full_clean()
        self.assertIn('evento', ctx1.exception.message_dict)

        p_encerrado = Participante(evento=ev_encerrado, matricula=self.usuario)
        with self.assertRaises(ValidationError) as ctx2:
            p_encerrado.full_clean()
        self.assertIn('evento', ctx2.exception.message_dict)

    def test_impede_inscricao_acima_das_vagas_disponiveis(self):
        ev_limitado = _create_evento('Oficina Restrita', vagas=1)
        outro_usuario = Usuario.objects.create(
            cpf='444.555.666-77',
            matricula='20260009',
            email='pedro@exemplo.com',
            senha='senha123',
            nome='Pedro Souza',
        )
        p1 = Participante.objects.create(
            evento=ev_limitado,
            matricula=self.usuario,
            status=Participante.STATUS_CONFIRMADO,
        )

        p2 = Participante(evento=ev_limitado, matricula=outro_usuario)
        with self.assertRaises(ValidationError) as ctx:
            p2.full_clean()
        self.assertIn('evento', ctx.exception.message_dict)

        # Cancelar a primeira inscrição libera a vaga
        p1.status = Participante.STATUS_CANCELADO
        p1.save()
        p2.full_clean()

    def test_cascade_ao_remover_usuario(self):
        Participante.objects.create(evento=self.evento, matricula=self.usuario)
        self.assertEqual(Participante.objects.count(), 1)
        self.usuario.delete()
        self.assertEqual(Participante.objects.count(), 0)

    def test_cascade_ao_remover_evento(self):
        Participante.objects.create(evento=self.evento, matricula=self.usuario)
        self.assertEqual(Participante.objects.count(), 1)
        self.evento.delete()
        self.assertEqual(Participante.objects.count(), 0)


class ParticipanteFormTest(TestCase):
    def setUp(self):
        self.evento = _create_evento('Semana Acadêmica')
        self.usuario = Usuario.objects.create(
            cpf='111.222.333-44',
            matricula='20260002',
            email='joao@exemplo.com',
            senha='secret',
            nome='João Santos',
        )

    def test_participante_form_valido(self):
        form = ParticipanteForm(
            data={
                'matricula': self.usuario.id,
                'evento': self.evento.id,
                'status': 'confirmado',
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_participante_form_invalido_sem_matricula(self):
        form = ParticipanteForm(
            data={
                'matricula': '',
                'evento': self.evento.id,
                'status': 'em_breve',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('matricula', form.errors)

    def test_participante_form_invalido_sem_evento(self):
        form = ParticipanteForm(
            data={
                'matricula': self.usuario.id,
                'evento': '',
                'status': 'em_breve',
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('evento', form.errors)

    def test_participante_form_bloqueia_evento_cancelado_encerrado_lotado_e_duplicado(self):
        ev_cancelado = _create_evento('Cancelado', status=Evento.Status.CANCELADO)
        ev_encerrado = _create_evento('Encerrado', status=Evento.Status.ENCERRADO)
        ev_lotado = _create_evento('Lotado', vagas=1)

        form_cancelado = ParticipanteForm(
            data={'matricula': self.usuario.id, 'evento': ev_cancelado.id, 'status': 'em_breve'}
        )
        self.assertFalse(form_cancelado.is_valid())
        self.assertIn('evento', form_cancelado.errors)

        form_encerrado = ParticipanteForm(
            data={'matricula': self.usuario.id, 'evento': ev_encerrado.id, 'status': 'em_breve'}
        )
        self.assertFalse(form_encerrado.is_valid())
        self.assertIn('evento', form_encerrado.errors)

        Participante.objects.create(evento=ev_lotado, matricula=self.usuario, status='confirmado')
        outro = Usuario.objects.create(
            cpf='777.888.999-00',
            matricula='20260099',
            email='lucas@exemplo.com',
            senha='senha123',
            nome='Lucas Lima',
        )
        form_lotado = ParticipanteForm(
            data={'matricula': outro.id, 'evento': ev_lotado.id, 'status': 'em_breve'}
        )
        self.assertFalse(form_lotado.is_valid())
        self.assertIn('evento', form_lotado.errors)

        Participante.objects.create(evento=self.evento, matricula=self.usuario, status='confirmado')
        form_dup = ParticipanteForm(
            data={'matricula': self.usuario.id, 'evento': self.evento.id, 'status': 'em_breve'}
        )
        self.assertFalse(form_dup.is_valid())

    def test_usuario_form_hash_senha_e_valida_email(self):
        form_invalido = UsuarioForm(
            data={
                'nome': 'Ana Costa',
                'matricula': '20260003',
                'cpf': '999.888.777-66',
                'email': 'email-invalido',
                'senha': 'minha-senha-segura',
            }
        )
        self.assertFalse(form_invalido.is_valid())
        self.assertIn('email', form_invalido.errors)

        form_cpf_invalido = UsuarioForm(
            data={
                'nome': 'Ana Costa',
                'matricula': '20260003',
                'cpf': 'cpf-invalido',
                'email': 'ana@exemplo.com',
                'senha': 'minha-senha-segura',
            }
        )
        self.assertFalse(form_cpf_invalido.is_valid())
        self.assertIn('cpf', form_cpf_invalido.errors)

        form_valido = UsuarioForm(
            data={
                'nome': 'Ana Costa',
                'matricula': '20260003',
                'cpf': '999.888.777-66',
                'email': 'ana@exemplo.com',
                'senha': 'minha-senha-segura',
            }
        )
        self.assertTrue(form_valido.is_valid(), form_valido.errors)
        usuario = form_valido.save()
        self.assertNotEqual(usuario.senha, 'minha-senha-segura')
        self.assertTrue(check_password('minha-senha-segura', usuario.senha))

    def test_usuario_admin_protege_senha_sem_hash_duplo(self):
        site = AdminSite()
        admin_obj = UsuarioAdmin(Usuario, site)
        factory = RequestFactory()
        request = factory.post('/admin/participante/usuario/add/')

        # Criação pelo form do Admin: deve aplicar hash
        form_create = UsuarioAdminForm(
            data={
                'nome': 'Admin Criado',
                'matricula': '20268001',
                'cpf': '555.666.777-88',
                'email': 'admincriado@exemplo.com',
                'senha': 'senha_em_texto_puro',
            }
        )
        self.assertTrue(form_create.is_valid(), form_create.errors)
        novo = form_create.save(commit=False)
        admin_obj.save_model(request, novo, form_create, change=False)
        novo.refresh_from_db()
        self.assertNotEqual(novo.senha, 'senha_em_texto_puro')
        self.assertTrue(check_password('senha_em_texto_puro', novo.senha))
        hash_inicial = novo.senha

        # Edição pelo form do Admin deixando senha em branco: mantém hash sem re-hashear
        form_edit_keep = UsuarioAdminForm(
            data={
                'nome': 'Admin Editado',
                'matricula': '20268001',
                'cpf': '555.666.777-88',
                'email': 'admincriado@exemplo.com',
                'senha': '',
            },
            instance=novo,
        )
        self.assertTrue(form_edit_keep.is_valid(), form_edit_keep.errors)
        editado = form_edit_keep.save(commit=False)
        admin_obj.save_model(request, editado, form_edit_keep, change=True)
        editado.refresh_from_db()
        self.assertEqual(editado.nome, 'Admin Editado')
        self.assertEqual(editado.senha, hash_inicial)
        self.assertTrue(check_password('senha_em_texto_puro', editado.senha))

        # Edição alterando para nova senha: novo hash válido sem duplo hash
        form_edit_new = UsuarioAdminForm(
            data={
                'nome': 'Admin Editado',
                'matricula': '20268001',
                'cpf': '555.666.777-88',
                'email': 'admincriado@exemplo.com',
                'senha': 'nova_senha_segura',
            },
            instance=editado,
        )
        self.assertTrue(form_edit_new.is_valid(), form_edit_new.errors)
        atualizado = form_edit_new.save(commit=False)
        admin_obj.save_model(request, atualizado, form_edit_new, change=True)
        atualizado.refresh_from_db()
        self.assertNotEqual(atualizado.senha, 'nova_senha_segura')
        self.assertNotEqual(atualizado.senha, hash_inicial)
        self.assertTrue(check_password('nova_senha_segura', atualizado.senha))

        # Passar hash já existente diretamente a save_model não provoca hash duplo
        hash_pronto = make_password('outra_senha')
        atualizado.senha = hash_pronto
        admin_obj.save_model(request, atualizado, form_edit_new, change=True)
        atualizado.refresh_from_db()
        self.assertEqual(atualizado.senha, hash_pronto)

    def test_filtro_inscricao_form(self):
        form_ok = FiltroInscricaoForm(
            data={'evento': self.evento.id, 'matricula': '2026', 'status': 'em_breve'}
        )
        self.assertTrue(form_ok.is_valid(), form_ok.errors)

        form_err = FiltroInscricaoForm(data={'evento': 999999})
        self.assertFalse(form_err.is_valid())


class ParticipanteViewsTest(TestCase):
    def setUp(self):
        self.user_full = User.objects.create_user(
            username='gestor_part',
            password='Password123!',
        )
        _grant_participante_perms(self.user_full)

        self.user_sem_perm = User.objects.create_user(
            username='sem_perm_part',
            password='Password123!',
        )

        self.user_so_inscricao = User.objects.create_user(
            username='so_inscricao',
            password='Password123!',
        )
        _grant_participante_perms(self.user_so_inscricao, 'add_participante')

        self.user_so_leitura = User.objects.create_user(
            username='so_leitura',
            password='Password123!',
        )
        _grant_participante_perms(self.user_so_leitura, 'view_participante')

        self.evento1 = _create_evento('Evento Django', days_offset=2)
        self.evento2 = _create_evento('Evento Cloud', days_offset=3)
        self.evento3 = _create_evento('Evento Dados', days_offset=4)
        self.usuario1 = Usuario.objects.create(
            cpf='111.111.111-11',
            matricula='20260101',
            email='alice@exemplo.com',
            senha='pbkdf2_sha256$fake$hash1',
            nome='Alice Ferreira',
        )
        self.usuario2 = Usuario.objects.create(
            cpf='222.222.222-22',
            matricula='20260202',
            email='bruno@exemplo.com',
            senha='pbkdf2_sha256$fake$hash2',
            nome='Bruno Oliveira',
        )

    # ------------------------------------------------------------------
    # Autenticação e Permissões
    # ------------------------------------------------------------------
    def test_anonimo_redireciona_para_login_em_todas_as_rotas(self):
        participante = Participante.objects.create(evento=self.evento1, matricula=self.usuario1)

        url_cad = reverse('participante:cadastrar_participante')
        url_list = reverse('participante:listar_inscricoes')
        url_sair = reverse('participante:sair_evento', args=[participante.id])

        for method, url, data in [
            ('get', url_cad, {}),
            ('post', url_cad, {'matricula': self.usuario2.id, 'evento': self.evento2.id, 'status': 'confirmado'}),
            ('get', url_list, {}),
            ('post', url_list, {'matricula': 'Alice'}),
            ('get', url_sair, {}),
            ('post', url_sair, {}),
        ]:
            resp = getattr(self.client, method)(url, data=data)
            self.assertEqual(resp.status_code, 302, f'Esperado 302 em {method.upper()} {url}')
            self.assertIn('/accounts/login/', resp['Location'])

        # Nenhuma exclusão ou cadastro indevido ocorreu
        self.assertTrue(Participante.objects.filter(id=participante.id).exists())
        self.assertEqual(Participante.objects.count(), 1)

    def test_usuario_autenticado_sem_permissao_recebe_403(self):
        participante = Participante.objects.create(evento=self.evento1, matricula=self.usuario1)
        self.client.force_login(self.user_sem_perm)

        url_cad = reverse('participante:cadastrar_participante')
        url_list = reverse('participante:listar_inscricoes')
        url_sair = reverse('participante:sair_evento', args=[participante.id])

        self.assertEqual(self.client.get(url_cad).status_code, 403)
        self.assertEqual(
            self.client.post(
                url_cad,
                data={'matricula': self.usuario2.id, 'evento': self.evento2.id, 'status': 'confirmado'},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get(url_list).status_code, 403)
        self.assertEqual(self.client.post(url_list, data={'matricula': 'Alice'}).status_code, 403)
        self.assertEqual(self.client.get(url_sair).status_code, 403)
        self.assertEqual(self.client.post(url_sair).status_code, 403)
        self.assertTrue(Participante.objects.filter(id=participante.id).exists())

    def test_permissao_granular_para_cadastro_de_usuario_auxiliar(self):
        self.client.force_login(self.user_so_inscricao)
        url = reverse('participante:cadastrar_participante')

        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertNotContains(resp_get, 'Cadastrar Novo Usuário')

        resp_post_usuario = self.client.post(
            url,
            data={
                'form_type': 'usuario',
                'usuario-nome': 'Sem Perm',
                'usuario-matricula': '20269001',
                'usuario-cpf': '444.444.444-44',
                'usuario-email': 'semperm@exemplo.com',
                'usuario-senha': 'senha12345',
            },
        )
        self.assertEqual(resp_post_usuario.status_code, 403)
        self.assertFalse(Usuario.objects.filter(matricula='20269001').exists())

    def test_permissao_somente_leitura_oculta_botoes_e_bloqueia_exclusao(self):
        participante = Participante.objects.create(evento=self.evento1, matricula=self.usuario1)
        self.client.force_login(self.user_so_leitura)

        resp = self.client.get(reverse('participante:listar_inscricoes'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'Sair do Evento')
        self.assertNotContains(resp, 'Nova Inscrição')

        resp_del = self.client.post(reverse('participante:sair_evento', args=[participante.id]))
        self.assertEqual(resp_del.status_code, 403)
        self.assertTrue(Participante.objects.filter(id=participante.id).exists())

    # ------------------------------------------------------------------
    # Operações Autorizadas e Regras de Negócio
    # ------------------------------------------------------------------
    def test_cadastrar_participante_get(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        self.assertEqual(url, '/participante/')

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'participante/inscricao_evento.html')
        self.assertContains(response, reverse('participante:listar_inscricoes'))
        self.assertContains(response, 'Evento Django')

    def test_cadastrar_participante_post_sucesso(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        response = self.client.post(
            url,
            data={
                'matricula': self.usuario1.id,
                'evento': self.evento1.id,
                'status': 'confirmado',
            },
        )
        self.assertRedirects(response, reverse('participante:listar_inscricoes'))
        self.assertEqual(Participante.objects.count(), 1)
        inscricao = Participante.objects.first()
        self.assertEqual(inscricao.matricula, self.usuario1)
        self.assertEqual(inscricao.evento, self.evento1)
        self.assertEqual(inscricao.status, 'confirmado')

    def test_cadastrar_participante_post_duplicado_e_evento_lotado_rejeitados(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        ev_vaga_unica = _create_evento('Evento Vaga Única', vagas=1)

        # Primeira inscrição OK
        resp1 = self.client.post(
            url,
            data={'matricula': self.usuario1.id, 'evento': ev_vaga_unica.id, 'status': 'confirmado'},
        )
        self.assertRedirects(resp1, reverse('participante:listar_inscricoes'))

        # Mesma pessoa no mesmo evento -> bloqueado
        resp_dup = self.client.post(
            url,
            data={'matricula': self.usuario1.id, 'evento': ev_vaga_unica.id, 'status': 'em_breve'},
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(Participante.objects.filter(evento=ev_vaga_unica).count(), 1)

        # Segunda pessoa no evento lotado -> bloqueado
        resp_lotado = self.client.post(
            url,
            data={'matricula': self.usuario2.id, 'evento': ev_vaga_unica.id, 'status': 'em_breve'},
        )
        self.assertEqual(resp_lotado.status_code, 200)
        self.assertIn('evento', resp_lotado.context['form'].errors)
        self.assertEqual(Participante.objects.filter(evento=ev_vaga_unica).count(), 1)

    def test_cadastrar_participante_post_invalido_reexibe_erros(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        response = self.client.post(
            url,
            data={
                'matricula': '',
                'evento': 999999,
                'status': 'em_breve',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'participante/inscricao_evento.html')
        self.assertEqual(Participante.objects.count(), 0)
        self.assertTrue(response.context['form'].errors)

    def test_cadastrar_usuario_via_form_auxiliar(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        response = self.client.post(
            url,
            data={
                'form_type': 'usuario',
                'usuario-nome': 'Carla Dias',
                'usuario-matricula': '20260303',
                'usuario-cpf': '333.333.333-33',
                'usuario-email': 'carla@exemplo.com',
                'usuario-senha': 'senha12345',
            },
        )
        self.assertRedirects(response, url)
        self.assertTrue(Usuario.objects.filter(matricula='20260303').exists())

    def test_listar_inscricoes_get_vazio(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:listar_inscricoes')
        self.assertEqual(url, '/participante/inscricoes/')

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'participante/eventos_inscritos.html')
        self.assertEqual(list(response.context['participantes']), [])
        self.assertContains(response, 'Nenhuma inscrição encontrada.')

    def test_listar_inscricoes_get_com_registros_e_badges(self):
        self.client.force_login(self.user_full)
        p1 = Participante.objects.create(evento=self.evento1, status='em_breve', matricula=self.usuario1)
        p2 = Participante.objects.create(evento=self.evento2, status='confirmado', matricula=self.usuario2)
        p3 = Participante.objects.create(evento=self.evento3, status='cancelado', matricula=self.usuario1)

        response = self.client.get(reverse('participante:listar_inscricoes'))
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(list(response.context['participantes']), [p1, p2, p3])
        self.assertContains(response, 'Evento Django')
        self.assertContains(response, 'Evento Cloud')
        self.assertContains(response, 'Evento Dados')
        self.assertContains(response, 'badge-subtle-warning')
        self.assertContains(response, 'badge-subtle-success')
        self.assertContains(response, 'badge-subtle-danger')
        self.assertContains(response, reverse('participante:sair_evento', args=[p1.id]))
        self.assertContains(response, "Confirma que deseja sair deste evento?")

    def test_listar_inscricoes_post_filtros(self):
        self.client.force_login(self.user_full)
        p1 = Participante.objects.create(evento=self.evento1, status='em_breve', matricula=self.usuario1)
        p2 = Participante.objects.create(evento=self.evento2, status='confirmado', matricula=self.usuario2)

        url = reverse('participante:listar_inscricoes')

        resp_evento = self.client.post(url, data={'evento': self.evento1.id})
        self.assertEqual(resp_evento.status_code, 200)
        self.assertEqual(list(resp_evento.context['participantes']), [p1])

        resp_matricula = self.client.post(url, data={'matricula': '20260202'})
        self.assertEqual(resp_matricula.status_code, 200)
        self.assertEqual(list(resp_matricula.context['participantes']), [p2])

        resp_nome = self.client.post(url, data={'matricula': 'Alice'})
        self.assertEqual(resp_nome.status_code, 200)
        self.assertEqual(list(resp_nome.context['participantes']), [p1])

        resp_status = self.client.post(url, data={'status': 'confirmado'})
        self.assertEqual(resp_status.status_code, 200)
        self.assertEqual(list(resp_status.context['participantes']), [p2])

    def test_sair_evento_post_remove_registro(self):
        self.client.force_login(self.user_full)
        participante = Participante.objects.create(evento=self.evento1, matricula=self.usuario1)
        url = reverse('participante:sair_evento', args=[participante.id])
        self.assertEqual(url, f'/participante/sair_do_evento/{participante.id}/')

        response = self.client.post(url)
        self.assertRedirects(response, reverse('participante:listar_inscricoes'))
        self.assertFalse(Participante.objects.filter(id=participante.id).exists())

    def test_sair_evento_get_nao_permitido(self):
        self.client.force_login(self.user_full)
        participante = Participante.objects.create(evento=self.evento1, matricula=self.usuario1)
        url = reverse('participante:sair_evento', args=[participante.id])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Participante.objects.filter(id=participante.id).exists())

    def test_sair_evento_inexistente_retorna_404(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:sair_evento', args=[99999])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 404)

    def test_usuario_somente_leitura_recebe_link_para_inscricoes_na_home_e_navbar(self):
        self.client.force_login(self.user_so_leitura)
        resp_home = self.client.get(reverse('home'))
        self.assertEqual(resp_home.status_code, 200)
        url_list = reverse('participante:listar_inscricoes')
        self.assertContains(resp_home, f'href="{url_list}"')

        resp_list = self.client.get(url_list)
        self.assertEqual(resp_list.status_code, 200)

    def test_revalidacao_sob_lock_rejeita_evento_cancelado_ou_removido_concorrentemente(self):
        self.client.force_login(self.user_full)
        url = reverse('participante:cadastrar_participante')
        original_is_valid = ParticipanteForm.is_valid

        def cancelar_apos_validacao(form_self):
            valido = original_is_valid(form_self)
            Evento.objects.filter(pk=self.evento1.pk).update(status=Evento.Status.CANCELADO)
            return valido

        with patch.object(ParticipanteForm, 'is_valid', autospec=True, side_effect=cancelar_apos_validacao):
            resp = self.client.post(
                url,
                data={
                    'matricula': self.usuario1.id,
                    'evento': self.evento1.id,
                    'status': 'confirmado',
                },
            )
        self.assertEqual(resp.status_code, 200)
        self.assertIn('evento', resp.context['form'].errors)
        self.assertEqual(Participante.objects.filter(evento=self.evento1).count(), 0)

        def remover_apos_validacao(form_self):
            valido = original_is_valid(form_self)
            Evento.objects.filter(pk=self.evento2.pk).delete()
            return valido

        with patch.object(ParticipanteForm, 'is_valid', autospec=True, side_effect=remover_apos_validacao):
            resp_del = self.client.post(
                url,
                data={
                    'matricula': self.usuario1.id,
                    'evento': self.evento2.id,
                    'status': 'confirmado',
                },
            )
        self.assertEqual(resp_del.status_code, 200)
        self.assertIn('evento', resp_del.context['form'].errors)
        self.assertEqual(Participante.objects.count(), 0)

    def test_usuario_admin_http_hash_e_preservacao_sem_duplo_hash(self):
        superuser = User.objects.create_superuser(
            username='admin_part_test',
            email='admin@exemplo.com',
            password='Password123!',
        )
        self.client.force_login(superuser)

        add_url = reverse('admin:participante_usuario_add')
        resp_add = self.client.post(
            add_url,
            data={
                'nome': 'Usuário Via Admin',
                'matricula': '20269501',
                'cpf': '666.777.888-99',
                'email': 'viaadmin@exemplo.com',
                'senha': 'SenhaPlanaAdmin123!',
            },
        )
        self.assertEqual(resp_add.status_code, 302)
        usuario = Usuario.objects.get(matricula='20269501')
        self.assertNotEqual(usuario.senha, 'SenhaPlanaAdmin123!')
        self.assertTrue(check_password('SenhaPlanaAdmin123!', usuario.senha))
        hash_original = usuario.senha

        change_url = reverse('admin:participante_usuario_change', args=[usuario.pk])
        resp_change = self.client.post(
            change_url,
            data={
                'nome': 'Usuário Via Admin Editado',
                'matricula': '20269501',
                'cpf': '666.777.888-99',
                'email': 'viaadmin@exemplo.com',
                'senha': '',
            },
        )
        self.assertEqual(resp_change.status_code, 302)
        usuario.refresh_from_db()
        self.assertEqual(usuario.nome, 'Usuário Via Admin Editado')
        self.assertEqual(usuario.senha, hash_original)
        self.assertTrue(check_password('SenhaPlanaAdmin123!', usuario.senha))


class ParticipanteConcorrenciaTest(TransactionTestCase):
    def test_inscricao_concorrente_na_ultima_vaga_permite_apenas_um_participante(self):
        gestor = User.objects.create_user(username='gestor_conc', password='Password123!')
        _grant_participante_perms(gestor)

        evento = _create_evento('Evento Concorrente', vagas=1)
        u1 = Usuario.objects.create(
            cpf='101.202.303-04',
            matricula='20267001',
            email='conc1@exemplo.com',
            senha='Password123!',
            nome='Concorrente Um',
        )
        u2 = Usuario.objects.create(
            cpf='404.505.606-07',
            matricula='20267002',
            email='conc2@exemplo.com',
            senha='Password123!',
            nome='Concorrente Dois',
        )
        url = reverse('participante:cadastrar_participante')

        def tentar_inscrever(usuario_id):
            close_old_connections()
            try:
                client = Client()
                client.force_login(gestor)
                resp = client.post(
                    url,
                    data={'matricula': usuario_id, 'evento': evento.id, 'status': 'confirmado'},
                )
                return resp.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(tentar_inscrever, [u1.id, u2.id]))

        self.assertEqual(Participante.objects.filter(evento=evento).count(), 1)
        self.assertEqual(sorted(statuses), [200, 302])
