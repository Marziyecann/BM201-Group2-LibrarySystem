from rest_framework import mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import filter_params
from kimlik.roles import is_staff_user

from . import services
from .models import Reservation
from .serializers import ReservationSerializer


class ReservationViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    """R-1 rezervasyon yapma ve listeleme, R-3 iptal.
    Uye yalnizca kendi kayitlarini gorur ve iptal eder; baskasinin kaydina 404 alir (11).
    Personel filtreleri: ?status=, ?book=, ?member=."""

    serializer_class = ReservationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Reservation.objects.select_related("book", "member", "copy").with_queue_position()
        user = self.request.user
        if not is_staff_user(user):
            return filter_params(qs.filter(member__user=user), self.request.query_params, Reservation.Status)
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
        created = services.rezervasyon_yap(member, serializer.validated_data["book"], user=user)
        created.queue_position = services.sira_no(created)
        serializer.instance = created

    @action(detail=True, methods=["post"], url_path="iptal")
    def iptal(self, request, pk=None):
        """R-3: Rezervasyonu iptal eder (uye yalnizca kendininkini, personel hepsini)."""
        res = services.iptal_et(self.get_object(), user=request.user)
        res.queue_position = None
        return Response(self.get_serializer(res).data)
