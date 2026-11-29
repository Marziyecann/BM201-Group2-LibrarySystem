from rest_framework import serializers

from .models import Fine


class FineSerializer(serializers.ModelSerializer):
    member = serializers.IntegerField(source="loan.member_id", read_only=True)
    member_name = serializers.CharField(source="loan.member.name", read_only=True)
    book_title = serializers.CharField(source="loan.copy.book.title", read_only=True)
    copy_barcode = serializers.CharField(source="loan.copy.barcode", read_only=True)
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Fine
        fields = [
            "id", "loan", "member", "member_name", "book_title", "copy_barcode", "type", "type_display",
            "amount", "status", "status_display", "created_at", "paid_date", "cancel_reason",
        ]
        read_only_fields = fields


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300)
