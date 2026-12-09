"""C-1 gecikme cezasi ve borc, C-2 tahsilat, C-3 borc limitinde askiya alma, C-4 gerekceli iptal."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command

from ceza import services
from ceza.models import Fine
from katalog.models import Book, Copy
from odunc.models import Loan
from uyelik.models import Member
from yonetim.models import AuditLog, Setting

pytestmark = pytest.mark.django_db
URL = "/api/ceza/"
TODAY = date(2026, 11, 29)


def make_loan(member, due, returned=None, barcode=None):
    """`due` tarihinde teslim edilmesi gereken odunc; returned verilirse iade edilmis."""
    book = Book.objects.create(title=f"Kitap {Book.objects.count() + 1}")
    copy = Copy.objects.create(book=book, barcode=barcode or f"KB{Copy.objects.count() + 1:06d}",
                               status=Copy.Status.MUSAIT if returned else Copy.Status.ODUNCTE)
    status = Loan.Status.IADE_EDILDI if returned else Loan.Status.AKTIF
    return Loan.objects.create(copy=copy, member=member, loan_date=due - timedelta(days=14), due_date=due,
                               return_date=returned, status=status)


@pytest.fixture
def member():
    return Member.objects.create(name="Ayşe")


# --------------------------------------------------------------------------- C-1
@pytest.mark.parametrize("days_late, expected", [(-3, 0), (0, 0), (1, 2), (10, 20), (30, 60), (45, 60)])
def test_gecikme_tutari_gunluk_2_tl_tavan_60(member, days_late, expected):
    loan = make_loan(member, due=TODAY - timedelta(days=days_late))
    assert services.gecikme_tutari(loan, TODAY) == Decimal(expected)


def test_iade_edilmis_odunc_iade_gunune_kadar_sayilir(member):
    loan = make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 4))
    assert services.gecikme_tutari(loan, TODAY) == Decimal(6)


def test_gecikme_cezasi_bir_kez_yazilir(member):
    loan = make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 6))
    fine = services.gecikme_cezasi_olustur(loan, TODAY)
    assert fine.type == Fine.Type.GECIKME and fine.amount == Decimal(10) and fine.status == Fine.Status.ODENMEDI
    assert services.gecikme_cezasi_olustur(loan, TODAY) is None
    assert Fine.objects.count() == 1


def test_gecikmeyen_iadede_ceza_yok(member):
    loan = make_loan(member, due=TODAY, returned=TODAY)
    assert services.gecikme_cezasi_olustur(loan, TODAY) is None and not Fine.objects.exists()


def test_borc_odenmemis_ceza_ve_biriken_gecikmenin_toplami(member):
    returned = make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 6))
    services.gecikme_cezasi_olustur(returned, TODAY)                # 10 TL odenmemis
    make_loan(member, due=TODAY - timedelta(days=7))                  # iade edilmemis: 14 TL birikiyor
    make_loan(member, due=TODAY + timedelta(days=3))                  # gecikmemis: 0
    assert services.odenmemis_ceza(member) == Decimal(10)
    assert services.biriken_gecikme(member, TODAY) == Decimal(14)
    assert services.uye_borcu(member, TODAY) == Decimal(24)


def test_odenmis_ve_iptal_ceza_borca_girmez(member):
    loan = make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 11))
    fine = services.gecikme_cezasi_olustur(loan, TODAY)
    services.tahsil_et(fine, TODAY)
    loan2 = make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 11))
    services.iptal_et(services.gecikme_cezasi_olustur(loan2, TODAY), "Sistem hatası", TODAY)
    assert services.uye_borcu(member, TODAY) == 0


# --------------------------------------------------------------------------- C-3
def test_borc_limitinde_otomatik_askiya_alma_ve_odeyince_aktiflesme(member):
    loan = make_loan(member, due=date(2026, 10, 1), returned=date(2026, 11, 1))  # 31 gun -> tavan 60 TL
    fine = services.gecikme_cezasi_olustur(loan, TODAY)
    member.refresh_from_db()
    assert member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.BORC
    services.tahsil_et(fine, TODAY)
    member.refresh_from_db()
    assert member.status == Member.Status.AKTIF and member.suspension_reason == ""


def test_limitin_altinda_askiya_alinmaz(member):
    services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 25)), TODAY)  # 48
    member.refresh_from_db()
    assert member.status == Member.Status.AKTIF


def test_elle_askiya_alinan_uye_borc_odenince_aktiflesmez(member):
    fine = services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 10, 1), returned=date(2026, 11, 1)), TODAY)
    member.refresh_from_db()
    member.suspension_reason = Member.SuspensionReason.ELLE
    member.save()
    services.tahsil_et(fine, TODAY)
    member.refresh_from_db()
    assert member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.ELLE


def test_gece_komutu_iade_etmeyen_uyeyi_askiya_alir(member, monkeypatch):
    make_loan(member, due=TODAY - timedelta(days=25))  # 50 TL birikti, ceza kaydi henuz yok
    other = Member.objects.create(name="Mehmet")
    make_loan(other, due=TODAY - timedelta(days=2))     # 4 TL
    monkeypatch.setattr("django.utils.timezone.localdate", lambda: TODAY)
    call_command("update_suspensions")
    member.refresh_from_db(), other.refresh_from_db()
    assert member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.BORC
    assert other.status == Member.Status.AKTIF


def test_kayip_bedeli_ayri_ceza(member):
    loan = make_loan(member, due=TODAY + timedelta(days=5))
    fine = services.kayip_hasar_cezasi_olustur(loan, Fine.Type.KAYIP, TODAY)
    assert fine.amount == Decimal(200) and fine.type == Fine.Type.KAYIP
    with pytest.raises(services.CezaHatasi):
        services.kayip_hasar_cezasi_olustur(loan, Fine.Type.GECIKME, TODAY)


# --------------------------------------------------------------------------- C-2, C-4
def test_ayni_ceza_iki_kez_tahsil_edilemez(member):
    fine = services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 3)), TODAY)
    services.tahsil_et(fine, TODAY)
    assert fine.status == Fine.Status.ODENDI and fine.paid_date == TODAY
    with pytest.raises(services.CezaHatasi):
        services.tahsil_et(fine, TODAY)


def test_iptal_gerekce_ister_ve_odenmis_ceza_iptal_edilmez(member):
    fine = services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 3)), TODAY)
    with pytest.raises(services.CezaHatasi):
        services.iptal_et(fine, "  ", TODAY)
    services.tahsil_et(fine, TODAY)
    with pytest.raises(services.CezaHatasi):
        services.iptal_et(fine, "Yanlış kayıt", TODAY)


# --------------------------------------------------------------------------- Y-1 ayarlar, Y-2 audit log
def ayarla(key, value):
    Setting.objects.update_or_create(key=key, defaults={"value": value})


def test_ceza_tutarlari_ayarlardan_okunur(member):
    ayarla("daily_late_fee", "3")
    ayarla("max_late_fee", "12")
    ayarla("lost_or_damaged_fee", "150")
    assert services.gecikme_tutari(make_loan(member, due=TODAY - timedelta(days=2)), TODAY) == Decimal(6)
    assert services.gecikme_tutari(make_loan(member, due=TODAY - timedelta(days=10)), TODAY) == Decimal(12)
    assert services.biriken_gecikme(member, TODAY) == Decimal(18)
    loan = make_loan(member, due=TODAY + timedelta(days=5))
    assert services.kayip_hasar_cezasi_olustur(loan, Fine.Type.KAYIP, TODAY).amount == Decimal(150)


def test_borc_limiti_ayardan_okunur(member):
    ayarla("debt_limit", "10")
    services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 6)), TODAY)
    member.refresh_from_db()
    assert member.status == Member.Status.ASKIDA  # 10 TL borc, limit 10


def test_kayip_bedeli_sifirsa_anlasilir_hata(member):
    ayarla("lost_or_damaged_fee", "0")
    with pytest.raises(services.CezaHatasi):
        services.kayip_hasar_cezasi_olustur(make_loan(member, due=TODAY), Fine.Type.HASAR, TODAY)


def test_askiya_alma_ve_aktiflesme_audit_loga_yazilir(member):
    loan = make_loan(member, due=date(2026, 10, 1), returned=date(2026, 11, 1))  # 60 TL
    fine = services.gecikme_cezasi_olustur(loan, TODAY)
    services.tahsil_et(fine, TODAY)
    actions = list(AuditLog.objects.filter(entity="Member", entity_id=str(member.pk))
                   .order_by("id").values_list("action", "user"))
    assert actions == [("UYE_ASKIYA_ALINDI", None), ("UYE_AKTIFLESTI", None)]


def test_limit_degismeyince_audit_yazilmaz(member):
    services.gecikme_cezasi_olustur(make_loan(member, due=date(2026, 11, 1), returned=date(2026, 11, 3)), TODAY)
    assert not AuditLog.objects.filter(entity="Member").exists()


# --------------------------------------------------------------------------- API ve yetki
@pytest.fixture
def uye_ve_ceza(api_client):
    client = api_client()
    me = Member.objects.create(name="Ayşe", user=client.user)
    other = Member.objects.create(name="Mehmet")
    mine = services.gecikme_cezasi_olustur(make_loan(me, due=date(2026, 11, 1), returned=date(2026, 11, 3)), TODAY)
    theirs = services.gecikme_cezasi_olustur(make_loan(other, due=date(2026, 11, 1), returned=date(2026, 11, 5)), TODAY)
    return client, me, mine, theirs


def test_uye_yalnizca_kendi_cezalarini_gorur(uye_ve_ceza):
    client, _, mine, theirs = uye_ve_ceza
    r = client.get(URL)
    assert r.status_code == 200 and [f["id"] for f in r.data["results"]] == [mine.id]
    assert client.get(f"{URL}{theirs.id}/").status_code == 404


def test_uye_tahsil_ve_iptal_edemez(uye_ve_ceza):
    client, _, mine, _ = uye_ve_ceza
    assert client.post(f"{URL}{mine.id}/tahsil/").status_code == 403
    assert client.post(f"{URL}{mine.id}/iptal/", {"reason": "x"}).status_code == 403


def test_uye_kendi_borcunu_gorur(uye_ve_ceza):
    client, me, _, _ = uye_ve_ceza
    r = client.get(f"{URL}borc/")
    assert r.status_code == 200 and r.data["member"] == me.id and r.data["total"] == Decimal(4)


def test_anonim_erisim_reddedilir(client):
    assert client.get(URL).status_code in (401, 403)


def test_kutuphaneci_tahsil_eder_ve_filtreler(api_client, uye_ve_ceza):
    _, me, mine, theirs = uye_ve_ceza
    staff = api_client("Kütüphaneci")
    r = staff.get(URL, {"member": me.id, "status": "odenmedi"})
    assert [f["id"] for f in r.data["results"]] == [mine.id]
    assert staff.get(URL, {"status": "YOK"}).status_code == 400
    r = staff.post(f"{URL}{theirs.id}/tahsil/")
    assert r.status_code == 200 and r.data["status"] == "ODENDI"
    assert staff.post(f"{URL}{theirs.id}/tahsil/").status_code == 400  # ikinci tahsilat: is kurali
    assert staff.post(f"{URL}{mine.id}/iptal/", {"reason": "x"}).status_code == 403  # iptal yalnizca Admin
    log = AuditLog.objects.get(action="CEZA_TAHSIL_EDILDI")
    assert log.entity == "Fine" and log.entity_id == str(theirs.id) and log.user == staff.user


def test_admin_gerekceyle_iptal_eder(api_client, uye_ve_ceza):
    _, _, mine, _ = uye_ve_ceza
    admin = api_client("Admin")
    assert admin.post(f"{URL}{mine.id}/iptal/", {}).status_code == 400
    r = admin.post(f"{URL}{mine.id}/iptal/", {"reason": "Kitap kütüphanede bulundu"})
    assert r.status_code == 200 and r.data["status"] == "IPTAL" and r.data["cancel_reason"]
    log = AuditLog.objects.get(action="CEZA_IPTAL_EDILDI")
    assert log.entity_id == str(mine.id) and log.user == admin.user and "Kitap kütüphanede bulundu" in log.detail


def test_personel_borc_icin_uye_secmeli(api_client, uye_ve_ceza):
    _, me, _, _ = uye_ve_ceza
    staff = api_client("Kütüphaneci")
    assert staff.get(f"{URL}borc/").status_code == 400
    assert staff.get(f"{URL}borc/", {"member": me.id}).data["total"] == Decimal(4)


def test_borc_ozeti_limiti_ayardan_gosterir(uye_ve_ceza):
    client, _, _, _ = uye_ve_ceza
    ayarla("debt_limit", "75")
    assert client.get(f"{URL}borc/").data["limit"] == Decimal(75)
