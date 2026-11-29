"""U-1 uye kaydi, U-2 arama/duzenleme, U-3 elle askiya alma ve aktiflestirme. Yalnizca personel.
Uyenin kendi profil ekrani U-5 (3. hafta); o zamana kadar uye kendi bilgisini /api/kimlik/me/ ile alir."""
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import filter_params
from kimlik.permissions import IsStaff

from . import services
from .models import Member
from .serializers import MemberSerializer


class MemberViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.ReadOnlyModelViewSet):
    """?search= ad, e-posta, telefon ya da uye no; ?status=AKTIF,ASKIDA. Uye silinmez."""

    serializer_class = MemberSerializer
    permission_classes = [IsStaff]

    def get_queryset(self):
        qs = Member.objects.select_related("user").prefetch_related("categories").order_by("name", "id")
        if q := self.request.query_params.get("search", "").strip():
            cond = Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__contains=q)
            if q.isdigit():
                cond |= Q(pk=int(q))
            qs = qs.filter(cond)
        return filter_params(qs, self.request.query_params, Member.Status)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member, parola = services.uye_kaydet(**serializer.validated_data)
        data = MemberSerializer(member).data
        data["temporary_password"] = parola  # yalnizca bu yanitta, bir kez (oneri raporu 9)
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        serializer.instance = services.uye_guncelle(serializer.instance, **serializer.validated_data)

    @action(detail=True, methods=["post"], url_path="create-account")
    def create_account(self, request, pk=None):
        """Giris hesabi olmayan uyeye (or. seed uyesi) hesap acar."""
        member = self.get_object()
        parola = services.hesap_ac(member)
        return Response({**MemberSerializer(member).data, "temporary_password": parola}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        return Response(MemberSerializer(services.askiya_al(self.get_object())).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return Response(MemberSerializer(services.aktiflestir(self.get_object())).data)
