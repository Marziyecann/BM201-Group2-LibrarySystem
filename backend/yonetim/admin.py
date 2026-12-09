from django.contrib import admin

from .models import AuditLog, Setting


@admin.register(Setting)
class SettingAdmin(admin.ModelAdmin):
    list_display = ["key", "value"]
    search_fields = ["key"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    # Audit log kayitlari degistirilemez ve silinemez (oneri raporu 11).
    list_display = ["timestamp", "user", "action", "entity", "entity_id", "detail"]
    list_filter = ["action", "entity"]
    search_fields = ["entity_id", "detail", "user__username"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
