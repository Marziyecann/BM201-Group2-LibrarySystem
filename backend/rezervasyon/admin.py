from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    # Kural iceren tablo: admin panelinde salt okunur (oneri raporu 11).
    list_display = ["book", "member", "status", "created_at", "pickup_deadline"]
    list_filter = ["status"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
