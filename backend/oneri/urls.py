from django.urls import path

from .views import BenzerKitapView, OneriView, TurTercihiView, YeniGelenlerView

urlpatterns = [
    path("", OneriView.as_view(), name="oneri"),
    path("benzer/<int:book_id>/", BenzerKitapView.as_view(), name="benzer-kitap"),
    path("tercihler/", TurTercihiView.as_view(), name="tur-tercihleri"),
    path("yeni-gelenler/", YeniGelenlerView.as_view(), name="yeni-gelenler"),
]
