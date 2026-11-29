"""Uc rol grubu her kurulumda hazir olsun (seed calismasa da personel ve uye hesabi acilabilsin)."""
from django.db import migrations

ROLES = ("Admin", "Kütüphaneci", "Üye")


def create_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for name in ROLES:
        Group.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(create_roles, migrations.RunPython.noop)]
