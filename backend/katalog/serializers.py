from rest_framework import serializers

from .models import Author, Book, Category, Publisher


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
