from django.urls import path

from .views import BenzerKitapView, OneriView

urlpatterns = [
    path("", OneriView.as_view(), name="oneri"),
    path("benzer/<int:book_id>/", BenzerKitapView.as_view(), name="benzer-kitap"),
]
