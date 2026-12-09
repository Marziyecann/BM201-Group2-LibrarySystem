from django.db.models import Count, Q
from rest_framework import exceptions, filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from config.api import filter_params
from kimlik.permissions import IsStaff

from .models import Author, Book, Category, Copy, Publisher
from .permissions import IsStaffOrReadOnly, is_staff_user
from . import services
from .serializers import AuthorSerializer, BookSerializer, CategorySerializer, CopySerializer, PublisherSerializer


def _turkce_eslesen_idler(rows, query_text: str):
    """Turkce buyuk/kucuk harf ve sadeleştirilmis karakter eslesmesi (SQLite LIKE sinirini asar)."""
    tokens = [services.turkce_sade(tok) for tok in query_text.split() if tok.strip()]
    if not tokens:
        return None
    matched = []
    for row_id, fields in rows:
        haystack = " ".join(services.turkce_sade(f) for f in fields if f)
        if all(tok in haystack for tok in tokens):
            matched.append(row_id)
    return matched


class ProtectedDestroyMixin:
    """Kitabi olan yazar/yayinevi silinemez; odunc gecmisi ve egitim verisi bozulmasin."""

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.books.exists():
            return Response({"detail": "Bu kayda bağlı kitaplar var, silinemez."}, status=status.HTTP_400_BAD_REQUEST)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AuthorViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    serializer_class = AuthorSerializer
    permission_classes = [IsStaffOrReadOnly]

    def get_queryset(self):
        qs = Author.objects.annotate(book_count=Count("books", distinct=True)).order_by("name", "id")
        if search := (self.request.query_params.get("search") or "").strip():
            ids = _turkce_eslesen_idler(
                ((a.id, (a.name,)) for a in qs.only("id", "name")),
                search,
            )
            if ids is not None:
                qs = qs.filter(id__in=ids)
        return qs


class PublisherViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    serializer_class = PublisherSerializer
    permission_classes = [IsStaffOrReadOnly]

    def get_queryset(self):
        qs = Publisher.objects.annotate(book_count=Count("books", distinct=True)).order_by("name", "id")
        if search := (self.request.query_params.get("search") or "").strip():
            ids = _turkce_eslesen_idler(
                ((p.id, (p.name,)) for p in qs.only("id", "name")),
                search,
            )
            if ids is not None:
                qs = qs.filter(id__in=ids)
        return qs


class CategoryViewSet(viewsets.ModelViewSet):
    """KT-4 kategori yonetimi: okuma herkese acik, ekleme/duzenleme/silme personel yetkisinde."""

    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        return Category.objects.select_related("parent").annotate(book_count=Count("books", distinct=True)).order_by("name", "id")

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.books.exists() or obj.children.exists():
            return Response(
                {"detail": "Bu kategoriye bağlı kitaplar veya alt kategoriler var, silinemez."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BookViewSet(viewsets.ModelViewSet):
    """KT-1 ekleme/duzenleme/hizmet disi birakma, KT-3 Turkce arama, KT-5 gelismis filtreleme, KT-6 kapak gorseli."""

    serializer_class = BookSerializer
    permission_classes = [IsStaffOrReadOnly]

    def get_queryset(self):
        qs = Book.objects.select_related("publisher").prefetch_related("authors", "categories").annotate(
            available_copies=Count("copies", filter=Q(copies__status=Copy.Status.MUSAIT), distinct=True)
        ).order_by("title", "id")
        params = self.request.query_params
        # Uyeler hizmet disi kitaplari gormez; personel ?include_inactive=1 ile ya da aktiflestir aksiyonunda gorur.
        include_inactive = is_staff_user(self.request.user) and (
            params.get("include_inactive") in ("1", "true", "True") or self.action == "aktiflestir"
        )
        if not include_inactive:
            qs = qs.filter(is_active=True)

        # KT-5: Gelismis filtreleme (category, year_min, year_max, available)
        if category_raw := params.get("category"):
            cat_ids = [c.strip() for c in category_raw.split(",") if c.strip()]
            if not cat_ids or not all(c.isdigit() for c in cat_ids):
                raise exceptions.ValidationError({"category": "Geçerli kategori kimliği olmalı."})
            qs = qs.filter(categories__id__in=[int(c) for c in cat_ids]).distinct()

        year_min = None
        if year_min_raw := params.get("year_min"):
            try:
                year_min = int(year_min_raw)
            except ValueError:
                raise exceptions.ValidationError({"year_min": "Geçerli yıl olmalı."})
            qs = qs.filter(year__gte=year_min)

        year_max = None
        if year_max_raw := params.get("year_max"):
            try:
                year_max = int(year_max_raw)
            except ValueError:
                raise exceptions.ValidationError({"year_max": "Geçerli yıl olmalı."})
            qs = qs.filter(year__lte=year_max)

        if year_min is not None and year_max is not None and year_min > year_max:
            raise exceptions.ValidationError({"year_min": "Başlangıç yılı bitiş yılından büyük olamaz."})

        if (available_raw := params.get("available")) is not None and available_raw != "":
            val = available_raw.lower()
            if val in ("1", "true"):
                qs = qs.filter(available_copies__gt=0)
            elif val in ("0", "false"):
                qs = qs.filter(available_copies=0)
            else:
                raise exceptions.ValidationError({"available": "Geçersiz müsaitlik filtresi."})

        # KT-3: Turkce buyuk/kucuk harf duyarsiz arama (?search= veya ?q=)
        search = (params.get("search") or params.get("q") or "").strip()
        if search:
            by_id = {}
            for bid, title, tr_title, isbn, author_name in qs.values_list(
                "id", "title", "turkish_title", "isbn", "authors__name"
            ):
                entry = by_id.get(bid)
                if entry is None:
                    entry = [title or "", tr_title or "", isbn or "", []]
                    by_id[bid] = entry
                if author_name:
                    entry[3].append(author_name)
            rows = [(bid, (d[0], d[1], d[2], " ".join(d[3]))) for bid, d in by_id.items()]
            ids = _turkce_eslesen_idler(rows, search)
            if ids is not None:
                qs = qs.filter(id__in=ids)
        return qs

    def destroy(self, request, *args, **kwargs):
        # Kitaplar silinmez, hizmet disi birakilir (oneri raporu 9) ve audit log'a yazilir (Y-2).
        services.kitap_hizmet_disi_birak(self.get_object(), user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], permission_classes=[IsStaff], url_path="aktiflestir")
    def aktiflestir(self, request, pk=None):
        book = services.kitap_aktiflestir(self.get_object(), user=request.user)
        return Response(self.get_serializer(book).data)

    @action(detail=True, methods=["delete"], permission_classes=[IsStaff], url_path="cover")
    def remove_cover(self, request, pk=None):
        book = self.get_object()
        if book.cover_image:
            book.cover_image.delete(save=False)
            book.cover_image = None
            book.save(update_fields=["cover_image"])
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
