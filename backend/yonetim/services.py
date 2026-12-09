"""Yonetim servis katmani: Y-1 ayarlar (Setting) ve Y-2/Y-3 audit log (AuditLog).

Diger modullerin cagirdigi arayuz (oneri raporu 10.1, 11, 12.2):
- ayar_al(key), ayar_int(key), ayar_decimal(key): Setting tablosundan kural degerini okur.
- ayar_guncelle(updates, user=None): Admin ayarlari gunceller, degisiklikleri audit log'a yazar.
- audit_yaz(action, entity, entity_id="", user=None, detail=""): kritik islemleri kaydeder.
"""
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import exceptions

from config.api import IsKuraliHatasi

from .models import AuditLog, Setting


class YonetimHatasi(IsKuraliHatasi):
    pass


# Oneri raporu Tablo 9: tum ayarlanabilir is kurallari, varsayilan degerleri ve dogrulama sinirlari.
SETTING_SPECS = [
    {
        "key": "loan_period_days",
        "label": "Ödünç süresi",
        "unit": "gün",
        "value_type": "int",
        "default": "14",
        "min": 1,
        "max": 365,
    },
    {
        "key": "max_active_loans",
        "label": "Üye başına azami aktif ödünç",
        "unit": "kitap",
        "value_type": "int",
        "default": "5",
        "min": 1,
        "max": 100,
    },
    {
        "key": "max_renewals",
        "label": "Azami süre uzatma sayısı",
        "unit": "kez",
        "value_type": "int",
        "default": "1",
        "min": 0,
        "max": 10,
    },
    {
        "key": "renew_days",
        "label": "Süre uzatma süresi",
        "unit": "gün",
        "value_type": "int",
        "default": "14",
        "min": 1,
        "max": 365,
    },
    {
        "key": "daily_late_fee",
        "label": "Günlük gecikme cezası",
        "unit": "TL",
        "value_type": "decimal",
        "default": "2",
        "min": Decimal("0"),
        "max": Decimal("1000"),
    },
    {
        "key": "max_late_fee",
        "label": "Ödünç başına gecikme cezası tavanı",
        "unit": "TL",
        "value_type": "decimal",
        "default": "60",
        "min": Decimal("0"),
        "max": Decimal("10000"),
    },
    {
        "key": "debt_limit",
        "label": "Borç limiti",
        "unit": "TL",
        "value_type": "decimal",
        "default": "50",
        "min": Decimal("1"),
        "max": Decimal("100000"),
    },
    {
        "key": "lost_or_damaged_fee",
        "label": "Kayıp veya hasarlı nüsha bedeli",
        "unit": "TL",
        "value_type": "decimal",
        "default": "200",
        "min": Decimal("0"),
        "max": Decimal("100000"),
    },
    {
        "key": "max_active_reservations",
        "label": "Üye başına azami aktif rezervasyon",
        "unit": "adet",
        "value_type": "int",
        "default": "3",
        "min": 1,
        "max": 50,
    },
    {
        "key": "reservation_pickup_days",
        "label": "Rezervasyon alma süresi",
        "unit": "gün",
        "value_type": "int",
        "default": "3",
        "min": 1,
        "max": 60,
    },
]

SPEC_BY_KEY = {spec["key"]: spec for spec in SETTING_SPECS}


def _validate_setting_value(spec, raw_value):
    text = str(raw_value).strip()
    if not text:
        raise YonetimHatasi(f"{spec['label']} boş bırakılamaz.")
    if spec["value_type"] == "int":
        try:
            num = int(text)
        except ValueError:
            raise YonetimHatasi(f"{spec['label']} tam sayı olmalı.")
        if num < spec["min"] or num > spec["max"]:
            raise YonetimHatasi(f"{spec['label']} {spec['min']} ile {spec['max']} arasında olmalı.")
        return str(num)
    try:
        dec = Decimal(text)
    except InvalidOperation:
        raise YonetimHatasi(f"{spec['label']} geçerli bir sayı olmalı.")
    if dec < spec["min"] or dec > spec["max"]:
        raise YonetimHatasi(f"{spec['label']} {spec['min']} ile {spec['max']} arasında olmalı.")
    return str(dec.normalize()) if dec != 0 else "0"


def ayar_al(key, default=None):
    """Setting tablosundan ham metin degeri doner; kayit yoksa Tablo 9 varsayilanini kullanir."""
    obj = Setting.objects.filter(pk=key).only("value").first()
    if obj is not None:
        return obj.value
    if key in SPEC_BY_KEY:
        return SPEC_BY_KEY[key]["default"]
    return default


