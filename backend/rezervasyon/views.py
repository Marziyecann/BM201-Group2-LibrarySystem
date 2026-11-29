from rest_framework import mixins, permissions, serializers, viewsets

from config.api import filter_params
from katalog.permissions import is_staff_user

from . import services
from .models import Reservation
from .serializers import ReservationSerializer


class ReservationViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    """R-1 rezervasyon yapma ve listeleme. Uye yalnizca kendi kayitlarini gorur;
    baskasinin kaydina erisirse 404 alir (kayit seviyesinde yetki, 11).
    Personel filtreleri: ?status=, ?book=, ?member=."""

    serializer_class = ReservationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Reservation.objects.select_related("book", "copy").with_queue_position()
        user = self.request.user
        if not is_staff_user(user):
            return qs.filter(member__user=user)
        return filter_params(qs, self.request.query_params, Reservation.Status, ["book", "member"])

    def perform_create(self, serializer):
        user = self.request.user
        if is_staff_user(user):
            member = serializer.validated_data.get("member")
            if member is None:
                raise serializers.ValidationError({"member": "Personel üye seçmelidir."})
        else:
            member = getattr(user, "member", None)
            if member is None:
                raise serializers.ValidationError({"detail": "Hesabınıza bağlı üye kaydı yok."})
        created = services.rezervasyon_yap(member, serializer.validated_data["book"])
        created.queue_position = services.sira_no(created)
        serializer.instance = created
