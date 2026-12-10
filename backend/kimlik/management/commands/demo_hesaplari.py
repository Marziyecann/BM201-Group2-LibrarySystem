"""Demo hesaplari (oneri raporu Tablo 11, 4. hafta): her rol icin bir giris hesabi.

Once seed: python manage.py seed_demo
Sonra:     python manage.py demo_hesaplari --password <parola>

Parola verilmezse rastgele uretilip bir kez yazilir; parola depoya yazilmaz. Komut tekrar calistirilabilir:
hesaplar yeniden olusturulmaz, yalnizca parolasi ve rolu guncellenir.

Hesaplar:
- admin        Admin
- kutuphaneci  Kutuphaneci
- uye1@kutuphane.test  Uye; seed'deki en uzun odunc gecmisli uyeye baglanir (oneriler dolu gelir),
                       elinde bir aktif odunc olur (profil ve sure uzatma icin)
- uye2@kutuphane.test  Uye; elinde geciken bir odunc olur (geciken listesi, borc ve iade cezasi icin)
"""
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from katalog.models import Copy
from kimlik import services as hesap
from kimlik.models import PasswordState
from kimlik.roles import ADMIN, KUTUPHANECI, UYE
from odunc.services import OduncHatasi, odunc_ver
from uyelik.models import Member

STAFF = [("admin", ADMIN), ("kutuphaneci", KUTUPHANECI)]
MEMBERS = [("uye1@kutuphane.test", 3), ("uye2@kutuphane.test", 20)]  # (kullanici adi, odunc kac gun once verildi)


class Command(BaseCommand):
    help = "Admin, kutuphaneci ve iki uye demo hesabini olusturur ya da parolasini yeniler."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Butun demo hesaplarinin parolasi (verilmezse rastgele uretilir)")

    @transaction.atomic
    def handle(self, password=None, **opts):
        generated = not password
        password = password or hesap.gecici_parola(12)
        try:
            for username, role in STAFF:
                self.account(username, role, password)
            self.members(password)
        except hesap.HesapHatasi as e:  # or. --password dogrulayicilardan gecmedi
            raise CommandError(str(e))

        self.stdout.write(self.style.SUCCESS("Demo hesaplari hazir. Kullanici adlari:"))
        for username, role in STAFF + [(u, UYE) for u, _ in MEMBERS]:
            self.stdout.write(f"  {username:24} {role}")
        if generated:
            self.stdout.write(self.style.WARNING(f"Parola (yalnizca simdi gosteriliyor): {password}"))

    def members(self, password):
        """Uye hesaplari giris hesabi olmayan seed uyelerine baglanir; once baglananlar yeniden kullanilir."""
        members = list(
            Member.objects.filter(user__isnull=True).annotate(n=Count("loans")).order_by("-n", "id")[: len(MEMBERS)]
        )
        linked = {m.user.username: m for m in Member.objects.filter(user__username__in=[u for u, _ in MEMBERS])}
        for username, days_ago in MEMBERS:
            member = linked.get(username) or (members.pop(0) if members else None)
            if member is None:
                raise CommandError("Hesaba baglanacak uye yok. Once python manage.py seed_demo calistirin.")
            user = self.account(username, UYE, password, first_name=member.name)
            if member.user_id != user.id:
                member.user, member.email = user, username
                member.save(update_fields=["user", "email"])
            self.active_loan(member, days_ago)

    def account(self, username, role, password, first_name=""):
        user, created = User.objects.get_or_create(username=username, defaults={"first_name": first_name})
        if "@" in username:
            user.email = username
        hesap.parola_ayarla(user, password)  # dogrulayicilardan gecer, zorunlu degistirme isareti olmaz
        user.save()
        user.groups.add(Group.objects.get_or_create(name=role)[0])
        PasswordState.objects.update_or_create(user=user, defaults={"must_change": False})
        self.stdout.write(f"{'Olusturuldu' if created else 'Guncellendi'}: {username}")
        return user

    def active_loan(self, member, days_ago):
        """Uyenin aktif oduncu yoksa musait bir nusha verir; days_ago > 14 ise odunc gecikmis olur."""
        if member.loans.active().exists():
            return
        copy = Copy.objects.filter(status=Copy.Status.MUSAIT, book__is_active=True).order_by("?").first()
        if copy is None:
            self.stdout.write(self.style.WARNING("Musait nusha yok; demo oduncu verilmedi."))
            return
        try:
            loan = odunc_ver(member, copy, today=timezone.localdate() - timedelta(days=days_ago))
        except OduncHatasi as e:
            self.stdout.write(self.style.WARNING(f"{member} icin demo oduncu verilemedi: {e}"))
            return
        self.stdout.write(f"  {member.user.username}: {copy.barcode} odunc verildi, son teslim {loan.due_date}")
