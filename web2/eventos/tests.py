from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import CategoriaEventoForm, EventoForm, LocalForm
from .models import CategoriaEvento, Evento, Local

User = get_user_model()


class EventosModelsTests(TestCase):
    def setUp(self):
        self.categoria = CategoriaEvento.objects.create(
            nome='Simpósio',
            descricao='Eventos científicos anuais',
            ativo=True,
        )
        self.local = Local.objects.create(
            nome='Auditório Central',
            endereco='Bloco A, Térreo',
            capacidade_maxima=100,
            descricao='Equipado com projeção e som',
            ativo=True,
        )
        self.inicio = timezone.now() + timedelta(days=2)
        self.fim = self.inicio + timedelta(hours=3)

    def test_str_representations(self):
        evento = Evento.objects.create(
            titulo='Simpósio de IA',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=50,
        )
        self.assertEqual(str(self.categoria), 'Simpósio')
        self.assertEqual(str(self.local), 'Auditório Central')
        self.assertEqual(str(evento), 'Simpósio de IA')

    def test_default_ordering(self):
        CategoriaEvento.objects.create(nome='Congresso')
        Local.objects.create(nome='Anfiteatro', endereco='Bloco B', capacidade_maxima=50)

        nomes_categorias = list(CategoriaEvento.objects.values_list('nome', flat=True))
        nomes_locais = list(Local.objects.values_list('nome', flat=True))
        self.assertEqual(nomes_categorias, sorted(nomes_categorias))
        self.assertEqual(nomes_locais, sorted(nomes_locais))

        ev_tarde = Evento.objects.create(
            titulo='Evento Tardio',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio + timedelta(days=5),
            data_fim=self.inicio + timedelta(days=5, hours=2),
            vagas=10,
        )
        ev_cedo = Evento.objects.create(
            titulo='Evento Cedo',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=10,
        )
        self.assertEqual(list(Evento.objects.all()), [ev_cedo, ev_tarde])

    def test_categoria_nome_unique(self):
        with self.assertRaises(IntegrityError):
            CategoriaEvento.objects.create(nome='Simpósio')

    def test_local_capacidade_minima(self):
        local_invalido = Local(nome='Sala Zero', endereco='Bloco Z', capacidade_maxima=0)
        with self.assertRaises(ValidationError) as ctx:
            local_invalido.full_clean()
        self.assertIn('capacidade_maxima', ctx.exception.message_dict)

    def test_evento_rejeita_data_fim_menor_ou_igual_data_inicio(self):
        evento_igual = Evento(
            titulo='Evento Mesma Hora',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.inicio,
            vagas=10,
        )
        with self.assertRaises(ValidationError) as ctx:
            evento_igual.full_clean()
        self.assertIn('data_fim', ctx.exception.message_dict)

        evento_anterior = Evento(
            titulo='Evento Invertido',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.inicio - timedelta(hours=1),
            vagas=10,
        )
        with self.assertRaises(ValidationError) as ctx2:
            evento_anterior.full_clean()
        self.assertIn('data_fim', ctx2.exception.message_dict)

    def test_evento_rejeita_vagas_acima_da_capacidade_local(self):
        evento = Evento(
            titulo='Evento Lotado',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=101,
        )
        with self.assertRaises(ValidationError) as ctx:
            evento.full_clean()
        self.assertIn('vagas', ctx.exception.message_dict)

    def test_evento_aceita_vagas_iguais_a_capacidade_local(self):
        evento = Evento(
            titulo='Evento Capacidade Máxima',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=100,
        )
        evento.full_clean()

    def test_protect_impede_excluir_categoria_ou_local_vinculado(self):
        Evento.objects.create(
            titulo='Evento Protegido',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=20,
        )
        with self.assertRaises(ProtectedError):
            self.categoria.delete()
        with self.assertRaises(ProtectedError):
            self.local.delete()

    def test_local_impede_reduzir_capacidade_abaixo_das_vagas_de_eventos_associados(self):
        Evento.objects.create(
            titulo='Evento Capacidade 60',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=60,
        )
        self.local.capacidade_maxima = 50
        with self.assertRaises(ValidationError) as ctx:
            self.local.full_clean()
        self.assertIn('capacidade_maxima', ctx.exception.message_dict)

        self.local.capacidade_maxima = 60
        self.local.full_clean()

    def test_evento_rejeita_categoria_ou_local_inativos_e_preserva_vinculo_na_edicao(self):
        cat_inativa = CategoriaEvento.objects.create(nome='Cat Inativa', ativo=False)
        loc_inativo = Local.objects.create(
            nome='Local Inativo', endereco='Bloco Z', capacidade_maxima=50, ativo=False
        )

        ev_novo = Evento(
            titulo='Novo Com Inativos',
            categoria=cat_inativa,
            local=loc_inativo,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=10,
        )
        with self.assertRaises(ValidationError) as ctx:
            ev_novo.full_clean()
        self.assertIn('categoria', ctx.exception.message_dict)
        self.assertIn('local', ctx.exception.message_dict)

        # Evento criado com cadastros ativos e depois inativados pode ser editado mantendo-os
        ev_existente = Evento.objects.create(
            titulo='Evento Existente',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=20,
        )
        self.categoria.ativo = False
        self.categoria.save()
        self.local.ativo = False
        self.local.save()

        ev_existente.titulo = 'Evento Existente Editado'
        ev_existente.full_clean()

        # Mas não pode trocar para OUTRA categoria inativa
        ev_existente.categoria = cat_inativa
        with self.assertRaises(ValidationError) as ctx2:
            ev_existente.full_clean()
        self.assertIn('categoria', ctx2.exception.message_dict)


