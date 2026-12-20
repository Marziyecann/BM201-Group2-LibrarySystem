from rest_framework import serializers

from katalog.models import Book


class OneriKitapSerializer(serializers.ModelSerializer):
    author_names = serializers.SlugRelatedField(source="authors", slug_field="name", many=True, read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "turkish_title", "author_names", "year"]


class TurTercihiSerializer(serializers.Serializer):
    categories = serializers.ListField(child=serializers.IntegerField(min_value=1))


# Asagidakiler yalnizca API dokumaninda yanitin seklini gosterir.
class OneriYanitSerializer(serializers.Serializer):
    member = serializers.IntegerField()
    strategy = serializers.CharField(help_text="ALS, TUR veya POPULERLIK")
    results = OneriKitapSerializer(many=True)


class BenzerKitapYanitSerializer(serializers.Serializer):
    book = serializers.IntegerField()
    results = OneriKitapSerializer(many=True)


class TurSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class TurTercihiYanitSerializer(serializers.Serializer):
    categories = TurSerializer(many=True)
    min = serializers.IntegerField()


class YeniGelenlerYanitSerializer(serializers.Serializer):
    member = serializers.IntegerField()
    days = serializers.IntegerField()
    preferred = serializers.BooleanField()
    results = OneriKitapSerializer(many=True)
