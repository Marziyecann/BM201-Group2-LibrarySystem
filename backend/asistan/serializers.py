from rest_framework import serializers


class AsistanMesajSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=500, trim_whitespace=True)
