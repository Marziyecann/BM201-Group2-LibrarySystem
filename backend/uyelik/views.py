"""U-1 uye kaydi, U-2 arama/duzenleme, U-3 elle askiya alma ve aktiflestirme, U-4 uye ozeti (personel);
U-5 uyenin kendi profili (/api/uyelik/me/)."""
from django.db.models import Q
from rest_framework import exceptions, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from config.api import filter_params
from kimlik.permissions import IsStaff

from . import services
from .models import Member
from .serializers import MemberSerializer, ProfileSerializer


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
        member, parola = services.uye_kaydet(**serializer.validated_data, yapan=request.user)
        data = MemberSerializer(member).data
        data["temporary_password"] = parola  # yalnizca bu yanitta, bir kez (oneri raporu 9)
        return Response(data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        serializer.instance = services.uye_guncelle(serializer.instance, yapan=self.request.user, **serializer.validated_data)

    @action(detail=True, methods=["post"], url_path="create-account")
    def create_account(self, request, pk=None):
        """Giris hesabi olmayan uyeye (or. seed uyesi) hesap acar."""
        member = self.get_object()
        parola = services.hesap_ac(member, yapan=request.user)
        return Response({**MemberSerializer(member).data, "temporary_password": parola}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        return Response(MemberSerializer(services.askiya_al(self.get_object(), yapan=request.user)).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return Response(MemberSerializer(services.aktiflestir(self.get_object(), yapan=request.user)).data)

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        """U-4: odunc sayilari, borc ve odunc engelleri. Gecmis listeleri:
        /api/odunc/loans/?member=<id> ve /api/ceza/?member=<id>."""
        return Response(services.uye_ozeti(self.get_object()))


class MyProfileView(APIView):
    """U-5: GET kendi profil + ozet; PATCH {"phone": ...}. Uye kaydi olmayan hesap 404 alir.
    Odunc ve ceza gecmisi zaten kayit seviyesinde filtrelenen /api/odunc/loans/ ve /api/ceza/ uclarindan gelir."""

    def member(self, request):
        member = getattr(request.user, "member", None)
        if member is None:
            raise exceptions.NotFound("Hesabınıza bağlı üye kaydı yok.")
        return member

    def response(self, member):
        return Response({**ProfileSerializer(member).data, "summary": services.uye_ozeti(member)})

    def get(self, request):
        return self.response(self.member(request))

    def patch(self, request):
        member = self.member(request)
        data = ProfileSerializer(member, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        return self.response(services.profil_guncelle(member, phone=data.validated_data.get("phone", member.phone)))
