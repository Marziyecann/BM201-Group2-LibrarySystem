"""Uyelik servisleri: U-1 uye kaydi ve giris hesabi, U-2 duzenleme, U-3 elle askiya alma/aktiflestirme,
U-4 / U-5 uye ozeti (odunc sayilari, borc, odunc engelleri)."""
import logging

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from ceza import services as ceza
from config.api import IsKuraliHatasi
from kimlik import services as hesap
from kimlik.roles import UYE
from odunc import services as odunc
from yonetim.services import audit_yaz

from .models import Member

logger = logging.getLogger(__name__)


class UyelikHatasi(IsKuraliHatasi):
    pass


def email_kullanimda(email, exclude=None):
    return Member.objects.filter(email__iexact=email).exclude(pk=getattr(exclude, "pk", None)).exists()


@transaction.atomic
def uye_kaydet(*, name, email, phone="", categories=(), yapan=None):
    """U-1: Uye kaydi ve giris hesabi birlikte acilir. Dondurur: (uye, gecici_parola). yapan: personel (audit)."""
    if email_kullanimda(email):
        raise UyelikHatasi("Bu e-posta ile kayıtlı bir üye var.")
    member = Member.objects.create(name=name, email=email, phone=phone)
    member.categories.set(categories)
    audit_yaz("UYE_KAYDEDILDI", "Member", member.pk, user=yapan, detail=f"{name} ({email})")
    return member, hesap_ac(member, yapan=yapan)


@transaction.atomic
def hesap_ac(member, yapan=None):
    """Giris hesabi olmayan uyeye (or. seed uyesi) hesap acar; kullanici adi e-postadir.
    Dondurur: gecici parola (yalnizca bir kez gosterilir)."""
    if member.user_id:
        raise UyelikHatasi("Üyenin zaten giriş hesabı var.")
    if not member.email:
        raise UyelikHatasi("Giriş hesabı için üyenin e-postası olmalı.")
    first, _, last = member.name.rpartition(" ")
    user, parola = hesap.hesap_olustur(
        username=member.email.lower(), role=UYE, email=member.email, first_name=first or last, last_name=last if first else "",
        yapan=yapan,
    )
    member.user = user
    member.save(update_fields=["user"])
    return parola


@transaction.atomic
def uye_guncelle(member, yapan=None, **fields):
    """U-2: Ad, e-posta, telefon, tur tercihleri. E-posta degisirse giris hesabi da guncellenir."""
    categories = fields.pop("categories", None)
    new_email = fields.get("email")
    if new_email is not None and new_email.lower() != member.email.lower():
        if email_kullanimda(new_email, exclude=member):
            raise UyelikHatasi("Bu e-posta ile kayıtlı başka bir üye var.")
        if member.user_id:
            user = member.user
            if type(user).objects.filter(username__iexact=new_email).exclude(pk=user.pk).exists():
                raise UyelikHatasi("Bu e-posta başka bir hesabın kullanıcı adı.")
            user.username, user.email = new_email.lower(), new_email
            user.save(update_fields=["username", "email"])
    for name, value in fields.items():
        setattr(member, name, value)
    member.save()
    if categories is not None:
        member.categories.set(categories)
    degisen = ", ".join(sorted([*fields, *(["categories"] if categories is not None else [])]))
    audit_yaz("UYE_GUNCELLENDI", "Member", member.pk, user=yapan, detail=f"{member.name}: {degisen}")
    return member


def askiya_al(member, yapan=None):
    """U-3: Elle askiya alma. Neden "Elle" olur; boyle bir uye yalnizca elle aktiflesir (10.4).
    Borc nedeniyle askidaki uye elle de askiya alinirsa neden "Elle"ye doner: borc odense bile acilmaz."""
    if member.status == Member.Status.ASKIDA and member.suspension_reason == Member.SuspensionReason.ELLE:
        raise UyelikHatasi("Üye zaten elle askıya alınmış.")
    member.status, member.suspension_reason = Member.Status.ASKIDA, Member.SuspensionReason.ELLE
    member.save(update_fields=["status", "suspension_reason"])
    # Ceza modulunun borc askisiyla ayni eylem adi; neden ayrintida. Bildirim olayi (UYE_ASKIYA_ALINDI)
    # yalnizca borc askisi icindir (mesaji borc ve limit icerir), elle askida yayinlanmaz.
    audit_yaz("UYE_ASKIYA_ALINDI", "Member", member.pk, user=yapan, detail=f"{member.name}: Askıda (neden: Elle)")
    logger.info("Uye askiya alindi: %s", member.pk)
    return member


@transaction.atomic
def aktiflestir(member, yapan=None):
    """U-3: Yalnizca elle askiya alinmis uye elle aktiflesir. Borc nedeniyle askidaki uye,
    borcu limitin altina inince otomatik aktiflesir (10.4, C-3 Taha).
    Elle aski kalkinca borc kurali hemen uygulanir: borcu limitteyse uye "Borc" nedeniyle askida kalir,
    borcu odeyince kendiliginden acilir. Boylece gece isine kadar "Aktif" gorunmez."""
    if member.status == Member.Status.AKTIF:
        raise UyelikHatasi("Üye zaten aktif.")
    if member.suspension_reason == Member.SuspensionReason.BORC:
        raise UyelikHatasi("Borç nedeniyle askıya alınan üye, borcu limitin altına inince otomatik aktifleşir.")
    member.status, member.suspension_reason = Member.Status.AKTIF, ""
    member.save(update_fields=["status", "suspension_reason"])
    audit_yaz("UYE_AKTIFLESTI", "Member", member.pk, user=yapan, detail=f"{member.name}: Askıda (Elle) → Aktif")
    logger.info("Uye aktiflestirildi: %s", member.pk)
    ceza.borc_durumunu_guncelle(member)
    return member


def uye_ozeti(member, today=None):
    """U-4 (personel) ve U-5 (uyenin kendisi) icin tek bakista durum. Borc ceza modulunden,
    odunc engelleri odunc modulunden gelir; kurallar burada tekrar yazilmaz (12.2)."""
    today = today or timezone.localdate()
    by_status = dict(member.loans.order_by().values_list("status").annotate(n=Count("id")))
    unpaid, accrued = ceza.odenmemis_ceza(member), ceza.biriken_gecikme(member, today)
    blockers = odunc.uye_engelleri(member, today)
    return {
        "loans": {
            "total": sum(by_status.values()),
            "active": by_status.get("AKTIF", 0),
            "overdue": member.loans.overdue(today).count(),
            "returned": by_status.get("IADE_EDILDI", 0),
            "lost": by_status.get("KAYIP", 0),
            "max_active": odunc.azami_aktif_odunc(),
        },
        "debt": {
            "unpaid_fines": f"{unpaid:.2f}",
            "accrued_late_fees": f"{accrued:.2f}",
            "total": f"{unpaid + accrued:.2f}",
            "limit": f"{ceza.borc_limiti():.2f}",
        },
        "can_borrow": not blockers,
        "blockers": blockers,
    }


def profil_guncelle(member, *, phone):
    """U-5: Uye kendi profilinde yalnizca telefonunu degistirir. Ad ve e-posta (giris adi) personelce
    degistirilir (U-2); tur tercihleri ML-3 ekranindadir (Taha)."""
    member.phone = phone
    member.save(update_fields=["phone"])
    return member
