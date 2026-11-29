from django.contrib import admin

from .models import ModelRun


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ["model_name", "version", "trained_at", "is_active"]
    list_filter = ["model_name", "is_active"]
