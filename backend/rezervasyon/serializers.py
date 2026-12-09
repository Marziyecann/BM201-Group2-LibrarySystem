from rest_framework import serializers

from .models import Reservation


class ReservationSerializer(serializers.ModelSerializer):
    book_title = serializers.CharField(source="book.title", read_only=True)
    member_name = serializers.CharField(source="member.name", read_only=True)
    copy_barcode = serializers.CharField(source="copy.barcode", read_only=True, default=None)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    queue_position = serializers.IntegerField(read_only=True)  # with_queue_position() ekler

    class Meta:
        model = Reservation
        fields = [
            "id", "book", "book_title", "member", "member_name", "copy", "copy_barcode",
            "status", "status_display", "created_at", "pickup_deadline", "queue_position",
        ]
        read_only_fields = ["copy", "status", "created_at", "pickup_deadline"]
        # Personel bir uye adina rezervasyon yapabilir; uye icin oturumdaki uye kullanilir.
        extra_kwargs = {"member": {"required": False}}
        # Tek aktif rezervasyon kisitini servis kontrol eder; DRF'in otomatik
        # unique validator'i member alanini zorunlu yapmasin.
        validators = []
