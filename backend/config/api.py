"""Moduller arasi ortak API yardimcilari."""
from rest_framework import exceptions, views


class IsKuraliHatasi(Exception):
    """Servis katmanindaki is kurali ihlali. API'de 400 olarak doner;
    her modulun hata siniflari bundan turer, view'larda try/except gerekmez."""


def exception_handler(exc, context):
    if isinstance(exc, IsKuraliHatasi):
        exc = exceptions.ValidationError({"detail": str(exc)})
    return views.exception_handler(exc, context)


def filter_params(qs, params, choices=None, fk_fields=()):
    """?status=A,B (choices ile dogrulanir) ve ?<fk>=<id> filtreleri; gecersiz deger 400."""
    if (wanted := params.get("status")) and choices is not None:
        statuses = wanted.upper().split(",")
        if unknown := set(statuses) - set(choices.values):
            raise exceptions.ValidationError({"status": f"Geçersiz durum: {', '.join(sorted(unknown))}"})
        qs = qs.filter(status__in=statuses)
    for field in fk_fields:
        if value := params.get(field):
            if not value.isdigit():
                raise exceptions.ValidationError({field: "Sayı olmalı."})
            qs = qs.filter(**{f"{field}_id": value})
    return qs