class EventosFormsTests(TestCase):
    def setUp(self):
        self.categoria = CategoriaEvento.objects.create(nome='Workshop')
        self.local = Local.objects.create(nome='Lab 01', endereco='Bloco C', capacidade_maxima=30)

    def test_categoria_form_valido(self):
        form = CategoriaEventoForm(data={'nome': 'Palestra', 'descricao': 'Descrição', 'ativo': True})
        self.assertTrue(form.is_valid())

    def test_local_form_valido(self):
        form = LocalForm(
            data={
                'nome': 'Sala 102',
                'endereco': 'Prédio 2',
                'capacidade_maxima': 40,
                'descricao': 'Sala climatizada',
                'ativo': True,
            }
        )
        self.assertTrue(form.is_valid())

    def test_evento_form_validacoes_data_e_vagas(self):
        form = EventoForm(
            data={
                'titulo': 'Workshop Django',
                'descricao': 'Prática intensiva',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-10-10T14:00',
                'data_fim': '2026-10-10T12:00',
                'vagas': 50,
                'status': Evento.Status.PLANEJADO,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('data_fim', form.errors)
        self.assertIn('vagas', form.errors)

    def test_evento_form_valido(self):
        form = EventoForm(
            data={
                'titulo': 'Workshop Django',
                'descricao': 'Prática intensiva',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-10-10T14:00',
                'data_fim': '2026-10-10T17:00',
                'vagas': 30,
                'status': Evento.Status.EM_ANDAMENTO,
            }
        )
        self.assertTrue(form.is_valid())

    def test_local_form_impede_reduzir_capacidade_abaixo_de_evento(self):
        inicio = timezone.now() + timedelta(days=2)
        Evento.objects.create(
            titulo='Workshop Lotado',
            categoria=self.categoria,
            local=self.local,
            data_inicio=inicio,
            data_fim=inicio + timedelta(hours=2),
            vagas=25,
        )
        form_invalido = LocalForm(
            data={
                'nome': self.local.nome,
                'endereco': self.local.endereco,
                'capacidade_maxima': 20,
                'descricao': '',
                'ativo': True,
            },
            instance=self.local,
        )
        self.assertFalse(form_invalido.is_valid())
        self.assertIn('capacidade_maxima', form_invalido.errors)

        form_valido = LocalForm(
            data={
                'nome': self.local.nome,
                'endereco': self.local.endereco,
                'capacidade_maxima': 25,
                'descricao': '',
                'ativo': True,
            },
            instance=self.local,
        )
        self.assertTrue(form_valido.is_valid(), form_valido.errors)

    def test_evento_form_filtra_inativos_e_preserva_existentes_na_edicao(self):
        cat_inativa = CategoriaEvento.objects.create(nome='Inativa', ativo=False)
        loc_inativo = Local.objects.create(
            nome='Local Inativo', endereco='Bloco X', capacidade_maxima=40, ativo=False
        )

        form_novo = EventoForm()
        self.assertNotIn(cat_inativa, form_novo.fields['categoria'].queryset)
        self.assertNotIn(loc_inativo, form_novo.fields['local'].queryset)

        form_post_inativo = EventoForm(
            data={
                'titulo': 'Evento Inativo',
                'descricao': '',
                'categoria': cat_inativa.pk,
                'local': loc_inativo.pk,
                'data_inicio': '2026-10-10T14:00',
                'data_fim': '2026-10-10T17:00',
                'vagas': 10,
                'status': Evento.Status.PLANEJADO,
            }
        )
        self.assertFalse(form_post_inativo.is_valid())
        self.assertIn('categoria', form_post_inativo.errors)
        self.assertIn('local', form_post_inativo.errors)

        # Evento já existente cujas referências foram inativadas posteriormente
        inicio = timezone.now() + timedelta(days=3)
        evento = Evento.objects.create(
            titulo='Evento Antigo',
            categoria=self.categoria,
            local=self.local,
            data_inicio=inicio,
            data_fim=inicio + timedelta(hours=2),
            vagas=15,
        )
        self.categoria.ativo = False
        self.categoria.save()
        self.local.ativo = False
        self.local.save()

        form_edicao = EventoForm(instance=evento)
        self.assertIn(self.categoria, form_edicao.fields['categoria'].queryset)
        self.assertIn(self.local, form_edicao.fields['local'].queryset)
        self.assertNotIn(cat_inativa, form_edicao.fields['categoria'].queryset)

        form_edicao_post = EventoForm(
            data={
                'titulo': 'Evento Antigo Atualizado',
                'descricao': 'Nova desc',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-10-10T14:00',
                'data_fim': '2026-10-10T17:00',
                'vagas': 15,
                'status': Evento.Status.PLANEJADO,
            },
            instance=evento,
        )
        self.assertTrue(form_edicao_post.is_valid(), form_edicao_post.errors)


class EventosViewsTests(TestCase):
    def setUp(self):
        self.user_full = User.objects.create_user(username='gestor', password='Password123!')
        perms = Permission.objects.filter(content_type__app_label='eventos')
        self.user_full.user_permissions.set(perms)

        self.user_sem_perm = User.objects.create_user(username='comum', password='Password123!')

        self.categoria = CategoriaEvento.objects.create(nome='Seminário', descricao='Seminários acadêmicos')
        self.local = Local.objects.create(nome='Auditório Norte', endereco='Campus I', capacidade_maxima=80)
        self.inicio = timezone.now() + timedelta(days=3)
        self.fim = self.inicio + timedelta(hours=2)
        self.evento = Evento.objects.create(
            titulo='Seminário de Engenharia',
            descricao='Apresentação de pesquisas',
            categoria=self.categoria,
            local=self.local,
            data_inicio=self.inicio,
            data_fim=self.fim,
            vagas=40,
            status=Evento.Status.PLANEJADO,
        )

    # ------------------------------------------------------------------
    # Autenticação, Permissões e Métodos HTTP
    # ------------------------------------------------------------------
    def test_anonimo_redireciona_para_login(self):
        urls = [
            reverse('eventos:lista_eventos'),
            reverse('eventos:criar_evento'),
            reverse('eventos:detalhe_evento', args=[self.evento.pk]),
            reverse('eventos:editar_evento', args=[self.evento.pk]),
            reverse('eventos:lista_categorias'),
            reverse('eventos:criar_categoria'),
            reverse('eventos:detalhe_categoria', args=[self.categoria.pk]),
            reverse('eventos:editar_categoria', args=[self.categoria.pk]),
            reverse('eventos:lista_locais'),
            reverse('eventos:criar_local'),
            reverse('eventos:detalhe_local', args=[self.local.pk]),
            reverse('eventos:editar_local', args=[self.local.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, f'Falha de redirecionamento em {url}')
            self.assertIn('/accounts/login/', response.url)

        for url in [
            reverse('eventos:excluir_evento', args=[self.evento.pk]),
            reverse('eventos:excluir_categoria', args=[self.categoria.pk]),
            reverse('eventos:excluir_local', args=[self.local.pk]),
        ]:
            response = self.client.post(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn('/accounts/login/', response.url)

    def test_usuario_sem_permissao_recebe_403(self):
        self.client.force_login(self.user_sem_perm)

        get_urls = [
            reverse('eventos:lista_eventos'),
            reverse('eventos:criar_evento'),
            reverse('eventos:detalhe_evento', args=[self.evento.pk]),
            reverse('eventos:editar_evento', args=[self.evento.pk]),
            reverse('eventos:lista_categorias'),
            reverse('eventos:criar_categoria'),
            reverse('eventos:detalhe_categoria', args=[self.categoria.pk]),
            reverse('eventos:editar_categoria', args=[self.categoria.pk]),
            reverse('eventos:lista_locais'),
            reverse('eventos:criar_local'),
            reverse('eventos:detalhe_local', args=[self.local.pk]),
            reverse('eventos:editar_local', args=[self.local.pk]),
        ]
        for url in get_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 403, f'Esperado 403 em {url}')

        post_urls = [
            reverse('eventos:excluir_evento', args=[self.evento.pk]),
            reverse('eventos:excluir_categoria', args=[self.categoria.pk]),
            reverse('eventos:excluir_local', args=[self.local.pk]),
        ]
        for url in post_urls:
            response = self.client.post(url)
            self.assertEqual(response.status_code, 403, f'Esperado 403 em {url}')

    def test_metodos_http_invalidos_retornam_405(self):
        self.client.force_login(self.user_full)

        # Exclusões não aceitam GET
        self.assertEqual(self.client.get(reverse('eventos:excluir_evento', args=[self.evento.pk])).status_code, 405)
        self.assertEqual(
            self.client.get(reverse('eventos:excluir_categoria', args=[self.categoria.pk])).status_code,
            405,
        )
        self.assertEqual(self.client.get(reverse('eventos:excluir_local', args=[self.local.pk])).status_code, 405)

        # Listagens e detalhes não aceitam POST
        self.assertEqual(self.client.post(reverse('eventos:lista_eventos')).status_code, 405)
        self.assertEqual(self.client.post(reverse('eventos:detalhe_evento', args=[self.evento.pk])).status_code, 405)
        self.assertEqual(self.client.post(reverse('eventos:lista_categorias')).status_code, 405)
        self.assertEqual(self.client.post(reverse('eventos:lista_locais')).status_code, 405)

    # ------------------------------------------------------------------
    # CRUD de Categorias
    # ------------------------------------------------------------------
    def test_crud_categoria_completo(self):
        self.client.force_login(self.user_full)

        # Lista
        resp = self.client.get(reverse('eventos:lista_categorias'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'eventos/categorias/lista.html')
        self.assertContains(resp, 'Seminário')

        # Criar (GET)
        resp_get = self.client.get(reverse('eventos:criar_categoria'))
        self.assertEqual(resp_get.status_code, 200)
        self.assertTemplateUsed(resp_get, 'eventos/categorias/form.html')
        self.assertEqual(resp_get.context['titulo_pagina'], 'Nova Categoria')

        # Criar (POST)
        resp_post = self.client.post(
            reverse('eventos:criar_categoria'),
            {'nome': 'Mesa Redonda', 'descricao': 'Debates abertos', 'ativo': 'on'},
        )
        self.assertRedirects(resp_post, reverse('eventos:lista_categorias'))
        nova = CategoriaEvento.objects.get(nome='Mesa Redonda')

        # Detalhe
        resp_det = self.client.get(reverse('eventos:detalhe_categoria', args=[nova.pk]))
        self.assertEqual(resp_det.status_code, 200)
        self.assertTemplateUsed(resp_det, 'eventos/categorias/detalhe.html')
        self.assertIn('eventos_relacionados', resp_det.context)

        # Editar (GET + POST)
        resp_ed_get = self.client.get(reverse('eventos:editar_categoria', args=[nova.pk]))
        self.assertEqual(resp_ed_get.status_code, 200)
        self.assertEqual(resp_ed_get.context['titulo_pagina'], 'Editar Categoria')

        resp_ed_post = self.client.post(
            reverse('eventos:editar_categoria', args=[nova.pk]),
            {'nome': 'Mesa Redonda Atualizada', 'descricao': 'Nova desc', 'ativo': ''},
        )
        self.assertRedirects(resp_ed_post, reverse('eventos:detalhe_categoria', args=[nova.pk]))
        nova.refresh_from_db()
        self.assertEqual(nova.nome, 'Mesa Redonda Atualizada')
        self.assertFalse(nova.ativo)

        # Excluir sem vínculo
        resp_del = self.client.post(reverse('eventos:excluir_categoria', args=[nova.pk]))
        self.assertRedirects(resp_del, reverse('eventos:lista_categorias'))
        self.assertFalse(CategoriaEvento.objects.filter(pk=nova.pk).exists())

    def test_excluir_categoria_vinculada_trata_protected_error(self):
        self.client.force_login(self.user_full)
        resp = self.client.post(reverse('eventos:excluir_categoria', args=[self.categoria.pk]))
        self.assertRedirects(resp, reverse('eventos:lista_categorias'))
        self.assertTrue(CategoriaEvento.objects.filter(pk=self.categoria.pk).exists())
        msgs = [m.message for m in get_messages(resp.wsgi_request)]
        self.assertTrue(any('Não é possível excluir' in msg for msg in msgs))

    # ------------------------------------------------------------------
    # CRUD de Locais
    # ------------------------------------------------------------------
    def test_crud_local_completo(self):
        self.client.force_login(self.user_full)

        # Lista
        resp = self.client.get(reverse('eventos:lista_locais'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'eventos/locais/lista.html')
        self.assertContains(resp, 'Auditório Norte')

        # Criar (GET + POST)
        resp_get = self.client.get(reverse('eventos:criar_local'))
        self.assertEqual(resp_get.status_code, 200)
        self.assertTemplateUsed(resp_get, 'eventos/locais/form.html')
        self.assertEqual(resp_get.context['titulo_pagina'], 'Novo Local')

        resp_post = self.client.post(
            reverse('eventos:criar_local'),
            {
                'nome': 'Sala Multimídia',
                'endereco': 'Bloco D, Sala 12',
                'capacidade_maxima': 45,
                'descricao': 'Com projetor 4K',
                'ativo': 'on',
            },
        )
        self.assertRedirects(resp_post, reverse('eventos:lista_locais'))
        novo_local = Local.objects.get(nome='Sala Multimídia')

        # Detalhe
        resp_det = self.client.get(reverse('eventos:detalhe_local', args=[novo_local.pk]))
        self.assertEqual(resp_det.status_code, 200)
        self.assertTemplateUsed(resp_det, 'eventos/locais/detalhe.html')
        self.assertIn('eventos_relacionados', resp_det.context)

        # Editar (GET + POST)
        resp_ed_get = self.client.get(reverse('eventos:editar_local', args=[novo_local.pk]))
        self.assertEqual(resp_ed_get.status_code, 200)
        self.assertEqual(resp_ed_get.context['titulo_pagina'], 'Editar Local')

        resp_ed_post = self.client.post(
            reverse('eventos:editar_local', args=[novo_local.pk]),
            {
                'nome': 'Sala Multimídia II',
                'endereco': 'Bloco D, Sala 14',
                'capacidade_maxima': 60,
                'descricao': 'Atualizada',
                'ativo': 'on',
            },
        )
        self.assertRedirects(resp_ed_post, reverse('eventos:detalhe_local', args=[novo_local.pk]))
        novo_local.refresh_from_db()
        self.assertEqual(novo_local.capacidade_maxima, 60)

        # Excluir sem vínculo
        resp_del = self.client.post(reverse('eventos:excluir_local', args=[novo_local.pk]))
        self.assertRedirects(resp_del, reverse('eventos:lista_locais'))
        self.assertFalse(Local.objects.filter(pk=novo_local.pk).exists())

    def test_excluir_local_vinculado_trata_protected_error(self):
        self.client.force_login(self.user_full)
        resp = self.client.post(reverse('eventos:excluir_local', args=[self.local.pk]))
        self.assertRedirects(resp, reverse('eventos:lista_locais'))
        self.assertTrue(Local.objects.filter(pk=self.local.pk).exists())
        msgs = [m.message for m in get_messages(resp.wsgi_request)]
        self.assertTrue(any('Não é possível excluir' in msg for msg in msgs))

    # ------------------------------------------------------------------
    # CRUD de Eventos
    # ------------------------------------------------------------------
    def test_crud_evento_completo(self):
        self.client.force_login(self.user_full)

        # Lista
        resp = self.client.get(reverse('eventos:lista_eventos'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'eventos/lista.html')
        self.assertContains(resp, 'Seminário de Engenharia')

        # Criar (GET)
        resp_get = self.client.get(reverse('eventos:criar_evento'))
        self.assertEqual(resp_get.status_code, 200)
        self.assertTemplateUsed(resp_get, 'eventos/form.html')
        self.assertEqual(resp_get.context['titulo_pagina'], 'Novo Evento')

        # Criar inválido (data_fim <= data_inicio e vagas > capacidade)
        resp_inv = self.client.post(
            reverse('eventos:criar_evento'),
            {
                'titulo': 'Evento Inválido',
                'descricao': '',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-11-10T15:00',
                'data_fim': '2026-11-10T14:00',
                'vagas': 500,
                'status': Evento.Status.PLANEJADO,
            },
        )
        self.assertEqual(resp_inv.status_code, 200)
        self.assertTemplateUsed(resp_inv, 'eventos/form.html')
        self.assertIn('data_fim', resp_inv.context['form'].errors)
        self.assertIn('vagas', resp_inv.context['form'].errors)

        # Criar válido (POST)
        resp_post = self.client.post(
            reverse('eventos:criar_evento'),
            {
                'titulo': 'Feira de Tecnologia',
                'descricao': 'Exposição de projetos',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-11-10T09:00',
                'data_fim': '2026-11-10T18:00',
                'vagas': 75,
                'status': Evento.Status.PLANEJADO,
            },
        )
        self.assertRedirects(resp_post, reverse('eventos:lista_eventos'))
        novo_evento = Evento.objects.get(titulo='Feira de Tecnologia')

        # Detalhe
        resp_det = self.client.get(reverse('eventos:detalhe_evento', args=[novo_evento.pk]))
        self.assertEqual(resp_det.status_code, 200)
        self.assertTemplateUsed(resp_det, 'eventos/detalhe.html')
        self.assertContains(resp_det, 'Feira de Tecnologia')

        # Editar (GET + POST)
        resp_ed_get = self.client.get(reverse('eventos:editar_evento', args=[novo_evento.pk]))
        self.assertEqual(resp_ed_get.status_code, 200)
        self.assertEqual(resp_ed_get.context['titulo_pagina'], 'Editar Evento')

        resp_ed_post = self.client.post(
            reverse('eventos:editar_evento', args=[novo_evento.pk]),
            {
                'titulo': 'Feira de Tecnologia 2026',
                'descricao': 'Atualizado',
                'categoria': self.categoria.pk,
                'local': self.local.pk,
                'data_inicio': '2026-11-10T09:00',
                'data_fim': '2026-11-10T19:00',
                'vagas': 80,
                'status': Evento.Status.EM_ANDAMENTO,
            },
        )
        self.assertRedirects(resp_ed_post, reverse('eventos:detalhe_evento', args=[novo_evento.pk]))
        novo_evento.refresh_from_db()
        self.assertEqual(novo_evento.titulo, 'Feira de Tecnologia 2026')
        self.assertEqual(novo_evento.status, Evento.Status.EM_ANDAMENTO)

        # Excluir
        resp_del = self.client.post(reverse('eventos:excluir_evento', args=[novo_evento.pk]))
        self.assertRedirects(resp_del, reverse('eventos:lista_eventos'))
        self.assertFalse(Evento.objects.filter(pk=novo_evento.pk).exists())

    def test_excluir_evento_trata_protected_error(self):
        self.client.force_login(self.user_full)
        with patch.object(Evento, 'delete', side_effect=ProtectedError('Vinculado', set())):
            resp = self.client.post(reverse('eventos:excluir_evento', args=[self.evento.pk]))
        self.assertRedirects(resp, reverse('eventos:lista_eventos'))
        self.assertTrue(Evento.objects.filter(pk=self.evento.pk).exists())
        msgs = [m.message for m in get_messages(resp.wsgi_request)]
        self.assertTrue(any('Não é possível excluir' in msg for msg in msgs))

    def test_estados_vazios_renderizam_sem_erros(self):
        self.client.force_login(self.user_full)
        Evento.objects.all().delete()
        CategoriaEvento.objects.all().delete()
        Local.objects.all().delete()

        for url_name in ['eventos:lista_eventos', 'eventos:lista_categorias', 'eventos:lista_locais']:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

    def test_botoes_ocultos_para_usuario_somente_leitura(self):
        user_view = User.objects.create_user(username='leitor_ev', password='Password123!')
        perms_view = Permission.objects.filter(
            content_type__app_label='eventos',
            codename__in=['view_evento', 'view_categoriaevento', 'view_local'],
        )
        user_view.user_permissions.set(perms_view)
        self.client.force_login(user_view)

        for url, forbidden_labels in [
            (reverse('eventos:lista_eventos'), ['+ Novo Evento', 'Editar', 'Excluir']),
            (reverse('eventos:detalhe_evento', args=[self.evento.pk]), ['Editar', 'Excluir']),
            (reverse('eventos:lista_categorias'), ['+ Nova Categoria', 'Editar', 'Excluir']),
            (reverse('eventos:detalhe_categoria', args=[self.categoria.pk]), ['Editar', 'Excluir']),
            (reverse('eventos:lista_locais'), ['+ Novo Local', 'Editar', 'Excluir']),
            (reverse('eventos:detalhe_local', args=[self.local.pk]), ['Editar', 'Excluir']),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            for label in forbidden_labels:
                self.assertNotContains(resp, f'>{label}<', msg_prefix=f'{url} exibiu {label}')
