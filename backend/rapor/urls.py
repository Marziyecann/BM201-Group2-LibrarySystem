from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="rapor-dashboard"),
    path("populer/", views.PopulerView.as_view(), name="rapor-populer"),
    path("geciken-ve-cezalar/", views.GecikenVeCezalarView.as_view(), name="rapor-geciken-ve-cezalar"),
    path("export/<str:report_type>/<str:fmt>/", views.RaporExportView.as_view(), name="rapor-export"),
]
