from django.shortcuts import get_object_or_404
from rest_framework import exceptions, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import filter_params
from katalog.permissions import is_staff_user
from uyelik.models import Member

from . import services
from .models import Fine
from .serializers import CancelSerializer, FineSerializer


def is_admin(user):
    return user.is_superuser or user.groups.filter(name="Admin").exists()


class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return is_staff_user(request.user)


class IsAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class FineViewSet(viewsets.ReadOnlyModelViewSet):
    """Cezalar. Uye yalnizca kendi cezalarini gorur; baskasinin cezasina erisirse 404 alir (11).
    Personel filtreleri: ?status=, ?type=, ?member=, ?loan=.
    POST <id>/tahsil/  C-2 tahsilat (Admin, Kutuphaneci)
    POST <id>/iptal/   C-4 gerekceli iptal (yalnizca Admin)
    GET  borc/         C-1 borc ozeti (uye: kendisi; personel: ?member=<id>)"""

    serializer_class = FineSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Fine.objects.select_related("loan__member", "loan__copy__book")
        user = self.request.user
        if not is_staff_user(user):
            return qs.filter(loan__member__user=user)
        params = self.request.query_params
        qs = filter_params(qs, params, Fine.Status, ["loan"])
        if fine_type := params.get("type"):
            if fine_type.upper() not in Fine.Type.values:
                raise exceptions.ValidationError({"type": f"Geçersiz tür: {fine_type}"})
            qs = qs.filter(type=fine_type.upper())
        if member := params.get("member"):
            if not member.isdigit():
                raise exceptions.ValidationError({"member": "Sayı olmalı."})
            qs = qs.filter(loan__member_id=member)
        return qs

    @action(detail=True, methods=["post"], permission_classes=[IsStaff])
    def tahsil(self, request, pk=None):
        fine = services.tahsil_et(self.get_object(), user=request.user)
        return Response(FineSerializer(fine).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def iptal(self, request, pk=None):
        data = CancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        fine = services.iptal_et(self.get_object(), data.validated_data["reason"], user=request.user)
        return Response(FineSerializer(fine).data)

    @action(detail=False, methods=["get"])
    def borc(self, request):
        user = request.user
        if is_staff_user(user):
            member_id = request.query_params.get("member", "")
            if not member_id.isdigit():
                raise exceptions.ValidationError({"member": "Personel üye seçmelidir (?member=<id>)."})
            member = get_object_or_404(Member, pk=member_id)
        else:
            member = getattr(user, "member", None)
            if member is None:
                raise exceptions.NotFound("Hesabınıza bağlı üye kaydı yok.")
        unpaid = services.odenmemis_ceza(member)
        accrued = services.biriken_gecikme(member)
        return Response({
            "member": member.pk,
            "unpaid_fines": unpaid,
            "accrued_late_fees": accrued,
            "total": unpaid + accrued,
            "limit": services.borc_limiti(),
            "status": member.status,
            "suspension_reason": member.suspension_reason,
        })
