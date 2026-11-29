from rest_framework import serializers

from . import services
from .models import Author, Book, Category, Copy, Publisher


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ["id", "name"]


class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = ["id", "name"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "parent"]


class BookSerializer(serializers.ModelSerializer):
    author_names = serializers.SlugRelatedField(source="authors", slug_field="name", many=True, read_only=True)
    publisher_name = serializers.CharField(source="publisher.name", read_only=True, default=None)
    available_copies = serializers.IntegerField(read_only=True)
    isbn = serializers.CharField(max_length=17, required=False, allow_blank=True)  # tireli giris kabul edilir

    class Meta:
        model = Book
        fields = [
            "id", "title", "turkish_title", "isbn", "year", "description",
            "publisher", "publisher_name", "authors", "author_names", "categories",
            "is_active", "created_at", "available_copies",
        ]
        read_only_fields = ["is_active", "created_at"]

    def validate_isbn(self, value):
        value = value.replace("-", "").strip().upper()
        if value and (len(value) not in (10, 13) or not value[:-1].isdigit() or not (value[-1].isdigit() or value[-1] == "X")):
            raise serializers.ValidationError("ISBN 10 ya da 13 haneli olmalı.")
        return value


class CopySerializer(serializers.ModelSerializer):
    """N-1/N-2. Durum salt okunur: yalnizca servis katmani (odunc, iade, rezervasyon) degistirir."""

    book_title = serializers.CharField(source="book.title", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    barcode = serializers.CharField(max_length=32, required=False, allow_blank=True)

    class Meta:
        model = Copy
        fields = ["id", "book", "book_title", "barcode", "status", "status_display", "acquired_date"]
        read_only_fields = ["status"]

    def validate_barcode(self, value):
        value = services.barkod_normalize(value)
        if not value and self.instance:
            raise serializers.ValidationError("Barkod boş bırakılamaz.")
        if value and Copy.objects.filter(barcode=value).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError("Bu barkod başka bir nüshada kullanılıyor.")
        return value

    def validate_book(self, book):
        if self.instance and book != self.instance.book:
            raise serializers.ValidationError("Nüshanın kitabı değiştirilemez.")
        return book