def ayar_int(key):
    return int(ayar_al(key))


def ayar_decimal(key):
    return Decimal(str(ayar_al(key)))


def tum_ayarlar():
    """Tum bilinen ayarlari veritabanindaki guncel degerleriyle ve ustverisiyle doner."""
    stored = dict(Setting.objects.values_list("key", "value"))
    return [
        {
            "key": spec["key"],
            "label": spec["label"],
            "unit": spec["unit"],
            "value_type": spec["value_type"],
            "default": spec["default"],
            "value": stored.get(spec["key"], spec["default"]),
        }
        for spec in SETTING_SPECS
    ]


@transaction.atomic
def ayar_guncelle(updates: dict, user=None):
    """Y-1: Verilen ayar anahtarlarini dogrular, kaydeder ve degisen her ayar icin audit log yazar."""
    if not isinstance(updates, dict) or not updates:
        raise YonetimHatasi("Güncellenecek en az bir ayar gönderilmelidir.")

    normalized = {}
    for key, raw_value in updates.items():
        if key not in SPEC_BY_KEY:
            raise YonetimHatasi(f"Bilinmeyen ayar anahtarı: {key}")
        normalized[key] = _validate_setting_value(SPEC_BY_KEY[key], raw_value)

    # Capraz kural: gecikme tavanı gunluk cezadan kucuk olmasin.
    daily = Decimal(normalized.get("daily_late_fee", ayar_al("daily_late_fee")))
    cap = Decimal(normalized.get("max_late_fee", ayar_al("max_late_fee")))
    if cap > 0 and cap < daily:
        raise YonetimHatasi("Gecikme cezası tavanı günlük gecikme cezasından küçük olamaz.")

    stored = dict(Setting.objects.filter(pk__in=normalized.keys()).values_list("key", "value"))
    for key, new_val in normalized.items():
        old_val = stored.get(key, SPEC_BY_KEY[key]["default"])
        Setting.objects.update_or_create(key=key, defaults={"value": new_val})
        if old_val != new_val:
            audit_yaz(
                action="AYAR_DEGISTIRILDI",
                entity="Setting",
                entity_id=key,
                user=user,
                detail=f"{SPEC_BY_KEY[key]['label']}: {old_val} → {new_val}",
            )
    return tum_ayarlar()


# --------------------------------------------------------------------------- Y-2, Y-3
def audit_yaz(action: str, entity: str, entity_id="", user=None, detail: str = "") -> AuditLog:
    """Y-2: Sistemdeki kritik islemi AuditLog tablosuna yazar."""
    actor = user if (user is not None and getattr(user, "is_authenticated", False)) else None
    return AuditLog.objects.create(
        user=actor,
        action=action,
        entity=entity,
        entity_id="" if entity_id is None else str(entity_id),
        detail=(detail or "")[:500],
    )


def _parse_iso_date(raw: str, field_name: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise exceptions.ValidationError({field_name: "Geçerli tarih olmalı (YYYY-AA-GG)."})


def audit_filtrele(qs, params):
    """Y-3: action, entity, user, date_from, date_to, search filtreleri; gecersiz degerde 400."""
    if actions := params.get("action"):
        qs = qs.filter(action__in=[a.strip() for a in actions.split(",") if a.strip()])
    if entities := params.get("entity"):
        qs = qs.filter(entity__in=[e.strip() for e in entities.split(",") if e.strip()])
    if user_id := params.get("user"):
        if not user_id.isdigit():
            raise exceptions.ValidationError({"user": "Sayı olmalı."})
        qs = qs.filter(user_id=int(user_id))
    if date_from := params.get("date_from"):
        d = _parse_iso_date(date_from, "date_from")
        start = timezone.make_aware(datetime.combine(d, time.min))
        qs = qs.filter(timestamp__gte=start)
    if date_to := params.get("date_to"):
        d = _parse_iso_date(date_to, "date_to")
        end = timezone.make_aware(datetime.combine(d, time.max))
        qs = qs.filter(timestamp__lte=end)
    if search := (params.get("search") or "").strip():
        qs = qs.filter(
            Q(action__icontains=search)
            | Q(entity__icontains=search)
            | Q(entity_id__icontains=search)
            | Q(detail__icontains=search)
            | Q(user__username__icontains=search)
        )
    return qs
