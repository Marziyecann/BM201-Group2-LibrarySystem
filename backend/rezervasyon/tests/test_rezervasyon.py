"""R-1 rezervasyon yapma, R-2 sira takibi ve iadede nusha ayirma."""
from datetime import timedelta

import pytest
from django.contrib.auth.models import Group, User
from django.db import IntegrityError
from django.utils import timezone
from rest_framework.test import APIClient

from katalog.models import Book, Copy
from odunc.models import Loan
from rezervasyon import services
from rezervasyon.models import Reservation
from uyelik.models import Member

pytestmark = pytest.mark.django_db
URL = "/api/rezervasyon/"


def member_client(name="ayse"):
    user = User.objects.create_user(name, password="x")
    member = Member.objects.create(user=user, name=name)
    c = APIClient()
    c.force_authenticate(user)
    return c, member


def staff_client():
    user = User.objects.create_user("kutuphaneci", password="x")
    user.groups.add(Group.objects.get_or_create(name="Kütüphaneci")[0])
    c = APIClient()
    c.force_authenticate(user)
    return c


def borrowed_book(title="Dune", copies=1):
    b = Book.objects.create(title=title)
    for i in range(copies):
        Copy.objects.create(book=b, barcode=f"{title}-{i}", status=Copy.Status.ODUNCTE)
    return b


