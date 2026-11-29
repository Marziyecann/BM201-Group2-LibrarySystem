from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.api import filter_params
from kimlik.permissions import IsStaff
from kimlik.roles import is_staff_user, own_records

from . import services
from .models import Loan
from .serializers import LendSerializer, LoanSerializer


class LoanViewSet(viewsets.ReadOnlyModelViewSet):
    """Odunc kayitlari. Uye yalnizca kendi oduncunu gorur, baskasininkine 404 alir (11).
    Personel filtreleri: ?status=AKTIF,IADE_EDILDI ?member= ?copy=

    POST /             O-1 odunc verme (personel): {"member": 5, "barcode": "KB000012"}
    POST /<id>/return/ O-2 iade alma (personel)
    POST /<id>/renew/  O-3 sure uzatma (uye kendi oduncunu, personel hepsini)
    """

    serializer_class = LoanSerializer

    def get_permissions(self):
        if self.action in ("create", "return_loan"):
            return [IsStaff()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = own_records(Loan.objects.select_related("copy__book", "member"), self.request.user)
        if is_staff_user(self.request.user):
            qs = filter_params(qs, self.request.query_params, Loan.Status, ["member", "copy"])
        return qs

    def create(self, request):
        data = LendSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        loan = services.odunc_ver(data.validated_data["member"], data.validated_data["barcode"])
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return")
    def return_loan(self, request, pk=None):
        return Response(LoanSerializer(services.iade_al(self.get_object())).data)

    @action(detail=True, methods=["post"])
    def renew(self, request, pk=None):
        return Response(LoanSerializer(services.sure_uzat(self.get_object())).data)
