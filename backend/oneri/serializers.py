from rest_framework import serializers

from katalog.models import Book


class OneriKitapSerializer(serializers.ModelSerializer):
    author_names = serializers.SlugRelatedField(source="authors", slug_field="name", many=True, read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "turkish_title", "author_names", "year"]


class TurTercihiSerializer(serializers.Serializer):
    categories = serializers.ListField(child=serializers.IntegerField(min_value=1))
