from django.apps import AppConfig


class OneriConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'oneri'

    def ready(self):
        from bildirim.olaylar import ODUNC_VERILDI, abone_ol

        from .services import odunc_alinan_kitabi_cikar

        # Observer (6.3): odunc alinan kitap uyenin oneri listesinden hemen cikar.
        abone_ol(ODUNC_VERILDI, odunc_alinan_kitabi_cikar)
