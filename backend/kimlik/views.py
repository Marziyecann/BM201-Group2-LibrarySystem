"""K-1 giris/cikis ve K-3 personel hesabi yonetimi."""
import logging

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import services
from .permissions import IsAdmin
from .roles import ADMIN, STAFF_ROLES
from .serializers import LoginSerializer, MeSerializer, StaffSerializer

logger = logging.getLogger(__name__)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Arayuz acilista bunu cagirir; csrftoken cerezi yazilir, yazma isteklerinde
    X-CSRFToken basligiyla geri gonderilir (oneri raporu 6.4)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"detail": "CSRF çerezi ayarlandı."})


class LoginView(APIView):
    """K-1. Dakikada en fazla 5 deneme (11); fazlasi 429 alir."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        # DRF anonim istekte CSRF bakmaz; giris CSRF'ine karsi burada zorunlu tutulur.
        SessionAuthentication().enforce_csrf(request)
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = authenticate(request, **data.validated_data)
        # shortcut: Audit log (Y-2, Marziye) gelince basarili/basarisiz girisler oraya yazilacak (11).
        if user is None:
            logger.warning("Basarisiz giris: %s", data.validated_data["username"])
            return Response({"detail": "Kullanıcı adı veya parola hatalı."}, status=status.HTTP_400_BAD_REQUEST)
        login(request, user)
        logger.info("Giris: %s", user.username)
        return Response(MeSerializer(user).data)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """Oturumdaki kullanici, rolleri ve uye kaydi. Oturum yoksa 403."""

    def get(self, request):
        return Response(MeSerializer(request.user).data)


class StaffViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.ReadOnlyModelViewSet):
    """K-3 personel hesabi yonetimi (yalnizca Admin). Hesap silinmez, pasiflestirilir (is_active=false)."""

    serializer_class = StaffSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        return (User.objects.filter(Q(groups__name__in=STAFF_ROLES) | Q(is_superuser=True))
                .distinct().prefetch_related("groups").order_by("username"))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        user, parola = services.hesap_olustur(
            username=v["username"], role=v["role"], email=v.get("email", ""),
            first_name=v.get("first_name", ""), last_name=v.get("last_name", ""),
        )
        data = StaffSerializer(user).data
        data["temporary_password"] = parola  # yalnizca bu yanitta, bir kez
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        user = serializer.instance
        new_role = serializer.validated_data.pop("role", None)
        # Istegi yapan hep aktif bir Admin; kendini kilitleyemezse sistem Admin'siz de kalamaz.
        if user == self.request.user and (serializer.validated_data.get("is_active") is False or new_role not in (None, ADMIN)):
            raise services.HesapHatasi("Kendi hesabınızı pasifleştiremez ya da Admin rolünüzü kaldıramazsınız.")
        serializer.save()
        if new_role:
            services.rol_degistir(user, new_role)
