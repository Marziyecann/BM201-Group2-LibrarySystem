from django.contrib import admin

from .models import Author, Book, Category, Copy, Publisher

admin.site.register([Author, Publisher, Category, Book])


@admin.register(Copy)
class CopyAdmin(admin.ModelAdmin):
    # Nusha durumu yalnizca servis katmanindan degisir (oneri raporu 11).
    def has_change_permission(self, request, obj=None):
        return False
