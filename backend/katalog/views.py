from django.db.models import Count, Q
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import filter_params
from kimlik.permissions import IsStaff

from .models import Author, Book, Category, Copy, Publisher
from .permissions import IsStaffOrReadOnly, is_staff_user
from . import services
from .serializers import AuthorSerializer, BookSerializer, CategorySerializer, CopySerializer, PublisherSerializer


class ProtectedDestroyMixin:
    """Kitabi olan yazar/yayinevi silinemez; odunc gecmisi ve egitim verisi bozulmasin."""

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.books.exists():
            return Response({"detail": "Bu kayda bağlı kitaplar var, silinemez."}, status=status.HTTP_400_BAD_REQUEST)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuthorViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class PublisherViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Publisher.objects.all()
    serializer_class = PublisherSerializer
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    # Kategori yonetimi (KT-4, P2) 3. haftada; simdilik kitap formu icin liste.
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class BookViewSet(viewsets.ModelViewSet):
    """KT-1 ekleme/duzenleme/hizmet disi birakma, KT-3 arama (?search=baslik, yazar, ISBN)."""

    serializer_class = BookSerializer
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "turkish_title", "authors__name", "isbn"]

    def get_queryset(self):
        qs = Book.objects.select_related("publisher").prefetch_related("authors", "categories").annotate(
            available_copies=Count("copies", filter=Q(copies__status=Copy.Status.MUSAIT))
        ).order_by("title", "id")
        # Uyeler hizmet disi kitaplari gormez; personel ?include_inactive=1 ile gorur.
        if not (is_staff_user(self.request.user) and self.request.query_params.get("include_inactive")):
            qs = qs.filter(is_active=True)
        return qs

    def destroy(self, request, *args, **kwargs):
        # Kitaplar silinmez, hizmet disi birakilir (oneri raporu 9).
        book = self.get_object()
        book.is_active = False
        book.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class CopyViewSet(mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.ReadOnlyModelViewSet):
    """N-1 barkodlu nusha ekleme, N-2 durum takibi (?book=, ?status=, ?search=barkod),
    N-3 kayip/hasar/bulundu/onarildi, N-4 hizmet disi birakma."""

    serializer_class = CopySerializer
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["barcode"]

    def get_queryset(self):
        qs = Copy.objects.select_related("book").order_by("barcode")
        return filter_params(qs, self.request.query_params, Copy.Status, ["book"])

    def perform_create(self, serializer):
        d = serializer.validated_data
        serializer.instance = services.nusha_ekle(
            d["book"], d.get("barcode", ""), d.get("acquired_date"), user=self.request.user
        )

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="kayip")
    def kayip(self, request, pk=None):
        copy, fines = services.kayip_bildir(self.get_object(), user=request.user)
        data = self.get_serializer(copy).data
        data["created_fines"] = [{"id": f.id, "type": f.type, "amount": str(f.amount)} for f in fines]
        return Response(data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="bulundu")
    def bulundu(self, request, pk=None):
        copy, reserved = services.bulundu_bildir(self.get_object(), user=request.user)
        data = self.get_serializer(copy).data
        data["assigned_reservation_id"] = reserved.id if reserved else None
        return Response(data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="hasar")
    def hasar(self, request, pk=None):
        loan = None
        if loan_id := request.data.get("loan"):
            from odunc.models import Loan

            loan = Loan.objects.filter(pk=loan_id).first()
            if loan is None:
                return Response({"loan": ["Ödünç kaydı bulunamadı."]}, status=status.HTTP_400_BAD_REQUEST)
        copy, fines = services.hasar_bildir(self.get_object(), user=request.user, loan=loan)
        data = self.get_serializer(copy).data
        data["created_fines"] = [{"id": f.id, "type": f.type, "amount": str(f.amount)} for f in fines]
        return Response(data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="onarildi")
    def onarildi(self, request, pk=None):
        copy, reserved = services.onarildi_bildir(self.get_object(), user=request.user)
        data = self.get_serializer(copy).data
        data["assigned_reservation_id"] = reserved.id if reserved else None
        return Response(data)

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="hizmet-disi")
    def hizmet_disi(self, request, pk=None):
        copy = services.hizmet_disi_birak(self.get_object(), user=request.user)
        return Response(self.get_serializer(copy).data)
