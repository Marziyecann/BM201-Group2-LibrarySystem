from django.apps import AppConfig


class BildirimConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'bildirim'

    def ready(self):
        from . import olaylar, services

        olaylar.abone_ol(olaylar.ODUNC_VERILDI, services.odunc_verildi)
        olaylar.abone_ol(olaylar.NUSHA_AYRILDI, services.nusha_ayrildi)
        olaylar.abone_ol(olaylar.UYE_ASKIYA_ALINDI, services.uye_askiya_alindi)
        olaylar.abone_ol(olaylar.UYE_AKTIFLESTI, services.uye_aktiflesti)
