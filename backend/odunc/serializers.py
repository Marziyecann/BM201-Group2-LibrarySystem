from django.utils import timezone
from rest_framework import serializers

from katalog.models import Copy
from katalog.services import barkod_normalize
from uyelik.models import Member

from . import services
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


class OverdueLoanSerializer(LoanSerializer):
    """O-4 satiri: kac gun gecikti, biriken ceza ve uyeye ulasmak icin iletisim bilgisi."""

    days_overdue = serializers.SerializerMethodField()
    accrued_fee = serializers.SerializerMethodField()
    member_phone = serializers.CharField(source="member.phone", read_only=True)
    member_email = serializers.CharField(source="member.email", read_only=True)

    class Meta(LoanSerializer.Meta):
        fields = LoanSerializer.Meta.fields + ["days_overdue", "accrued_fee", "member_phone", "member_email"]
        read_only_fields = fields

    def _info(self, loan):
        if not hasattr(loan, "_gecikme"):
            loan._gecikme = services.gecikme_bilgisi(loan)
        return loan._gecikme

    def get_days_overdue(self, loan):
        return self._info(loan)["days_overdue"]

    def get_accrued_fee(self, loan):
        return f"{self._info(loan)['accrued_fee']:.2f}"


class BarcodeSerializer(serializers.Serializer):
    barcode = serializers.CharField()


def iade_yaniti(loan):
    """O-2 / O-5 iade yaniti: odunc + yazilan gecikme cezasi + nushanin ayrildigi rezervasyon."""
    data = LoanSerializer(loan).data
    fee, reserved = getattr(loan, "late_fee", None), getattr(loan, "reserved_for", None)
    data["late_fee"] = f"{fee.amount:.2f}" if fee else None
    data["reserved_for"] = {"id": reserved.pk, "member": reserved.member_id, "member_name": reserved.member.name} if reserved else None
    return data