def test_member_reserves_borrowed_book():
    c, member = member_client()
    book = borrowed_book()
    r = c.post(URL, {"book": book.id}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["member"] == member.id and r.data["status"] == "BEKLIYOR" and r.data["queue_position"] == 1


def test_member_cannot_reserve_for_someone_else():
    c, me = member_client()
    _, other = member_client("mehmet")
    r = c.post(URL, {"book": borrowed_book().id, "member": other.id}, format="json")
    assert r.status_code == 201 and r.data["member"] == me.id


def test_rejected_when_copy_available():
    c, _ = member_client()
    book = borrowed_book()
    Copy.objects.create(book=book, barcode="free")
    r = c.post(URL, {"book": book.id}, format="json")
    assert r.status_code == 400 and "müsait" in r.data["detail"]


def test_rejected_for_inactive_book_or_book_without_copies():
    c, _ = member_client()
    inactive = borrowed_book("Eski")
    inactive.is_active = False
    inactive.save()
    assert c.post(URL, {"book": inactive.id}, format="json").status_code == 400
    assert c.post(URL, {"book": Book.objects.create(title="Bos").id}, format="json").status_code == 400


def test_member_cannot_reserve_book_they_already_borrowed():
    c, member = member_client()
    book = borrowed_book()
    Loan.objects.create(copy=book.copies.get(), member=member, due_date=timezone.localdate())
    r = c.post(URL, {"book": book.id}, format="json")
    assert r.status_code == 400 and "ödünçte" in r.data["detail"]


def test_suspended_member_cannot_reserve():
    c, member = member_client()
    member.status = Member.Status.ASKIDA
    member.save()
    assert c.post(URL, {"book": borrowed_book().id}, format="json").status_code == 400


def test_one_active_reservation_per_book():
    c, member = member_client()
    book = borrowed_book()
    assert c.post(URL, {"book": book.id}, format="json").status_code == 201
    assert c.post(URL, {"book": book.id}, format="json").status_code == 400
    with pytest.raises(IntegrityError):  # veritabani kisiti da korur
        Reservation.objects.create(book=book, member=member)


def test_at_most_three_active_reservations():
    c, _ = member_client()
    for i in range(services.AZAMI_AKTIF_REZERVASYON):
        assert c.post(URL, {"book": borrowed_book(f"K{i}").id}, format="json").status_code == 201
    r = c.post(URL, {"book": borrowed_book("Fazla").id}, format="json")
    assert r.status_code == 400 and "En fazla" in r.data["detail"]


def test_member_sees_only_own_reservations():
    c1, m1 = member_client()
    c2, m2 = member_client("mehmet")
    book = borrowed_book()
    own = services.rezervasyon_yap(m1, book)
    other = services.rezervasyon_yap(m2, book)
    assert [r["id"] for r in c1.get(URL).data["results"]] == [own.id]
    assert c1.get(f"{URL}{other.id}/").status_code == 404
    r = c2.get(f"{URL}{other.id}/")
    assert r.status_code == 200 and r.data["queue_position"] == 2


def test_staff_reserves_for_member_and_filters():
    staff = staff_client()
    _, member = member_client()
    book = borrowed_book()
    assert staff.post(URL, {"book": book.id}, format="json").status_code == 400  # uye secilmeli
    assert staff.post(URL, {"book": book.id, "member": member.id}, format="json").status_code == 201
    assert staff.get(URL, {"book": book.id, "status": "bekliyor"}).data["count"] == 1
    assert staff.get(URL, {"status": "HAZIR"}).data["count"] == 0


def test_returned_copy_goes_to_first_in_queue():
    _, m1 = member_client()
    _, m2 = member_client("mehmet")
    book = borrowed_book(copies=2)
    first = services.rezervasyon_yap(m1, book)
    second = services.rezervasyon_yap(m2, book)
    copy = book.copies.first()

    ready = services.siradakine_ayir(copy)

    assert ready == first
    first.refresh_from_db()
    copy.refresh_from_db()
    assert copy.status == Copy.Status.AYRILDI
    assert first.status == Reservation.Status.HAZIR and first.copy == copy
    assert timezone.now() + timedelta(days=2) < first.pickup_deadline <= timezone.now() + timedelta(days=3)
    assert services.sira_no(second) == 1  # sira ilerledi


def test_returned_copy_becomes_available_without_queue():
    book = borrowed_book()
    copy = book.copies.get()
    assert services.siradakine_ayir(copy) is None
    copy.refresh_from_db()
    assert copy.status == Copy.Status.MUSAIT


def test_lost_copy_is_not_assigned():
    _, member = member_client()
    book = borrowed_book()
    services.rezervasyon_yap(member, book)
    copy = book.copies.get()
    Copy.objects.filter(pk=copy.pk).update(status=Copy.Status.KAYIP)
    with pytest.raises(Exception):
        services.siradakine_ayir(copy)
    assert Reservation.objects.get().status == Reservation.Status.BEKLIYOR


def test_complete_only_for_member_it_was_assigned_to():
    _, m1 = member_client()
    _, m2 = member_client("mehmet")
    book = borrowed_book()
    res = services.rezervasyon_yap(m1, book)
    copy = book.copies.get()
    services.siradakine_ayir(copy)
    assert services.tamamla(copy, m2) is False
    assert services.tamamla(copy, m1) is True
    res.refresh_from_db()
    assert res.status == Reservation.Status.TAMAMLANDI


# --------------------------------------------------------------------------- R-3, R-4, Y-1
def test_member_cancels_waiting_reservation_updates_queue():
    c1, m1 = member_client()
    c2, m2 = member_client("mehmet")
    book = borrowed_book()
    r1 = services.rezervasyon_yap(m1, book)
    r2 = services.rezervasyon_yap(m2, book)
    assert services.sira_no(r2) == 2

    # Baskasinin rezervasyonunu iptal etmeye calismak 404 (kayit seviyesinde yetki)
    assert c2.post(f"{URL}{r1.id}/iptal/").status_code == 404

    resp = c1.post(f"{URL}{r1.id}/iptal/")
    assert resp.status_code == 200 and resp.data["status"] == "IPTAL"
    assert services.sira_no(r2) == 1
    # Zaten iptal edilen tekrar iptal edilemez
    assert c1.post(f"{URL}{r1.id}/iptal/").status_code == 400


def test_cancel_ready_reservation_passes_copy_to_next_or_available():
    c1, m1 = member_client()
    _, m2 = member_client("mehmet")
    book = borrowed_book()
    r1 = services.rezervasyon_yap(m1, book)
    r2 = services.rezervasyon_yap(m2, book)
    copy = book.copies.get()
    services.siradakine_ayir(copy)

    # r1 (HAZIR) iptal -> nusha r2'ye ayrilir
    assert c1.post(f"{URL}{r1.id}/iptal/").status_code == 200
    r2.refresh_from_db()
    copy.refresh_from_db()
    assert r2.status == Reservation.Status.HAZIR and r2.copy == copy
    assert copy.status == Copy.Status.AYRILDI

    # r2 (HAZIR) personel tarafindan iptal -> sira bos oldugu icin nusha MUSAIT
    staff = staff_client()
    assert staff.post(f"{URL}{r2.id}/iptal/").status_code == 200
    copy.refresh_from_db()
    assert copy.status == Copy.Status.MUSAIT


def test_expire_reservations_passes_copy_to_next_and_command():
    from django.core.management import call_command

    _, m1 = member_client()
    _, m2 = member_client("mehmet")
    book = borrowed_book()
    r1 = services.rezervasyon_yap(m1, book)
    r2 = services.rezervasyon_yap(m2, book)
    copy = book.copies.get()
    services.siradakine_ayir(copy)

    # Alma suresi henuz dolmadi -> 0 kapanir
    assert services.suresi_dolanlari_kapat() == 0

    # Alma suresini gecmise cek -> r1 SURESI_DOLDU, nusha r2'ye ayrilir
    Reservation.objects.filter(pk=r1.pk).update(pickup_deadline=timezone.now() - timedelta(minutes=5))
    call_command("expire_reservations")

    r1.refresh_from_db()
    r2.refresh_from_db()
    copy.refresh_from_db()
    assert r1.status == Reservation.Status.SURESI_DOLDU
    assert r2.status == Reservation.Status.HAZIR and r2.copy == copy
    assert copy.status == Copy.Status.AYRILDI

    # r2'nin de suresi dolunca sira bos -> nusha MUSAIT
    Reservation.objects.filter(pk=r2.pk).update(pickup_deadline=timezone.now() - timedelta(minutes=1))
    assert services.suresi_dolanlari_kapat() == 1
    r2.refresh_from_db()
    copy.refresh_from_db()
    assert r2.status == Reservation.Status.SURESI_DOLDU
    assert copy.status == Copy.Status.MUSAIT


def test_reservation_reads_dynamic_settings_from_y1():
    from yonetim.services import ayar_guncelle

    ayar_guncelle({"max_active_reservations": "1", "reservation_pickup_days": "5"})
    c, member = member_client()
    b1 = borrowed_book("K1")
    b2 = borrowed_book("K2")
    assert c.post(URL, {"book": b1.id}, format="json").status_code == 201
    # Yeni limit 1 -> ikinci rezervasyon reddedilir
    r = c.post(URL, {"book": b2.id}, format="json")
    assert r.status_code == 400 and "En fazla 1" in r.data["detail"]

    # Alma suresi 5 gun olmali
    ready = services.siradakine_ayir(b1.copies.get())
    assert timezone.now() + timedelta(days=4) < ready.pickup_deadline <= timezone.now() + timedelta(days=5)


def test_assigned_copy_notifies_member(django_capture_on_commit_callbacks, mailoutbox):
    from bildirim.models import Notification

    _, member = member_client()
    member.email = "ayse@example.com"
    member.save()
    book = borrowed_book()
    services.rezervasyon_yap(member, book)

    with django_capture_on_commit_callbacks(execute=True):
        services.siradakine_ayir(book.copies.get())

    notification = Notification.objects.get(user=member.user)
    assert notification.type == Notification.Type.NUSHA_AYRILDI
    assert "Rezervasyonunuz hazır" in notification.message and "Dune" in notification.message
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ["ayse@example.com"]


def test_no_notification_when_nobody_waits(django_capture_on_commit_callbacks):
    from bildirim.models import Notification

    member_client()
    book = borrowed_book()
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        services.siradakine_ayir(book.copies.get())
    assert callbacks == [] and not Notification.objects.exists()


def test_expired_reservation_notifies_next_member(django_capture_on_commit_callbacks):
    from bildirim.models import Notification

    _, first = member_client()
    _, second = member_client("mehmet")
    book = borrowed_book()
    services.rezervasyon_yap(first, book)
    services.rezervasyon_yap(second, book)
    with django_capture_on_commit_callbacks(execute=True):
        services.siradakine_ayir(book.copies.get())
        assert services.suresi_dolanlari_kapat(now=timezone.now() + timedelta(days=30)) == 1

    assert Notification.objects.filter(user=first.user, type=Notification.Type.NUSHA_AYRILDI).count() == 1
    assert Notification.objects.filter(user=second.user, type=Notification.Type.NUSHA_AYRILDI).count() == 1


def test_new_copy_goes_to_waiting_member():
    # N-1 + 10.5: kitabi bekleyen varken eklenen nusha sirayi atlayip Musait olmamali
    from katalog import services as katalog_servis

    _, member = member_client()
    book = borrowed_book()
    res = services.rezervasyon_yap(member, book)
    copy = katalog_servis.nusha_ekle(book)
    copy.refresh_from_db()
    res.refresh_from_db()
    assert copy.status == Copy.Status.AYRILDI
    assert res.status == Reservation.Status.HAZIR and res.copy_id == copy.id


def test_lost_reserved_copy_passes_to_other_available_copy():
    # Ayrilan nusha kaybolursa, kitabin baska Musait nushasi varsa rezervasyon ona gecer
    from katalog import services as katalog_servis

    _, member = member_client()
    book = borrowed_book(copies=2)
    res = services.rezervasyon_yap(member, book)
    first, second = book.copies.order_by("id")
    services.siradakine_ayir(first)  # first -> Ayrildi (uyeye)
    Copy.objects.filter(pk=second.pk).update(status=Copy.Status.MUSAIT)  # ikinci iade, bekleyen yok
    katalog_servis.kayip_bildir(first)
    res.refresh_from_db()
    second.refresh_from_db()
    assert res.status == Reservation.Status.HAZIR and res.copy_id == second.id
    assert second.status == Copy.Status.AYRILDI
