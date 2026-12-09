"""Tablo 9'daki varsayilan is kurali ayarlarini her kurulumda Setting tablosuna yazar."""
from django.db import migrations

DEFAULT_SETTINGS = [
    ("loan_period_days", "14"),
    ("max_active_loans", "5"),
    ("max_renewals", "1"),
    ("renew_days", "14"),
    ("daily_late_fee", "2"),
    ("max_late_fee", "60"),
    ("debt_limit", "50"),
    ("lost_or_damaged_fee", "200"),
    ("max_active_reservations", "3"),
    ("reservation_pickup_days", "3"),
]


def seed_defaults(apps, schema_editor):
    Setting = apps.get_model("yonetim", "Setting")
    for key, value in DEFAULT_SETTINGS:
        Setting.objects.get_or_create(key=key, defaults={"value": value})


class Migration(migrations.Migration):
    dependencies = [("yonetim", "0001_initial")]
    operations = [migrations.RunPython(seed_defaults, migrations.RunPython.noop)]
