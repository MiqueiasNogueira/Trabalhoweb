from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync_role_groups(sender, **kwargs):
    if sender is not None and sender.label not in {
        'auth',
        'eventos',
        'palestrante',
        'participante',
        'core',
    }:
        return

    from .roles import ensure_role_groups

    ensure_role_groups(using=kwargs.get('using'))


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        post_migrate.connect(
            _sync_role_groups,
            dispatch_uid='core_sync_role_groups',
        )
