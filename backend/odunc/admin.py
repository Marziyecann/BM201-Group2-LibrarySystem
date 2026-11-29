from django.contrib import admin

from .models import Loan


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    # Kural iceren tablolar admin panelinde salt okunurdur; yalnizca servis katmani degistirir (oneri raporu 11).
    list_display = ["id", "copy", "member", "loan_date", "due_date", "return_date", "status"]
    list_filter = ["status"]
    search_fields = ["copy__barcode", "member__name", "copy__book__title"]
    list_select_related = ["copy", "member"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
