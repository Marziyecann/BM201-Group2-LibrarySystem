from django.utils import timezone
from rest_framework import serializers

from katalog.models import Copy
from katalog.services import barkod_normalize
from uyelik.models import Member

from .models import Loan


class LoanSerializer(serializers.ModelSerializer):
    copy_barcode = serializers.CharField(source="copy.barcode", read_only=True)
    book = serializers.IntegerField(source="copy.book_id", read_only=True)
    book_title = serializers.CharField(source="copy.book.title", read_only=True)
    member_name = serializers.CharField(source="member.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    is_overdue = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = [
            "id", "copy", "copy_barcode", "book", "book_title", "member", "member_name",
            "loan_date", "due_date", "return_date", "renew_count", "status", "status_display", "is_overdue",
        ]
        read_only_fields = fields

    def get_is_overdue(self, loan):
        return loan.status == Loan.Status.AKTIF and loan.due_date < timezone.localdate()


class LendSerializer(serializers.Serializer):
    """O-1 istegi: uye no ve nusha barkodu (kutuphaneci barkodu okutur)."""

    member = serializers.PrimaryKeyRelatedField(queryset=Member.objects.all())
    barcode = serializers.CharField()

    def validate_barcode(self, value):
        try:
            return Copy.objects.select_related("book").get(barcode=barkod_normalize(value))
        except Copy.DoesNotExist:
            raise serializers.ValidationError("Bu barkodla bir nüsha yok.")
