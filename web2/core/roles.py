from django.contrib.auth.models import Group, Permission
from django.db import DEFAULT_DB_ALIAS
from django.db.utils import OperationalError, ProgrammingError

ROLE_PARTICIPANTE = 'participante'
ROLE_PALESTRANTE = 'palestrante'
ROLE_GERENTE = 'gerente'

ROLE_CHOICES = [
    (ROLE_PARTICIPANTE, 'Participante'),
    (ROLE_PALESTRANTE, 'Palestrante'),
    (ROLE_GERENTE, 'Gerente'),
]

PARTICIPANTE_PERMISSIONS = [
    ('participante', 'view_participante'),
    ('participante', 'add_participante'),
    ('participante', 'change_participante'),
    ('participante', 'delete_participante'),
    ('participante', 'view_usuario'),
]

PALESTRANTE_PERMISSIONS = PARTICIPANTE_PERMISSIONS + [
    ('palestrante', 'view_palestrante'),
    ('palestrante', 'add_palestrante'),
    ('palestrante', 'change_palestrante'),
    ('palestrante', 'delete_palestrante'),
    ('palestrante', 'view_atividade'),
    ('palestrante', 'add_atividade'),
    ('palestrante', 'change_atividade'),
    ('palestrante', 'delete_atividade'),
    ('palestrante', 'view_atividadepalestrante'),
    ('palestrante', 'add_atividadepalestrante'),
    ('palestrante', 'change_atividadepalestrante'),
    ('palestrante', 'delete_atividadepalestrante'),
    ('palestrante', 'view_patrocinador'),
    ('palestrante', 'add_patrocinador'),
    ('palestrante', 'change_patrocinador'),
    ('palestrante', 'delete_patrocinador'),
    ('palestrante', 'view_patrocinio'),
    ('palestrante', 'add_patrocinio'),
    ('palestrante', 'change_patrocinio'),
    ('palestrante', 'delete_patrocinio'),
]

GERENTE_APP_LABELS = ('eventos', 'palestrante', 'participante')


def _resolve_permissions(perm_specs, using=DEFAULT_DB_ALIAS):
    permissions = []
    for app_label, codename in perm_specs:
        perm = (
            Permission.objects.using(using)
            .filter(content_type__app_label=app_label, codename=codename)
            .first()
        )
        if perm is not None:
            permissions.append(perm)
    return permissions


def ensure_role_groups(sender=None, using=DEFAULT_DB_ALIAS, **kwargs):
    """Cria/sincroniza os grupos de perfil (participante, palestrante, gerente)."""
    db_alias = using or DEFAULT_DB_ALIAS
    try:
        participante_group, _ = Group.objects.using(db_alias).get_or_create(
            name=ROLE_PARTICIPANTE
        )
        participante_group.permissions.set(
            _resolve_permissions(PARTICIPANTE_PERMISSIONS, using=db_alias)
        )

        palestrante_group, _ = Group.objects.using(db_alias).get_or_create(
            name=ROLE_PALESTRANTE
        )
        palestrante_group.permissions.set(
            _resolve_permissions(PALESTRANTE_PERMISSIONS, using=db_alias)
        )

        gerente_group, _ = Group.objects.using(db_alias).get_or_create(
            name=ROLE_GERENTE
        )
        gerente_perms = list(
            Permission.objects.using(db_alias).filter(
                content_type__app_label__in=GERENTE_APP_LABELS
            )
        )
        gerente_group.permissions.set(gerente_perms)
    except (OperationalError, ProgrammingError):
        return {}

    return {
        ROLE_PARTICIPANTE: participante_group,
        ROLE_PALESTRANTE: palestrante_group,
        ROLE_GERENTE: gerente_group,
    }


def assign_user_role(user, role):
    """Atribui o grupo correspondente ao usuário recém-criado."""
    groups = ensure_role_groups()
    group = groups.get(role)
    if group is None:
        raise ValueError(f'Perfil de conta inválido: {role}')
    user.groups.add(group)
    return group
