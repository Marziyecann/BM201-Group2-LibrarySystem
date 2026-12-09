from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("audit-logs", views.AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("settings/", views.SettingListView.as_view(), name="setting-list"),
    path("settings/<str:key>/", views.SettingDetailView.as_view(), name="setting-detail"),
    *router.urls,
]
