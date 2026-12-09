from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.api import filter_params
from kimlik.permissions import IsStaff
from kimlik.roles import is_staff_user, own_records

from . import services
from .models import Loan
from .serializers import BarcodeSerializer, LendSerializer, LoanSerializer, OverdueLoanSerializer, iade_yaniti


class LoanViewSet(viewsets.ReadOnlyModelViewSet):
    """Odunc kayitlari. Uye yalnizca kendi oduncunu gorur, baskasininkine 404 alir (11).
    Filtreler: ?status=AKTIF,IADE_EDILDI (herkes), ?member= ?copy= (personel)

    POST /                   O-1 odunc verme (personel): {"member": 5, "barcode": "KB000012"}
    POST /<id>/return/       O-2 iade alma (personel)
    POST /<id>/renew/        O-3 sure uzatma (uye kendi oduncunu, personel hepsini)
    GET  /overdue/           O-4 geciken oduncler, en cok geciken once (personel); ?member=
    POST /return-by-barcode/ O-5 barkodla iade: {"barcode": "KB000012"} (personel)
    Iade yanitlarinda late_fee (yazilan gecikme cezasi) ve reserved_for (nushanin ayrildigi uye) da doner.
    """

    serializer_class = LoanSerializer

    def get_permissions(self):
        if self.action in ("create", "return_loan", "return_by_barcode", "overdue"):
            return [IsStaff()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = own_records(Loan.objects.select_related("copy__book", "member"), user)
        # ?status= herkes icin (uye kendi kayitlari icinde suzer, U-5); ?member= ve ?copy= yalnizca personel.
        return filter_params(qs, self.request.query_params, Loan.Status, ["member", "copy"] if is_staff_user(user) else [])

    def create(self, request):
        data = LendSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        loan = services.odunc_ver(data.validated_data["member"], data.validated_data["barcode"], user=request.user)
        return Response(LoanSerializer(loan).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return")
    def return_loan(self, request, pk=None):
        return Response(iade_yaniti(services.iade_al(self.get_object(), user=request.user)))

    @action(detail=False, methods=["post"], url_path="return-by-barcode")
    def return_by_barcode(self, request):
        data = BarcodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(iade_yaniti(services.barkodla_iade_al(data.validated_data["barcode"], user=request.user)))

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        qs = filter_params(services.gecikenler(), request.query_params, None, ["member"])
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(OverdueLoanSerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def renew(self, request, pk=None):
        return Response(LoanSerializer(services.sure_uzat(self.get_object(), user=request.user)).data)
