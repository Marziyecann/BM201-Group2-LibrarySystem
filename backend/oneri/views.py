from django.shortcuts import get_object_or_404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import APIView

from katalog.models import Book
from katalog.permissions import is_staff_user
from uyelik.models import Member

from . import services
from .serializers import OneriKitapSerializer


class OneriView(APIView):
    """GET /api/oneri/  ML-1 "Sana onerilenler". Uye kendi listesini gorur; personel ?member=<id>.
    Yanitta hangi stratejinin kullanildigi da doner (ALS, TUR, POPULERLIK)."""

    def get(self, request):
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
        strategy, books = services.uyeye_oner(member)
        return Response({"member": member.pk, "strategy": strategy, "results": OneriKitapSerializer(books, many=True).data})


class BenzerKitapView(APIView):
    """GET /api/oneri/benzer/<kitap>/  ML-2 "Bu kitabi alanlar sunlari da aldi" (item-kNN)."""

    def get(self, request, book_id):
        book = get_object_or_404(Book, pk=book_id, is_active=True)
        return Response({"book": book.pk, "results": OneriKitapSerializer(services.benzer_kitaplar(book), many=True).data})
