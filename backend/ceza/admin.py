from django.contrib import admin

from .models import Fine


@admin.register(Fine)
class FineAdmin(admin.ModelAdmin):
    # Kural iceren tablo: admin panelinde salt okunur (oneri raporu 11).
    list_display = ["loan", "type", "amount", "status", "created_at", "paid_date"]
    list_filter = ["type", "status"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
