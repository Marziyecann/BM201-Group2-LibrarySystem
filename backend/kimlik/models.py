from django.conf import settings
from django.db import models


class PasswordState(models.Model):
    """K-4: Giris hesabinin parola durumu. Gecici parolayla acilan hesap (K-3, U-1) ilk giriste
    parolasini degistirmek zorundadir; isaret parola degisince (K-4) ya da sifirlaninca (K-5) kalkar.
    Kaydi olmayan hesap (createsuperuser, demo hesaplari) zorunlu degildir."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="password_state")
    must_change = models.BooleanField(default=False)
    changed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} ({'değiştirmeli' if self.must_change else 'tamam'})"
