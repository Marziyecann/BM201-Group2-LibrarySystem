"""K-4: Ilk giriste parola degistirme zorunlulugu backend'de uygulanir; yalnizca arayuze birakilmaz."""
from django.http import JsonResponse

from . import services

# Parolasini degistirmesi gereken kullanicinin erisebildigi uclar.
SERBEST = (
    "/api/kimlik/csrf/",
    "/api/kimlik/login/",
    "/api/kimlik/logout/",
    "/api/kimlik/me/",
    "/api/kimlik/password/",
    "/api/kimlik/password-reset/",
)


class ParolaDegistirmeZorunlu:
    """Gecici parolayla giris yapan kullanici parolasini degistirene kadar diger API istekleri 403 alir.
    Arayuz bu yaniti (code: password_change_required) gorunce parola degistirme ekranina gider."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if (path.startswith("/api/") and not path.startswith(SERBEST)
                and request.user.is_authenticated and services.parola_degismeli(request.user)):
            return JsonResponse(
                {"detail": "Devam etmeden önce geçici parolanızı değiştirmelisiniz.", "code": "password_change_required"},
                status=403,
            )
        return self.get_response(request)
