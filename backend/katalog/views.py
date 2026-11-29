from django.db.models import Count, Q
from rest_framework import filters, mixins, status, viewsets
from rest_framework.response import Response

from config.api import filter_params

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
    """N-1 barkodlu nusha ekleme, N-2 nusha durum takibi (?book=, ?status=, ?search=barkod).
    Silme yok: hizmet disi birakma N-4 ile servis katmanindan yapilacak."""

    serializer_class = CopySerializer
    permission_classes = [IsStaffOrReadOnly]
    filter_backends = [filters.SearchFilter]
    search_fields = ["barcode"]

    def get_queryset(self):
        qs = Copy.objects.select_related("book").order_by("barcode")
        return filter_params(qs, self.request.query_params, Copy.Status, ["book"])

    def perform_create(self, serializer):
        d = serializer.validated_data
        serializer.instance = services.nusha_ekle(d["book"], d.get("barcode", ""), d.get("acquired_date"))
