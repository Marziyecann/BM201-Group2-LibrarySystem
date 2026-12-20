from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import APIView

from katalog.models import Book
from katalog.permissions import is_staff_user
from uyelik.models import Member

from . import services
from .serializers import (
    BenzerKitapYanitSerializer,
    OneriKitapSerializer,
    OneriYanitSerializer,
    TurTercihiSerializer,
    TurTercihiYanitSerializer,
    YeniGelenlerYanitSerializer,
)

# API dokumani (/api/docs/) icin; davranisi degistirmez.
UYE_PARAMETRESI = OpenApiParameter("member", int, description="Üye numarası. Personel için zorunlu; üyede yok sayılır.")


def _uye_sec(request):
    user = request.user
    if is_staff_user(user):
        member_id = request.query_params.get("member", "")
        if not member_id.isdigit():
            raise exceptions.ValidationError({"member": "Personel üye seçmelidir (?member=<id>)."})
        return get_object_or_404(Member, pk=member_id)
    member = getattr(user, "member", None)
    if member is None:
        raise exceptions.NotFound("Hesabınıza bağlı üye kaydı yok.")
    return member


class OneriView(APIView):
    """GET /api/oneri/  ML-1 "Sana onerilenler". Uye kendi listesini gorur; personel ?member=<id>.
    Yanitta hangi stratejinin kullanildigi da doner (ALS, TUR, POPULERLIK)."""

    @extend_schema(parameters=[UYE_PARAMETRESI], responses=OneriYanitSerializer)
    def get(self, request):
        member = _uye_sec(request)
        strategy, books = services.uyeye_oner(member)
        return Response({"member": member.pk, "strategy": strategy, "results": OneriKitapSerializer(books, many=True).data})


class BenzerKitapView(APIView):
    """GET /api/oneri/benzer/<kitap>/  ML-2 "Bu kitabi alanlar sunlari da aldi" (item-kNN)."""

    @extend_schema(responses=BenzerKitapYanitSerializer)
    def get(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id, is_active=True)
        return Response({"book": book.pk, "results": OneriKitapSerializer(services.benzer_kitaplar(book), many=True).data})


class TurTercihiView(APIView):
    """GET/PUT /api/oneri/tercihler/  ML-3 uyenin tur tercihleri (en az 3 tur)."""

    def _uye(self, request):
        member = getattr(request.user, "member", None)
        if member is None:
            raise exceptions.NotFound("Hesabınıza bağlı üye kaydı yok.")
        return member

    def _yanit(self, categories):
        return {
            "categories": [{"id": c.pk, "name": c.name} for c in categories],
            "min": services.MIN_TUR_TERCIHI,
        }

    @extend_schema(responses=TurTercihiYanitSerializer)
    def get(self, request):
        member = self._uye(request)
        return Response(self._yanit(services.tur_tercihleri(member)))

    @extend_schema(request=TurTercihiSerializer, responses=TurTercihiYanitSerializer)
    def put(self, request):
        member = self._uye(request)
        serializer = TurTercihiSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        categories = services.tur_tercihlerini_kaydet(
            member, serializer.validated_data["categories"], user=request.user,
        )
        return Response(self._yanit(categories))


class YeniGelenlerView(APIView):
    """GET /api/oneri/yeni-gelenler/  ML-4 uyenin tercih ettigi turlerde son 30 gunde eklenen kitaplar."""

    @extend_schema(parameters=[UYE_PARAMETRESI], responses=YeniGelenlerYanitSerializer)
    def get(self, request):
        member = _uye_sec(request)
        books, preferred = services.yeni_gelenler(member)
        return Response({
            "member": member.pk,
            "days": services.YENI_GELEN_GUN,
            "preferred": preferred,
            "results": OneriKitapSerializer(books, many=True).data,
        })
