"""Odunc modulunun diger modullerle baglantilari: Tablo 9 kurallari Ayarlar'dan (Y-1), kritik islemler
audit log'a (Y-2), "odunc verildi" olayi bildirim ve oneri modullerine (B-1, ML-1)."""
import re
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group, User
from rest_framework.test import APIClient

from bildirim.models import Notification
from ceza.models import Fine
from katalog.models import Book, Copy
from kimlik.roles import KUTUPHANECI
from odunc.services import OduncHatasi, iade_al, odunc_ver, sure_uzat, uye_engelleri
from rezervasyon import services as rezervasyon
from uyelik.models import Member
from yonetim.models import AuditLog, Setting

pytestmark = pytest.mark.django_db
TODAY = date(2026, 12, 1)


def ayarla(**values):
    for key, value in values.items():
        Setting.objects.update_or_create(key=key, defaults={"value": str(value)})


def kopya(barcode, title="Dune"):
    return Copy.objects.create(book=Book.objects.create(title=title), barcode=barcode)


@pytest.fixture
def staff():
    user = User.objects.create_user("kutuphaneci", password="x")
    user.groups.add(Group.objects.get_or_create(name=KUTUPHANECI)[0])
    return user


def test_loan_rules_follow_settings():
    ayarla(loan_period_days=21, max_active_loans=2, max_renewals=2, renew_days=7)
    ayse = Member.objects.create(name="Ayşe")
    loan = odunc_ver(ayse, kopya("KB000001"), today=TODAY)
    assert loan.due_date == TODAY + timedelta(21)
    odunc_ver(ayse, kopya("KB000002"), today=TODAY)
    with pytest.raises(OduncHatasi, match="en fazla 2 kitap"):
        odunc_ver(ayse, kopya("KB000003"), today=TODAY)

    assert sure_uzat(loan, today=TODAY).due_date == TODAY + timedelta(28)
    assert sure_uzat(loan, today=TODAY).due_date == TODAY + timedelta(35)
    with pytest.raises(OduncHatasi, match="en fazla 2 kez"):
        sure_uzat(loan, today=TODAY)


def test_debt_limit_follows_settings():
    ayse = Member.objects.create(name="Ayşe")
    loan = odunc_ver(ayse, kopya("KB000001"), today=TODAY)
    iade_al(loan, today=TODAY + timedelta(19))                    # 5 gun gecikme = 10 TL
    assert Fine.objects.get(loan=loan).amount == Decimal(10)
    assert uye_engelleri(ayse, TODAY + timedelta(19)) == []        # varsayilan limit 50 TL
    ayarla(debt_limit=10)
    [engel] = uye_engelleri(ayse, TODAY + timedelta(19))
    assert re.fullmatch(r"Üyenin borcu \(10(\.00)? TL\) 10 TL limitine ulaştı\.", engel)


def test_lend_renew_return_are_audited_with_staff(staff):
    ayse, mehmet = Member.objects.create(name="Ayşe"), Member.objects.create(name="Mehmet")
    loan = odunc_ver(ayse, kopya("KB000001"), today=TODAY, user=staff)
    sure_uzat(loan, today=TODAY, user=staff)
    rezervasyon.rezervasyon_yap(mehmet, loan.copy.book)
    iade_al(loan, today=TODAY + timedelta(30), user=staff)        # 2 gun gecikme

    logs = {a.action: a for a in AuditLog.objects.filter(entity="Loan", entity_id=str(loan.pk))}
    assert set(logs) == {"ODUNC_VERILDI", "SURE_UZATILDI", "IADE_ALINDI"}
    assert all(a.user == staff for a in logs.values())
    assert "KB000001" in logs["ODUNC_VERILDI"].detail and "Ayşe" in logs["ODUNC_VERILDI"].detail
    assert "gecikme cezası 4.00 TL" in logs["IADE_ALINDI"].detail
    assert "Mehmet için ayrıldı" in logs["IADE_ALINDI"].detail


def test_api_writes_the_staff_user_into_audit(api_client):
    client = api_client(KUTUPHANECI)
    member = Member.objects.create(name="Ayşe")
    kopya("KB000001")
    assert client.post("/api/odunc/loans/", {"member": member.pk, "barcode": "kb000001"}, format="json").status_code == 201
    assert client.post("/api/odunc/loans/return-by-barcode/", {"barcode": "KB000001"}, format="json").status_code == 200
    assert list(AuditLog.objects.filter(entity="Loan").order_by("id").values_list("action", "user")) == [
        ("ODUNC_VERILDI", client.user.pk), ("IADE_ALINDI", client.user.pk)]


def test_lending_notifies_member_after_commit(django_capture_on_commit_callbacks):
    user = User.objects.create_user("ayse@ornek.test", password="x")
    ayse = Member.objects.create(name="Ayşe", email="ayse@ornek.test", user=user)
    with django_capture_on_commit_callbacks(execute=True):
        odunc_ver(ayse, kopya("KB000001", title="Dune"), today=TODAY)
    n = Notification.objects.get(user=user)
    assert n.type == Notification.Type.ODUNC_VERILDI and "Dune" in n.message


def test_rejected_loan_publishes_nothing(django_capture_on_commit_callbacks):
    user = User.objects.create_user("ayse@ornek.test", password="x")
    ayse = Member.objects.create(name="Ayşe", user=user, status=Member.Status.ASKIDA,
                                 suspension_reason=Member.SuspensionReason.ELLE)
    with django_capture_on_commit_callbacks(execute=True) as callbacks, pytest.raises(OduncHatasi):
        odunc_ver(ayse, kopya("KB000001"), today=TODAY)
    assert callbacks == [] and not Notification.objects.exists() and not AuditLog.objects.filter(entity="Loan").exists()
